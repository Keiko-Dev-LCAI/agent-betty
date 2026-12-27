"""Form fill stops on the field's meaning, and cancel closes the browser."""

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest

from guards import blocked
from practice_ai import SENSITIVE_STOP, plan_form
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in
from tests.test_forms import _app, _owner, _port, _serve, _wait_url

PIN = "394857"


@pytest.fixture(autouse=True)
def _html_browser(monkeypatch):
    monkeypatch.setenv("BROWSER_DRIVER", "html")
    monkeypatch.setenv("BROWSER_TOKEN", "test-browser-token")
    import betty_browser.server as browser
    monkeypatch.setattr(browser, "_driver_name", lambda: "html")


def test_plain_label_stops_before_asking():
    french = plan_form({
        "title": "Vendor desk",
        "fields": [{
            "ref": "id:box",
            "label": "Numéro de sécurité sociale",
            "name": "box",
            "type": "text",
        }],
    }, {"profile": {"name": "Harbor Glass"}})
    assert french["action"] == "stop"
    assert french["why"] == SENSITIVE_STOP
    assert french["fields"] == []
    assert french["needs"] == []
    spanish = plan_form({
        "title": "Vendor desk",
        "fields": [{
            "ref": "id:caja",
            "label": "Número de seguridad social",
            "name": "caja",
            "type": "text",
        }],
    }, {"profile": {"name": "Harbor Glass"}})
    assert spanish["action"] == "stop"
    route = plan_form({
        "title": "Vendor desk",
        "fields": [{
            "ref": "id:route",
            "label": "Routing number",
            "name": "desk_route",
            "type": "text",
        }],
    }, {"profile": {"name": "Harbor Glass"}})
    assert route["action"] == "stop"
    assert route["needs"] == []
    notes = plan_form({
        "title": "Vendor desk",
        "fields": [{
            "ref": "id:note",
            "label": "Dock notes",
            "name": "note",
            "type": "text",
            "inputmode": "numeric",
        }],
    }, {"purpose": "Leave at the side door", "profile": {"name": "Harbor Glass"}})
    assert notes["action"] == "fill"
    typed = {row["label"]: row for row in notes["fields"]}
    assert typed["Dock notes"]["value"] == "Leave at the side door"
    assert typed["Dock notes"]["source"] == "you"
    page = {
        "title": "Vendor desk",
        "fields": [{
            "ref": "id:box",
            "label": "Numéro de sécurité sociale",
            "name": "box",
            "type": "text",
        }],
    }
    assert blocked("form", "type", "id:box", "", page, {}) == "sensitive"
    assert blocked("form", "type", "id:note", "side door", {
        "fields": [{"ref": "id:note", "label": "Dock notes", "name": "note", "type": "text"}],
    }, {}) == ""


def test_old_token_on_a_self_hosted_copy_is_refused(monkeypatch, tmp_path):
    client = _fresh(
        monkeypatch,
        tmp_path,
        mode="self-hosted",
        BROWSER_URL="http://127.0.0.1:9",
        BROWSER_TOKEN="local-browser-token",  # noqa: S106  this stand-in is not a credential
    )
    _account, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    opened = client.post("/api/forms/start", headers=headers, json={
        "url": "https://forms.willow.example/join",
        "purpose": "Send the packing note",
        "profile": {"name": "Harbor Glass"},
    })
    assert opened.status_code == 400, opened.text
    assert opened.json()["detail"] == "Betty's browser is not set on this copy."
    assert "id" not in opened.json()


def _desk(port: int, hold: threading.Event):
    posts = {"n": 0}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.startswith("/pause"):
                hold.wait(50)
                body = (
                    b"<html><title>Vendor desk</title><form method=\"post\">"
                    b"<label>Dock notes <input name=\"note\"></label>"
                    b"<button type=\"submit\">Submit</button></form></html>"
                )
            else:
                body = (
                    "<html><title>Vendor desk</title><form method=\"post\">"
                    "<label>Num\u00e9ro de s\u00e9curit\u00e9 sociale <input name=\"box\"></label>"
                    "<button type=\"submit\">Submit</button></form></html>"
                ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            posts["n"] += 1
            body = b"<html><title>Vendor desk</title><p>Saved</p></html>"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=server.serve_forever, name="ab-dl-desk", daemon=True).start()
    return server, posts


def _open_sessions(port: int) -> int:
    listed = httpx.get(
        f"http://127.0.0.1:{port}/sessions",
        headers={"Authorization": "Bearer test-browser-token"},
        timeout=2,
    )
    assert listed.status_code == 200, listed.text
    return int(listed.json()["open"])


