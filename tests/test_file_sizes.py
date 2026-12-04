"""No own source file over 500 lines (house rule; design README B20, design 10 section 7).

Docs and generated files are exempt. A file that a later wave deletes may sit
in EXEMPT until then, under a ceiling: it may shrink, never grow, and its entry
goes as soon as the file is gone or back under the limit. The list may only shrink.
The rule holds for the UI catalogues too (``CATALOGUES``): they are written by hand,
like code.
"""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 500
SOURCE_SUFFIXES = {".py", ".sh", ".js", ".ts", ".vue", ".css"}

#: Set 2026-11-22 (Wave 3 row 3.7). path -> (line ceiling, the wave that deletes it).
EXEMPT: dict[str, tuple[int, str]] = {}

#: Generated files, rewritten by a tool and checked by it: ``pnpm -C web check:api`` fails when
#: the API types differ from /openapi.json. Each must carry its generator's header.
GENERATED = {"web/src/api/schema.d.ts": "Generated from /openapi.json by `pnpm gen:api`"}

#: The catalogues, by glob under the root: a language's every line, written by hand and read whole
#: (a web one grew to 944 lines under no check, ADWEB-7). Each file is under the limit: one split
#: by area (``web/src/i18n.ts`` merges them).
CATALOGUES = ("web/src/locales/*.json", "agents_debate/locales/*.json")

#: EXEMPT as first set, frozen: an entry may go or its ceiling drop, nothing more.
FIRST_CEILINGS = {
    "gui/app.py": 2354,
    "tests/test_gui_hardening.py": 1289,
    "agents_debate/providers/feishu_longpoll_client.py": 705,
    "agents_debate/providers/feishu_provider.py": 590,
    "agents_debate/server/webhook_server.py": 597,
    "tests/test_cli_arguments.py": 602,
    "agents_debate/utils/memory.py": 726,
    "tests/test_memory_recall.py": 845,
}

#: The lines a file keeps below the limit once a review had to split it (set 2026-11-24, the
#: join-lane review's second reader, FIXES-7): the next change that needs more splits by job
#: again before it is due, not in the few lines the file had left.
ROOM = 30
#: path -> the line count the review found, a few lines under the limit.
SPLIT: dict[str, int] = {
    "web/src/j9Feishu.test.ts": 498,
    "web/src/stores/room.ts": 488,
    "tests/bridges/test_feishu_gate.py": 483,
    "web/src/pages/room/Room.vue": 499,  # Wave K's second review pass (ADFIX-8)
    "web/src/pages/report/Report.vue": 492,  # the final review's first round (ADWEB-7)
    "agents_debate/runner/drive.py": 484,  # the final review's first round, its fixes (ADFIX-6)
    "tests/web/test_gap_pages_live.py": 494,
    "scripts/live_proof.py": 491,  # Wave 10's review pass: the live proof's three files
    "scripts/live_proof_support.py": 482,
    "tests/test_live_proof.py": 485,
    "web/src/gapPages.test.ts": 488,  # the final review's third round, its fixes (ADFIX-3-6)
}


def own_source_files():
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    return [p for p in listed if Path(p).suffix in SOURCE_SUFFIXES and (ROOT / p).is_file()]


def line_count(path: str) -> int:
    with open(ROOT / path, "rb") as handle:
        return sum(1 for _ in handle)


def test_the_scan_sees_the_package():
    files = own_source_files()
    assert "agents_debate/engine/run.py" in files
    assert "tests/test_file_sizes.py" in files


def test_no_own_source_file_is_over_500_lines():
    too_long = {
        path: line_count(path)
        for path in own_source_files()
        if path not in EXEMPT and path not in GENERATED and line_count(path) > LIMIT
    }
    assert too_long == {}, "split these files by job (house rule, B20)"


def catalogue_files() -> list[str]:
    return [
        str(path.relative_to(ROOT)) for pattern in CATALOGUES for path in sorted(ROOT.glob(pattern))
    ]


def test_no_catalogue_file_is_over_500_lines():
    files = catalogue_files()
    assert "web/src/locales/en.json" in files and "agents_debate/locales/zh.json" in files
    too_long = {path: line_count(path) for path in files if line_count(path) > LIMIT}
    assert too_long == {}, "split a catalogue by area (house rule, B20)"


def test_the_files_a_review_had_to_split_keep_their_room():
    for path, was in SPLIT.items():
        assert (ROOT / path).is_file(), f"{path} is gone: drop its SPLIT entry"
        assert line_count(path) <= LIMIT - ROOM, (
            f"{path} is back within {ROOM} lines of {LIMIT} (it had {was} before it was split):"
            " split it by job before adding to it"
        )


def test_generated_files_say_so():
    for path, header in GENERATED.items():
        with open(ROOT / path, encoding="utf-8") as handle:
            assert header in handle.readline(), path


def test_exempt_files_only_shrink_and_leave_the_list_when_short():
    for path, (ceiling, _wave) in EXEMPT.items():
        assert (ROOT / path).is_file(), f"{path} is gone: drop its EXEMPT entry"
        lines = line_count(path)
        assert lines > LIMIT, f"{path} is back under {LIMIT} lines: drop its EXEMPT entry"
        assert lines <= ceiling, f"{path} grew past its ceiling {ceiling}; split it instead"


def test_the_exempt_list_only_shrinks():
    for path, (ceiling, _wave) in EXEMPT.items():
        assert path in FIRST_CEILINGS, f"{path} is a new exemption; split it instead"
        assert ceiling <= FIRST_CEILINGS[path], f"{path}'s ceiling was raised; split it instead"
