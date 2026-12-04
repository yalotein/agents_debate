-- Rollback of 0009_claim_running_cap.sql. Run by hand as ad_migrate. The claim goes back to what
-- 0002 wrote, which counts nothing per workspace: from then on a workspace can run any number of
-- its debates at once again. The function stays where it is (the runner calls it, and 0002's own
-- rollback drops it): only its body returns to 0002's.
-- Afterwards delete the row '0009_claim_running_cap.sql' from agents_debate.schema_migrations.
SET LOCAL lock_timeout = '5s';

CREATE OR REPLACE FUNCTION agents_debate.ad_claim_debate(p_runner text, p_kinds text[], p_lease_s int)
RETURNS TABLE (claimed_id uuid, claimed_epoch int, claimed_resumed boolean)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    d record;
    v_seq bigint;
BEGIN
    IF coalesce(p_runner, '') = '' OR p_lease_s IS NULL OR p_lease_s NOT BETWEEN 5 AND 300 THEN
        RAISE EXCEPTION 'bad claim' USING ERRCODE = '22023';
    END IF;
    LOOP
        SELECT x.id, x.tenant, x.status, x.reclaims, x.round, x.started_at,
               x.engine_state IS NOT NULL AS has_state
          INTO d FROM agents_debate.debates x
         WHERE (x.status = 'queued' OR (x.status = 'running' AND x.lease_until < now())
                OR (x.status = 'paused' AND coalesce(x.lease_until, '-infinity') < now()
                    AND x.paused_at < now() - make_interval(mins => coalesce(
                        (x.config -> 'limits' ->> 'max_pause_minutes')::int, 1440))))
           AND x.local_kinds <@ p_kinds
         ORDER BY x.queued_at NULLS LAST, x.created_at
         LIMIT 1 FOR UPDATE SKIP LOCKED;
        IF NOT FOUND THEN
            RETURN;
        END IF;
        UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = d.id
        RETURNING next_seq - 1 INTO v_seq;
        IF d.status = 'running' AND d.reclaims >= 3 THEN
            UPDATE agents_debate.debates
               SET status = 'failed', status_reason = 'reclaim_limit', ended_at = now(),
                   runner_id = NULL, lease_until = NULL, current_turn_id = NULL,
                   lease_epoch = lease_epoch + 1
             WHERE id = d.id;
            INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, actor_id,
                                              round, payload)
            VALUES (d.tenant, d.id, v_seq, 'debate.completed', 'runner', p_runner, d.round,
                    jsonb_build_object('status', 'failed', 'reason', 'reclaim_limit',
                        'rounds', d.round, 'duration_s',
                        floor(extract(epoch FROM now() - coalesce(d.started_at, now())))::int));
            PERFORM pg_notify('ad_events', d.id::text);
            CONTINUE;
        END IF;
        UPDATE agents_debate.debates x
           SET status = 'running', runner_id = p_runner, paused_at = NULL,
               status_reason = CASE WHEN d.status = 'paused' OR x.status_reason = 'pause_limit'
                                    THEN 'pause_limit' END,
               lease_until = now() + make_interval(secs => p_lease_s),
               lease_epoch = x.lease_epoch + 1,
               reclaims = x.reclaims + CASE WHEN d.status = 'running' THEN 1 ELSE 0 END,
               started_at = coalesce(x.started_at, now())
         WHERE x.id = d.id
        RETURNING x.id, x.lease_epoch, d.has_state INTO claimed_id, claimed_epoch, claimed_resumed;
        INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, actor_id,
                                          round, payload)
        SELECT d.tenant, d.id, v_seq,
               CASE WHEN d.has_state THEN 'debate.resumed' ELSE 'debate.started' END,
               'runner', p_runner, d.round,
               CASE WHEN d.has_state
                    THEN jsonb_build_object('runner_id', p_runner, 'epoch', claimed_epoch,
                             'from_seq', v_seq - 1, 'reclaims', x.reclaims)
                    ELSE jsonb_build_object('runner_id', p_runner, 'epoch', claimed_epoch) END
          FROM agents_debate.debates x WHERE x.id = d.id;
        PERFORM pg_notify('ad_events', d.id::text);
        RETURN NEXT;
        RETURN;
    END LOOP;
END $$;
