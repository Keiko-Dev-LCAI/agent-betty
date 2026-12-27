"""The identity guard fails closed, and a self-hosted copy does not use the demo site."""

import os
import subprocess
from pathlib import Path

from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "tools" / "pii-guard.sh"
EMAIL = "madeup.person@example.test"
PERSON = "kelp-person-4419"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert _git(repo, "init").returncode == 0
    assert _git(repo, "config", "user.name", "Pell Writer").returncode == 0
    assert _git(repo, "config", "user.email", "pell.writer@example.test").returncode == 0
    return repo


def _patterns(tmp_path: Path) -> Path:
    path = tmp_path / "patterns"
    path.write_text(f"{EMAIL.replace('.', '\\.')}\n{PERSON}\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return path


def _guard(repo: Path, patterns: Path, *args: str) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PII_GUARD_PATTERNS"] = str(patterns)
    return subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["bash", str(GUARD), *args],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=repo, env=env, check=False, capture_output=True, text=True,
    )


def test_guard_blocks_a_token_a_message_a_filename_and_a_missing_file(tmp_path):
    repo = _repo(tmp_path)
    patterns = _patterns(tmp_path)
    token = "m" * 24
    leaked = repo / "notes.txt"
    leaked.write_text(f"SESSION_TOKEN={token} test fixture\n", encoding="utf-8")
    assert _git(repo, "add", "notes.txt").returncode == 0
    blocked = _guard(repo, patterns, "--staged", "--author")
    assert blocked.returncode == 1, blocked.stdout + blocked.stderr
    assert "key or password" in blocked.stdout
    assert token not in blocked.stdout
    assert token not in blocked.stderr

    named = repo / f"{PERSON}.txt"
    named.write_text("hello\n", encoding="utf-8")
    assert _git(repo, "add", f"{PERSON}.txt").returncode == 0
    by_name = _guard(repo, patterns, "--staged", "--author")
    assert by_name.returncode == 1
    assert "personal info" in by_name.stdout

    message = tmp_path / "message.txt"
    message.write_text(f"Ask {EMAIL} about the kelp bill\n", encoding="utf-8")
    mailed = _guard(repo, patterns, "--message", str(message), "--author")
    assert mailed.returncode == 1
    assert "personal info" in mailed.stdout

    missing = _guard(repo, tmp_path / "renamed-patterns", "--staged")
    assert missing.returncode == 1
    assert "missing" in missing.stderr

    _git(repo, "config", "user.email", EMAIL)
    authored = _guard(repo, patterns, "--staged", "--author")
    assert authored.returncode == 1
    assert "author" in authored.stdout


def test_dev_requirements_pin_both_hashes():
    text = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "httpx2==2.18.1" in text
    assert "--hash=sha256:72412b3d2491b60287ed0d261b197e3b1b884212a2054925cc486a8f3d878372" in text
    assert "--hash=sha256:f88c9d269efd0b6ee4a8e646a58d2729e91deca8573c99b735de5c9623cb58d6" in text


def test_self_hosted_share_and_push_use_this_copy(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path / "self")
    _who, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    home = client.get("/")
    assert home.status_code == 200
    assert "agentbetty.win" not in home.text
    assert 'content="http://testserver/"' in home.text
    me = client.get("/api/me", headers=headers).json()
    import server
    box = server.app.state.box
    box.db.save_push(
        me["business_id"], me["wallet"],
        "https://fcm.googleapis.com/wp/kelp-one", "p256dh-key", "auth-key",
    )
    seen = {}

    def fake(**kwargs):
        seen["sub"] = kwargs["vapid_claims"]["sub"]

    monkeypatch.setattr("pywebpush.webpush", fake)
    import outbound
    server._push(box, me["business_id"], me["wallet"], "A bill is due", "message")
    assert outbound.drain(2)
    assert seen["sub"] == "http://testserver"
    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    assert 'content="https://agentbetty.win/"' in demo.get("/").text
    named = _fresh(monkeypatch, tmp_path / "named", BETTY_PUBLIC_URL="https://desk.kelp-harbor.example")
    assert 'content="https://desk.kelp-harbor.example/"' in named.get("/").text
