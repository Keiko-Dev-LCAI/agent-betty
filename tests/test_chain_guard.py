"""Gitleaks blocks a new chain id and a default secret, and keeps a commented public id."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

_AUTHOR = {
    "GIT_AUTHOR_NAME": "Pell Writer",
    "GIT_AUTHOR_EMAIL": "pell.writer@example.test",
    "GIT_COMMITTER_NAME": "Pell Writer",
    "GIT_COMMITTER_EMAIL": "pell.writer@example.test",
}

_APP = Path(__file__).resolve().parents[1]
_SCAN = _APP / "tools" / "secret_scan.py"
_PIECE = "ab17c0de"
_BODY = "B7kQm2Np" + "4Vx9Lc8R" + "w3Ty6Zh1" + "Jd5Fs0Hn" + "UaXe"


def _git(repo: Path, *args: str) -> None:
    env = dict(os.environ)
    env.update(_AUTHOR)
    subprocess.check_call(  # noqa: S603  argument list is written here; the shell is not used
        ["git", "-C", str(repo), *args],  # noqa: S607  the program name is a fixed tool, not a request value
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _scan(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["GITLEAKS_BIN"] = "/tmp/ab-gitleaks/gitleaks"  # noqa: S108  the official binary lives in this scratch directory
    return subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [sys.executable, str(_SCAN), *args, "--source", str(repo)],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_new_ids_fail_a_commented_public_id_passes_and_history_keeps_a_deleted_id(tmp_path):
    repo = tmp_path / "desk"
    (repo / "tools").mkdir(parents=True)
    allow = (_APP / "tools" / "chain-allowlist.txt").read_text(encoding="utf-8")
    (repo / "tools" / "chain-allowlist.txt").write_text(allow, encoding="utf-8")
    (repo / ".gitleaks.toml").write_text((_APP / ".gitleaks.toml").read_text(encoding="utf-8"), encoding="utf-8")
    (repo / "note.txt").write_text("a public note\n", encoding="utf-8")
    _git(repo, "init", "-b", "scratch")
    _git(repo, "add", "tools/chain-allowlist.txt", ".gitleaks.toml", "note.txt")
    _git(repo, "commit", "-m", "start from public constants")

    made40 = "0x" + _PIECE * 5
    assert len(made40) == 42
    (repo / "slip.txt").write_text(made40 + "\n", encoding="utf-8")
    bad40 = _scan(repo, "--worktree")
    assert bad40.returncode == 1
    assert "chain-address" in bad40.stderr
    assert made40 not in bad40.stderr
    (repo / "slip.txt").unlink()

    made64 = "0x" + _PIECE * 8
    assert len(made64) == 66
    (repo / "slip.json").write_text('{"id":"%s"}\n' % made64, encoding="utf-8")
    bad64 = _scan(repo, "--worktree")
    assert bad64.returncode == 1
    assert "chain-id-64" in bad64.stderr
    assert made64 not in bad64.stderr
    (repo / "slip.json").unlink()

    (repo / "old.json").write_text('{"id":"%s"}\n' % made40, encoding="utf-8")
    _git(repo, "add", "old.json")
    _git(repo, "commit", "-m", "add a made up id")
    (repo / "old.json").unlink()
    _git(repo, "add", "old.json")
    _git(repo, "commit", "-m", "drop the made up id")
    history = _scan(repo, "--history")
    assert history.returncode == 1
    assert "chain-address" in history.stderr
    assert "chain-allowlist.txt" not in history.stderr
    assert made40 not in history.stderr

    public = allow.split("#", 1)[0].strip()
    (repo / "listed.txt").write_text(public + "\n", encoding="utf-8")
    clean = _scan(repo, "--worktree")
    assert clean.returncode == 0
    assert public not in clean.stderr

    bare_lines = []
    for line in allow.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        bare_lines.append(stripped.split("#", 1)[0].rstrip())
    (repo / "tools" / "chain-allowlist.txt").write_text("\n".join(bare_lines) + "\n", encoding="utf-8")
    uncommented = _scan(repo, "--worktree")
    assert uncommented.returncode == 1
    assert "has no comment" in uncommented.stderr
    (repo / "tools" / "chain-allowlist.txt").write_text(allow, encoding="utf-8")

    token = "gh" + "p_" + _BODY
    assert len(token) == 40
    (repo / "key.txt").write_text(token + "\n", encoding="utf-8")
    leaked = _scan(repo, "--worktree")
    assert leaked.returncode == 1
    assert "github-pat" in leaked.stderr
    assert token not in leaked.stderr
    shutil.rmtree(repo)
