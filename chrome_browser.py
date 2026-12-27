"""Browser client that drives a paired Chrome. The login never rides on a command."""

from __future__ import annotations

import base64

from browser_client import BrowserError
from hosts import chrome_host_list

# One wait per command. A person (site permission, a code) gets the same
# length on the server and in the add-on, because the command carries it.
PERSON_WAIT_S = 120.0
COMMAND_WAIT = {
    "open": 45.0,
    "goto": PERSON_WAIT_S,
    "outline": 45.0,
    "act": 45.0,
    "type_secret": 45.0,
    "wait_code": PERSON_WAIT_S,
    "shot": 5.0,
    "close": 8.0,
    "wipe": 8.0,
}


def command_wait(op: str) -> float:
    return float(COMMAND_WAIT.get(str(op or ""), 45.0))

_SECRET_AUTO = {"current-password", "new-password", "one-time-code"}


def _name_list(value, limit: int = 40) -> list:
    if not isinstance(value, list):
        return []
    names = []
    for item in value:
        text = str(item or "").strip()
        if text and text not in names:
            names.append(text[:80])
        if len(names) >= limit:
            break
    return names


def pay_facts(spec: dict) -> dict:
    """The same pay facts the server gate reads, carried to the paired browser."""
    spec = spec or {}
    return {
        "payment_method": " ".join(str(spec.get("payment_method") or "").split())[:120],
        "site_checks": _name_list(spec.get("site_checks")),
        "betty_checks": _name_list(spec.get("betty_checks")),
    }


def _scrub(outline: dict) -> dict:
    secrets = set()
    fields = outline.get("fields") or []
    for field in fields:
        if not isinstance(field, dict):
            continue
        kind = str(field.get("type") or "").lower()
        auto = str(field.get("autocomplete") or "").lower()
        value = str(field.get("value") or "")
        if value and value != "••••" and (kind == "password" or auto in _SECRET_AUTO):
            secrets.add(value)
    for field in fields:
        if not isinstance(field, dict):
            continue
        kind = str(field.get("type") or "").lower()
        auto = str(field.get("autocomplete") or "").lower()
        value = str(field.get("value") or "")
        if value and (value in secrets or kind == "password" or auto in _SECRET_AUTO):
            field["value"] = "••••"
    return outline


class ChromeBrowser:
    """Same method names as BrowserClient. Commands carry a role, never a secret."""

    def __init__(self, hub, device_id: str, spec: dict, run_id: str):
        self.hub = hub
        self.device_id = device_id or ""
        self.spec = spec or {}
        self.run_id = run_id or ""
        self._decision = None
        self.sent = False

    def set_decision(self, decision: dict) -> None:
        """The click decision from the one gate. Never a constant."""
        self._decision = dict(decision or {})

    def wake(self, pause=None, limit: float = 120.0, opener=None) -> None:
        if self.hub and self.hub.online(self.device_id):
            return
        raise BrowserError("Waiting for your Chrome.")

    def open(self, allow_host: str, sign_in_hosts=None) -> str:
        extra = sign_in_hosts if sign_in_hosts is not None else self.spec.get("sign_in_hosts")
        self._round("open", {
            "host": allow_host,
            "hosts": chrome_host_list(allow_host, extra),
            "demo": self.spec.get("mode") == "demo",
            "sample_host": self.spec.get("sample_host") or "",
            "run_id": self.run_id,
            "payee": self.spec.get("payee") or "",
            "amount_cents": int(self.spec.get("amount_cents") or 0),
            "invoice_number": str(self.spec.get("invoice_number") or "")[:40],
            "intent": self.spec.get("intent") or "pay",
            "bank": self.spec.get("login_kind") == "bank",
            "pay_allowed": bool(self.spec.get("login_payable")) if "login_payable" in self.spec else bool(self.spec.get("bank_pay_allowed")),
            **pay_facts(self.spec),
        })
        return self.run_id or "chrome"

    def goto(self, sid: str, url: str) -> None:
        self._round("goto", {"url": url})

    def outline(self, sid: str) -> dict:
        result = self._round("outline", {})
        data = result.get("outline") if isinstance(result.get("outline"), dict) else {}
        return _scrub(data)

    def act(self, sid: str, action: str, ref: str, text: str) -> None:
        if action == "type_secret":
            role = text if text in {"username", "password"} else ""
            self._round("type_secret", {"ref": ref, "role": role})
            return
        if action == "wait_code":
            self._round("wait_code", {"ref": ref})
            return
        self._round("act", {"action": action, "ref": ref, "text": "" if action == "type_secret" else text})

    def screenshot(self, sid: str) -> bytes:
        result = self._round("shot", {}, timeout=5)
        try:
            raw = base64.b64decode(str(result.get("png") or ""))
        except Exception as exc:
            raise BrowserError("Betty's browser did not return a screenshot.") from exc
        if not raw.startswith(b"\x89PNG"):
            raise BrowserError("Betty's browser did not return a screenshot.")
        return raw

    def close(self, sid: str) -> None:
        for op in ("close", "wipe"):
            try:
                self._round(op, {}, timeout=8)
            except BrowserError:
                break
        if self.hub and self.run_id and hasattr(self.hub, "drop_run"):
            self.hub.drop_run(self.run_id)

    def open_count(self) -> int:
        return 1 if self.hub and self.hub.online(self.device_id) else 0

    def _round(self, op: str, payload: dict, timeout: float | None = None):
        if not self.hub or not self.device_id:
            raise BrowserError("Waiting for your Chrome.")
        if timeout is None:
            timeout = command_wait(op)
        self.sent = False
        body = dict(payload or {})
        body["wait_s"] = float(timeout)
        decided = self._decision
        self._decision = None
        if "decision" not in body:
            if op == "act":
                kind = str((decided or {}).get("kind") or "")
                if kind not in {"allowed", "pass"}:
                    from guards import StepBlocked
                    raise StepBlocked("decision")
                body["decision"] = decided
            else:
                body["decision"] = {"kind": "pass"}
        command_id = self.hub.push(
            self.device_id, op, body, run_id=self.run_id, ttl=max(float(timeout), 1.0),
        )
        self.sent = True
        result = self.hub.wait_result(command_id, timeout)
        if not isinstance(result, dict):
            raise BrowserError("Waiting for your Chrome.")
        if result.get("ok") is False:
            rule = str(result.get("rule") or "")
            if rule in {"run", "expired"}:
                raise BrowserError("Stopped.")
            if rule:
                from guards import StepBlocked
                raise StepBlocked(rule)
            message = str(result.get("error") or "The Chrome tab closed.")
            raise BrowserError(message[:160])
        return result
