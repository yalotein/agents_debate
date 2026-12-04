-- Rollback of 0003_ledger.sql. Run by hand as ad_migrate; it destroys every claim, reply,
-- question and blind spot. Afterwards delete the row '0003_ledger.sql' from
-- agents_debate.schema_migrations.
SET LOCAL lock_timeout = '5s';

DROP FUNCTION IF EXISTS agents_debate.ad_close_stopped_ledger(uuid);

DROP TABLE IF EXISTS agents_debate.blind_spots, agents_debate.questions, agents_debate.replies,
    agents_debate.claims;
