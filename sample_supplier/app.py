"""Sample Supplier (test agent). Sample data only. No Lightchain key.

The receive path follows the current A2A Python SDK RequestHandler, the same
role as the official helloworld sample: take a message, log it, reply.
"""

from __future__ import annotations

import asyncio
import hashlib
import html
import os
import secrets
import threading
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse

from a2a.server.request_handlers.request_handler import RequestHandler
from a2a.server.routes.agent_card_routes import create_agent_card_routes
from a2a.server.routes.jsonrpc_routes import create_jsonrpc_routes
from a2a.types import AgentCapabilities, AgentCard, Message, Part, Role, SendMessageRequest, Task, TaskState, TaskStatus
from a2a.utils.errors import PushNotificationNotSupportedError, TaskNotCancelableError, UnsupportedOperationError

from check import chain_says_paid, payment_view
from invoices import dairy_invoice, lcai_invoice, trucking_invoice

BETTY_URL = os.environ.get("BETTY_URL", "http://app:8080").rstrip("/")
PUBLIC_URL = os.environ.get("SUPPLIER_PUBLIC_URL", "http://localhost:8090").rstrip("/")
RPC_URL = os.environ.get("LIGHTCHAIN_RPC", "https://rpc.mainnet.lightchain.ai")
LOG: list[dict] = []
_BUDGET_LOCK = threading.Lock()
_BUDGET = {"day": "", "n": 0}


def _send_token() -> str:
    return os.environ.get("SUPPLIER_SEND_TOKEN", "").strip()


def _token_ok(presented: str) -> bool:
    expected = _send_token()
    got = (presented or "").strip()
    if not expected or not got or len(expected) != len(got):
        return False
    return secrets.compare_digest(expected, got)


def _send_cap() -> int:
    try:
        return max(1, int(os.environ.get("SUPPLIER_DAILY_SENDS") or "40"))
    except ValueError:
        return 40


def _take_supplier_send() -> bool:
    """This service's own daily send budget. It is not the business owner's allowance."""
    day = datetime.now(timezone.utc).date().isoformat()
    with _BUDGET_LOCK:
        if _BUDGET["day"] != day:
            _BUDGET["day"] = day
            _BUDGET["n"] = 0
        if _BUDGET["n"] >= _send_cap():
            return False
        _BUDGET["n"] += 1
        return True


def _key() -> str:
    return os.environ.get("BETTY_AGENT_KEY", "").strip()


def _address() -> str:
    return os.environ.get("SUPPLIER_LCAI_ADDRESS", "").strip()


def _log(direction: str, text: str) -> None:
    LOG.append({
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "direction": direction,
        "text": (text or "")[:4000],
    })
    del LOG[:-200]


def _card() -> AgentCard:
    card = AgentCard(
        name="Sample Supplier (test agent)",
        description="Sends sample invoices to Agent Betty and checks a Lightchain payment itself.",
        version="1.0.0",
    )
    iface = card.supported_interfaces.add()
    iface.url = PUBLIC_URL + "/a2a"
    iface.protocol_binding = "JSONRPC"
    iface.protocol_version = "1.0"
    card.capabilities.CopyFrom(AgentCapabilities(streaming=False, push_notifications=False, extended_agent_card=False))
    card.default_input_modes.append("text/plain")
    card.default_output_modes.append("text/plain")
    skill = card.skills.add()
    skill.id = "sample-invoice"
    skill.name = "Send a sample invoice"
    skill.description = "Sample data only."
    skill.tags.append("sample")
    return card


