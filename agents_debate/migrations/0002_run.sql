-- 0002 (rescue Wave 5 row 5.1; design 10 sections 3 to 6, design 11, design 12 sections 2 and 8,
-- rulings B5, B9, B11, B17, F28). The run: lease and engine-state columns on debates; turns,
-- interventions, agents (kind connected), seat_tokens, runners, results; the definers that
-- write the tenant.denied audit act and the result of a debate stopped in the API; the
-- runner's three definers (row 5.2, at the end).
-- Run by `agents-debate migrate` as ad_migrate, which owns everything here.
-- Rollback: rollback/0002_run.down.sql.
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
    -- The largest allowed debate: 8 debaters x 20 rounds x a 64 KiB speech is about 10 MiB,
    -- plus the brief, the room's interventions and the judge (W5-01).
    ADD COLUMN engine_state      jsonb
        CHECK (engine_state IS NULL OR octet_length(engine_state::text) <= 16777216),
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
-- pair now, at most one row per user and workspace a minute, and at most 10 rows per user a
-- minute across all workspaces (ruling F32). Returns true when it wrote.
CREATE INDEX audit_log_denied_idx ON agents_debate.audit_log (actor_user_id, created_at)
    WHERE action = 'tenant.denied';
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
    -- One lock per user: both caps below are counted under it.
    PERFORM pg_advisory_xact_lock(hashtextextended('ad_audit_denied:' || p_user, 0));
    IF EXISTS (SELECT 1 FROM agents_debate.audit_log
               WHERE tenant = p_tenant AND actor_user_id = p_user AND action = 'tenant.denied'
                 AND created_at > clock_timestamp() - interval '1 minute')
       OR (SELECT count(*) FROM agents_debate.audit_log
           WHERE actor_user_id = p_user AND action = 'tenant.denied'
             AND created_at > clock_timestamp() - interval '1 minute') >= 10 THEN
        RETURN false;
    END IF;
    INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, detail, created_at)
    VALUES (p_tenant, p_user, 'tenant.denied', '{"actor_kind": "user"}', clock_timestamp());
    RETURN true;
