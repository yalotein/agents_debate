import re
from pathlib import Path

from dotenv import dotenv_values


def test_env_example_does_not_enable_optional_credentials_or_integrations():
    values = dotenv_values(".env.example")

    assert set(values) == {"DEBATE_DEBUG"}


def test_env_example_names_no_model_api_key():
    template = Path(".env.example").read_text(encoding="utf-8")
    removed = r"MODERATOR_LLM|OPENROUTER_|OPENAI_|ANTHROPIC_API_KEY|MINIMAX_|AI_PROVIDER|AI_MODEL"
    assert not re.search(removed, template)


def test_literal_environment_reads_are_documented():
    roots = (Path("agents_debate"), Path("examples"))
    source = "\n".join(
        path.read_text(encoding="utf-8", errors="ignore")
        for root in roots
        for path in root.rglob("*.py")
    )
    patterns = (
        r"(?:os|_os)\.getenv\(\s*['\"]([A-Z][A-Z0-9_]*)",
        r"(?:os|_os)\.environ\.get\(\s*['\"]([A-Z][A-Z0-9_]*)",
        r"(?:os|_os)\.environ\[\s*['\"]([A-Z][A-Z0-9_]*)",
    )
    referenced = set().union(*(set(re.findall(pattern, source)) for pattern in patterns))

    assert referenced <= template_variables()


def template_variables() -> set[str]:
    """Every variable the two templates list: the legacy modes in .env.example, the Wave 4
    services in config/secrets.env.example."""
    template = "\n".join(
        Path(name).read_text(encoding="utf-8")
        for name in (".env.example", "config/secrets.env.example")
    )
    return set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]*)\s*=", template, re.MULTILINE))


def test_every_template_variable_is_read():
    """The reverse of the test above: a variable a template lists that no source of the product
    or of its scripts names is a setting an operator sets for nothing (``AD_PUBLIC_URL`` stood
    in the secrets template with no reader, R2 lenses:CRITIC-6)."""
    read: set[str] = set()
    for root in (Path("agents_debate"), Path("examples"), Path("scripts")):
        for path in root.rglob("*"):
            if path.suffix not in {".py", ".sh"} or "locales" in path.parts:
                continue  # the catalogues name variables in their messages only
            read.update(
                re.findall(
                    r"\b[A-Z][A-Z0-9_]*\b", path.read_text(encoding="utf-8", errors="ignore")
                )
            )

    assert template_variables() <= read


def test_optional_env_template_variables_have_user_facing_documentation():
    template = Path(".env.example").read_text(encoding="utf-8")
    docs = Path("ENVIRONMENT.md").read_text(encoding="utf-8")
    names = set(re.findall(r"^#?\s*([A-Z][A-Z0-9_]*)\s*=", template, re.MULTILINE))

    assert all(f"`{name}`" in docs for name in names)


def test_compose_preview_does_not_claim_to_load_the_env_template():
    compose = Path("docker-compose.yml").read_text(encoding="utf-8")
    environment = Path("ENVIRONMENT.md").read_text(encoding="utf-8")

    assert "env_file:" not in compose
    assert "does not load `.env`" in environment