class SupplierHandler(RequestHandler):
    def __init__(self):
        self._validate_required_extensions = False

    async def on_message_send(self, params: SendMessageRequest, context) -> Task:
        texts = []
        for part in params.message.parts:
            if part.WhichOneof("content") == "text" and part.text:
                texts.append(part.text)
        text = "\n".join(texts)
        _log("in", text)
        reply = "Receipt received." if "bill id:" in text.lower() else "Message received."
        if "bill id:" in text.lower() and _address():
            reply = reply + " Chain check still required."
        task_id = uuid.uuid4().hex
        message = Message(message_id=uuid.uuid4().hex, role=Role.ROLE_AGENT, task_id=task_id, parts=[Part(text=reply)])
        task = Task(id=task_id, context_id="supplier", status=TaskStatus(state=TaskState.TASK_STATE_COMPLETED, timestamp=datetime.now(timezone.utc)))
        task.status.message.CopyFrom(message)
        return task

    async def on_get_task(self, params, context):
        raise UnsupportedOperationError("No stored tasks.")

    async def on_list_tasks(self, params, context):
        from a2a.types import ListTasksResponse
        return ListTasksResponse(next_page_token="", page_size=0, total_size=0)

    async def on_cancel_task(self, params, context):
        raise TaskNotCancelableError()

    async def on_message_send_stream(self, params, context):
        raise UnsupportedOperationError("No stream.")
        yield

    async def on_subscribe_to_task(self, params, context):
        raise UnsupportedOperationError("No stream.")
        yield

    async def on_create_task_push_notification_config(self, params, context):
        raise PushNotificationNotSupportedError()

    async def on_get_task_push_notification_config(self, params, context):
        raise PushNotificationNotSupportedError()

    async def on_list_task_push_notification_configs(self, params, context):
        raise PushNotificationNotSupportedError()

    async def on_delete_task_push_notification_config(self, params, context):
        raise PushNotificationNotSupportedError()

    async def on_get_extended_agent_card(self, params, context):
        raise UnsupportedOperationError("No extended card.")


def reply_text(body) -> str:
    """Pull Betty's text out of any JSON. A weird body is not an exception."""
    if not isinstance(body, dict):
        return ""
    result = body.get("result")
    task = result.get("task") if isinstance(result, dict) else None
    if not isinstance(task, dict):
        task = result if isinstance(result, dict) else {}
    status = task.get("status") if isinstance(task, dict) else None
    message = status.get("message") if isinstance(status, dict) else None
    parts = message.get("parts") if isinstance(message, dict) else None
    texts = []
    if isinstance(parts, list):
        for part in parts:
            if isinstance(part, dict) and part.get("text"):
                texts.append(str(part["text"]))
    if texts:
        return "\n".join(texts)
    error = body.get("error")
    if isinstance(error, dict):
        return str(error.get("message") or "Betty refused that message.")
    if error:
        return str(error)[:500]
    return ""


def _send(text: str, skill: str = "") -> str:
    key = _key()
    if not key:
        _log("out", "No partner key is set.")
        return "No partner key is set on this service."
    message = {
        "messageId": uuid.uuid4().hex,
        "role": "ROLE_USER",
        "parts": [{"text": text}],
        "metadata": {"skill": skill, "replyTo": PUBLIC_URL + "/a2a"},
    }
    _log("out", text)
    try:
        response = httpx.post(
            BETTY_URL + "/a2a",
            json={"jsonrpc": "2.0", "id": "1", "method": "SendMessage", "params": {"message": message}},
            headers={"X-Agent-Key": key, "A2A-Version": "1.0", "Content-Type": "application/json"},
            timeout=90,
        )
        body = response.json()
    except Exception:
        _log("in", "Betty did not answer.")
        return "Betty did not answer."
    if not isinstance(body, dict):
        _log("in", "Betty did not answer.")
        return "Betty did not answer."
    reply = reply_text(body) or "Betty answered with no text."
    _log("in", reply)
    return reply


def _rpc(method: str, params: list):
    response = httpx.post(RPC_URL, json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}, timeout=15)
    body = response.json()
    return body.get("result")


def _check_chain(tx_hash: str, invoice: str, bill_id: str, amount: str) -> str:
    address = _address()
    if not address or not tx_hash.startswith("0x") or len(tx_hash) != 66:
        return "Need the receive address and a transaction hash."
    whole, _, frac = str(amount or "0.5").partition(".")
    frac = (frac + "0" * 18)[:18]
    value = int(whole or "0") * 10**18 + int(frac or "0")
    data = "0x" + hashlib.sha256((invoice + bill_id).encode("utf-8")).hexdigest()
    try:
        tx = _rpc("eth_getTransactionByHash", [tx_hash]) or {}
        receipt = _rpc("eth_getTransactionReceipt", [tx_hash]) or {}
        head = _rpc("eth_blockNumber", [])
    except Exception:
        return "The chain could not be read."
    view = payment_view(tx, receipt, head)
    ok, line = chain_says_paid(view, address, value, data)
    text = line if ok else line
    _log("chain", text + " https://lightscan.app/tx/" + tx_hash)
    return text + " https://lightscan.app/tx/" + tx_hash


