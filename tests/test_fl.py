"""Chrome and form waits share one server clock and end on their own."""

import shutil
import subprocess
import threading
import time
from pathlib import Path

import pytest

import forms
import payrun
from chrome_browser import PERSON_WAIT_S, ChromeBrowser, command_wait
from extension_hub import Hub
from guards import StepBlocked
from hosts import chrome_host_list, host_in_list
from payrun import Control, _act

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or "/usr/bin/node"


class _Quiet:
    def __init__(self):
        self.commands = []

    def online(self, _device):
        return True

    def push(self, device, op, payload, run_id="", ttl=120):
        self.commands.append({"op": op, "payload": payload, "ttl": ttl, "run_id": run_id})
        return "cmd-fl"

    def wait_result(self, _command_id, _timeout):
        return {"ok": True}


def test_user_id_is_a_username_role_and_an_empty_type_stops():
    control = Control()
    control.session_id = "sid"
    control.outline = {
        "fields": [{"ref": "id:user", "type": "text", "name": "user_id", "label": "User", "value": ""}],
    }
    seen = []

    class Recorder:
        def set_decision(self, _decision):
            return None

        def act(self, _sid, action, ref, text):
            seen.append((action, ref, text))

    _act(Recorder(), control, {"browser_mode": "chrome", "intent": "pay"}, "type", "id:user", "")
    assert seen == [("type_secret", "id:user", "username")]
    control.outline = {
        "fields": [{"ref": "id:note", "type": "text", "name": "note", "label": "Note", "value": ""}],
    }
    with pytest.raises(StepBlocked):
        _act(Recorder(), control, {"browser_mode": "chrome", "intent": "pay"}, "type", "id:note", "")


def test_the_addon_receives_the_server_host_list_and_the_person_wait():
    hub = _Quiet()
    browser = ChromeBrowser(hub, "ab" * 8, {"mode": "self"}, "run-fl")
    browser.open("www.example.com", ["login.vendor.com"])
    opened = hub.commands[0]
    hosts = opened["payload"]["hosts"]
    assert "www.example.com" in hosts
    assert "example.com" in hosts
    assert "login.vendor.com" in hosts
    assert host_in_list("login.example.com", hosts)
    assert not host_in_list("other.test", hosts)
    assert opened["payload"]["wait_s"] == command_wait("open")
    browser.goto("sid", "https://login.example.com/in")
    gone = hub.commands[1]
    assert gone["payload"]["wait_s"] == PERSON_WAIT_S
    assert gone["payload"]["wait_s"] >= 70
    assert gone["ttl"] >= 70
    assert command_wait("wait_code") == PERSON_WAIT_S
    assert chrome_host_list("www.example.com", []) == hosts or "example.com" in chrome_host_list("www.example.com", [])


