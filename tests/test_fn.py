"""Least rights: private files, one push key, no-store, and images that are not root."""

import importlib
import os
import stat
import subprocess
import threading
from pathlib import Path

import pytest
from starlette.testclient import TestClient

import server
from server import SECURITY_HEADERS
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tools.chromium_gap import too_far

ROOT = Path(__file__).resolve().parents[1]


def _mode(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def test_a_fresh_data_dir_is_private_and_one_push_key(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("SESSION_SECRET", raising=False)
    monkeypatch.delenv("VAPID_PRIVATE_KEY", raising=False)
    monkeypatch.delenv("VAPID_PUBLIC_KEY", raising=False)
    fresh = importlib.reload(server)
    data = tmp_path
    assert _mode(data) == 0o700
    database = data / "agentbetty.db"
    secret = data / "session.secret"
    assert database.is_file()
    assert secret.is_file()
    assert _mode(database) == 0o600
    assert _mode(secret) == 0o600
    for suffix in ("-wal", "-shm"):
        extra = Path(str(database) + suffix)
        if extra.exists():
            assert _mode(extra) == 0o600
    import py_vapid
    calls = {"n": 0}
    real = py_vapid.Vapid.generate_keys

    def slow(self):
        calls["n"] += 1
        return real(self)

    monkeypatch.setattr(py_vapid.Vapid, "generate_keys", slow)
    box = fresh.app.state.box
    found = []
    errors = []

    def ask():
        local = TestClient(fresh.app)
        try:
            body = local.get("/api/push/public-key")
            if body.status_code != 200:
                errors.append(body.text)
                return
            found.append(body.json()["public_key"])
        except Exception as exc:
            errors.append(repr(exc))
        finally:
            local.close()

    threads = [threading.Thread(target=ask) for _ in range(30)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    assert not errors, errors
    assert len(found) == 30
    assert calls["n"] == 1
    assert len(set(found)) == 1
    assert found[0]
    saved = (data / "vapid.json").read_text(encoding="utf-8")
    assert found[0] in saved
    assert _mode(data / "vapid.json") == 0o600
    assert box.vapid_public == found[0]


def test_team_and_a_forced_500_keep_no_store_and_security_headers(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    team = client.get("/api/team", headers=headers)
    assert team.status_code == 200, team.text
    assert team.headers["cache-control"] == "no-store"
    for key, value in SECURITY_HEADERS.items():
        assert team.headers[key] == value
    page = client.get("/")
    assert page.headers["cache-control"] == "no-cache"

    def explode(*_args, **_kwargs):
        raise RuntimeError("fn-boom")

    monkeypatch.setattr(server.app.state.box.db, "members", explode)
    quiet = TestClient(server.app, raise_server_exceptions=False)
    failed = quiet.get("/api/team", headers=headers)
    quiet.close()
    assert failed.status_code == 500
    assert "fn-boom" not in failed.text
    assert failed.headers["cache-control"] == "no-store"
    for key, value in SECURITY_HEADERS.items():
        assert failed.headers[key] == value
    client.close()


def test_chromium_more_than_one_major_behind_fails():
    assert too_far(159, 161) is True
    assert too_far(160, 161) is False
    assert too_far(161, 159) is False
    assert (ROOT / "betty_browser" / "chromium_major.txt").read_text(encoding="utf-8").strip() == "161"
    requirements = (ROOT / "betty_browser" / "requirements.txt").read_text(encoding="utf-8")
    assert "playwright==1.66.1" in requirements
    launch = (ROOT / "betty_browser" / "drivers.py").read_text(encoding="utf-8")
    assert "chromium_sandbox=True" in launch
    assert '"--no-sandbox"' not in launch


def test_images_pin_hashes_and_run_as_betty():
    for name in (
        ROOT / "requirements.txt",
        ROOT / "betty_browser" / "requirements.txt",
        ROOT / "sample_supplier" / "requirements.txt",
        ROOT / "sample_biller" / "requirements.txt",
    ):
        text = name.read_text(encoding="utf-8")
        assert "--hash=sha256:" in text, name
        assert "\nuvicorn\n" not in f"\n{text}\n"
        assert "\nhttpx\n" not in f"\n{text}\n"
    app = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "--require-hashes" in app
    assert "USER root" not in app
    assert "4755" not in app
    assert "setpriv --reuid=10001 --regid=10001 --init-groups --no-new-privs" in app
    assert "claim_data.py" in app
    # The browser image has no data volume and no setuid helper. It still
    # starts as betty. The app image starts as root only to hand the folders over.
    for name in (
        ROOT / "betty_browser" / "Dockerfile",
        ROOT / "sample_supplier" / "Dockerfile",
        ROOT / "sample_biller" / "Dockerfile",
    ):
        text = name.read_text(encoding="utf-8")
        assert "USER betty" in text
        assert "--require-hashes" in text
        assert "USER root" not in text
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "seccomp=betty_browser/seccomp_profile.json" in compose
    profile = (ROOT / "betty_browser" / "seccomp_profile.json").read_text(encoding="utf-8")
    assert '"clone"' in profile
    assert '"setns"' in profile
    assert '"unshare"' in profile


def _build(tag, dockerfile, context):
    done = subprocess.run(
        ["docker", "build", "-t", tag, "-f", str(dockerfile), str(context)],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stderr[-2000:]


def _uid(tag, extra=None):
    cmd = ["docker", "run", "--rm"]
    if extra:
        cmd.extend(extra)
    cmd.extend([tag, "id", "-u"])
    done = subprocess.run(cmd, check=False, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr[-1000:]
    return done.stdout.strip()


def test_each_image_is_not_root_and_the_browser_keeps_its_sandbox():
    builds = (
        ("ab-fn-app", ROOT / "Dockerfile", ROOT),
        ("ab-fn-supplier", ROOT / "sample_supplier" / "Dockerfile", ROOT / "sample_supplier"),
        ("ab-fn-biller", ROOT / "sample_biller" / "Dockerfile", ROOT / "sample_biller"),
        ("ab-fn-browser", ROOT / "betty_browser" / "Dockerfile", ROOT),
    )
    seccomp = ROOT / "betty_browser" / "seccomp_profile.json"
    try:
        for tag, dockerfile, context in builds:
            _build(tag, dockerfile, context)
            if tag == "ab-fn-app":
                # Root only until the start command drops. A bare id is that first user.
                assert _uid(tag) == "0"
                bits = subprocess.run(
                    ["docker", "run", "--rm", "--entrypoint", "sh", tag, "-c", "find / -xdev -perm -4000 -print"],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                assert bits.returncode == 0, bits.stderr[-1000:]
                assert bits.stdout.strip() == "", bits.stdout
            else:
                assert _uid(tag) != "0"
        probe = r"""
import os
from pathlib import Path
from betty_browser.drivers import PlaywrightPool
pool = PlaywrightPool()
pool.browser()
found = []
for cmd in Path("/proc").glob("[0-9]*/cmdline"):
    pid = cmd.parent.name
    try:
        exe = os.readlink("/proc/" + pid + "/exe")
        raw = cmd.read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")
    except OSError:
        continue
    if exe.endswith("chrome") or exe.endswith("chromium") or exe.endswith("chrome-headless-shell"):
        found.append((exe, "--no-sandbox" in raw))
pool.reset()
if not found:
    raise SystemExit("no chromium process")
if any(bad for _exe, bad in found):
    raise SystemExit("no-sandbox")
print("sandbox-ok", len(found))
"""
        done = subprocess.run(
            [
                "docker", "run", "--rm", "--init", "--ipc=host",
                "--security-opt", f"seccomp={seccomp}",
                "ab-fn-browser", "python", "-c", probe,
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert done.returncode == 0, done.stderr[-2000:] + done.stdout[-500:]
        assert "sandbox-ok" in done.stdout
    finally:
        subprocess.run(
            ["docker", "rmi", "-f", *[tag for tag, _dockerfile, _context in builds]],
            check=False, capture_output=True, text=True,
        )
