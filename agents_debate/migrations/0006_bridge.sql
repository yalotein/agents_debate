-- 0006 (rescue Wave 10 row 10.1; design 12 section 7, decision D2).
-- Chat senders bound to agents_memory accounts by a workspace owner. A bridge (an ordinary
-- API client with its own key) may speak for a Feishu sender only through a row here that
-- names that bridge's account, and then only as the bound account, whose live membership the
-- gate checks on every use (service/bridges.py act_for). Members read; owners write.
-- Run by `agents-debate migrate` as ad_migrate. Rollback: rollback/0006_bridge.down.sql.
SET LOCAL lock_timeout = '5s';

CREATE TABLE agents_debate.bridge_bindings (
    tenant         text NOT NULL,
    channel        text NOT NULL CHECK (channel = 'feishu'),
    external_id    text NOT NULL CHECK (external_id ~ '^[A-Za-z0-9_-]{1,128}$'),
    user_id        text NOT NULL CHECK (char_length(user_id) BETWEEN 1 AND 256),
    bridge_user_id text NOT NULL CHECK (char_length(bridge_user_id) BETWEEN 1 AND 256),
    display_name   text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 256),
    created_by     text NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant, channel, external_id)
);

GRANT SELECT, INSERT, UPDATE, DELETE ON agents_debate.bridge_bindings TO ad_app;
ALTER TABLE agents_debate.bridge_bindings ENABLE ROW LEVEL SECURITY;

-- Permissive policies add up: every member of the gated workspace reads (a bridge looks up
-- the sender it speaks for); only an owner of it inserts, changes or deletes.
CREATE POLICY t ON agents_debate.bridge_bindings FOR SELECT TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY o ON agents_debate.bridge_bindings FOR ALL TO ad_app
    USING (tenant = (SELECT agents_debate.ad_tenant())
           AND (SELECT agents_debate.ad_role()) = 'owner')
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant())
                AND (SELECT agents_debate.ad_role()) = 'owner');
