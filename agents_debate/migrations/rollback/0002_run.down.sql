-- Rollback of 0002_run.sql. Run by hand as ad_migrate; it destroys every turn, intervention,
-- agent, seat token, result and engine snapshot. Afterwards delete the row '0002_run.sql' from
-- agents_debate.schema_migrations.
SET LOCAL lock_timeout = '5s';

DROP FUNCTION IF EXISTS agents_debate.ad_seat_token_lookup(text, boolean),
    agents_debate.ad_audit_denied(text, text),
    agents_debate.ad_stopped_result(uuid, jsonb, text),
    agents_debate.ad_runner_seen(text, text[], text, text),
    agents_debate.ad_claim_debate(text, text[], int),
    agents_debate.ad_set_runner_context(uuid, text, int);
DROP TABLE IF EXISTS agents_debate.results, agents_debate.runners, agents_debate.seat_tokens,
    agents_debate.agents, agents_debate.interventions, agents_debate.turns;
ALTER TABLE agents_debate.seats DROP CONSTRAINT IF EXISTS seats_debate_id_id_key;
DROP INDEX IF EXISTS agents_debate.debates_claim_idx, agents_debate.audit_log_denied_idx;
ALTER TABLE agents_debate.debates
    DROP COLUMN IF EXISTS current_turn_id, DROP COLUMN IF EXISTS local_kinds,
    DROP COLUMN IF EXISTS runner_id, DROP COLUMN IF EXISTS lease_until,
    DROP COLUMN IF EXISTS lease_epoch, DROP COLUMN IF EXISTS reclaims,
    DROP COLUMN IF EXISTS engine_state, DROP COLUMN IF EXISTS deadline_at,
    DROP COLUMN IF EXISTS paused_at, DROP COLUMN IF EXISTS stop_requested_at;
-- Back to 0001's table grants for the API.
REVOKE SELECT, INSERT, UPDATE ON agents_debate.debates FROM ad_app;
GRANT SELECT, INSERT, UPDATE ON agents_debate.debates TO ad_app;