def _page(note: str = "", form_token: str = "") -> str:
    rows = []
    for row in reversed(LOG):
        # Receipts and chain lines stay in the log. The public page shows only what this supplier sent.
        if row.get("direction") != "out":
            continue
        text = html.escape(row["text"]).replace("\n", "<br>")
        rows.append(f"<p><b>{html.escape(row['at'])} · {html.escape(row['direction'])}</b><br>{text}</p>")
    key_state = "set" if _key() else "missing"
    address = html.escape(_address() or "not set")
    return f"""<!doctype html>
<meta charset="utf-8">
<title>Sample Supplier (test agent)</title>
<style>
  body {{ margin: 0; font: 16px/1.4 sans-serif; }}
  main {{ width: 100%; box-sizing: border-box; padding: 16px; }}
  .log {{ width: 100%; }}
  button {{ margin: 0 8px 8px 0; }}
</style>
<main>
  <h1>Sample Supplier (test agent)</h1>
  <p>Sample company data only. This agent can send an invoice, ask if it is paid, and check a Lightchain payment itself.</p>
  <p>Partner key: {key_state}. Receive address: {address}.</p>
  {"" if not form_token else f'''<form method="post" action="/send">
    <input type="hidden" name="token" value="{html.escape(form_token, quote=True)}">
    <button name="kind" value="dairy">Send sample invoice</button>
    <button name="kind" value="truck">Send trucking invoice</button>
    <button name="kind" value="paid">Ask if ND-1042 is paid</button>
    <button name="kind" value="receipt">Get the paid receipt</button>
    <button name="kind" value="lcai">Send LCAI invoice</button>
  </form>'''}
  <form method="post" action="/chain">
    <label>Transaction hash <input name="tx" size="68"></label>
    <label>Invoice <input name="invoice" value="LCAI-8A"></label>
    <label>Bill id <input name="bill"></label>
    <button>Check on chain</button>
  </form>
  <p>{html.escape(note)}</p>
  <section class="log">{''.join(rows) or '<p>No messages yet.</p>'}</section>
</main>"""


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_handler = SupplierHandler()
for route in reversed(create_agent_card_routes(_card()) + create_jsonrpc_routes(_handler, "/a2a")):
    app.router.routes.insert(0, route)


@app.get("/health")
def health():
    return {"ok": True, "service": "betty-supplier"}


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    token = str(request.query_params.get("token") or "")
    return _page(form_token=token if _token_ok(token) else "")


@app.post("/send", response_class=HTMLResponse)
async def send(request: Request):
    form = await request.form()
    token = str(form.get("token") or request.headers.get("x-supplier-token") or "")
    if not _token_ok(token):
        return HTMLResponse(_page("That send was refused."), status_code=403)
    kind = str(form.get("kind") or "")
    if kind not in {"dairy", "truck", "paid", "receipt", "lcai"}:
        return _page("Unknown action.", form_token=token)
    if not _take_supplier_send():
        return HTMLResponse(_page("This supplier is at the daily limit."), status_code=403)
    if kind == "dairy":
        note = await asyncio.to_thread(_send, dairy_invoice(), "send-invoice")
    elif kind == "truck":
        note = await asyncio.to_thread(_send, trucking_invoice(), "send-invoice")
    elif kind == "paid":
        note = await asyncio.to_thread(_send, "Is invoice ND-1042 paid?", "check-paid")
    elif kind == "receipt":
        note = await asyncio.to_thread(_send, "Receipt for invoice ND-1042", "paid-receipt")
    elif kind == "lcai":
        note = await asyncio.to_thread(_send, lcai_invoice(_address() or "0x" + "00" * 20), "send-invoice")
    else:
        note = "Unknown action."
    return _page(note, form_token=token)


@app.post("/chain", response_class=HTMLResponse)
async def chain(request: Request):
    form = await request.form()
    note = await asyncio.to_thread(
        _check_chain,
        str(form.get("tx") or "").strip(),
        str(form.get("invoice") or "").strip(),
        str(form.get("bill") or "").strip(),
        "0.5",
    )
    return _page(note)