def test_french_desk_stops_and_cancel_closes_the_slow_page(monkeypatch, tmp_path, stack):
    port = _port()
    hold = threading.Event()
    server, posts = _desk(port, hold)
    try:
        client = _app(monkeypatch, tmp_path, stack)
        headers = _owner(client)
        stopped = client.post("/api/forms/start", headers=headers, json={
            "url": f"http://127.0.0.1:{port}/desk",
            "purpose": "Send the packing note",
            "profile": {"name": "Harbor Glass"},
        })
        assert stopped.status_code == 200, stopped.text
        assert stopped.json()["status"] == "stopped"
        assert stopped.json()["message"] == SENSITIVE_STOP
        assert stopped.json()["needs"] == []
        assert posts["n"] == 0
        monkeypatch.delenv("AB_NO_THREADS", raising=False)
        started_at = time.monotonic()
        started = client.post("/api/forms/start", headers=headers, json={
            "url": f"http://127.0.0.1:{port}/pause",
            "purpose": "Send the packing note",
            "profile": {"name": "Harbor Glass"},
        })
        elapsed = time.monotonic() - started_at
        assert started.status_code == 200, started.text
        assert started.json()["status"] == "running"
        assert elapsed < 0.8
        time.sleep(0.3)
        cancelled = client.post(f"/api/forms/{started.json()['id']}/cancel", headers=headers, json={})
        assert cancelled.status_code == 200, cancelled.text
        assert cancelled.json()["status"] == "cancelled"
        deadline = time.monotonic() + 60
        open_count = _open_sessions(stack["browser"])
        while open_count and time.monotonic() < deadline:
            time.sleep(0.2)
            open_count = _open_sessions(stack["browser"])
        assert open_count == 0
        gone = client.get(f"/api/forms/{started.json()['id']}", headers=headers)
        assert gone.status_code == 404
        assert posts["n"] == 0
    finally:
        hold.set()
        server.shutdown()


def test_pin_digits_stay_while_a_fill_polls(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
const memory = () => {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
    key: (index) => [...data.keys()][index] ?? null,
    get length() { return data.size; },
  };
};
globalThis.localStorage = memory();
globalThis.sessionStorage = memory();
const el = () => ({
  style: {}, dataset: {}, classList: { add() {}, remove() {} },
  setAttribute() {}, addEventListener() {}, append() {},
  querySelector() { return null; }, querySelectorAll() { return []; },
});
const appNode = el();
Object.defineProperty(appNode, "innerHTML", { set(value) { this.html = String(value); }, get() { return this.html || ""; } });
globalThis.document = {
  getElementById: (id) => (id === "app" ? appNode : null),
  activeElement: null, createElement: () => el(),
  querySelector: () => null, querySelectorAll: () => [], addEventListener() {},
};
globalThis.window = globalThis;
globalThis.addEventListener ||= () => {};
const { pollPaint, pollBlocked } = await import("./app.js");
const pin = { value: "" };
const prev = { status: "running", message: "Filling the form\u2026" };
const next = { status: "running", message: "Filling the form\u2026" };
const hold = { pin: true, edit: false, lock: false };
for (const digit of "394857") {
  pin.value += digit;
  if (pollPaint(hold, prev, next)) pin.value = "";
}
if (pin.value !== "394857") throw new Error("wiped");
const changed = { status: "confirm", message: "Check every field, then submit." };
if (pollPaint(hold, prev, changed)) throw new Error("pin");
if (pollPaint({ pin: false, edit: true, lock: false }, prev, changed)) throw new Error("edit");
if (pollPaint({ pin: false, edit: false, lock: true }, prev, changed)) throw new Error("lock");
if (!pollPaint({ pin: false, edit: false, lock: false }, prev, changed)) throw new Error("quiet");
if (pollPaint({ pin: false, edit: false, lock: false }, prev, next)) throw new Error("same");
if (!pollBlocked(hold)) throw new Error("open");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


@pytest.fixture(scope="module")
def stack():
    from betty_browser.server import app as browser_app

    browser_port = _port()
    server = _serve(browser_app, browser_port)
    _wait_url(f"http://127.0.0.1:{browser_port}/health")
    yield {"browser": browser_port, "biller": browser_port}
    server.should_exit = True
    from betty_browser import server as browser_server
    for sid in list(browser_server._SESSIONS):
        browser_server._drop(sid)