def test_addon_membership_allows_the_login_host_and_refuses_a_third(tmp_path):
    folder = tmp_path / "guard"
    folder.mkdir()
    (folder / "guard.js").write_text((ROOT / "extension" / "guard.js").read_text(encoding="utf-8"), encoding="utf-8")
    script = r"""
import { hostLocked, secretFits } from "./guard.js";
const ctx = { host: "www.example.com", hosts: ["www.example.com", "example.com", "login.vendor.com"] };
if (hostLocked(ctx, "https://login.example.com/in") !== "") process.exit(2);
if (hostLocked(ctx, "https://other.test/in") !== "vendor_host") process.exit(3);
if (hostLocked({ host: "hearth.example" }, "https://hearth.example/pay") !== "") process.exit(4);
if (hostLocked({ host: "hearth.example" }, "https://other.example/pay") !== "vendor_host") process.exit(5);
if (!secretFits({ type: "text", name: "user_id" }, "username")) process.exit(6);
if (secretFits({ type: "text" }, "password")) process.exit(7);
if (!secretFits({ type: "password" }, "password")) process.exit(8);
console.log("ok");
"""
    ran = subprocess.run([NODE, "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def test_allow_after_70_seconds_uses_the_server_wait_and_a_stopped_worker_says_open_betty():
    background = (ROOT / "extension" / "background.js").read_text(encoding="utf-8")
    assert "170000" not in background
    assert "waitMsOf(payload)" in background
    assert "Waiting for you to allow this site." in background
    assert "Waiting for you to type the code." in background
    block = background.split('if (command.op === "type_secret")', 1)[1].split('if (command.op === "wait_code")', 1)[0]
    assert 'askPage("login-step"' in block
    assert "Open Betty again to send the login" in block
    assert "login.password" not in block
    assert "login.username" not in block
    ask = (ROOT / "extension" / "ask.html").read_text(encoding="utf-8")
    assert "Waiting for you to allow this site." in ask


def test_panel_shows_a_wrong_pin_and_polls_a_long_ask(tmp_path):
    side = (ROOT / "extension" / "sidepanel.js").read_text(encoding="utf-8")
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    pay = side.split('textContent = "Pay"', 1)[1].split("item.append(pay)", 1)[0]
    assert "panel-pay" in pay
    assert "panelPin" not in pay
    assert "pin:" not in pay
    assert "ASK_WAIT_MS = 100000" in side
    assert "panel-ask-poll" in side
    assert "panel-pay" in side
    ask = app.split('type === "panel-ask"', 1)[1].split('type === "panel-ask-poll"', 1)[0]
    assert ask.index("started: true") < ask.index("sendAsk")
    assert "Waiting for your answers." in view
    assert 'run.status === "needs_you"' in view
    folder = tmp_path / "panel"
    folder.mkdir()
    start = side.index("function panelText")
    end = side.index("function sleep")
    script = side[start:end] + """
const shown = panelText({ ok: false, body: { message: "Wrong payment PIN." } }, "Approved in the open tab.");
if (shown !== "Wrong payment PIN.") process.exit(2);
const later = panelText({ ok: true, body: { pending: false, text: "The yard is closed." } }, "");
if (later !== "The yard is closed.") process.exit(3);
console.log("ok");
"""
    ran = subprocess.run([NODE, "--input-type=module", "--eval", script], cwd=folder, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


class _Desk:
    def __init__(self, _url, _token):
        self.events = []

    def wake(self):
        self.events.append("wake")

    def open(self, host):
        self.events.append("open")
        return "sid-fl"

    def goto(self, sid, url):
        self.events.append("goto")

    def outline(self, sid):
        return {
            "title": "Supplier hours",
            "fields": [{"ref": "shift", "label": "Shift hours", "name": "shift", "type": "text"}],
            "buttons": [{"ref": "save-hours", "text": "Save"}],
        }

    def act(self, sid, step, ref, text):
        self.events.append(step)

    def close(self, sid):
        self.events.append("close")

    def screenshot(self, sid):
        return b""


def _spec():
    return {
        "business_id": "biz-fl-hours",
        "wallet": "0x" + "cd" * 20,
        "url": "https://hours-desk.example/supplier-hours",
        "sample_host": "hours-desk.example",
        "mode": "self",
        "browser_url": "http://127.0.0.1:9",
        "browser_token": "browser-test-token",
        "purpose": "supplier hours",
        "username": "",
        "password": "",
    }


def test_an_open_form_resumes_then_expires_and_a_new_one_starts(monkeypatch):
    monkeypatch.setattr(forms, "BrowserClient", _Desk)
    forms._RUNS.clear()
    try:
        opened = forms.start(_spec())
        assert opened["status"] == "needs_you"
        assert opened["needs"]
        assert opened["wait_s"] == forms.FORM_WAIT_S
        assert forms.FORM_WAIT_S >= 1800
        again = forms.open_for("biz-fl-hours")
        assert again["open"]["id"] == opened["id"]
        assert again["open"]["status"] == "needs_you"
        asked = forms._RUNS[opened["id"]]["asked_at"]
        forms.sweep(asked + 70)
        assert forms._RUNS[opened["id"]]["status"] == "needs_you"
        forms.sweep(asked + PERSON_WAIT_S + 1)
        assert forms._RUNS[opened["id"]]["status"] == "needs_you"
        forms.sweep(asked + forms.FORM_WAIT_S + 1)
        done = forms._RUNS[opened["id"]]
        assert done["status"] == "expired"
        assert done["bag"]["username"] == ""
        assert done["bag"]["password"] == ""
        assert forms.open_for("biz-fl-hours") == {"open": None}
        nxt = forms.start(_spec())
        assert nxt["status"] == "needs_you"
        assert nxt["id"] != opened["id"]
    finally:
        forms._RUNS.clear()


def test_one_waiting_form_fills_a_cap_of_one(monkeypatch):
    monkeypatch.setattr(forms, "BrowserClient", _Desk)
    monkeypatch.setattr(forms, "FORM_WAIT_CAP", 1)
    forms._RUNS.clear()
    try:
        opened = forms.start(_spec())
        assert opened["status"] == "needs_you"
        other = _spec()
        other["business_id"] = "biz-fl-other"
        with pytest.raises(forms.FormError) as caught:
            forms.start(other)
        assert caught.value.status == 429
        assert str(caught.value) == forms._WAIT_FULL
        assert forms._RUNS[opened["id"]]["status"] == "needs_you"
    finally:
        forms._RUNS.clear()


def test_five_hundred_runs_do_not_grow_threads_or_the_dead_store():
    hub = Hub()
    before = threading.active_count()
    for index in range(500):
        hub.drop_run(f"run-fl-{index}")
        payrun._forget_later(f"run-fl-{index}")
    assert threading.active_count() == before
    assert len(hub._dead) == 500
    hub.sweep_dead(time.time() + 10000)
    assert hub._dead == {}
    payrun.sweep_forgotten(time.monotonic() + 10000)
    assert payrun._FORGET_AT == {}


def test_the_tick_sweeps_forms_and_dead_chrome_runs():
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    worker = server.split("def _worker_once", 1)[1][:2500]
    assert "forms.sweep" in worker
    assert "payrun.sweep_forgotten" in worker
    assert "sweep_dead" in worker
    routes = [line.strip() for line in (ROOT / "server.py").read_text(encoding="utf-8").splitlines()]
    open_at = next(i for i, line in enumerate(routes) if '"/api/forms/open"' in line)
    id_at = next(i for i, line in enumerate(routes) if '"/api/forms/{form_id}"' in line)
    assert open_at < id_at
