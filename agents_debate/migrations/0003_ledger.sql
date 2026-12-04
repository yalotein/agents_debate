-- 0003 (rescue Wave 7 row 7.2; design 11 section 4, design 10 section 3, ruling B9: tables
-- arrive with their code). The claim ledger: claims, replies, questions, blind spots. The runner
-- writes them in the transaction that accepts the speech that moved them (protocol/ledger.py
-- decides; runner/ledger.py writes); the API only reads them.
-- Run by `agents-debate migrate` as ad_migrate, which owns everything here.
-- Rollback: rollback/0003_ledger.down.sql.
--
-- Same rules as 0001 and 0002: every table carries (tenant, debate_id) to its debate and names
-- a seat through (debate_id, seat_id); policy T for both runtime roles; RLS ENABLED, never FORCED.
SET LOCAL lock_timeout = '5s';

CREATE TABLE agents_debate.claims (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant     text NOT NULL,
    debate_id  uuid NOT NULL,
    label      text NOT NULL CHECK (label ~ '^[A-H][1-9][0-9]?$'),
    seat_id    uuid NOT NULL,
    round      int NOT NULL CHECK (round >= 0),
    text       text NOT NULL CHECK (char_length(text) BETWEEN 1 AND 600),
    evidence   jsonb NOT NULL DEFAULT '[]',
    status     text NOT NULL DEFAULT 'open'
                   CHECK (status IN ('open', 'contested', 'conceded', 'agreed', 'unanswered')),
    event_seq  bigint,
    created_at timestamptz NOT NULL DEFAULT now(),
    meta       jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE,
    FOREIGN KEY (debate_id, seat_id) REFERENCES agents_debate.seats (debate_id, id) ON DELETE CASCADE,
    UNIQUE (debate_id, label),
    UNIQUE (debate_id, id)
);

CREATE TABLE agents_debate.replies (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant          text NOT NULL,
    debate_id       uuid NOT NULL,
    claim_id        uuid NOT NULL,
    seat_id         uuid NOT NULL,
    round           int NOT NULL CHECK (round >= 0),
    move            text NOT NULL CHECK (move IN ('rebut', 'concede', 'clarify')),
    text            text NOT NULL CHECK (char_length(text) BETWEEN 1 AND 600),
    evidence        jsonb NOT NULL DEFAULT '[]',
    answered_round  int,
    withdrawn_round int,
    event_seq       bigint,
    created_at      timestamptz NOT NULL DEFAULT now(),
    meta            jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE,
    FOREIGN KEY (debate_id, claim_id) REFERENCES agents_debate.claims (debate_id, id)
        ON DELETE CASCADE,
    FOREIGN KEY (debate_id, seat_id) REFERENCES agents_debate.seats (debate_id, id) ON DELETE CASCADE
);
CREATE INDEX replies_claim_idx ON agents_debate.replies (debate_id, claim_id);

-- seat_id NULL: asked by a person in the room, through intervention_id.
CREATE TABLE agents_debate.questions (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant          text NOT NULL,
    debate_id       uuid NOT NULL,
    label           text NOT NULL CHECK (label ~ '^Q[1-9][0-9]{0,2}$'),
    seat_id         uuid,
    intervention_id uuid,
    to_seat_id      uuid,
    claim_id        uuid,
    round           int NOT NULL CHECK (round >= 0),
    text            text NOT NULL CHECK (char_length(text) BETWEEN 1 AND 600),
    status          text NOT NULL DEFAULT 'open'
                        CHECK (status IN ('open', 'answered', 'unanswered')),
    answered_seq    bigint,
    created_at      timestamptz NOT NULL DEFAULT now(),
    meta            jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE,
    FOREIGN KEY (debate_id, seat_id) REFERENCES agents_debate.seats (debate_id, id) ON DELETE CASCADE,
    FOREIGN KEY (debate_id, to_seat_id) REFERENCES agents_debate.seats (debate_id, id)
        ON DELETE CASCADE,
    FOREIGN KEY (debate_id, claim_id) REFERENCES agents_debate.claims (debate_id, id)
        ON DELETE CASCADE,
    UNIQUE (debate_id, label)
);

CREATE TABLE agents_debate.blind_spots (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant     text NOT NULL,
    debate_id  uuid NOT NULL,
    source     text NOT NULL CHECK (source IN ('unanswered_attack', 'unanswered_question',
                   'unexamined_claim', 'room_flag', 'judge_note')),
    text       text NOT NULL CHECK (char_length(text) BETWEEN 1 AND 600),
    basis      jsonb NOT NULL DEFAULT '[]',
    created_by text NOT NULL CHECK (created_by IN ('hub', 'room', 'judge')),
    event_seq  bigint,
    created_at timestamptz NOT NULL DEFAULT now(),
    meta       jsonb NOT NULL DEFAULT '{}',
    FOREIGN KEY (tenant, debate_id) REFERENCES agents_debate.debates (tenant, id) ON DELETE CASCADE
);
CREATE INDEX blind_spots_debate_idx ON agents_debate.blind_spots (debate_id);

-- The runner moves the ledger; a blind spot is never changed once written. The API reads.
GRANT SELECT, INSERT, UPDATE ON agents_debate.claims, agents_debate.replies,
    agents_debate.questions TO ad_runner;
