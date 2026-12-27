"""BUILD5: image copy, column allowlists, demo browser lock, and the sample logo."""

import ast
import base64
import fnmatch
import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from db import DB

ROOT = Path(__file__).resolve().parents[1]


def _dockerignore_rules(text: str) -> list[str]:
    rules = []
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if line:
            rules.append(line)
    return rules


def _rule_matches(rel: str, pattern: str) -> bool:
    pat = pattern.rstrip("/")
    name = rel.strip("/")
    if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(name.split("/", 1)[0], pat):
        return True
    return "/" not in pat and fnmatch.fnmatch(Path(name).name, pat)


def _docker_ignored(rel: str, rules: list[str]) -> bool:
    ignored = False
    for rule in rules:
        negate = rule.startswith("!")
        if _rule_matches(rel, rule[1:] if negate else rule):
            ignored = not negate
    return ignored


def _copied_modules(dockerfile: str, rules: list[str], root: Path) -> set[str]:
    found = set()
    for raw in dockerfile.splitlines():
        line = raw.strip()
        if not line.startswith("COPY "):
            continue
        parts = line.split()
        if len(parts) < 3:
            continue
        for source in parts[1:-1]:
            token = Path(source).name
            if any(mark in source for mark in "*?["):
                for path in root.iterdir():
                    if not fnmatch.fnmatch(path.name, token) or _docker_ignored(path.name, rules):
                        continue
                    if path.is_file() and path.suffix == ".py":
                        found.add(path.stem)
                    elif path.is_dir() and (path / "__init__.py").is_file():
                        found.add(path.name)
                continue
            rel = source.removeprefix("./")
            if _docker_ignored(rel, rules) or _docker_ignored(rel.split("/", 1)[0], rules):
                continue
            path = root / rel
            if path.is_file() and path.suffix == ".py":
                found.add(path.stem)
            elif path.is_dir() and (path / "__init__.py").is_file():
                found.add(path.name)
    return found


def _local_imports(text: str, root: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            names.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names.add(node.module.split(".", 1)[0])
    local = set()
    for name in names:
        if (root / f"{name}.py").is_file() or (root / name / "__init__.py").is_file():
            local.add(name)
    return local


def test_image_copies_every_module_server_imports():
    rules = _dockerignore_rules((ROOT / ".dockerignore").read_text(encoding="utf-8"))
    copied = _copied_modules((ROOT / "Dockerfile").read_text(encoding="utf-8"), rules, ROOT)
    missing = sorted(_local_imports((ROOT / "server.py").read_text(encoding="utf-8"), ROOT) - copied)
    assert missing == []
    assert _docker_ignored("tools/pii-guard.sh", rules)
    assert _docker_ignored("tests/test_api.py", rules)
    assert not _docker_ignored("server.py", rules)
    assert not _docker_ignored("sample_biller/site.py", rules)


def test_named_copy_list_would_fail_when_a_module_is_missing():
    rules = _dockerignore_rules((ROOT / ".dockerignore").read_text(encoding="utf-8"))
    dockerfile = "COPY server.py db.py ./\nCOPY sample_biller ./sample_biller\n"
    copied = _copied_modules(dockerfile, rules, ROOT)
    missing = _local_imports((ROOT / "server.py").read_text(encoding="utf-8"), ROOT) - copied
    assert "forms" in missing


def test_column_allowlist_rejects_a_made_up_key(tmp_path):
    database = DB(tmp_path / "betty.db")
    wallet = "0x" + "ab" * 20
    business_id = database.create_business("demo", 10000, "{}", {"pay": "mistral-small:24b"})
    member_id = database.add_member(business_id, wallet, "owner", "active", "owner")
    database.update_member(member_id, role="approver")
    assert database.member_by_id(member_id)["role"] == "approver"
    with pytest.raises(ValueError, match="Unknown column"):
        database.update_member(member_id, **{"role": "owner", "not_a_column": "x"})
    assert database.member_by_id(member_id)["role"] == "approver"
    database.update_business(business_id, anchor_on=1)
    with pytest.raises(ValueError, match="Unknown column"):
        database.update_business(business_id, not_a_column=1)
    assert database.business(business_id)["anchor_on"] == 1
    alert_id = database.add_security_alert(business_id, "critical", "pin_fail", "Locked.", wallet)
    database.update_security_alert(business_id, alert_id, status="checked")
    with pytest.raises(ValueError, match="Unknown column"):
        database.update_security_alert(business_id, alert_id, message="changed")
    row = database.security_alert(business_id, alert_id)
    assert row["status"] == "checked"
    assert row["message"] == "Locked."
    database.update_member(member_id)
    database.update_business(business_id)
    database.update_security_alert(business_id, alert_id)


def test_sample_logo_matches_the_256_png_and_reset_keeps_a_user_logo():
    raw = (ROOT / "static/brand/sample-bakery.png").read_bytes()
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", raw[16:24]) == (256, 256)
    assert len(raw) > 10000
    sample = (ROOT / "static/js/sample.js").read_text(encoding="utf-8")
    marker = 'export const SAMPLE_LOGO = "data:image/png;base64,'
    encoded = sample.split(marker, 1)[1].split('"', 1)[0]
    assert base64.b64decode(encoded) == raw
    assert 'export const SEED_VERSION = "8"' in sample
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    assert "function keptUserLogo()" in app
    assert "await seedDemo(pin, kept)" in app
    assert 'file.name === "sample-bakery.png"' in app


def test_demo_browser_refuses_every_host_when_the_allow_list_is_empty(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "")
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    import betty_browser.server as browser
    monkeypatch.setattr(browser, "_driver_name", lambda: "html")

    client = TestClient(browser.app)
    headers = {"Authorization": "Bearer browser-test-token"}
    refused = client.post("/sessions", headers=headers, json={"allow_host": "pay.sample.test"})
    assert refused.status_code == 403
    assert refused.json()["detail"] == "That site is not allowed on this copy."


def test_demo_browser_allows_a_host_that_is_on_the_list(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "pay.sample.test")
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    import betty_browser.server as browser
    monkeypatch.setattr(browser, "_driver_name", lambda: "html")

    client = TestClient(browser.app)
    headers = {"Authorization": "Bearer browser-test-token"}
    refused = client.post("/sessions", headers=headers, json={"allow_host": "evil.test"})
    assert refused.status_code == 403
    opened = client.post("/sessions", headers=headers, json={"allow_host": "pay.sample.test"})
    assert opened.status_code == 200, opened.text
    browser._SESSIONS.pop(opened.json()["id"], None)


def test_self_hosted_browser_allows_any_host_when_the_list_is_empty(monkeypatch):
    monkeypatch.setenv("ALLOWED_HOSTS", "")
    monkeypatch.setenv("BETTY_MODE", "self-hosted")
    monkeypatch.setenv("BROWSER_TOKEN", "browser-test-token")
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    import betty_browser.server as browser
    monkeypatch.setattr(browser, "_driver_name", lambda: "html")

    client = TestClient(browser.app)
    headers = {"Authorization": "Bearer browser-test-token"}
    opened = client.post("/sessions", headers=headers, json={"allow_host": "vendor.example"})
    assert opened.status_code == 200, opened.text
    browser._SESSIONS.pop(opened.json()["id"], None)


def test_starlette_testclient_uses_httpx2():
    import starlette.testclient as client_mod

    assert getattr(client_mod.httpx, "__name__", "") == "httpx2"
