"""The colours the web app ships are the ones the contrast script measured (design 31 section 2.6).

``web/src/styles/tokens.css`` is read as CSS, every ``--ds-*`` colour is mapped to the script's
token name, the two sets must be equal in both themes, and then ``contrast_check.py`` itself must
exit 0. A token changed in the CSS without the script, or a pair that stops passing, fails here.
"""

import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHIPPED = ROOT / "web/src/styles/tokens.css"
SCRIPT = ROOT / "docs/plans/2026-11-21-three-layer-rescue/design/contrast_check.py"
#: Hex colours the script does not gate: the hard-shadow colour is never text, mark or boundary.
UNMEASURED = {"shadow"}


def _camel(name: str) -> str:
    head, *rest = name.split("-")
    return head + "".join(part.title() for part in rest)


def shipped() -> dict[str, dict[str, str]]:
    """Theme -> token -> hex, the way a browser resolves it (light inherits what it leaves out)."""
    css = SHIPPED.read_text(encoding="utf-8")
    blocks = dict(re.findall(r"(:root|html:not\(\.dark\))\s*{([^}]*)}", css))
    themes: dict[str, dict[str, str]] = {}
    base: dict[str, str] = {}
    for theme, selector in (("dark", ":root"), ("light", "html:not(.dark)")):
        values = dict(base)
        values.update(re.findall(r"--ds-([a-z-]+):\s*([^;]+);", blocks[selector]))
        base = values
        themes[theme] = {}
        for name, value in values.items():
            ref = re.fullmatch(r"var\(--ds-([a-z-]+)\)", value.strip())
            value = values[ref.group(1)] if ref else value.strip()
            if re.fullmatch(r"#[0-9A-Fa-f]{6}", value):
                themes[theme][_camel(name)] = value.upper()
    return themes


def measured() -> dict[str, dict[str, str]]:
    """The script's ``T`` table, read without running the script (it runs on import)."""
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"))
    node = next(n for n in tree.body if isinstance(n, ast.Assign) and ast.unparse(n.targets) == "T")
    table = eval(ast.unparse(node.value), {"__builtins__": {}, "dict": dict})  # noqa: S307
    return {theme: {k: v.upper() for k, v in t.items()} for theme, t in table.items()}


def test_shipped_tokens_are_the_measured_tokens():
    ours, theirs = shipped(), measured()
    for theme in ("dark", "light"):
        # Every token the script measures ships with that value, and no hex colour ships unmeasured.
        unmeasured = {k: v for k, v in ours[theme].items() if k not in UNMEASURED}
        assert unmeasured == theirs[theme], theme


def test_contrast_script_passes():
    done = subprocess.run(
        [sys.executable, "-I", str(SCRIPT)], capture_output=True, text=True, timeout=60
    )
    assert done.returncode == 0, done.stdout[-2000:]
    assert "failures: 0" in done.stdout
