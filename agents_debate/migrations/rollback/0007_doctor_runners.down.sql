-- Rollback of 0007_doctor_runners.sql.
SET LOCAL lock_timeout = '5s';

DROP FUNCTION IF EXISTS agents_debate.ad_runners(int);
