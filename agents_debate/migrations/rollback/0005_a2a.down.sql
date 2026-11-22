-- Rollback of 0005_a2a.sql. Run by hand as ad_migrate; it deletes every a2a agent with its
-- pinned card and sealed credential (seats that named one keep a dangling agent_id).
-- Afterwards delete the row '0005_a2a.sql' from agents_debate.schema_migrations.
SET LOCAL lock_timeout = '5s';

DROP FUNCTION IF EXISTS agents_debate.ad_store_agent_credential(uuid, bytea),
    agents_debate.ad_agent_credential(uuid);
DELETE FROM agents_debate.agents WHERE kind = 'a2a';
ALTER TABLE agents_debate.agents
    DROP CONSTRAINT IF EXISTS agents_a2a_card,
    DROP CONSTRAINT IF EXISTS agents_kind_check,
    ADD CONSTRAINT agents_kind_check CHECK (kind IN ('connected')),
    DROP COLUMN IF EXISTS card_url, DROP COLUMN IF EXISTS interface_url,
    DROP COLUMN IF EXISTS protocol_binding, DROP COLUMN IF EXISTS protocol_version,
    DROP COLUMN IF EXISTS card, DROP COLUMN IF EXISTS card_sha256,
    DROP COLUMN IF EXISTS auth_scheme, DROP COLUMN IF EXISTS auth_header,
    DROP COLUMN IF EXISTS credential_enc;
-- Back to 0002's table grants for the API.
GRANT SELECT, INSERT, UPDATE ON agents_debate.agents TO ad_app;
