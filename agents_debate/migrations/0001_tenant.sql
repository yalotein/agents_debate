-- 0001 (rescue Wave 4 row 4.1; design 10 sections 2 and 3, design 12 section 3, rulings B6, B9).
-- The tenant store: the context gate and its readers, debates, seats, events, audit_log.
-- Run by `agents-debate migrate` as ad_migrate, which owns everything here; schema_migrations
-- is made by the runner. `agents-debate provision` made the roles and the grants on
-- agents_memory.am_member_role. Rollback: rollback/0001_tenant.down.sql.
--
-- Row-level security is ENABLED, never FORCED: policies bind ad_app and ad_runner; the owner
-- ad_migrate is not bound, which is what lets the definer functions read ad_context.
-- No policy reads a session setting: the tenant comes from a row only the gate can write,
-- keyed by backend pid and transaction id, so a raw set_config changes nothing.
SET LOCAL lock_timeout = '5s';

GRANT USAGE ON SCHEMA agents_debate TO ad_app, ad_runner;

-- One row per database connection. No grant to any runtime role: only definer functions
-- read or write it. UNLOGGED: a context never needs to survive a crash.
CREATE UNLOGGED TABLE agents_debate.ad_context (
    pid     int PRIMARY KEY,
    txid    bigint NOT NULL,
    tenant  text NOT NULL,
    user_id text NOT NULL,
    role    text NOT NULL
);

-- The gate. Team: AM's live membership, now, with no cache. Personal: tenant equals user.
CREATE FUNCTION agents_debate.ad_set_context(p_tenant text, p_user text) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_role text;
BEGIN
    IF p_tenant IS NULL OR p_user IS NULL OR p_tenant = '' OR p_user = '' THEN
        RAISE EXCEPTION 'no debate scope' USING ERRCODE = '42501';
    ELSIF p_tenant ~ '^team_' THEN
        v_role := agents_memory.am_member_role(p_tenant, p_user);
        IF v_role IS NULL THEN
            RAISE EXCEPTION 'no debate scope' USING ERRCODE = '42501';
        END IF;
    ELSIF p_tenant IS DISTINCT FROM p_user THEN
        RAISE EXCEPTION 'no debate scope' USING ERRCODE = '42501';
    ELSE
        v_role := 'owner';
    END IF;
    INSERT INTO agents_debate.ad_context (pid, txid, tenant, user_id, role)
    VALUES (pg_backend_pid(), txid_current(), p_tenant, p_user, v_role)
    ON CONFLICT (pid) DO UPDATE SET txid = EXCLUDED.txid, tenant = EXCLUDED.tenant,
                                    user_id = EXCLUDED.user_id, role = EXCLUDED.role;
    RETURN v_role;
