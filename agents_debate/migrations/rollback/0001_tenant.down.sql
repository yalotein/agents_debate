-- Rollback of 0001_tenant.sql. Run by hand as ad_migrate; it destroys every debate row.
-- Afterwards delete the row '0001_tenant.sql' from agents_debate.schema_migrations.
SET LOCAL lock_timeout = '5s';

DROP TABLE IF EXISTS agents_debate.audit_log, agents_debate.events, agents_debate.seats,
    agents_debate.debates, agents_debate.ad_context;
DROP FUNCTION IF EXISTS agents_debate.ad_set_context(text, text), agents_debate.ad_tenant(),
    agents_debate.ad_user(), agents_debate.ad_role();
REVOKE USAGE ON SCHEMA agents_debate FROM ad_app, ad_runner;
