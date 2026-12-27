"""Screens, the agent card, and the example settings say what the code does."""

import importlib.util
import os
import subprocess
from pathlib import Path

from agents_a2a import build_card
from agents_parse import _png_text, parse_invoice, render_invoice_png
from browser_token import ensure_browser_token
from payrun import browser_token_ok
from settingslist import BROWSER_TOKEN_MIN, SETTINGS

ROOT = Path(__file__).resolve().parents[1]
PLAIN_OFFICE = "Betty reads the spreadsheets in one folder on this computer. The file stays on this computer. Ask sends the matching rows to the AI service."
PLAIN_ASK = "Your question and the matching bills, contacts and sheet rows are sent to the AI service."
PLAIN_INVOICES = "Invoices from other AI agents and pay-run details are kept on the server so Betty can work."
PICTURE = "Rechnung 77, 64,00 €"


def test_privacy_sentences_match_the_screens_and_the_notice():
    privacy = (ROOT / "static/js/privacy.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    reconcile = (ROOT / "static/js/reconcile.js").read_text(encoding="utf-8")
    notice = (ROOT / "NOTICE.md").read_text(encoding="utf-8")
    page = (ROOT / "static/notice.html").read_text(encoding="utf-8")
    assert PLAIN_OFFICE in privacy
    assert PLAIN_ASK in privacy
    assert PLAIN_INVOICES in privacy
    assert "PLAIN.office" in view
    assert "The rows stay in this browser" not in view
    assert PLAIN_INVOICES in view
    assert PLAIN_ASK in notice and PLAIN_ASK in page
    assert "The file is read in this browser" in reconcile
    assert "fetch(" not in reconcile
    assert "Switch user" not in view
    assert 'data-action="log-off">Log off' in view


def test_agent_card_lists_pictures_only_when_a_vision_model_is_set():
    quiet = list(build_card("https://agentbetty.example", "demo", "").default_input_modes)
    seeing = list(build_card("https://agentbetty.example", "demo", "glyph-reader").default_input_modes)
    assert "image/png" not in quiet and "image/jpeg" not in quiet
    assert "text/plain" in quiet and "application/pdf" in quiet
    assert "image/png" in seeing and "image/jpeg" in seeing


def test_a_picture_invoice_is_read_when_vision_is_set(monkeypatch, tmp_path):
    drawn = _png_text(render_invoice_png(PICTURE))
    parsed = parse_invoice(drawn)
    assert parsed["invoice_number"] == "77", drawn
    assert parsed["amount_cents"] == 0, parsed
    assert "64,00" in parsed["money_text"]
    monkeypatch.setenv("LIGHTCHAIN_VISION_MODEL", "glyph-reader")
    spec = importlib.util.spec_from_file_location("fo_a2a", Path(__file__).with_name("test_agents_a2a.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    client, headers = module._owner(monkeypatch, tmp_path)
    key, _partner_id = module._partner(client, headers)
    reply = module._reply(module._send(client, key, "", raw=render_invoice_png(PICTURE), media="image/png"))
    assert "filed invoice 77" in reply.lower(), reply
    assert "betty pays in dollars and needs the amount from the person." in reply.lower(), reply
    assert "empty" not in reply.lower(), reply
    assert "pdf or text" not in reply.lower(), reply
    inbox = client.get("/api/agents/inbox", headers=headers).json()["bills"]
    row = next(item for item in inbox if item.get("invoice_number") == "77")
    assert row["amount_cents"] == 0


def test_example_settings_match_the_readme_and_the_server():
    example = (ROOT / ".env.example").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    for name, shown, number in SETTINGS:
        assert f"{name}={shown}" in example
        assert f"`{name}`" in readme
        if number is not None:
            assert f'_env_int("{name}", {number})' in server
            assert f"Default {number}." in readme
    assert "DEMO_PAY_RUNS_PER_WALLET_PER_DAY=10" not in example
    assert "DEMO_DAILY_JOB_CAP=150" not in example
    assert BROWSER_TOKEN_MIN == 16
    assert "at least 16 characters" in readme


def test_browser_token_has_a_minimum_and_compose_writes_one_shared_token(tmp_path):
    assert not browser_token_ok("")
    assert not browser_token_ok("short-token")
    assert not browser_token_ok("local-browser-token")
    assert browser_token_ok("a" * BROWSER_TOKEN_MIN)
    path = tmp_path / "browser.token"
    first = ensure_browser_token({"BROWSER_TOKEN": ""}, str(path))
    second = ensure_browser_token({"BROWSER_TOKEN": ""}, str(path))
    assert first == second
    assert browser_token_ok(first)
    assert oct(path.stat().st_mode & 0o777) == "0o600"
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert compose.count("betty-data:/data") == 1
    assert "betty-token:/token:ro" in compose
    assert "/token/browser.token" in compose
    assert "/data/browser.token" not in compose
    assert "token_urlsafe(32)" in compose


def test_a_policy_file_of_3_4_mb_is_inside_the_one_limit():
    policies = (ROOT / "static/js/policies.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert "export const POLICY_FILE_MAX = 5 * 1024 * 1024" in policies
    assert "readFile(file, POLICY_FILE_MAX)" in app
    assert "POLICY_FILE_MAX / (1024 * 1024)" in view
    limit = 5 * 1024 * 1024
    assert int(3.4 * 1024 * 1024) < limit
    assert "FILE_CIPHER_MAX = 12_000_000" in server
    assert 12_000_000 >= int(limit * 4 / 3) + 64


def test_extension_options_allow_http_only_on_this_computer():
    html = (ROOT / "extension/options.html").read_text(encoding="utf-8")
    assert "content-script" not in html
    assert "externally_connectable" in html
    script = ROOT / "extension/options.js"
    node = os.environ.get("NODE", "node")
    code = f"""
import {{ originAllowed }} from {script.as_uri()!r};
const rows = [
  ["http://10.0.0.8:8080", false],
  ["http://localhost:8080", true],
  ["http://127.0.0.1:8080", true],
  ["https://betty.example", true],
  ["http://betty.example", false],
];
for (const [origin, ok] of rows) {{
  if (originAllowed(origin) !== ok) {{
    console.error(origin);
    process.exit(1);
  }}
}}
"""
    env = os.environ.copy()
    env.pop("DISPLAY", None)
    env.pop("WAYLAND_DISPLAY", None)
    env.pop("XAUTHORITY", None)
    env.pop("DBUS_SESSION_BUS_ADDRESS", None)
    env.pop("XDG_RUNTIME_DIR", None)
    done = subprocess.run([node, "--input-type=module", "-e", code], check=False, capture_output=True, text=True, env=env)
    assert done.returncode == 0, done.stderr
