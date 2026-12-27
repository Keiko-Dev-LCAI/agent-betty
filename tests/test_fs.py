"""The guard judges a key by its shape, and a served script must match the repo.

The made-up key is built at run time. This file does not store it in one piece.
"""

import os
import re
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen

from tests_live.test_root import require_repo_script

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "tools" / "pii-guard.sh"


def _key() -> str:
    """Forty made-up characters, with hyphens. The pieces stay apart in this file."""
    return "-".join(["m4kQ9", "n8pR", "t2vX", "b6cZ", "d1fH", "j5wL", "q9sY", "a3e2"])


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


def _run(repo: Path, home: Path, *args: str, author_name: str = "") -> subprocess.CompletedProcess:
    home.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.pop("PII_GUARD_PATTERNS", None)
    env["HOME"] = str(home)
    env["TMPDIR"] = str(home)
    if author_name:
        env["GIT_AUTHOR_NAME"] = author_name
        env["GIT_COMMITTER_NAME"] = author_name
    return subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["bash", str(GUARD), *args],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=repo, env=env, check=False, capture_output=True, text=True,
    )


def test_a_hyphenated_key_on_a_latest_line_is_refused(tmp_path):
    repo = _repo(tmp_path)
    made = _key()
    line = "the latest build example.com __ " + made + "\n"
    (repo / "scratch.txt").write_text(line, encoding="utf-8")
    assert _git(repo, "add", "scratch.txt").returncode == 0
    result = _run(repo, tmp_path / "home", "--staged", "--keys-only")
    shown = result.stdout + result.stderr
    assert result.returncode == 1
    assert re.search(r"scratch\.txt:\d+ key or password", result.stdout)
    assert made not in shown


def test_latest_and_example_without_a_key_still_pass(tmp_path):
    repo = _repo(tmp_path)
    (repo / "note.txt").write_text("the latest example.com __ build\n", encoding="utf-8")
    assert _git(repo, "add", "note.txt").returncode == 0
    result = _run(repo, tmp_path / "home", "--staged", "--keys-only")
    assert result.returncode == 0
    assert "BLOCKED" not in result.stdout
    assert "BLOCKED" not in result.stderr


def test_a_commit_message_with_a_key_is_refused(tmp_path):
    repo = _repo(tmp_path)
    made = _key()
    message = tmp_path / "message.txt"
    message.write_text("Ship the desk\n\n" + made + "\n", encoding="utf-8")
    result = _run(repo, tmp_path / "home", "--message", str(message), "--keys-only")
    shown = result.stdout + result.stderr
    assert result.returncode == 1
    assert re.search(r"commit-message:\d+ key or password", result.stdout)
    assert made not in shown


def test_an_author_name_that_is_a_key_is_refused(tmp_path):
    repo = _repo(tmp_path)
    made = _key()
    message = tmp_path / "plain.txt"
    message.write_text("Ship the desk\n", encoding="utf-8")
    blocked = _run(repo, tmp_path / "home", "--message", str(message), "--author", "--keys-only", author_name=made)
    shown = blocked.stdout + blocked.stderr
    assert blocked.returncode == 1
    assert re.search(r"author:\d+ key or password", blocked.stdout)
    assert made not in shown
    allowed = _run(repo, tmp_path / "home2", "--message", str(message), "--author", "--keys-only", author_name="Pell Writer")
    assert allowed.returncode == 0


def _serve(body: bytes) -> ThreadingHTTPServer:
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802  the library names this method
            path = self.path.split("?", 1)[0]
            if path != "/js/dates.js":
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):  # noqa: A003  the library names this method
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server


def _fetch(server: ThreadingHTTPServer) -> str:
    port = server.server_address[1]
    with urlopen(f"http://127.0.0.1:{port}/js/dates.js", timeout=5) as response:  # noqa: S310  the host is this test's own server
        assert response.status == 200
        return response.read().decode("utf-8")


def test_a_changed_dates_script_is_refused_before_node_runs():
    original = (ROOT / "static" / "js" / "dates.js").read_bytes()
    server = _serve(original + b"\n// changed for the check\n")
    ran = []
    try:
        served = _fetch(server)
        try:
            require_repo_script("dates.js", served, ROOT)
            ran.append("node")
        except RuntimeError as error:
            assert str(error).startswith("refused:")
        assert ran == []
    finally:
        server.shutdown()
        server.server_close()


def test_the_repo_dates_script_matches_and_may_run():
    original = (ROOT / "static" / "js" / "dates.js").read_bytes()
    server = _serve(original)
    ran = []
    try:
        served = _fetch(server)
        require_repo_script("dates.js", served, ROOT)
        ran.append("node")
        assert ran == ["node"]
    finally:
        server.shutdown()
        server.server_close()
