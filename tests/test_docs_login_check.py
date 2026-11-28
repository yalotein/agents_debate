"""What the guides say about the CLI's login (ruling F18, R1 fixes:ADFIX-7).

``claude --version`` shows the CLI is installed and ``claude auth status`` reads the operator's
settings, which a debater never loads: neither is the product's login check. The login is probed
by one sandboxed call, the read canary (``runner/canary.py``), when a debate starts. Three guides
used to send the reader to those commands, and the environment guide listed one in its preflight.

Both READMEs are held too (issue I-092): the quick start's step 3 of each is the install guide of
its language, sentence for sentence, so a README names the command as its guide does. The English
pair says ``never loads`` and the Chinese pair 不能用来确认: the command is named only as what it
is not, in the words of the guide of that language.
"""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
#: The sentence of each guide that says how the login is probed.
PROBED = {
    "ENVIRONMENT.md": "its login is probed by one sandboxed call when a debate starts",
    "README.md": "Its login is probed by one sandboxed call when a debate starts",
    "README_zh.md": "由一次沙箱内的调用探测",
    "docs/DEPLOYMENT.md": "Its login is probed by one sandboxed call when a debate starts",
    "docs/installation.md": "Its login is probed by one sandboxed call when a debate starts",
    "docs/installation_zh.md": "由一次沙箱内的调用探测",
}
#: What no guide says again: a CLI command that would show whether the debaters may run.
NOT_A_CHECK = (
    "verify the login with",  # `claude --version` shows the binary, not the login
    "verify the CLI you selected",
    "codex --version",  # Codex's login is probed by its canary too (ruling F35)
    "确认你选择的 CLI 可用",
)


@pytest.mark.parametrize("guide", sorted(PROBED))
def test_a_guide_says_how_the_login_is_probed_and_hands_over_no_cli_command_for_it(guide):
    text = (ROOT / guide).read_text(encoding="utf-8")
    assert PROBED[guide] in text
    for phrase in NOT_A_CHECK:
        assert phrase not in text, phrase
    for line in text.splitlines():  # the status command is named only as what it is not
        if "claude auth status" in line:
            assert "never loads" in line or "不能用来确认" in line, line