END $$;
REVOKE ALL ON FUNCTION agents_debate.ad_set_context(text, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_set_context(text, text) TO ad_app;  -- not ad_runner

-- Readers. The gate's INSERT gave this transaction an id; a transaction that never called the
-- gate has none (txid_current_if_assigned() is NULL) and so matches no row, and a read does not
-- spend a transaction id.
CREATE FUNCTION agents_debate.ad_tenant() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.tenant FROM agents_debate.ad_context c
    WHERE c.pid = pg_backend_pid() AND c.txid = txid_current_if_assigned() $$;

CREATE FUNCTION agents_debate.ad_user() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.user_id FROM agents_debate.ad_context c
    WHERE c.pid = pg_backend_pid() AND c.txid = txid_current_if_assigned() $$;

CREATE FUNCTION agents_debate.ad_role() RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT c.role FROM agents_debate.ad_context c
    WHERE c.pid = pg_backend_pid() AND c.txid = txid_current_if_assigned() $$;

REVOKE ALL ON FUNCTION agents_debate.ad_tenant(), agents_debate.ad_user(),
    agents_debate.ad_role() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_tenant(), agents_debate.ad_user(),
    agents_debate.ad_role() TO ad_app, ad_runner;

CREATE TABLE agents_debate.debates (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant          text NOT NULL,
    title           text NOT NULL DEFAULT '',
    topic           text NOT NULL CHECK (char_length(topic) BETWEEN 1 AND 2000),
    brief           text NOT NULL DEFAULT '' CHECK (char_length(brief) <= 20000),
    language        text CHECK (language IN ('en', 'zh')),  -- NULL = auto (ruling F5)
    config          jsonb NOT NULL DEFAULT '{}',
    status          text NOT NULL DEFAULT 'draft' CHECK (status IN
                        ('draft', 'queued', 'running', 'paused', 'completed', 'stopped', 'failed')),
    status_reason   text,
    round           int NOT NULL DEFAULT 0,
    next_seq        bigint NOT NULL DEFAULT 1,
    created_by      text NOT NULL,
    idempotency_key text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    queued_at       timestamptz,
    started_at      timestamptz,
    ended_at        timestamptz,
    archived_at     timestamptz,
    meta            jsonb NOT NULL DEFAULT '{}',
    UNIQUE (tenant, id),  -- target of the child tables' (tenant, debate_id) keys
    UNIQUE (tenant, created_by, idempotency_key)
);
CREATE INDEX debates_list_idx ON agents_debate.debates (tenant, status, created_at DESC);

-- Child rows carry (tenant, debate_id) to their debate: a foreign-key check does not apply
-- row-level security, so a plain debate_id key would let one workspace attach a row to
-- another workspace's debate by its id.
CREATE TABLE agents_debate.seats (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant            text NOT NULL,
    debate_id         uuid NOT NULL,
    position          int NOT NULL CHECK (position >= 0),
    name              text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 80),
    stance            text NOT NULL CHECK (stance IN ('support', 'oppose', 'neutral', 'judge')),
    role              text NOT NULL DEFAULT '' CHECK (char_length(role) <= 500),
    kind              text NOT NULL CHECK (kind IN
                          ('claude_code', 'codex', 'a2a', 'connected', 'human')),
    agent_id          uuid,
    user_id           text,
    model             text,
    rules             text NOT NULL DEFAULT '' CHECK (char_length(rules) <= 12000),
    status            text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'muted', 'left')),
    failures          int NOT NULL DEFAULT 0,
    muted_until_round int,
    meta              jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE,
    UNIQUE (debate_id, position),
    UNIQUE (debate_id, name)
);

CREATE TABLE agents_debate.events (
    tenant          text NOT NULL,
    debate_id       uuid NOT NULL,
    seq             bigint NOT NULL,
    v               smallint NOT NULL DEFAULT 1,
    type            text NOT NULL,
    actor_kind      text NOT NULL CHECK (actor_kind IN ('system', 'runner', 'seat', 'user')),
    actor_id        text,
    round           int,
    seat_id         uuid,
    payload         jsonb NOT NULL DEFAULT '{}',
    idempotency_key text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    meta            jsonb NOT NULL DEFAULT '{}',
    PRIMARY KEY (debate_id, seq),
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE,
    UNIQUE (debate_id, idempotency_key)
);

-- Workspace-level acts (design 12 section 8). detail holds no text and no secret.
CREATE TABLE agents_debate.audit_log (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant        text NOT NULL,
    actor_user_id text NOT NULL,
    action        text NOT NULL,
    target        text,
    detail        jsonb NOT NULL DEFAULT '{}',
    request_id    text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    meta          jsonb NOT NULL DEFAULT '{}'
);
CREATE INDEX audit_log_tenant_idx ON agents_debate.audit_log (tenant, created_at DESC);

-- Grants. events and audit_log are append-only for every runtime role. The runner's grants
-- are useful only under the lease context that Wave 5 adds; until then it reads zero rows.
GRANT SELECT, INSERT, UPDATE, DELETE ON agents_debate.debates, agents_debate.seats TO ad_app;
GRANT SELECT, UPDATE ON agents_debate.debates, agents_debate.seats TO ad_runner;
GRANT SELECT, INSERT ON agents_debate.events TO ad_app, ad_runner;
GRANT SELECT, INSERT ON agents_debate.audit_log TO ad_app;

-- Policy T on every tenant table.
ALTER TABLE agents_debate.debates ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.seats ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.events ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.audit_log ENABLE ROW LEVEL SECURITY;

CREATE POLICY t ON agents_debate.debates FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.seats FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.events FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
-- Anyone in the workspace may write an audit row; only its owners read them.
CREATE POLICY t ON agents_debate.audit_log FOR INSERT TO ad_app, ad_runner
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t_owner_read ON agents_debate.audit_log FOR SELECT TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant())
           AND (SELECT agents_debate.ad_role()) = 'owner');
