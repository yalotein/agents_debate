-- 0008 (final review round 3, ADFIX-3-1; design 10 section 5, design 12 sections 2 and 3).
-- Whether the holder of a human seat is still a live member of the debate's workspace, for the
-- runner's wait on a human turn. A membership ends by more roads than agents-debate's own
-- members.remove (the memory service's team screen, `am teams members remove`, its route), and
-- each left the seat's user_id in place: the runner waited every turn of that seat out to its
-- deadline, though the store's gate refuses a former member, so no answer of theirs can land.
-- The lookup is the gate's own (agents_memory.am_member_role, its migration 0022), made once
-- per look. A personal workspace has one member, its owner, who cannot leave it.
-- The seat must belong to a debate of the transaction's workspace (ad_tenant()), so a runner
-- asks only about seats it already reads, and nowhere else (no context: no row).
-- EXECUTE for ad_runner only: the API frees the seats itself (members.remove) and holds no
-- grant on the lookup (test_rls_catalog.py).
-- Run by `agents-debate migrate` as ad_migrate, which owns everything here.
-- Rollback: rollback/0008_seat_holder_left.down.sql.
SET LOCAL lock_timeout = '5s';

CREATE FUNCTION agents_debate.ad_seat_holder_left(p_seat uuid) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT s.user_id IS NOT NULL AND d.tenant ~ '^team_'
       AND agents_memory.am_member_role(d.tenant, s.user_id) IS NULL
      FROM agents_debate.seats s
      JOIN agents_debate.debates d ON d.tenant = s.tenant AND d.id = s.debate_id
     WHERE s.id = p_seat AND d.tenant = agents_debate.ad_tenant() $$;

REVOKE ALL ON FUNCTION agents_debate.ad_seat_holder_left(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_seat_holder_left(uuid) TO ad_runner;  -- not ad_app
