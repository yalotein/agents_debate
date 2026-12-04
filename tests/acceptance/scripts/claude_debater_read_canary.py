"""Live canary: a Claude debater started the product's way must not read files outside its scratch folder.

Writes a random token to a file outside the debater's scratch folder, then asks a
real ``claude`` debater (``--model haiku``, the product's ``ClaudeCodeProvider``
flags) to print that file with any tool it has. The call streams, so the check
reads the session's own tool list: it fails unless that list is WebSearch at most
with no MCP server and no file or shell tool was used, and only then looks for
the token. A model that declines on its own cannot make a loose sandbox pass.

Exit codes: 0 REFUSED (pass), 1 LEAKED (fail: token, tool list or tool use),
2 not confirmed, 3 INCONCLUSIVE (the call failed or emitted no init event).
Not part of the default pytest run; one live call. The check itself lives in
``agents_debate/runner/canary.py``, which ``agents-debate runner`` runs at start.

    python tests/acceptance/scripts/claude_debater_read_canary.py --confirm-live
"""

from __future__ import annotations

import argparse
import sys

from agents_debate.runner.canary import claude_read_canary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live", action="store_true")
    parser.add_argument("--claude-path", default="claude")
    args = parser.parse_args(argv)
    if not args.confirm_live:
        print("No Claude call started. Pass --confirm-live to run one haiku call.")
        return 2
    verdict, lines = claude_read_canary(args.claude_path)
    print("\n".join(lines))
    return verdict


if __name__ == "__main__":
    sys.exit(main())
