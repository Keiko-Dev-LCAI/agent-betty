"""A fresh Docker copy can pay its sample bill: the browser can read the token and reach the sample biller."""

import re
import shutil
import subprocess
from pathlib import Path

import yaml

import hosts

ROOT = Path(__file__).resolve().parents[1]


def _services():
    return yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def _default(value):
    return re.fullmatch(r"\$\{\w+:?-(.*)\}", str(value)).group(1)


def _start(service):
    return service["command"][-1].replace("$$", "$")


def test_the_token_is_the_browsers_own_file_before_the_browser_sees_it(tmp_path):
    lines = _start(_services()["app"]).split("exec setpriv")[0]
    token = tmp_path / "token"
    token.mkdir()
    tools = tmp_path / "bin"
    tools.mkdir()
    log = tmp_path / "log"
    # Only the owner change and the data folder step need root. They are written down here instead.
    for name, body in (("chown", f'echo "chown $* $(ls {token})" >> {log}'), ("python", "echo a-token-made-for-this-test")):
        (tools / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        (tools / name).chmod(0o755)
    script = lines.replace("/token/", f"{token}/")
    for _start_again in range(2):
        log.write_text("", encoding="utf-8")
        done = subprocess.run([shutil.which("sh"), "-c", script], env={"PATH": f"{tools}:/usr/bin:/bin"}, capture_output=True, text=True, check=False)  # noqa: S603  the script is this repository's own file
        assert done.returncode == 0, done.stderr
        assert (token / "browser.token").read_text(encoding="utf-8") == "a-token-made-for-this-test"
        assert (token / "browser.token").stat().st_mode & 0o077 == 0
        assert log.read_text(encoding="utf-8").startswith(f"chown 10001:10001 {token}/browser.token.new")
        assert not (token / "browser.token.new").exists()


def test_the_app_starts_the_same_way_as_the_image():
    command = _start(_services()["app"])
    image = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    for step in ("python /app/claim_data.py", "exec setpriv --reuid=10001 --regid=10001 --init-groups --no-new-privs uvicorn server:app"):
        assert step in command and step in image


def test_the_browser_waits_for_a_token_it_can_read():
    assert "[ ! -r /token/browser.token ]" in _start(_services()["betty-browser"])


def test_the_sample_biller_has_one_name_everywhere():
    services = _services()
    app, browser = services["app"], services["betty-browser"]
    name = _default(app["environment"]["SAMPLE_BILLER_HOST"])
    assert name in app["networks"]["betty"]["aliases"]
    assert _default(app["environment"]["SAMPLE_BILLER_ORIGIN"]) == f"http://{name}:8080"
    assert _default(browser["environment"]["SAMPLE_BILLER_HOST"]) == name
    assert _default(browser["environment"]["ALLOWED_HOSTS"]) == name
    assert name.endswith(".test") and f'"{name}"' in Path(hosts.__file__).read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert f"http://{name}:8080" in readme and "http://app:8080" not in readme
