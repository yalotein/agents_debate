"""What a row of ``debates.list`` says of its record, in short (design 33 section 7.7; I-039).

The lineage line comes from the list, so no page reads a result document per row: beside each
summary the list selects one object, ``record`` of the alias ``in_short`` in :data:`JOIN`. It
holds a debate's verdict (a decided synthesis: that of its stored result, or for an imported
archive that of its first event, ruling F29), its claims by final state, the labels it carried
from its parent and how many earlier investigations were recalled into it (both from its one
``memory.recalled`` event, the row ``compose`` reads too; null when there is none: a debate that
has not started, or an imported archive), and its publication (``debates.meta``, what
``memory.publish`` wrote) for the workspace memory page. Nothing long is read: the judge's text
and the recalled lines stay in their rows, because the list is polled while a debate runs.
"""

from __future__ import annotations

JOIN = """ LEFT JOIN LATERAL (
    SELECT jsonb_build_object(
               'verdict', CASE
                   WHEN coalesce(r.document -> 'synthesis' -> 'decided', i.synthesis -> 'decided')
                        = 'true'::jsonb
                    AND coalesce(r.document -> 'synthesis' ->> 'recommendation',
                                 i.synthesis ->> 'recommendation', '') <> ''
                   THEN jsonb_build_object(
                       'recommendation', coalesce(r.document -> 'synthesis' ->> 'recommendation',
                                                  i.synthesis ->> 'recommendation'),
                       'confidence', coalesce(r.document -> 'synthesis' -> 'confidence',
                                              i.synthesis -> 'confidence'))
               END,
               'claims', coalesce(
                   (SELECT jsonb_object_agg(c.status, c.n)
                    FROM (SELECT status, count(*) AS n FROM agents_debate.claims k
                          WHERE k.debate_id = d.id GROUP BY status) c), '{}'::jsonb),
               'carried', coalesce(
                   (SELECT jsonb_agg(x ->> 'label')
                    FROM jsonb_array_elements(coalesce(m.payload -> 'carried', '[]'::jsonb)) x),
                   '[]'::jsonb),
               'recalled', CASE WHEN m.payload IS NULL THEN NULL
                   ELSE jsonb_array_length(coalesce(m.payload -> 'investigations', '[]'::jsonb)) END,
               'published', d.meta -> 'memory' -> 'published') AS record
    FROM (SELECT 1) one
    LEFT JOIN agents_debate.results r ON r.debate_id = d.id
    LEFT JOIN LATERAL (SELECT e.payload -> 'synthesis' AS synthesis FROM agents_debate.events e
                       WHERE e.debate_id = d.id AND e.type = 'debate.imported'
                       ORDER BY e.seq LIMIT 1) i ON true
    LEFT JOIN LATERAL (SELECT e.payload FROM agents_debate.events e
                       WHERE e.debate_id = d.id AND e.type = 'memory.recalled'
                       ORDER BY e.seq LIMIT 1) m ON true
) in_short ON true"""


def verdict_of(record: dict) -> dict | None:
    """The record's verdict as a row of the list takes it: ``None`` without a decided synthesis.
    The confidence is taken only when the record holds a JSON number: an imported archive's
    synthesis is whatever its old file said, and one word in one record must not fail the list of
    the whole workspace (K:SVC-6)."""
    verdict = record.get("verdict")
    if not verdict:
        return None
    said = verdict.get("confidence")
    return {**verdict, "confidence": said if type(said) in (int, float) else None}
