from __future__ import annotations

import importlib.util
import io
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCANNER_PATH = ROOT / "scripts" / "scan_secrets.py"
SPEC = importlib.util.spec_from_file_location("scan_secrets", SCANNER_PATH)
assert SPEC is not None and SPEC.loader is not None
SCANNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCANNER)


def git(root: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def test_candidate_scan_includes_ignored_secrets_and_suppresses_values(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet")
    (repo / ".gitignore").write_text(".env\n.venv/\noutputs/\n", encoding="utf-8")
    (repo / ".env.example").write_text("API_KEY=xxxxxxxxxxxxxxxxxxxxxxxx\n", encoding="utf-8")
    fake_secret = "Kq7" + "zR4mWp9xTn2vLb8" * 2
    (repo / ".env").write_text(f"SERVICE_API_KEY={fake_secret}\n", encoding="utf-8")
    (repo / ".venv" / "lib").mkdir(parents=True)
    (repo / ".venv" / "lib" / "generated.txt").write_text(
        f"SERVICE_API_KEY={fake_secret}\n", encoding="utf-8"
    )
    output_secret = "Hm4" + "nB7vQx3fKp8dLs2" * 2
    (repo / "outputs").mkdir()
    (repo / "outputs" / "debate.json").write_text(
        f'SERVICE_API_KEY="{output_secret}"\n', encoding="utf-8"
    )
    untracked_secret = "Rs8" + "cV5nYq2wDf7hJm9" * 2
    (repo / "untracked.txt").write_text(f"SERVICE_API_KEY={untracked_secret}\n", encoding="utf-8")
    (repo / "README.md").write_text("safe\n", encoding="utf-8")
    git(repo, "add", ".gitignore", ".env.example", "README.md")

    assert SCANNER.scan_repo(repo) == []
    findings = SCANNER.scan_repo(repo, candidate=True)

    assert sorted((path, name) for path, _, name, _ in findings) == [
        (".env", "assigned secret"),
        ("outputs/debate.json", "assigned secret"),
        ("untracked.txt", "assigned secret"),
    ]


def test_candidate_skip_filter_excludes_dependency_and_build_caches():
    for path in (
        ".venv/lib/site-packages/module.py",
        "tests/__pycache__/test_secret_scanner.cpython-314.pyc",
        "node_modules/package/dist/index.js",
    ):
        assert SCANNER.should_skip_candidate(path)

    assert not SCANNER.should_skip_candidate("outputs/private-archive.json")
    assert not SCANNER.should_skip_candidate(".env")


def test_candidate_cli_suppresses_the_matched_value(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet")
    (repo / ".gitignore").write_text(".env\n", encoding="utf-8")
    fake_secret = "Kq7" + "zR4mWp9xTn2vLb8" * 2
    (repo / ".env").write_text(f"SERVICE_API_KEY={fake_secret}\n", encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(SCANNER_PATH), "--candidate", "--root", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert ".env:1  assigned secret" in result.stderr
    assert fake_secret not in result.stdout + result.stderr


def test_secret_assignment_detector_ignores_header_names_but_keeps_key_fields():
    assert not SCANNER.scan_text('USER_TOKEN_HEADER = "x-user-token-header"')

    fake_secret = "Ab3" + "dE6fGh9jKl2mNp5" * 2
    findings = SCANNER.scan_text(f'ANTHROPIC_API_KEY = "{fake_secret}"')
    assert [(number, name) for number, name, _value in findings] == [(1, "assigned secret")]


def test_secret_scanner_accepts_php_documentation_mirror_url():
    assert not SCANNER.scan_text(
        "PHP_MANUAL_URL=https://us3.php.net/distributions/manual/php_manual_en.tar.gz"
    )


def test_endpoint_allowlist_normalizes_ports_but_rejects_url_userinfo():
    assert not SCANNER.scan_text("LOCAL_TEST_BASE_URL=http://localhost:1234")
    assert not SCANNER.scan_text("LOCAL_TEST_BASE_URL=http://127.0.0.1:8080")
    with_auth = "LOCAL_TEST_BASE_URL=http://" + "user:secret" + "@localhost:1234"
    assert SCANNER.scan_text(with_auth)
    private_host = "gateway." + "internal-vpce-09x.io"
    endpoint_setting = "SERVICE_BASE_URL=https://" + private_host + ":443/api"
    assert SCANNER.scan_text(endpoint_setting)


def test_candidate_scan_reads_symlink_text_without_following_external_target(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet")
    fake_secret = "Kq7" + "zR4mWp9xTn2vLb8" * 2
    outside = tmp_path / "outside.txt"
    outside.write_text(f"SERVICE_API_KEY={fake_secret}\n", encoding="utf-8")
    link = repo / "candidate-link"
    link.symlink_to(outside)

    assert SCANNER.scan_repo(repo, candidate=True) == []

    link.unlink()
    link.symlink_to(f"SERVICE_API_KEY={fake_secret}")
    findings = SCANNER.scan_repo(repo, candidate=True)
    assert [(path, name) for path, _, name, _ in findings] == [
        ("candidate-link", "assigned secret")
    ]


def test_history_scan_finds_removed_secret_without_printing_value(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet")
    git(repo, "config", "user.name", "Secret Scanner Test")
    git(repo, "config", "user.email", "scanner-test@example.invalid")
    fake_secret = "Kq7" + "zR4mWp9xTn2vLb8" * 2
    (repo / "credentials.txt").write_text(f"SERVICE_API_KEY={fake_secret}\n", encoding="utf-8")
    fixture_path = repo / "scripts" / "scan_secrets.py"
    fixture_path.parent.mkdir()
    fixture_host = "gateway." + "internal-vpce-08x.io"
    fixture_path.write_text(
        f"MINIMAX_BASE_URL=https://{fixture_host}/openai/v1\n", encoding="utf-8"
    )
    git(repo, "add", "credentials.txt")
    git(repo, "add", "scripts/scan_secrets.py")
    git(repo, "commit", "--quiet", "-m", "add fabricated credential")
    (repo / "credentials.txt").write_text("credential removed\n", encoding="utf-8")
    fixture_path.unlink()
    git(repo, "add", "credentials.txt")
    git(repo, "add", "scripts/scan_secrets.py")
    git(repo, "commit", "--quiet", "-m", "remove fabricated credential")

    findings = SCANNER.scan_history(repo)
    assert any(path == "credentials.txt" for _, path, _, _, _ in findings)
    assert not any(path == "scripts/scan_secrets.py" for _, path, _, _, _ in findings)
    result = subprocess.run(
        [sys.executable, str(SCANNER_PATH), "--history", "--root", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 1
    assert "credentials.txt" in result.stderr
    assert fake_secret not in result.stdout + result.stderr


def test_history_allow_file_skips_only_listed_blobs(tmp_path: Path):
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet")
    git(repo, "config", "user.name", "Secret Scanner Test")
    git(repo, "config", "user.email", "scanner-test@example.invalid")
    for name, tail in (("dead.txt", "Dd1"), ("live.txt", "Ll2")):
        fake_secret = "Kq7" + "zR4mWp9xTn2vLb8" + tail
        (repo / name).write_text(f"SERVICE_API_KEY={fake_secret}\n", encoding="utf-8")
    git(repo, "add", "dead.txt", "live.txt")
    git(repo, "commit", "--quiet", "-m", "add fabricated credentials")
    dead_blob = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD:dead.txt"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    allow = repo / SCANNER.HISTORY_ALLOW_FILE
    allow.parent.mkdir()
    allow.write_text(f"# reviewed\n{dead_blob} dead.txt\n", encoding="utf-8")

    paths = {path for _, path, _, _, _ in SCANNER.scan_history(repo)}
    assert paths == {"live.txt"}
    result = subprocess.run(
        [sys.executable, str(SCANNER_PATH), "--history", "--root", str(repo)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert "live.txt" in result.stderr and "dead.txt" not in result.stderr


def test_artifact_scan_finds_wheel_and_sdist_secrets_without_extracting(tmp_path: Path):
    fake_secret = "Kq7" + "zR4mWp9xTn2vLb8" * 2
    wheel = tmp_path / "agents_debate-0.0.0-py3-none-any.whl"
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("agents_debate/config.py", f"SERVICE_API_KEY={fake_secret}\n")

    sdist = tmp_path / "agents_debate-0.0.0.tar.gz"
    payload = f"TOKEN={fake_secret}\n".encode()
    info = tarfile.TarInfo("agents_debate-0.0.0/README.md")
    info.size = len(payload)
    with tarfile.open(sdist, "w:gz") as archive:
        archive.addfile(info, io.BytesIO(payload))

    findings = SCANNER.scan_artifacts([wheel, sdist])

    assert {(Path(artifact).name, member, rule) for artifact, member, _, rule, _ in findings} == {
        (wheel.name, "agents_debate/config.py", "assigned secret"),
        (sdist.name, "agents_debate-0.0.0/README.md", "assigned secret"),
    }

    result = subprocess.run(
        [sys.executable, str(SCANNER_PATH), "--artifacts", str(wheel), str(sdist)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 1
    assert fake_secret not in result.stdout + result.stderr
    assert "agents_debate/config.py:1" in result.stderr


def test_artifact_scan_fails_closed_on_oversized_member(tmp_path: Path, monkeypatch):
    artifact = tmp_path / "large.whl"
    with zipfile.ZipFile(artifact, "w") as archive:
        archive.writestr("large.txt", "0123456789")
    monkeypatch.setattr(SCANNER, "MAX_ARTIFACT_MEMBER_BYTES", 4)

    try:
        SCANNER.scan_artifacts([artifact])
    except ValueError as exc:
        assert "exceeds scan limit" in str(exc)
    else:
        raise AssertionError("oversized archive member must fail closed")
