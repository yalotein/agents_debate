-- 0007 (rescue Join row J.1; NEW-260, design 33 sections 7.10 and 7.14).
-- Safe runner liveness read for system.doctor. ad_app keeps zero direct grants on
-- agents_debate.runners (test_rls_catalog.py), and this definer returns only kinds,
-- version and timestamps of recently seen runners — never internal hostnames or runner ids.
-- Run by `agents-debate migrate` as ad_migrate. Rollback: rollback/0007_doctor_runners.down.sql.
SET LOCAL lock_timeout = '5s';

CREATE FUNCTION agents_debate.ad_runners(p_window_s int DEFAULT 60)
RETURNS TABLE (kinds text[], version text, started_at timestamptz, last_seen_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
    SELECT r.kinds, r.version, r.started_at, r.last_seen_at
      FROM agents_debate.runners r
     WHERE r.last_seen_at >= now() - make_interval(
               secs => greatest(1, least(coalesce(p_window_s, 60), 86400)))
     ORDER BY r.last_seen_at DESC
     LIMIT 100 $$;

REVOKE ALL ON FUNCTION agents_debate.ad_runners(int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_runners(int) TO ad_app;  -- not ad_runner
