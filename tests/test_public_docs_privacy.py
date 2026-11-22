"""Public documentation must not publish workstation/account identifiers."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DOC_ROOTS = (
    ROOT / "docs",
    ROOT / "examples",
    ROOT / "agents_debate",
    ROOT / "tests",
)
ROOT_DOCS = (
    ROOT / "README.md",
    ROOT / "README_zh.md",
    ROOT / "ENVIRONMENT.md",
    ROOT / "tests" / "acceptance" / "README.md",
)


def _public_markdown_files():
    yield from ROOT_DOCS
    yield from ROOT.glob("*.md")
    for base in DOC_ROOTS:
        yield from base.rglob("*.md")


def test_public_docs_do_not_contain_private_paths_or_live_feishu_ids():
    private_path = re.compile(r"(?:/Users/[^/\s]+|/home/(?!appuser)[^/\s]+|/root/)")
    app_id = re.compile(r"\bcli_[0-9a-f]{12,}\b", re.IGNORECASE)
    violations = []

    for path in _public_markdown_files():
        content = path.read_text(encoding="utf-8")
        if private_path.search(content):
            violations.append(f"{path.relative_to(ROOT)}: private workstation path")
        if app_id.search(content):
            violations.append(f"{path.relative_to(ROOT)}: concrete Feishu app ID")

    assert not violations, "\n".join(violations)


def test_bilingual_readme_describes_the_memory_front_door_and_no_database_login():
    """Plan row 8.1: memory goes through agents_memory's HTTP front door; no setup doc offers
    a memory DSN any more."""
    docs = ("README.md", "README_zh.md", ".env.example", "docs/installation.md")
    for name in docs:
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "AGENTS_MEMORY_DSN" not in text, name
        assert "postgresql://am_app" not in text, name
    assert "HTTP front door" in (ROOT / "README.md").read_text(encoding="utf-8")
    assert "HTTP 前门" in (ROOT / "README_zh.md").read_text(encoding="utf-8")


def test_public_markdown_does_not_publish_concrete_postgres_passwords():
    concrete_dsn_password = re.compile(r"\bpostgres(?:ql)?://[^:/@\s]+:(?!<)[^@\s]+@")
    violations = []

    for path in _public_markdown_files():
        if concrete_dsn_password.search(path.read_text(encoding="utf-8")):
            violations.append(str(path.relative_to(ROOT)))

    assert not violations, "replace concrete DSN passwords with placeholders: " + ", ".join(
        violations
    )


def test_historical_feishu_plan_does_not_present_weak_or_superseded_setup_values():
    plan = (ROOT / "docs" / "plans" / "feat_hitl_feishu_integration.md").read_text(encoding="utf-8")

    assert "Historical proposal, not an operational setup guide" in plan
    assert "FEISHU_APP_SECRET_1=secret123" not in plan
    assert "FEISHU_ENCRYPT_KEY_1=key123" not in plan
    assert "Encrypt Key (for event verification)" not in plan
    assert "public IP or ngrok for testing" not in plan
    assert "TLS-terminating, access-controlled ingress" in plan
    assert "FEISHU_VERIFICATION_TOKEN_1=<replace-with-verification-token>" in plan


def test_historical_feishu_summary_uses_internal_bot_routes_not_app_ids():
    setup_guide = (ROOT / "docs" / "plans" / "implementation_summary.md").read_text(
        encoding="utf-8"
    )

    assert "not Feishu App IDs" in setup_guide
    assert "FEISHU_APP_SECRET_1=secret123" not in setup_guide
    assert "Encrypt Key for each" not in setup_guide
    assert "public IP or ngrok for testing" not in setup_guide
