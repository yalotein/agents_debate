"""Public documentation must not publish workstation/account identifiers."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DOC_ROOTS = (
    ROOT / "docs",
    ROOT / "examples",
    ROOT / "agents_debate",
    ROOT / "gui",
    ROOT / "tests",
)
ROOT_DOCS = (
    ROOT / "README.md",
    ROOT / "README_zh.md",
    ROOT / "ENVIRONMENT.md",
    ROOT / "FEISHU_PERMISSIONS.md",
    ROOT / "LONGPOLL_STATUS.md",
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


def test_public_feishu_guidance_requires_current_security_controls():
    mention_guide = (ROOT / "docs" / "FEISHU_MENTION_GUIDE.md").read_text(encoding="utf-8")
    permissions = (ROOT / "FEISHU_PERMISSIONS.md").read_text(encoding="utf-8")
    assert "Verification Token (Required)" in mention_guide
    assert "Do not expose the webhook over plain HTTP" in mention_guide
    assert "TLS-terminating, access-controlled" in mention_guide
    assert "verifies" in permissions
    assert "raw-body signature" in permissions
    assert "WEBHOOK_HOST=0.0.0.0" not in mention_guide


def test_bilingual_readme_memory_example_uses_replaceable_password_and_truthful_prerequisites():
    english = (ROOT / "README.md").read_text(encoding="utf-8")
    chinese = (ROOT / "README_zh.md").read_text(encoding="utf-8")

    example = "postgresql://am_app:<password>@localhost:5432/agents_memory"
    assert "postgresql://am_app:pw@localhost:5432/agents_memory" not in english
    assert "postgresql://am_app:pw@localhost:5432/agents_memory" not in chinese
    assert english.count(example) == 1
    assert chinese.count(example) == 1
    assert "Both the sibling package and a working DSN are required" in english
    assert "必须同时安装 sibling 包并配置可用 DSN" in chinese
    assert "Without either,\ndebates run unchanged." in english
    assert "任一条件缺失时辩论仍可正常运行" in chinese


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


def test_feishu_webhook_guides_use_internal_bot_routes_not_app_ids():
    mention_guide = (ROOT / "docs" / "FEISHU_MENTION_GUIDE.md").read_text(encoding="utf-8")
    setup_guide = (ROOT / "docs" / "plans" / "implementation_summary.md").read_text(
        encoding="utf-8"
    )

    assert "https://your-domain.example/webhook/feishu/bot_0" in mention_guide
    assert "https://abc123.ngrok.io/webhook/feishu/bot_0" in mention_guide
    assert "/webhook/feishu/cli_yourAppID" not in mention_guide
    assert "The final path segment is this application's internal bot ID" in mention_guide
    assert "not Feishu App IDs" in setup_guide
    assert "FEISHU_APP_SECRET_1=secret123" not in setup_guide
    assert "Encrypt Key for each" not in setup_guide
    assert "public IP or ngrok for testing" not in setup_guide