GRANT SELECT, INSERT ON agents_debate.blind_spots TO ad_runner;
GRANT SELECT ON agents_debate.claims, agents_debate.replies, agents_debate.questions,
    agents_debate.blind_spots TO ad_app;

ALTER TABLE agents_debate.claims ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.replies ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.questions ENABLE ROW LEVEL SECURITY;
ALTER TABLE agents_debate.blind_spots ENABLE ROW LEVEL SECURITY;

CREATE POLICY t ON agents_debate.claims FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.replies FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.questions FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));
CREATE POLICY t ON agents_debate.blind_spots FOR ALL TO ad_app, ad_runner
    USING (tenant = (SELECT agents_debate.ad_tenant()))
    WITH CHECK (tenant = (SELECT agents_debate.ad_tenant()));

-- W7-08: a debate stopped while no runner holds it (queued, or paused) never reaches the judge
-- node, and the API that ends it cannot write these tables. This definer closes that debate's
-- ledger the way protocol/ledger.py close() does, in the stop's transaction and before its
-- result is written: only a stopped debate of the caller's gated workspace with no result yet,
-- so once. A contested claim whose owner was told to answer a standing rebut (an accepted turn
-- of the owner, after the rebut, listed the label) and did not becomes unanswered; an open
-- claim no other seat ever replied to is unexamined (F52); an open question ends unanswered.
-- One blind spot each, and their events. Returns true when it closed.
CREATE FUNCTION agents_debate.ad_close_stopped_ledger(p_debate uuid) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, pg_temp AS $$
DECLARE
    d agents_debate.debates%ROWTYPE;
    x record;
    v_source text;
    v_seq bigint;
BEGIN
    SELECT * INTO d FROM agents_debate.debates
     WHERE id = p_debate AND tenant = agents_debate.ad_tenant() AND status = 'stopped'
       FOR UPDATE;
    IF NOT FOUND OR EXISTS (SELECT 1 FROM agents_debate.results WHERE debate_id = p_debate) THEN
        RETURN false;
    END IF;
    FOR x IN
        SELECT 'claim' AS kind, c.id, c.label, c.text,
               CASE WHEN c.status = 'contested' AND EXISTS (
                        SELECT 1 FROM agents_debate.replies r
                          JOIN agents_debate.turns t ON t.debate_id = r.debate_id
                         WHERE r.claim_id = c.id AND r.move = 'rebut' AND r.seat_id <> c.seat_id
                           AND r.withdrawn_round IS NULL AND r.answered_round IS NULL
                           AND t.seat_id = c.seat_id AND t.status = 'accepted'
                           AND t.speech_seq > r.event_seq
                           AND t.obligations @> jsonb_build_array(
                                   jsonb_build_object('label', c.label)))
                    THEN 'unanswered_attack'
                    WHEN c.status = 'open' AND NOT EXISTS (
                        SELECT 1 FROM agents_debate.replies r
                         WHERE r.claim_id = c.id AND r.seat_id <> c.seat_id)
                    THEN 'unexamined_claim' END AS source,
               1 AS part, c.event_seq AS place
          FROM agents_debate.claims c WHERE c.debate_id = p_debate
        UNION ALL
        SELECT 'question', q.id, q.label, q.text,
               CASE WHEN q.status = 'open' THEN 'unanswered_question' END,
               2, substr(q.label, 2)::bigint
          FROM agents_debate.questions q WHERE q.debate_id = p_debate
        ORDER BY part, place
    LOOP
        CONTINUE WHEN x.source IS NULL;
        IF x.source = 'unanswered_attack' THEN
            UPDATE agents_debate.claims SET status = 'unanswered' WHERE id = x.id;
            UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = p_debate
                RETURNING next_seq - 1 INTO v_seq;
            INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, payload)
            VALUES (d.tenant, p_debate, v_seq, 'claim.status_changed', 'system',
                    jsonb_build_object('label', x.label, 'status', 'unanswered', 'round', NULL));
        ELSIF x.source = 'unanswered_question' THEN
            UPDATE agents_debate.questions SET status = 'unanswered' WHERE id = x.id;
        END IF;
        UPDATE agents_debate.debates SET next_seq = next_seq + 1 WHERE id = p_debate
            RETURNING next_seq - 1 INTO v_seq;
        INSERT INTO agents_debate.events (tenant, debate_id, seq, type, actor_kind, payload)
        VALUES (d.tenant, p_debate, v_seq, 'blind_spot.added', 'system',
                jsonb_build_object('source', x.source, 'text', x.text,
                                   'basis', jsonb_build_array(x.label), 'created_by', 'hub'));
        INSERT INTO agents_debate.blind_spots (tenant, debate_id, source, text, basis, created_by,
                                               event_seq)
        VALUES (d.tenant, p_debate, x.source, x.text, jsonb_build_array(x.label), 'hub', v_seq);
    END LOOP;
    RETURN true;
END $$;
REVOKE ALL ON FUNCTION agents_debate.ad_close_stopped_ledger(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION agents_debate.ad_close_stopped_ledger(uuid) TO ad_app;
