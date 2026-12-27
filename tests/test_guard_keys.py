"""GitHub's check is keys and passwords only. A hit never prints the line.

The marker values in this file are made up. They are not real secrets.
"""

import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "tools" / "pii-guard.sh"
WORD = "cinder-note-3391"


def _marker() -> str:
    """Thirty made-up characters. The source file does not store them in a row."""
    return "k7" * 15


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert _git(repo, "init").returncode == 0
    assert _git(repo, "config", "user.name", "Pell Writer").returncode == 0
    assert _git(repo, "config", "user.email", "pell.writer@example.test").returncode == 0
    (repo / "ok.txt").write_text("hello\n", encoding="utf-8")
    assert _git(repo, "add", "ok.txt").returncode == 0
    assert _git(repo, "commit", "-m", "start").returncode == 0
    return repo


def _run(repo: Path, home: Path, *args: str, patterns: Path | None = None) -> subprocess.CompletedProcess:
    home.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.pop("PII_GUARD_PATTERNS", None)
    env["HOME"] = str(home)
    env["TMPDIR"] = str(home)
    if patterns is not None:
        env["PII_GUARD_PATTERNS"] = str(patterns)
    return subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["bash", str(GUARD), *args],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=repo, env=env, check=False, capture_output=True, text=True,
    )


def test_keys_only_clean_tree_needs_no_patterns_file(tmp_path):
    repo = _repo(tmp_path)
    result = _run(repo, tmp_path / "home", "--all", "--keys-only")
    assert result.returncode == 0
    assert "BLOCKED" not in result.stdout
    assert "BLOCKED" not in result.stderr


def test_keys_only_blocks_a_made_up_token_without_printing_it(tmp_path):
    repo = _repo(tmp_path)
    marker = _marker()
    (repo / "desk.txt").write_text("DESK_TOKEN=" + marker + "\n", encoding="utf-8")
    assert _git(repo, "add", "desk.txt").returncode == 0
    result = _run(repo, tmp_path / "home", "--staged", "--keys-only")
    shown = result.stdout + result.stderr
    assert result.returncode == 1
    assert re.search(r"desk\.txt:\d+ key or password", result.stdout)
    assert marker not in shown


def test_normal_mode_blocks_a_made_up_word_without_printing_it(tmp_path):
    repo = _repo(tmp_path)
    patterns = tmp_path / "patterns"
    patterns.write_text(WORD + "\n", encoding="utf-8")
    os.chmod(patterns, 0o600)
    (repo / "note.txt").write_text(f"See {WORD} today.\n", encoding="utf-8")
    assert _git(repo, "add", "note.txt").returncode == 0
    result = _run(repo, tmp_path / "home", "--staged", patterns=patterns)
    shown = result.stdout + result.stderr
    assert result.returncode == 1
    assert re.search(r"note\.txt:\d+ personal info", result.stdout)
    assert WORD not in shown


def test_normal_mode_still_blocks_when_the_patterns_file_is_missing(tmp_path):
    repo = _repo(tmp_path)
    result = _run(repo, tmp_path / "home", "--staged")
    assert result.returncode == 1
    assert "patterns file" in result.stderr
    assert "missing" in result.stderr


def _picture(tmp_path: Path, name: str, extra: bytes = b"") -> Path:
    repo = _repo(tmp_path)
    target = repo / name
    target.parent.mkdir(parents=True)
    target.write_bytes((ROOT / "static/brand/helpers/badge-web.png").read_bytes() + extra)
    assert _git(repo, "add", "-A").returncode == 0
    return repo


def test_a_named_signed_picture_passes_the_key_scan(tmp_path):
    repo = _picture(tmp_path, "static/brand/helpers/badge-web.png")
    result = _run(repo, tmp_path / "home", "--staged", "--keys-only")
    assert result.returncode == 0, result.stdout + result.stderr


def test_a_changed_or_moved_signed_picture_is_still_stopped(tmp_path):
    for place, name, extra in (
        ("changed", "static/brand/helpers/badge-web.png", b"\0"),
        ("moved", "static/brand/helpers/other.png", b""),
    ):
        (tmp_path / place).mkdir()
        repo = _picture(tmp_path / place, name, extra)
        result = _run(repo, tmp_path / place / "home", "--staged", "--keys-only")
        assert result.returncode == 1, place
        assert "key or password" in result.stdout


def test_a_named_signed_picture_is_still_read_for_personal_info(tmp_path):
    repo = _picture(tmp_path, "static/brand/helpers/badge-web.png")
    patterns = tmp_path / "patterns"
    patterns.write_text("badge-web\n", encoding="utf-8")
    result = _run(repo, tmp_path / "home", "--staged", patterns=patterns)
    assert result.returncode == 1
    assert "personal info" in result.stdout
