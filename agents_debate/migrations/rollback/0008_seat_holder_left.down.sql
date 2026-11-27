-- Rollback of 0008_seat_holder_left.sql.
SET LOCAL lock_timeout = '5s';

DROP FUNCTION IF EXISTS agents_debate.ad_seat_holder_left(uuid);
