-- 0002 (rescue Wave 5 row 5.1; design 10 sections 3 to 6, design 11, design 12 sections 2 and 8,
-- rulings B5, B9, B11, B17, F28). The run: lease and engine-state columns on debates; turns,
-- interventions, agents (kind connected), seat_tokens, runners, results; the definer that
-- writes the tenant.denied audit act. Run by `agents-debate migrate` as ad_migrate, which owns
-- everything here. Rollback: rollback/0002_run.down.sql.
--
-- Same rules as 0001: every tenant table carries (tenant, debate_id) to its debate, gets policy
-- T for both runtime roles, and RLS is ENABLED, never FORCED. Events keep their gapless seq from
-- debates.next_seq under the debate's row lock (design 10 section 5); nothing here changes that.
SET LOCAL lock_timeout = '5s';

-- The lease, the snapshot and the run limits (design 10 sections 3 and 5).
ALTER TABLE agents_debate.debates
    ADD COLUMN current_turn_id   uuid,
    ADD COLUMN local_kinds       text[] NOT NULL DEFAULT '{}',
    ADD COLUMN runner_id         text,
    ADD COLUMN lease_until       timestamptz,
    ADD COLUMN lease_epoch       int NOT NULL DEFAULT 0,
    ADD COLUMN reclaims          int NOT NULL DEFAULT 0,
    ADD COLUMN engine_state      jsonb
        CHECK (engine_state IS NULL OR octet_length(engine_state::text) <= 1048576),
    ADD COLUMN deadline_at       timestamptz,
    ADD COLUMN paused_at         timestamptz,
    ADD COLUMN stop_requested_at timestamptz;
CREATE INDEX debates_claim_idx ON agents_debate.debates (status, queued_at);

-- A child row names its seat through (debate_id, seat_id), so it cannot point at a seat of
-- another debate (a foreign-key check does not apply row-level security).
ALTER TABLE agents_debate.seats ADD UNIQUE (debate_id, id);

CREATE TABLE agents_debate.turns (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant         text NOT NULL,
    debate_id      uuid NOT NULL,
    seat_id        uuid NOT NULL,
    round          int NOT NULL CHECK (round >= 0),
    stage          text NOT NULL CHECK (stage IN
                       ('opening', 'cross_exam', 'rebuttal', 'closing', 'judge')),
    attempt        int NOT NULL DEFAULT 1 CHECK (attempt >= 1),
    status         text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'offered',
                       'claimed', 'submitted', 'accepted', 'failed', 'expired', 'canceled')),
    instruction    text NOT NULL DEFAULT '',
    system_prompt  text NOT NULL DEFAULT '',
    obligations    jsonb NOT NULL DEFAULT '[]',
    policy         jsonb NOT NULL DEFAULT '{}',
    deadline_at    timestamptz,
    claimed_by     text,
    claimed_at     timestamptz,
    token_sha256   text CHECK (token_sha256 ~ '^[0-9a-f]{64}$'),
    text           text CHECK (octet_length(text) <= 65536),  -- a speech is at most 64 KiB
    sources        jsonb NOT NULL DEFAULT '[]',
    remote_task_id text,
    error_code     text,
    speech_seq     bigint,
    created_at     timestamptz NOT NULL DEFAULT now(),
    meta           jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE,
    FOREIGN KEY (debate_id, seat_id) REFERENCES agents_debate.seats (debate_id, id) ON DELETE CASCADE,
    UNIQUE (debate_id, seat_id, round, stage, attempt)
);
-- A speech is accepted once, whoever retries; a seat has one open turn (design 10 section 3).
CREATE UNIQUE INDEX turns_accepted_once ON agents_debate.turns (debate_id, seat_id, round, stage)
    WHERE status = 'accepted';
CREATE UNIQUE INDEX turns_one_open ON agents_debate.turns (debate_id, seat_id)
    WHERE status IN ('pending', 'offered', 'claimed', 'submitted');

CREATE TABLE agents_debate.interventions (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant            text NOT NULL,
    debate_id         uuid NOT NULL,
    user_id           text NOT NULL,
    display_name      text NOT NULL DEFAULT '',
    kind              text NOT NULL DEFAULT 'comment'
                          CHECK (kind IN ('comment', 'question', 'flag')),
    target_seat_id    uuid,
    text              text NOT NULL CHECK (char_length(text) BETWEEN 1 AND 2000),
    status            text NOT NULL DEFAULT 'queued'
                          CHECK (status IN ('queued', 'delivered', 'dropped')),
    event_seq         bigint,
    delivered_turn_id uuid,
    idempotency_key   text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    meta              jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE,
    FOREIGN KEY (debate_id, target_seat_id) REFERENCES agents_debate.seats (debate_id, id)
        ON DELETE CASCADE,
    UNIQUE (debate_id, user_id, idempotency_key)
);
CREATE INDEX interventions_queue_idx ON agents_debate.interventions (debate_id, status, event_seq);

-- Registered agents. Kind a2a and its columns arrive with Wave 9 (migration 0005).
CREATE TABLE agents_debate.agents (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant          text NOT NULL,
    name            text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 80),
    kind            text NOT NULL DEFAULT 'connected' CHECK (kind IN ('connected')),
    owner_user_id   text NOT NULL,
    status          text NOT NULL DEFAULT 'unverified'
                        CHECK (status IN ('unverified', 'healthy', 'unhealthy', 'disabled')),
    last_seen_at    timestamptz,
    last_error_code text,
    busy_turn_id    uuid,
    created_by      text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    meta            jsonb NOT NULL DEFAULT '{}',
    UNIQUE (tenant, id),
    UNIQUE (tenant, name)
);