END $$;
REVOKE ALL ON FUNCTION agents_debate.ad_audit_denied(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_audit_denied(text, text) TO ad_app;  -- not ad_runner

-- A debate stopped while no runner holds it (queued, or paused) ends in the API, which has no
-- INSERT on results. This definer writes that debate's one result in the stop's transaction:
-- only for a stopped debate of the caller's gated workspace, and only once (NEW-141).
CREATE FUNCTION agents_debate.ad_stopped_result(p_debate uuid, p_document jsonb, p_markdown text)
RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
BEGIN
    INSERT INTO agents_debate.results (debate_id, tenant, document, markdown)
    SELECT d.id, d.tenant, p_document, coalesce(p_markdown, '') FROM agents_debate.debates d
    WHERE d.id = p_debate AND d.tenant = agents_debate.ad_tenant() AND d.status = 'stopped'
    ON CONFLICT (debate_id) DO NOTHING;
    RETURN FOUND;
END $$;
REVOKE ALL ON FUNCTION agents_debate.ad_stopped_result(uuid, jsonb, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_stopped_result(uuid, jsonb, text) TO ad_app;

-- The runner (design 10 section 5, rulings B10, B11, row 5.2). Three definers, EXECUTE for
-- ad_runner only. A runner reads and writes debate rows only inside a transaction that
-- ad_set_runner_context opened for a debate it holds, at the epoch it holds.

-- A runner says it is alive. runners holds no debate data; no runtime role has a grant on it.
CREATE FUNCTION agents_debate.ad_runner_seen(p_runner text, p_kinds text[], p_version text,
                                             p_host text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    INSERT INTO agents_debate.runners (id, kinds, version, host)
    VALUES (left(p_runner, 128), p_kinds, left(p_version, 40), left(p_host, 128))
    ON CONFLICT (id) DO UPDATE SET kinds = EXCLUDED.kinds, version = EXCLUDED.version,
                                   host = EXCLUDED.host, last_seen_at = now() $$;

-- Take one debate: queued, running with a lease that ran out, or paused (and let go) for longer
-- than its max_pause_minutes, whose local kinds this runner offers. Every claim raises the
-- epoch; taking a running one is a reclaim. A claim that would be the fourth reclaim in a row
-- ends the debate as failed (reclaim_limit) without loading its state, and the search goes on.
-- A pause that went on too long is taken with status_reason pause_limit: the runner ends it at
-- the judge (design 10 section 6). Returns no row when there is nothing to take.
CREATE FUNCTION agents_debate.ad_claim_debate(p_runner text, p_kinds text[], p_lease_s int)
RETURNS TABLE (claimed_id uuid, claimed_epoch int, claimed_resumed boolean)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    d record;
    v_seq bigint;
BEGIN
    IF coalesce(p_runner, '') = '' OR p_lease_s IS NULL OR p_lease_s NOT BETWEEN 5 AND 300 THEN
        RAISE EXCEPTION 'bad claim' USING ERRCODE = '22023';
    END IF;
    LOOP
        SELECT x.id, x.tenant, x.status, x.reclaims, x.round, x.started_at,
               x.engine_state IS NOT NULL AS has_state
          INTO d FROM agents_debate.debates x
         WHERE (x.status = 'queued' OR (x.status = 'running' AND x.lease_until < now())
                OR (x.status = 'paused' AND coalesce(x.lease_until, '-infinity') < now()
                    AND x.paused_at < now() - make_interval(mins => coalesce(
                        (x.config -> 'limits' ->> 'max_pause_minutes')::int, 1440))))
           AND x.local_kinds <@ p_kinds
         ORDER BY x.queued_at NULLS LAST, x.created_at
         LIMIT 1 FOR UPDATE SKIP LOCKED;
        IF NOT FOUND THEN
            RETURN;
        END IF;
        UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = d.id
        RETURNING next_seq - 1 INTO v_seq;
        IF d.status = 'running' AND d.reclaims >= 3 THEN
            UPDATE agents_debate.debates
               SET status = 'failed', status_reason = 'reclaim_limit', ended_at = now(),
                   runner_id = NULL, lease_until = NULL, current_turn_id = NULL,
                   lease_epoch = lease_epoch + 1
             WHERE id = d.id;
            INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, actor_id,
                                              round, payload)
            VALUES (d.tenant, d.id, v_seq, 'debate.completed', 'runner', p_runner, d.round,
                    jsonb_build_object('status', 'failed', 'reason', 'reclaim_limit',
                        'rounds', d.round, 'duration_s',
                        floor(extract(epoch FROM now() - coalesce(d.started_at, now())))::int));
            PERFORM pg_notify('ad_events', d.id::text);
            CONTINUE;
        END IF;
        UPDATE agents_debate.debates x
           SET status = 'running', runner_id = p_runner, paused_at = NULL,
               status_reason = CASE WHEN d.status = 'paused' OR x.status_reason = 'pause_limit'
                                    THEN 'pause_limit' END,
               lease_until = now() + make_interval(secs => p_lease_s),
               lease_epoch = x.lease_epoch + 1,
               reclaims = x.reclaims + CASE WHEN d.status = 'running' THEN 1 ELSE 0 END,
               started_at = coalesce(x.started_at, now())
         WHERE x.id = d.id
        RETURNING x.id, x.lease_epoch, d.has_state INTO claimed_id, claimed_epoch, claimed_resumed;
        INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, actor_id,
                                          round, payload)
        SELECT d.tenant, d.id, v_seq,
               CASE WHEN d.has_state THEN 'debate.resumed' ELSE 'debate.started' END,
               'runner', p_runner, d.round,
               CASE WHEN d.has_state
                    THEN jsonb_build_object('runner_id', p_runner, 'epoch', claimed_epoch,
                             'from_seq', v_seq - 1, 'reclaims', x.reclaims)
                    ELSE jsonb_build_object('runner_id', p_runner, 'epoch', claimed_epoch) END
          FROM agents_debate.debates x WHERE x.id = d.id;
        PERFORM pg_notify('ad_events', d.id::text);
        RETURN NEXT;
        RETURN;
    END LOOP;
END $$;

-- The runner's gate: the context row for the debate's workspace, role 'runner', only for the
-- runner and epoch that hold the debate now, while it is running or paused: a debate the API
-- ended or queued again is not the runner's any more (W5-02). 42501 means the lease is lost (B11).
CREATE FUNCTION agents_debate.ad_set_runner_context(p_debate uuid, p_runner text, p_epoch int)
RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_tenant text;
BEGIN
    SELECT tenant INTO v_tenant FROM agents_debate.debates
     WHERE id = p_debate AND runner_id = p_runner AND lease_epoch = p_epoch
       AND status IN ('running', 'paused');
    IF v_tenant IS NULL THEN
        RAISE EXCEPTION 'lease lost' USING ERRCODE = '42501';
    END IF;
    INSERT INTO agents_debate.ad_context (pid, txid, tenant, user_id, role)
    VALUES (pg_backend_pid(), txid_current(), v_tenant, p_runner, 'runner')
    ON CONFLICT (pid) DO UPDATE SET txid = EXCLUDED.txid, tenant = EXCLUDED.tenant,
                                    user_id = EXCLUDED.user_id, role = EXCLUDED.role;
    RETURN v_tenant;
END $$;

REVOKE ALL ON FUNCTION agents_debate.ad_runner_seen(text, text[], text, text),
    agents_debate.ad_claim_debate(text, text[], int),
    agents_debate.ad_set_runner_context(uuid, text, int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_runner_seen(text, text[], text, text),
    agents_debate.ad_claim_debate(text, text[], int),
    agents_debate.ad_set_runner_context(uuid, text, int) TO ad_runner;  -- not ad_app

-- Seat tokens (B5, design 12 section 2, row 5.5). A seat process holds no AM credential, so no
-- context exists before this lookup: the definer reads the token row by its SHA-256 and returns
-- the agent, its workspace and its owner; the API then runs ad_set_context(workspace, owner),
-- which checks the owner's live membership on every use. p_turn is false when the token was
-- sent to any capability but turns.next, submit or decline: such a use, and a revoked or
-- expired token, returns no row and is audited as seat_token.refused, one row per token a
-- minute. EXECUTE for ad_app only.
CREATE FUNCTION agents_debate.ad_seat_token_lookup(p_sha text, p_turn boolean)
RETURNS TABLE (agent_id uuid, tenant text, owner_user_id text)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE r record;
BEGIN
    SELECT t.id, t.agent_id, t.tenant, a.owner_user_id, t.revoked_at, t.expires_at INTO r
      FROM agents_debate.seat_tokens t
      JOIN agents_debate.agents a ON a.tenant = t.tenant AND a.id = t.agent_id
     WHERE t.token_sha256 = p_sha;
    IF NOT FOUND THEN
        RETURN;  -- an unknown token names no workspace: nothing to record
    END IF;
    IF p_turn AND r.revoked_at IS NULL AND (r.expires_at IS NULL OR r.expires_at > now()) THEN
        UPDATE agents_debate.seat_tokens SET last_used_at = now()
         WHERE id = r.id AND (last_used_at IS NULL OR last_used_at < now() - interval '1 minute');
        agent_id := r.agent_id; tenant := r.tenant; owner_user_id := r.owner_user_id;
        RETURN NEXT;
        RETURN;
    END IF;
    PERFORM pg_advisory_xact_lock(hashtextextended('ad_seat_token_refused:' || r.id::text, 0));
    IF NOT EXISTS (SELECT 1 FROM agents_debate.audit_log l
                   WHERE l.tenant = r.tenant AND l.action = 'seat_token.refused'
                     AND l.target = r.id::text
                     AND l.created_at > clock_timestamp() - interval '1 minute') THEN
        INSERT INTO agents_debate.audit_log (tenant, actor_user_id, action, target, detail, created_at)
        VALUES (r.tenant, r.owner_user_id, 'seat_token.refused', r.id::text,
                jsonb_build_object('actor_kind', 'seat', 'agent_id', r.agent_id,
                    'reason', CASE WHEN NOT p_turn THEN 'not_a_turn_call'
                                   WHEN r.revoked_at IS NOT NULL THEN 'revoked' ELSE 'expired' END),
                clock_timestamp());
    END IF;
END $$;
REVOKE ALL ON FUNCTION agents_debate.ad_seat_token_lookup(text, boolean) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_seat_token_lookup(text, boolean) TO ad_app;  -- not ad_runner
