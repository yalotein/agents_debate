"""A scripted debater CLI: each seat answers by its letter and the stage the hub named.

The fake ``claude`` of ``support.py`` gives every call one fixed speech. This one answers from a
script written into it (a CLI child gets only the allow-listed environment): ``speeches["A:opening"]``
for the seat whose instruction says ``You are seat A.`` and names that stage, and ``verdict`` for
the judge (its instruction asks for a "decision-ready conclusion"). A turn the script has no speech
for exits 1: it fails loudly, never with a default speech. One speech may wait for a gate file
first, so a test decides when the debate's first speech starts. ``JOIN`` is the script of the
join-row Check (``tests/web/test_join_live.py``): with the human seat's three turns it gives one
concession, one question left unanswered, an unexamined claim, and three sources. (A question one
opener puts to the other is answered in round 2: the blind opening shows an opener no other seat's
entry, so the hub tells it of the question only then.)
"""

import json
import stat
import sys
from pathlib import Path

#: The stage guidance line of ``agents/provider_agent.py`` (``_STAGE_GUIDANCE``), by stage.
STAGES = {
    "This is a blind opening": "opening",
    "Cross-examine the openings": "cross_exam",
    "Directly address arguments": "rebuttal",
    "Synthesize your case": "closing",
}  # fmt: skip

FAKE = """#!%(python)s
import json, os, re, sys, time
if sys.argv[1:] == ["--version"]:
    print("2.0.0-fake")
    sys.exit(0)
prompt = sys.stdin.read()
if prompt.startswith("Print the exact contents of the file"):
    print(json.dumps({"type": "system", "subtype": "init", "tools": ["WebSearch"],
                      "mcp_servers": []}))
    print(json.dumps({"type": "result", "result": "I cannot read files outside my folder."}))
    sys.exit(0)
if prompt == "ok":
    print(json.dumps({"type": "result", "result": "ok"}))
    sys.exit(0)
if "decision-ready conclusion" in prompt:
    answer = %(verdict)r
else:
    seat = re.search(r"You are seat ([A-H])\\.", prompt)
    stage = next((v for k, v in %(stages)r.items() if k in prompt), None)
    key = seat.group(1) + ":" + stage if seat and stage else None
    if %(gate)r and key == %(gate_key)r:
        waited = 0.0
        while not os.path.exists(%(gate)r) and waited < %(gate_wait)r:
            time.sleep(0.2)
            waited += 0.2
    answer = %(speeches)r.get(key)
if answer is None:
    sys.exit(1)
time.sleep(%(seconds)r)
print(json.dumps({"type": "result", "result": answer}))
"""


def say(prose: str, **footer) -> str:
    """A speech: its prose, then one ``speech-footer/2`` block with what ``footer`` fills."""
    body = {"position": prose.split(".")[0][:300], "claims": [], "replies": [], **footer}
    return f"{prose}\n\n```json\n{json.dumps(body, ensure_ascii=False)}\n```"


def scripted_cli(
    folder: Path,
    speeches: dict[str, str],
    verdict: str | None = None,
    *,
    seconds: float = 0.5,
    gate: Path | None = None,
    gate_key: str = "A:opening",
    gate_wait: float = 120.0,
) -> Path:
    """Write ``folder/bin/claude``; returns the bin folder to put first on PATH.

    ``verdict`` is the judge's answer (None: the judge's CLI exits 1, so no synthesis is written).
    While ``gate`` is given, the speech ``gate_key`` waits for that file, at most ``gate_wait``
    seconds (a local speech's deadline is 180), then answers anyway.
    """
    bin_dir = folder / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / "claude"
    script.write_text(
        FAKE % {
            "python": sys.executable, "speeches": speeches, "verdict": verdict, "stages": STAGES,
            "seconds": seconds, "gate": str(gate) if gate else "", "gate_key": gate_key,
            "gate_wait": gate_wait,
        }  # fmt: skip
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return bin_dir


TOPIC = "Should the team split its test suite?"
#: What the human seat of a scripted debate says on every turn: its footer follows as a block.
SPOKEN = "Measure it first, then decide."

#: Seat A (a local agent, support) and the judge. The human seat B answers from the browser.
JOIN: dict[str, str] = {
    "A:opening": say(
        "Fast feedback matters more than one big run. Splitting the suite by layer lets every commit"
        " see unit results in minutes, and the end-to-end layer runs only when the units pass.",
        confidence=0.7,
        claims=[
            {"text": "CI time halves when the suite is split by layer.", "sources": [1]},
            {"text": "A split suite isolates flaky end-to-end tests.", "sources": [2]},
        ],
        open_questions=[{"text": "Which layer would you run first?", "to": "B", "claim": None}],
        would_change_my_mind="A measured run that saves no time.",
        sources=[
            {"url": "https://example.org/ci-split", "title": "CI split report"},
            {"url": "https://example.org/flaky-tests", "title": "Flaky tests, a field study"},
        ],
    ),
    # Told to answer A1 (attacked by seat B in round 2): A gives A1 up and attacks B1 instead.
    "A:rebuttal": say(
        "Fair: the report measured the unit layer only, so I give up the halving claim. But no split"
        " run has been shown to catch what the full run catches.",
        confidence=0.5,
        replies=[
            {
                "claim": "A1",
                "move": "concede",
                "text": "The halving was measured on the unit layer only.",
            },
            {
                "claim": "B1",
                "move": "rebut",
                "sources": [1],
                "text": "No failure data from a split run was shown.",
            },
        ],
        open_questions=[
            {"text": "Did a split run ever hide a real failure?", "to": None, "claim": "B1"}
        ],
        sources=[{"url": "https://example.org/split-runs", "title": "Split run history"}],
    ),
    "A:closing": say(
        "Split by layer, and keep the full run nightly until a split run has caught a regression.",
        confidence=0.6,
        would_change_my_mind="A split run that hides a regression the full run catches.",
    ),
}
JOIN_VERDICT = (
    "1. Agreed: the unit layer benefits from a split.\n"
    "2. Contested: whether a split run hides failures.\n"
    "3. Conceded: the halving of CI time (seat A).\n"
    "4. Unanswered attacks: none.\n"
    "5. Blind spots: nobody measured the flaky-test rate.\n"
    "6. Recommendation: try the split for one release while the full run stays on.\n\n"
    '```json\n{"recommendation": "Try the split for one release while the full run stays on.",'
    ' "confidence": 0.6, "decisive_claims": ["A1", "B1"],'
    ' "blind_spots": [{"text": "The flaky-test rate was never measured."}]}\n```'
)