-- Seat tokens (B5): only the SHA-256 of a sk_ad_seat_ token is stored; prefix is for display.
CREATE TABLE agents_debate.seat_tokens (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant       text NOT NULL,
    agent_id     uuid NOT NULL,
    token_sha256 text NOT NULL UNIQUE CHECK (token_sha256 ~ '^[0-9a-f]{64}$'),
    prefix       text NOT NULL CHECK (char_length(prefix) = 8),
    created_by   text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    last_used_at timestamptz,
    expires_at   timestamptz,
    revoked_at   timestamptz,
    meta         jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, agent_id) REFERENCES agents_debate.agents (tenant, id) ON DELETE CASCADE
);

-- Live runners. No tenant and no debate data, so no RLS; it sits in the catalogue test's
-- exempt set, and no runtime role has a grant on it.
CREATE TABLE agents_debate.runners (
    id           text PRIMARY KEY,
    kinds        text[] NOT NULL DEFAULT '{}',
    version      text,
    host         text,
    started_at   timestamptz NOT NULL DEFAULT now(),
    last_seen_at timestamptz NOT NULL DEFAULT now()
);

-- A result is written once (PK debate_id; no UPDATE grant).
CREATE TABLE agents_debate.results (
    debate_id  uuid PRIMARY KEY,
    tenant     text NOT NULL,
    schema     text NOT NULL DEFAULT 'debate-result/1',
    document   jsonb NOT NULL,
    markdown   text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    meta       jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE
);

-- Grants. The API never reads the engine snapshot and never writes the runner's lease
-- columns: column grants on debates for ad_app (design 10 section 3).
REVOKE SELECT, INSERT, UPDATE ON agents_debate.debates FROM ad_app;
GRANT SELECT (id, tenant, title, topic, brief, language, config, status, status_reason, round,
              next_seq, created_by, idempotency_key, created_at, queued_at, started_at, ended_at,
              archived_at, meta, current_turn_id, local_kinds, runner_id, lease_until,
              lease_epoch, reclaims, deadline_at, paused_at, stop_requested_at)
    ON agents_debate.debates TO ad_app;
GRANT INSERT (id, tenant, title, topic, brief, language, config, status, status_reason, round,
              next_seq, created_by, idempotency_key, created_at, queued_at, started_at, ended_at,
              archived_at, meta, local_kinds, deadline_at, paused_at, stop_requested_at),
      UPDATE (title, topic, brief, language, config, status, status_reason, round, next_seq,
              queued_at, started_at, ended_at, archived_at, meta, local_kinds, deadline_at,
              paused_at, stop_requested_at)
    ON agents_debate.debates TO ad_app;

GRANT SELECT, INSERT, UPDATE ON agents_debate.turns TO ad_app, ad_runner;
GRANT SELECT, INSERT, UPDATE ON agents_debate.interventions TO ad_app;
GRANT SELECT, UPDATE ON agents_debate.interventions TO ad_runner;
GRANT SELECT, INSERT, UPDATE, DELETE ON agents_debate.agents TO ad_app;
GRANT SELECT, UPDATE ON agents_debate.agents TO ad_runner;
GRANT SELECT, INSERT, UPDATE ON agents_debate.seat_tokens TO ad_app;  -- revoke sets revoked_at
GRANT SELECT ON agents_debate.results TO ad_app;
GRANT SELECT, INSERT ON agents_debate.results TO ad_runner;

ALTER TABLE agents_debate.turns ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.interventions ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.agents ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.seat_tokens ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.results ENABLE ROW LEVEL SECURITY;

CREATE POLICY t ON agents_debate.turns FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.interventions FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.agents FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.seat_tokens FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.results FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));

-- Ruling F28: a refused gate leaves no context, so ad_app cannot insert the tenant.denied row
-- itself. This definer records it after the refusal: only when the gate would refuse the same
-- pair now, and at most one row per user and workspace a minute. Returns true when it wrote.
CREATE FUNCTION agents_debate.ad_audit_denied(p_tenant text, p_user text) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    IF coalesce(p_tenant, '') = '' OR coalesce(p_user, '') = ''
       OR char_length(p_tenant) > 128 OR char_length(p_user) > 128 THEN
        RETURN false;  -- shortcut: an unbounded id is not recorded; the API refuses it anyway
    END IF;
    IF p_tenant ~ '^team_' THEN
        IF agents_memory.am_member_role(p_tenant, p_user) IS NOT NULL THEN
            RETURN false;  -- a member: the gate lets this pair in, so there is nothing to record
        END IF;
    ELSIF p_tenant = p_user THEN
        RETURN false;      -- the caller's own personal workspace
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended('ad_audit_denied:' || p_tenant || ':' || p_user, 0));
    IF EXISTS (SELECT 1 FROM agents_debate.audit_log
               WHERE tenant = p_tenant AND actor_user_id = p_user AND action = 'tenant.denied'
                 AND created_at > clock_timestamp() - interval '1 minute') THEN
        RETURN false;
    END IF;
    INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, detail, created_at)
    VALUES (p_tenant, p_user, 'tenant.denied', '{"actor_kind": "user"}', clock_timestamp());
    RETURN true;
END $$;
REVOKE ALL ON FUNCTION agents_debate.ad_audit_denied(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_audit_denied(text, text) TO ad_app;  -- not ad_runner
