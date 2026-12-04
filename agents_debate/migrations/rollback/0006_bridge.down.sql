-- Rollback of 0006_bridge.sql. Run by hand as ad_migrate; every chat binding is lost, so no
-- bridge can speak for anyone until an owner binds again.
-- Afterwards delete the row '0006_bridge.sql' from agents_debate.schema_migrations.
SET LOCAL lock_timeout = '5s';

DROP TABLE IF EXISTS agents_debate.bridge_bindings;
