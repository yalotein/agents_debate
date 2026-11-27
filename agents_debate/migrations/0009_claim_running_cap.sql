-- 0009 (final review remainder, I-077; design 10 section 6 size limits, design 12 "Runs", RC-23).
-- Two debates running at once per workspace, kept where a debate is taken: the claim.
-- The security contract's "2 running and 10 queued debates per workspace" was half built. Ten
-- queued is refused by the API, at a start (afdfd20) and at a resume back to the queue (b868711);
-- the claim counted nothing per workspace, so a workspace that queued under the cap could run any
-- number of debates at once, and every other workspace's waited behind them.
--
-- ad_claim_debate is defined again (CREATE OR REPLACE: the signature, the owner and the grants
-- stay) with the cap in it:
--   * What holds a place is a debate a live runner still holds: status running or paused,
--     runner_id set and lease_until in the future. A debate whose lease ran out holds none: it is
--     reclaimed as before, and never waits for good.
--   * A paused debate whose runner has not let go holds its place. A pause lands at the next turn
--     boundary (runner/drive.py releases it there) and a resume hands a debate still held straight
--     back to running with no claim (control.resume): not counted, it is the one road by which a
--     workspace could pass two running without a claim. Counted, a pause frees its place when the
--     pause lands, which is when the room says it did.
--   * The debate being taken is left out of its own count, so a reclaim of the workspace's own
--     debate whose lease ran out is taken whenever the workspace has a free place.
--   * A workspace at its cap does not block the runner: the claim leaves its debates to a later
--     call and goes on to the next candidate, which is another workspace's when there is one.
--   * The count is taken under a lock of the claim's own: one advisory transaction lock every claim
--     takes and holds to the end of its call, so claims run one at a time and each counts what the
--     claims before it took. Two claims that start together cannot both find a workspace's last
--     place, and the queue keeps its order. A claim holds nothing else while it waits for the lock,
--     so it can deadlock with none (a lock per workspace could: one claim holds the first
--     workspace's while it waits for the second's). It is not the API's lock
--     (control.check_queue_room takes one per workspace): the two limits count different things,
--     and neither waits on the other.
--   * A claim that would be the fourth reclaim in a row still ends its debate failed before any
--     count: it takes no place.
-- The number is control.RUNNING_LIMIT's, beside QUEUE_LIMIT (agents_debate/service/control.py);
-- tests/store/test_claim_cap.py holds the claim to it on the gate's Postgres.
-- Run by `agents-debate migrate` as ad_migrate, which owns everything here.
-- Rollback: rollback/0009_claim_running_cap.down.sql.
SET LOCAL lock_timeout = '5s';

CREATE OR REPLACE FUNCTION agents_debate.ad_claim_debate(p_runner text, p_kinds text[], p_lease_s int)
RETURNS TABLE (claimed_id uuid, claimed_epoch int, claimed_resumed boolean)
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    d record;
    v_seq bigint;
    v_full text[] := '{}';  -- the workspaces found at their cap in this call
    v_held int;
BEGIN
    IF coalesce(p_runner, '') = '' OR p_lease_s IS NULL OR p_lease_s NOT BETWEEN 5 AND 300 THEN
        RAISE EXCEPTION 'bad claim' USING ERRCODE = '22023';
    END IF;
    -- One lock for every claim, held to the end of the call (I-077): claims run one at a time,
    -- so each counts what the claims before it took, and two that start together cannot both find
    -- a workspace's last place. A claim holds nothing else while it waits for it (a candidate row
    -- is taken with SKIP LOCKED, never waited for), so it can deadlock with none.
    PERFORM pg_advisory_xact_lock(hashtextextended('ad_claim', 0));
    LOOP
        -- One debate to look at: queued, running with a lease that ran out, or paused (and let
        -- go) for longer than its max_pause_minutes, whose local kinds this runner offers, the
        -- oldest first. A workspace found at its cap in this call is left out of the rest of it.
        SELECT x.id, x.tenant, x.status, x.reclaims, x.round, x.started_at,
               x.engine_state IS NOT NULL AS has_state
          INTO d FROM agents_debate.debates x
         WHERE (x.status = 'queued' OR (x.status = 'running' AND x.lease_until < now())
                OR (x.status = 'paused' AND coalesce(x.lease_until, '-infinity') < now()
                    AND x.paused_at < now() - make_interval(mins => coalesce(
                        (x.config -> 'limits' ->> 'max_pause_minutes')::int, 1440))))
           AND x.local_kinds <@ p_kinds
           AND NOT (x.tenant = ANY(v_full))
         ORDER BY x.queued_at NULLS LAST, x.created_at
         LIMIT 1 FOR UPDATE SKIP LOCKED;
        IF NOT FOUND THEN
            RETURN;
        END IF;
        IF d.status = 'running' AND d.reclaims >= 3 THEN
            -- The fourth reclaim in a row ends the debate as failed (reclaim_limit) without
            -- loading its state, and the search goes on. It takes no place: the cap is not asked.
            UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = d.id
            RETURNING next_seq - 1 INTO v_seq;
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
        -- The cap (I-077): two debates running at once per workspace, the design's number. What
        -- holds a place is a debate a live runner still holds, running or paused; the debate being
        -- taken is left out of its own count. Counted under the claim's lock, taken above.
        SELECT count(*) INTO v_held
          FROM agents_debate.debates h
         WHERE h.tenant = d.tenant AND h.id <> d.id
           AND h.status IN ('running', 'paused')
           AND h.runner_id IS NOT NULL AND h.lease_until > now();
        IF v_held >= 2 THEN
            v_full := v_full || d.tenant;  -- at its cap: left to a later call, not a refusal
            CONTINUE;
        END IF;
        -- Every claim raises the epoch; taking a running one is a reclaim. A pause that went on
        -- too long is taken with status_reason pause_limit: the runner ends it at the judge
        -- (design 10 section 6).
        UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = d.id
        RETURNING next_seq - 1 INTO v_seq;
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

REVOKE ALL ON FUNCTION agents_debate.ad_claim_debate(text, text[], int) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_claim_debate(text, text[], int) TO ad_runner;  -- not ad_app
