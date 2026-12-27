"""Chrome commands expire with the run, and a login is not chosen by a word."""

from extension_hub import Hub
from payrun import _chrome_secret_role


def test_a_cancelled_run_drops_a_command_that_arrives_later():
    hub = Hub()
    device = "c" * 16
    hub.push(
        device, "act",
        {"action": "click", "ref": "stamp-1", "decision": {"kind": "allowed"}},
        run_id="run-cedar-19", ttl=300,
    )
    hub.drop_run("run-cedar-19")
    assert hub.poll(device, timeout=0) is None
    late = hub.push(
        device, "act",
        {"action": "click", "ref": "stamp-1", "decision": {"kind": "allowed"}},
        run_id="run-cedar-19", ttl=-120,
    )
    result = hub.wait_result(late, timeout=1)
    assert result["ok"] is False
    assert result["rule"] == "run"


def test_an_expired_command_is_not_delivered():
    hub = Hub()
    device = "e" * 16
    hub.push(
        device, "goto",
        {"url": "https://harbor-ledger.example/pay", "decision": {"kind": "allowed"}},
        run_id="run-elm", ttl=-120,
    )
    assert hub.poll(device, timeout=0) is None
    live = hub.push(
        device, "outline",
        {"decision": {"kind": "allowed"}},
        run_id="run-elm-live", ttl=30,
    )
    found = hub.poll(device, timeout=0)
    assert found["id"] == live
    assert found["op"] == "outline"
    assert found["run_id"] == "run-elm-live"


def test_a_timed_out_wait_removes_the_command():
    hub = Hub()
    device = "f" * 16
    command = hub.push(device, "shot", {"decision": {"kind": "allowed"}}, run_id="run-fir", ttl=30)
    assert hub.wait_result(command, 0.05) is None
    assert hub.poll(device, timeout=0) is None


def test_username_role_uses_the_field_type_not_a_word():
    outline = {
        "fields": [
            {"ref": "due", "type": "text", "autocomplete": "", "label": "Amount due", "inputmode": "decimal"},
            {"ref": "mail", "type": "email", "autocomplete": "email", "label": "Clerk"},
            {"ref": "secret", "type": "password", "autocomplete": "current-password", "label": "Kennwort"},
        ],
    }
    assert _chrome_secret_role(outline, "due") == ""
    assert _chrome_secret_role(outline, "mail") == "username"
    assert _chrome_secret_role(outline, "secret") == "password"
