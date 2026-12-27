"""A local stand-in for the model. The test steers it. Nothing is sent off this machine."""

from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import practice_ai


class StandIn:
    """One HTTP model. Modes: ok, slow, fail_once, fail_always."""

    def __init__(self):
        self.mode = "ok"
        self.delay = 60.0
        self.calls = []
        self._fails = 0
        self._busy = 0
        self._gate = 0
        self._seq = 0
        self._lock = threading.Lock()
        self._httpd = None
        self.url = ""

    def set_mode(self, mode: str) -> None:
        with self._lock:
            self.mode = mode
            self._fails = 0
            self._gate = 0

    def mark(self) -> int:
        with self._lock:
            return len(self.calls)

    def idle(self) -> bool:
        with self._lock:
            return self._busy == 0

    def start(self) -> str:
        stand = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                if self.path.rstrip("/").endswith("/models"):
                    body = json.dumps({
                        "data": [
                            {"id": "gemma4:26b"},
                            {"id": "mistral-small:24b"},
                            {"id": "qwen3.6:27b"},
                        ],
                    }).encode()
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.send_response(404)
                self.end_headers()

            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                stand.answer(self, raw)

            def log_message(self, fmt, *args):
                return

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = self._httpd.server_address[1]
        self.url = f"http://127.0.0.1:{port}/v1"
        threading.Thread(target=self._httpd.serve_forever, name="ab-model", daemon=True).start()
        return self.url

    def stop(self) -> None:
        if self._httpd is not None:
            self._httpd.shutdown()
            self._httpd = None

    def answer(self, handler, raw: bytes) -> None:
        with self._lock:
            self._busy += 1
            self.calls.append(self.mode)
            mode = self.mode
            fail = mode == "fail_always" or (mode == "fail_once" and self._fails == 0)
            slow = mode == "slow"
            together = mode == "together"
            if mode == "fail_once" and self._fails == 0:
                self._fails += 1
            if together:
                self._gate += 1
            self._seq += 1
            job_id = f"job-stand-in-{self._seq}"
        try:
            if together:
                # Hold the first answers until three companies have asked, or eight seconds.
                end = time.time() + 8
                while time.time() < end:
                    with self._lock:
                        if self._gate >= 3:
                            break
                    time.sleep(0.05)
            if slow:
                time.sleep(self.delay)
            if fail:
                body = b'{"error":"down"}'
                code = 500
            else:
                try:
                    payload = json.loads(raw.decode("utf-8") or "{}")
                except json.JSONDecodeError:
                    payload = {}
                body = json.dumps(
                    _completion(payload if isinstance(payload, dict) else {}, job_id)
                ).encode()
                code = 200
            handler.send_response(code)
            handler.send_header("Content-Type", "application/json")
            handler.send_header("Content-Length", str(len(body)))
            handler.end_headers()
            handler.wfile.write(body)
        finally:
            with self._lock:
                self._busy -= 1


def _completion(payload: dict, job_id: str) -> dict:
    messages = payload.get("messages") if isinstance(payload.get("messages"), list) else []
    system = ""
    user = ""
    for message in messages:
        if not isinstance(message, dict):
            continue
        content = message.get("content")
        if isinstance(content, list):
            parts = []
            for part in content:
                if isinstance(part, dict):
                    parts.append(str(part.get("text") or ""))
                else:
                    parts.append(str(part))
            content = " ".join(parts)
        text = str(content or "")
        if message.get("role") == "system" and not system:
            system = text
        if message.get("role") == "user":
            user = text
    parsed = _parsed(system, user)
    return {
        "id": job_id,
        "choices": [{"message": {"role": "assistant", "content": json.dumps(parsed)}}],
    }


def _paper_bill(user: str) -> dict | None:
    """Copy the fields the paper itself prints. A paper with no invoice line is not guessed."""
    import re

    invoice_m = re.search(r"Invoice\s+([A-Za-z0-9][A-Za-z0-9-]*)", user or "")
    date_m = re.search(r"Date\s+(\d{4}-\d{2}-\d{2})", user or "")
    due_m = re.search(r"Due\s+(\d{4}-\d{2}-\d{2})", user or "")
    amount_m = re.search(r"Amount\s+\$?\s*(\d+\.\d{2})", user or "")
    if not (invoice_m and date_m and due_m and amount_m):
        return None
    before = (user or "").split("Invoice", 1)[0].replace(".", " ")
    vendor = " ".join(before.split())[:80]
    return {
        "vendor": vendor,
        "invoice": invoice_m.group(1),
        "date": date_m.group(1),
        "due": due_m.group(1),
        "amount": amount_m.group(1),
        "date_line": date_m.group(0),
        "due_line": due_m.group(0),
    }


def _parsed(system: str, user: str) -> dict:
    if "You read one paper" in system:
        read = _paper_bill(user)
        if read is not None:
            return read
        return {
            "vendor": "Northpier Dairy Co-op",
            "invoice": "ND-1042",
            "date": "2026-12-01",
            "due": "2026-12-30",
            "amount": "12.00",
            "date_line": "",
            "due_line": "",
        }
    if "leftover bank" in system:
        return {"sentence": "One row may match a bill.", "bill": "", "row": ""}
    payload = {}
    if user.strip().startswith("{"):
        try:
            loaded = json.loads(user)
        except json.JSONDecodeError:
            loaded = {}
        if isinstance(loaded, dict):
            payload = loaded
    outline = payload.get("outline") if isinstance(payload.get("outline"), dict) else None
    if outline is not None:
        kind = "form" if "purpose" in payload else "pay"
        result = practice_ai.PracticeAI().chat(kind, [{"role": "user", "content": user}])
        parsed = result.get("parsed")
        if isinstance(parsed, dict):
            return parsed
    if "You are Betty" in system or '"kind"' in system:
        return {
            "kind": "question",
            "answer": "The open bills are on the Bills page.",
            "action": "",
            "record": "",
        }
    return {"text": "Practice draft. Nothing is published."}
