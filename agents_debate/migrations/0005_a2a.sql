-- 0005 (rescue Wave 9 row 9.1; design 10 section 3, design 11 section 9.2, design 12 section 2).
-- Agents of kind a2a: the card URL, the pinned card and its SHA-256, the chosen HTTP+JSON
-- interface and auth scheme, and the remote agent's credential sealed with AD_SECRET_KEY.
-- Run by `agents-debate migrate` as ad_migrate. Rollback: rollback/0005_a2a.down.sql.
--
-- The API never reads credential_enc and never writes it directly: column grants for ad_app,
-- and two definers, one that stores a sealed value and one that hands back the sealed value of
-- one agent of the caller's workspace for its probe turn (agents.check), to the agent's
-- registrant or a workspace owner only (ruling F45). The runner reads the column only under a
-- live lease (ad_set_runner_context sets its workspace).
SET LOCAL lock_timeout = '5s';

ALTER TABLE agents_debate.agents
    DROP CONSTRAINT agents_kind_check,
    ADD CONSTRAINT agents_kind_check CHECK (kind IN ('connected', 'a2a')),
    ADD COLUMN card_url         text CHECK (char_length(card_url) <= 2048),
    ADD COLUMN interface_url    text CHECK (char_length(interface_url) <= 2048),
    ADD COLUMN protocol_binding text CHECK (protocol_binding = 'HTTP+JSON'),
    ADD COLUMN protocol_version text CHECK (char_length(protocol_version) <= 20),
    ADD COLUMN card             jsonb CHECK (card IS NULL OR octet_length(card::text) <= 262144),
    ADD COLUMN card_sha256      text CHECK (card_sha256 ~ '^[0-9a-f]{64}$'),
    ADD COLUMN auth_scheme      text CHECK (auth_scheme IN ('bearer', 'api_key')),
    ADD COLUMN auth_header      text CHECK (auth_header ~ '^[A-Za-z0-9-]{1,64}$'),
    ADD COLUMN credential_enc   bytea CHECK (octet_length(credential_enc) <= 16384),
    ADD CONSTRAINT agents_a2a_card CHECK ((kind = 'a2a') = (card_url IS NOT NULL
        AND interface_url IS NOT NULL AND card IS NOT NULL AND card_sha256 IS NOT NULL));

-- Every column but credential_enc, for the API.
REVOKE SELECT, INSERT, UPDATE ON agents_debate.agents FROM ad_app;
GRANT SELECT (id, tenant, name, kind, owner_user_id, status, last_seen_at, last_error_code,
              busy_turn_id, created_by, created_at, meta, card_url, interface_url,
              protocol_binding, protocol_version, card, card_sha256, auth_scheme, auth_header),
      INSERT (id, tenant, name, kind, owner_user_id, status, last_seen_at, last_error_code,
              busy_turn_id, created_by, created_at, meta, card_url, interface_url,
              protocol_binding, protocol_version, card, card_sha256, auth_scheme, auth_header),
      UPDATE (name, status, last_seen_at, last_error_code, busy_turn_id, meta, card_url,
              interface_url, protocol_binding, protocol_version, card, card_sha256, auth_scheme,
              auth_header)
    ON agents_debate.agents TO ad_app;

-- The sealed credential of an a2a agent in the caller's workspace; NULL clears it.
CREATE FUNCTION agents_debate.ad_store_agent_credential(p_agent uuid, p_sealed bytea)
RETURNS boolean
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    WITH done AS (
        UPDATE agents_debate.agents SET credential_enc = p_sealed
         WHERE id = p_agent AND kind = 'a2a' AND tenant = (SELECT agents_debate.ad_tenant())
        RETURNING 1)
    SELECT count(*) = 1 FROM done $$;

-- The sealed credential of one a2a agent in the caller's workspace, for agents.check's probe.
-- Only the agent's registrant or a workspace owner gets it (ruling F45); anyone else is refused
-- (42501) when there is one, and gets NULL when there is none.
CREATE FUNCTION agents_debate.ad_agent_credential(p_agent uuid) RETURNS bytea
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE v_sealed bytea; v_owner text;
BEGIN
    SELECT credential_enc, owner_user_id INTO v_sealed, v_owner FROM agents_debate.agents
     WHERE id = p_agent AND kind = 'a2a' AND tenant = (SELECT agents_debate.ad_tenant());
    IF v_sealed IS NOT NULL AND v_owner IS DISTINCT FROM (SELECT agents_debate.ad_user())
       AND (SELECT agents_debate.ad_role()) IS DISTINCT FROM 'owner' THEN
        RAISE EXCEPTION 'owner only' USING ERRCODE = '42501';
    END IF;
    RETURN v_sealed;
END $$;

REVOKE ALL ON FUNCTION agents_debate.ad_store_agent_credential(uuid, bytea),
    agents_debate.ad_agent_credential(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_store_agent_credential(uuid, bytea),
    agents_debate.ad_agent_credential(uuid) TO ad_app;  -- not ad_runner: it reads under its lease
