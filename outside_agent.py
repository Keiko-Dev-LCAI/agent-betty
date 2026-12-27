"""One client for every outside agent. No agent name, price, or payee is fixed here."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import logging
import re
import secrets
import sqlite3
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

# Base mainnet USDC. This checks the chain's token. It is not a price.
BASE_USDC = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
CALL_CAP_CENTS = 5
DAY_CAP_CENTS = 25
QUOTE_TTL = 600
ANSWER_MAX = 4000
TEXT_MAX = 8000
_ADDR = re.compile(r"^0x[a-fA-F0-9]{40}$")
_DOLLAR = re.compile(r"\$(\d+(?:\.\d+)?)")
_TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"
_AUTH_USED = "0x98de503528ee59b575ef0c0a2576a82497bfc029a5685b209e9ec333479b10a5"
MAYBE_ON_BASE = "This payment may have gone through, check Basescan"
RPCS = ("https://mainnet.base.org", "https://base-rpc.publicnode.com")
RPC_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_PROOF_TRIES = 4
_PROOF_WAIT = 2
NO_PRICE = "This agent asked to be paid but sent no price. Nothing was paid."
SEED_FILE = Path(__file__).resolve().parent / "seeds" / "demo-outside-agent.json"



def _exec(db, sql, args=()):
    with db.lock:
        db.conn.execute(sql, args)
        db.conn.commit()


def _row(db, sql, args=()):
    with db.lock:
        found = db.conn.execute(sql, args).fetchone()
    return dict(found) if found else None


def _rows(db, sql, args=()):
    with db.lock:
        found = db.conn.execute(sql, args).fetchall()
    return [dict(row) for row in found]


def ensure(db) -> None:
    with db.lock:
        db.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS outside_agents (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              card_url TEXT NOT NULL,
              name TEXT NOT NULL DEFAULT '',
              skill_id TEXT NOT NULL,
              skill_name TEXT NOT NULL DEFAULT '',
              call_cap_cents INTEGER NOT NULL,
              created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS outside_quotes (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              agent_id TEXT NOT NULL,
              bill_id TEXT NOT NULL DEFAULT '',
              shown TEXT NOT NULL,
              quote_json TEXT NOT NULL,
              created_at REAL NOT NULL,
              used INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS outside_pays (
              id TEXT PRIMARY KEY,
              business_id TEXT NOT NULL,
              bill_id TEXT NOT NULL DEFAULT '',
              agent_name TEXT NOT NULL,
              skill_id TEXT NOT NULL,
              amount_atomic INTEGER NOT NULL,
              pay_to TEXT NOT NULL,
              tx_hash TEXT NOT NULL,
              answer TEXT NOT NULL,
              answer_sha TEXT NOT NULL,
              receipt TEXT NOT NULL DEFAULT '',
              flagged INTEGER NOT NULL DEFAULT 0,
              day TEXT NOT NULL,
              created_at TEXT NOT NULL,
              status TEXT NOT NULL DEFAULT 'proved'
            );
            CREATE TABLE IF NOT EXISTS outside_seed (
              business_id TEXT PRIMARY KEY
            );
            """
        )
        cols = {row[1] for row in db.conn.execute("PRAGMA table_info(agent_settings)")}
        if "outside_on" not in cols:
            db.conn.execute("ALTER TABLE agent_settings ADD COLUMN outside_on INTEGER NOT NULL DEFAULT 0")
        if "daily_cap_cents" not in cols:
            db.conn.execute("ALTER TABLE agent_settings ADD COLUMN daily_cap_cents INTEGER NOT NULL DEFAULT 25")
        pay_cols = {row[1] for row in db.conn.execute("PRAGMA table_info(outside_pays)")}
        if "status" not in pay_cols:
            db.conn.execute("ALTER TABLE outside_pays ADD COLUMN status TEXT NOT NULL DEFAULT 'proved'")
        if "agent_host" not in pay_cols:
            db.conn.execute("ALTER TABLE outside_pays ADD COLUMN agent_host TEXT NOT NULL DEFAULT ''")
        db.conn.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS outside_pays_tx ON outside_pays(tx_hash) WHERE tx_hash LIKE '0x%'"
        )
        db.conn.commit()


def public_https(url: str) -> str:
    parsed = urlparse((url or "").strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not host:
        return "The agent card link must start with https."
    if host in {"localhost", "localhost.localdomain"} or host.endswith(".local") or host.endswith(".internal"):
        return "That link is not a public agent card."
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast):
        return "That link is not a public agent card."
    return ""


def dollars_to_cents(text) -> int | None:
    raw = str(text or "").strip().replace("$", "")
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", raw):
        return None
    whole, _, frac = raw.partition(".")
    frac = (frac + "00")[:2]
    return int(whole) * 100 + int(frac)


def cents_label(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def atomic_of(accept: dict) -> int | None:
    if not isinstance(accept, dict):
        return None
    raw = accept.get("maxAmountRequired")
    if raw in (None, ""):
        raw = accept.get("amount")
    try:
        return int(str(raw))
    except (TypeError, ValueError):
        return None


def usd_of(atomic: int) -> str:
    whole, frac = divmod(int(atomic), 1_000_000)
    return f"{whole}.{frac:06d}".rstrip("0").rstrip(".") if frac else f"{whole}.00"


def stated_price_cents(skill: dict) -> int | None:
    """Last plain dollar amount in the skill text. A +$ add-on is not the price."""
    if not isinstance(skill, dict):
        return None
    text = str(skill.get("description") or "")
    found = []
    for match in _DOLLAR.finditer(text):
        if text[match.start() - 1:match.start()] == "+":
            continue
        cents = dollars_to_cents(match.group(1))
        if cents is not None:
            found.append(cents)
    return found[-1] if found else None


def _major(version: str) -> str:
    text = str(version or "").strip()
    if text.startswith("1"):
        return "1.0"
    if text.startswith("0.3"):
        return "0.3"
    return text


def pick_interface(card: dict) -> dict:
    if not isinstance(card, dict):
        raise ValueError("That agent card could not be read.")
    found = []
    raw = card.get("supportedInterfaces") or card.get("supported_interfaces") or []
    for item in raw:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if url:
            found.append({"url": url, "version": _major(item.get("protocolVersion") or item.get("protocol_version"))})
    if not found:
        url = str(card.get("url") or "").strip()
        if url:
            found.append({"url": url, "version": _major(card.get("protocolVersion") or card.get("protocol_version"))})
    for item in found:
        if item["version"] == "1.0":
            return {"url": item["url"], "version": "1.0"}
    for item in found:
        if item["version"] == "0.3":
            return {"url": item["url"], "version": "0.3"}
    raise ValueError("This agent card has no address Betty can call.")


def extension_uri(card: dict) -> str:
    caps = card.get("capabilities") if isinstance(card, dict) else None
    items = (caps or {}).get("extensions") if isinstance(caps, dict) else None
    for item in items or []:
        if not isinstance(item, dict):
            continue
        uri = str(item.get("uri") or "")
        if "a2a-x402" in uri:
            return uri
    return ""


def skill_by_id(card: dict, skill_id: str) -> dict | None:
    for skill in (card or {}).get("skills") or []:
        if isinstance(skill, dict) and str(skill.get("id") or "") == str(skill_id or ""):
            return skill
    return None


def _example_object(skill: dict) -> dict | None:
    for example in skill.get("examples") or []:
        if isinstance(example, dict):
            return example
        if isinstance(example, str) and example.strip().startswith("{"):
            try:
                parsed = json.loads(example)
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed
    return None


def _string_paths(node, path, skip):
    found = []
    if isinstance(node, dict):
        for key, value in node.items():
            if key in skip:
                continue
            found.extend(_string_paths(value, path + [key], skip))
    elif isinstance(node, str):
        found.append(path)
    return found


def _put(node, path, value):
    cursor = node
    for key in path[:-1]:
        cursor = cursor[key]
    cursor[path[-1]] = value


def example_https(skill: dict) -> str:
    for example in (skill or {}).get("examples") or []:
        text = str(example or "").strip()
        if text.startswith("https://"):
            return text.split()[0]
    return ""


def message_parts(skill: dict, owner_text: str) -> tuple[str, dict | None, str]:
    """Return the text part, the data part, and the exact text the owner is shown."""
    text = str(owner_text or "")
    if len(text) > TEXT_MAX:
        raise ValueError("That text is too long.")
    modes = [str(mode).split(";", 1)[0].strip().lower() for mode in (skill.get("inputModes") or skill.get("input_modes") or [])]
    plain = "text/plain" in modes or any("plain text" in str(example).lower() for example in (skill.get("examples") or []))
    if plain:
        return text, None, text
    template = _example_object(skill)
    if template is None:
        return text, None, text
    try:
        pasted = json.loads(text)
    except json.JSONDecodeError:
        pasted = None
    if isinstance(pasted, dict):
        shown = json.dumps(pasted, ensure_ascii=False, separators=(",", ":"))
        return "", pasted, shown
    clone = json.loads(json.dumps(template))
    if "skill" in clone:
        clone["skill"] = str(skill.get("id") or "")
    paths = _string_paths(clone, [], {"skill"})
    if len(paths) != 1:
        raise ValueError("This skill needs more than one field. Paste the example with your own values.")
    _put(clone, paths[0], text.strip())
    shown = json.dumps(clone, ensure_ascii=False, separators=(",", ":"))
    return "", clone, shown


def build_rpc(version: str, text: str = "", data: dict | None = None, metadata: dict | None = None, task_id: str = "", role: str = "") -> dict:
    if version == "0.3":
        parts = []
        if text:
            parts.append({"kind": "text", "text": text})
        if data is not None:
            parts.append({"kind": "data", "data": data})
        message = {
            "messageId": uuid.uuid4().hex,
            "role": role or "user",
            "parts": parts,
        }
        method = "message/send"
    else:
        parts = []
        if text:
            parts.append({"text": text})
        if data is not None:
            parts.append({"data": data})
        message = {
            "messageId": uuid.uuid4().hex,
            "role": role or "ROLE_USER",
            "parts": parts,
        }
        method = "SendMessage"
    if metadata:
        message["metadata"] = metadata
    if task_id:
        message["taskId"] = task_id
    return {
        "jsonrpc": "2.0",
        "id": uuid.uuid4().hex,
        "method": method,
        "params": {"message": message},
    }


def a2a_headers(version: str, extension: str = "") -> dict:
    headers = {"Content-Type": "application/json", "A2A-Version": version}
    if extension:
        headers["A2A-Extensions"] = extension
        headers["X-A2A-Extensions"] = extension
    return headers


def send_a2a(url: str, payload: dict, version: str = "1.0", extension: str = "", transport=None, resolve=None, mode=None):
    found = exchange(
        {"url": url, "method": "POST", "json": payload, "headers": a2a_headers(version, extension)},
        transport=transport,
        resolve=resolve,
        mode=mode,
    )
    if int(found.get("status") or 0) != 200:
        raise ValueError("Betty could not reach that agent.")
    problem = rpc_error(found.get("body"))
    if problem:
        raise ValueError(problem)
    return found.get("body")


def exchange(request: dict, *, transport=None, resolve=None, mode=None) -> dict:
    import outbound

    def once():
        return _exchange_now(request, transport=transport, resolve=resolve, mode=mode)

    try:
        return outbound.run_bounded(once, outbound.CARD_DEADLINE)
    except outbound.OutboundError as exc:
        if str(exc) == outbound.REFUSED_REDIRECT:
            raise ValueError(outbound.REFUSED_REDIRECT) from exc
        raise ValueError("Betty could not reach that agent.") from exc


def _exchange_now(request: dict, *, transport=None, resolve=None, mode=None) -> dict:
    import outbound

    method = str(request.get("method") or "POST")
    headers = dict(request.get("headers") or {})
    response = outbound.send(
        method,
        request["url"],
        headers=headers,
        json=request.get("json"),
        deadline=outbound.CARD_DEADLINE,
        transport=transport,
        resolve=resolve,
        mode=mode,
    )
    lowered = {str(key).lower(): value for key, value in response.headers.items()}
    try:
        body = response.json()
    except Exception:
        body = {"text": (response.text or "")[:ANSWER_MAX]}
    if int(response.status_code) >= 400 and isinstance(body, dict) and body.get("text"):
        logging.getLogger("outbound").info("outside agent returned an error page")
        body = {}
    return {"status": response.status_code, "headers": lowered, "body": body}


def _b64_json(value: str) -> dict:
    padded = value + "=" * ((4 - len(value) % 4) % 4)
    parsed = json.loads(base64.b64decode(padded))
    if not isinstance(parsed, dict):
        raise ValueError(NO_PRICE)
    return parsed


def _accepts(body) -> list:
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except json.JSONDecodeError:
            return []
    if not isinstance(body, dict):
        return []
    accepts = body.get("accepts")
    if isinstance(accepts, list):
        return [item for item in accepts if isinstance(item, dict)]
    if body.get("payTo") or body.get("maxAmountRequired") or body.get("amount"):
        return [body]
    return []


def _task(body: dict) -> dict:
    if not isinstance(body, dict):
        return {}
    result = body.get("result") if isinstance(body.get("result"), dict) else body
    if isinstance(result.get("task"), dict):
        return result["task"]
    if result.get("status") or result.get("id"):
        return result
    return {}


def _state(task: dict) -> str:
    status = task.get("status") if isinstance(task.get("status"), dict) else {}
    text = str(status.get("state") or "").lower().replace("_", "-")
    text = text.replace("task-state-", "")
    if "input-required" in text:
        return "input-required"
    return text


def _payment_meta(task: dict) -> dict:
    status = task.get("status") if isinstance(task.get("status"), dict) else {}
    message = status.get("message") if isinstance(status.get("message"), dict) else {}
    meta = message.get("metadata") if isinstance(message.get("metadata"), dict) else {}
    if not meta and isinstance(task.get("metadata"), dict):
        meta = task["metadata"]
    return meta


def rpc_error(body) -> str:
    """A plain refusal. The remote text is logged here and is not returned."""
    if not isinstance(body, dict) or "error" not in body:
        return ""
    err = body.get("error")
    if isinstance(err, dict):
        detail = str(err.get("message") or "")[:300]
    else:
        detail = str(err or "")[:300]
    if detail:
        logging.getLogger("outbound").info("outside agent refused the call")
    return "The agent returned an error."


def read_quote(status: int, headers: dict, body) -> dict | None:
    """None means the reply did not ask to be paid. A payment with no price raises."""
    lowered = {str(key).lower(): value for key, value in (headers or {}).items()}
    if int(status) == 200:
        problem = rpc_error(body)
        if problem:
            raise ValueError(problem)
    if int(status) == 402:
        header = str(lowered.get("payment-required") or "")
        if header:
            try:
                required = _b64_json(header)
            except Exception as exc:
                raise ValueError(NO_PRICE) from exc
            accepts = _accepts(required)
            if not accepts:
                raise ValueError(NO_PRICE)
            return {"form": "v2", "task_id": "", "required": required, "accepts": accepts}
        accepts = _accepts(body)
        if not accepts:
            raise ValueError(NO_PRICE)
        return {"form": "v1", "task_id": "", "required": body if isinstance(body, dict) else {}, "accepts": accepts}
    task = _task(body if isinstance(body, dict) else {})
    if not task:
        return None
    meta = _payment_meta(task)
    pay_status = str(meta.get("x402.payment.status") or "")
    required = meta.get("x402.payment.required")
    if pay_status != "payment-required" and not isinstance(required, (dict, str)):
        return None
    accepts = _accepts(required)
    if not accepts:
        raise ValueError(NO_PRICE)
    return {
        "form": "in-band",
        "task_id": str(task.get("id") or ""),
        "required": required if isinstance(required, dict) else {},
        "accepts": accepts,
    }


def pick_accept(accepts: list) -> tuple[dict | None, str]:
    if not accepts:
        return None, NO_PRICE
    for item in accepts:
        scheme = str(item.get("scheme") or "").lower()
        network = str(item.get("network") or "")
        asset = str(item.get("asset") or item.get("token") or "").lower()
        if scheme == "exact" and network == "eip155:8453" and asset == BASE_USDC:
            return item, ""
    schemes = {str(item.get("scheme") or "").lower() for item in accepts}
    networks = {str(item.get("network") or "").lower() for item in accepts}
    if schemes and "exact" not in schemes and "permit2" in schemes:
        return None, "This agent wants an approval. Betty does not send that."
    if networks and "eip155:8453" not in networks and any(item.startswith("solana") for item in networks):
        return None, "This agent is not asking for USDC on Base."
    if "eip155:8453" not in networks:
        return None, "This price is not on Base."
    return None, "This price is not Base USDC."


def check_accept(accept: dict, call_cap_cents: int, day_left_atomic: int, stated_cents: int | None) -> str:
    if not isinstance(accept, dict):
        return "The price quote was not readable."
    scheme = str(accept.get("scheme") or "").lower()
    if scheme != "exact":
        return "Betty only pays the exact USDC price. She does not approve a token."
    if str(accept.get("network") or "") != "eip155:8453":
        return "This price is not on Base."
    if str(accept.get("asset") or accept.get("token") or "").lower() != BASE_USDC:
        return "This price is not Base USDC."
    if not _ADDR.match(str(accept.get("payTo") or "")):
        return "This price has no payee address."
    extra = accept.get("extra") if isinstance(accept.get("extra"), dict) else {}
    if not str(extra.get("name") or "").strip() or str(extra.get("version") or "").strip() == "":
        return "This price is missing the name and version needed to sign."
    try:
        timeout = int(accept.get("maxTimeoutSeconds"))
    except (TypeError, ValueError):
        return "This price has no time limit Betty can check."
    if timeout < 1 or timeout > 3600:
        return "This price time limit is not one Betty can use."
    atomic = atomic_of(accept)
    if atomic is None or atomic <= 0:
        return "This price amount is not a number."
    if atomic > int(call_cap_cents) * 10_000:
        return "This price is over the per-call cap."
    if atomic > int(day_left_atomic):
        return "This price is over the daily cap."
    if stated_cents is not None and atomic > int(stated_cents) * 10_000:
        return "This price is higher than the price on the agent card."
    return ""


def echo_differs(stored: dict, echo: dict) -> bool:
    if not isinstance(echo, dict):
        return True
    if str(echo.get("network") or "") != str(stored.get("network") or ""):
        return True
    if str(echo.get("asset") or "").lower() != str(stored.get("asset") or "").lower():
        return True
    if str(echo.get("payTo") or "").lower() != str(stored.get("payTo") or "").lower():
        return True
    left = atomic_of(echo)
    right = atomic_of(stored)
    return left is None or right is None or left != right


def _bytes32(value) -> str:
    raw = str(value or "").strip().lower()
    if raw.startswith("0x"):
        raw = raw[2:]
    if not raw or len(raw) > 64 or not re.fullmatch(r"[0-9a-f]+", raw):
        return ""
    return "0x" + raw.rjust(64, "0")


def _authorization(payload: dict) -> dict:
    if not isinstance(payload, dict):
        return {}
    inner = payload.get("payload") if isinstance(payload.get("payload"), dict) else payload
    auth = inner.get("authorization") if isinstance(inner, dict) else None
    return auth if isinstance(auth, dict) else {}


def payload_problem(payload: dict, accept: dict) -> str:
    if not isinstance(payload, dict):
        return "That payment is not valid."
    inner = payload.get("payload") if isinstance(payload.get("payload"), dict) else payload
    auth = inner.get("authorization") if isinstance(inner, dict) else None
    if not isinstance(auth, dict):
        return "That payment is not valid."
    if str(auth.get("to") or "").lower() != str(accept.get("payTo") or "").lower():
        return "The signed payment is not to the quoted payee."
    try:
        signed = int(str(auth.get("value")))
    except (TypeError, ValueError):
        return "The signed payment amount is not a number."
    if signed != atomic_of(accept):
        return "The signed payment is not the quoted amount."
    if not _ADDR.match(str(auth.get("from") or "")):
        return "The signed payment has no payer."
    if not _bytes32(auth.get("nonce")):
        return "The signed payment has no nonce."
    return ""


def decode_payment(raw: str) -> dict:
    try:
        parsed = json.loads(base64.b64decode(raw))
    except Exception as exc:
        raise ValueError("That payment is not valid.") from exc
    if not isinstance(parsed, dict):
        raise ValueError("That payment is not valid.")
    return parsed


def _part_text(part: dict) -> str:
    if not isinstance(part, dict):
        return ""
    if part.get("text"):
        return str(part["text"])
    data = part.get("data")
    if isinstance(data, (dict, list)):
        return json.dumps(data, ensure_ascii=False)[:ANSWER_MAX]
    return ""


def _walk_messages(node, found: list):
    if isinstance(node, dict):
        parts = node.get("parts")
        if isinstance(parts, list):
            for part in parts:
                text = _part_text(part)
                if text:
                    found.append(text)
        for value in node.values():
            _walk_messages(value, found)
    elif isinstance(node, list):
        for value in node:
            _walk_messages(value, found)


def _meta_nodes(body) -> list:
    found = []

    def walk(node):
        if isinstance(node, dict):
            if "x402.payment.receipts" in node or "x402.payment.status" in node:
                found.append(node)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk(body)
    return found


_TX64 = re.compile(r"^0x[0-9a-fA-F]{64}$")


def _reply_object(text: str) -> dict:
    raw = str(text or "").strip()
    if not raw:
        return {}
    try:
        found = json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start < 0 or end <= start:
            return {}
        try:
            found = json.loads(raw[start:end + 1])
        except json.JSONDecodeError:
            return {}
    if isinstance(found, list):
        found = next((item for item in found if isinstance(item, dict)), None)
    return found if isinstance(found, dict) else {}


def _receipt_candidate(data: dict) -> str:
    nested = data.get("receipt") if isinstance(data.get("receipt"), dict) else {}
    for value in (data.get("receipt_url"), nested.get("url")):
        text = str(value or "").strip()
        if text:
            return text
    return ""


def checked_reply(answer: str, agent_host: str, proved_tx: str, receipt: str = "") -> dict:
    """A link leaves the server only after the host check. The tx is the one the chain helper already accepted."""
    host = str(agent_host or "").lower().rstrip(".")
    data = _reply_object(answer)
    extra = _reply_object(receipt)
    candidate = _receipt_candidate(data) or _receipt_candidate(extra)
    link_receipt = ""
    if candidate and host and not public_https(candidate):
        parsed = urlparse(candidate)
        name = (parsed.hostname or "").lower().rstrip(".")
        if name == host and not parsed.username and not parsed.password:
            link_receipt = candidate
    proved = str(proved_tx or "")
    return {"link_receipt": link_receipt, "link_tx": proved if _TX64.fullmatch(proved) else ""}


def answer_bundle(body) -> dict:
    texts = []
    _walk_messages(body, texts)
    # The payment-required sentence is not the answer. Keep later text.
    answer = "\n".join(dict.fromkeys(texts))[:ANSWER_MAX]
    tx_hash = ""
    receipt = ""
    for meta in _meta_nodes(body):
        receipts = meta.get("x402.payment.receipts")
        if isinstance(receipts, list) and receipts:
            receipt = json.dumps(receipts, ensure_ascii=False)[:ANSWER_MAX]
            for item in receipts:
                if isinstance(item, dict) and str(item.get("transaction") or "").startswith("0x"):
                    tx_hash = str(item["transaction"])
    return {"answer": answer, "tx_hash": tx_hash, "receipt": receipt}


def prepare_payload(payload: dict, stored: dict) -> dict:
    """Version 2 payments carry the exact price the agent offered. The signature is unchanged."""
    accept = stored.get("accept") if isinstance(stored.get("accept"), dict) else {}
    try:
        version = int(accept.get("x402Version") or payload.get("x402Version") or 1)
    except (TypeError, ValueError):
        version = 1
    if version < 2:
        return payload
    accepted = stored.get("accepted")
    if not isinstance(accepted, dict):
        accepted = {key: value for key, value in accept.items() if key != "x402Version"}
    ready = {
        "x402Version": version,
        "accepted": accepted,
        "payload": payload.get("payload") if isinstance(payload.get("payload"), dict) else {},
    }
    resource = stored.get("resource")
    if isinstance(resource, dict) and resource.get("url"):
        ready["resource"] = resource
    return ready


def settlement_failure(body) -> str:
    """A refused settlement names its reason. It is not a missing chain receipt."""
    saw_fail = False
    reason = ""
    for meta in _meta_nodes(body):
        status = str(meta.get("x402.payment.status") or "")
        if status == "payment-failed":
            saw_fail = True
            if not reason:
                reason = str(meta.get("x402.payment.error") or "")
        receipts = meta.get("x402.payment.receipts")
        if not isinstance(receipts, list):
            continue
        for item in receipts:
            if not isinstance(item, dict):
                continue
            success = item.get("success")
            tx = str(item.get("transaction") or "")
            if success is True and tx.startswith("0x"):
                return ""
            if success is False or str(success).lower() == "false":
                saw_fail = True
                text = str(item.get("errorReason") or "")
                if text:
                    reason = text
    if not saw_fail:
        return ""
    if not reason:
        texts = []
        _walk_messages(body, texts)
        reason = texts[-1] if texts else ""
    return (reason or "The agent did not accept the payment.").strip()[:300]


def transfer_ok(receipt: dict, payer: str, pay_to: str, atomic: int, nonce: str) -> bool:
    """The transfer and the authorization nonce must both be in this receipt."""
    nonce_topic = _bytes32(nonce)
    if not isinstance(receipt, dict) or not nonce_topic:
        return False
    if str(receipt.get("status") or "") not in {"0x1", "1"}:
        return False
    saw_transfer = False
    saw_auth = False
    for log in receipt.get("logs") or []:
        if str(log.get("address") or "").lower() != BASE_USDC:
            continue
        topics = [str(topic).lower() for topic in (log.get("topics") or [])]
        if len(topics) < 3:
            continue
        if topics[0] == _TRANSFER:
            src = "0x" + topics[1][-40:]
            dst = "0x" + topics[2][-40:]
            try:
                value = int(str(log.get("data") or "0x0"), 16)
            except ValueError:
                continue
            if src == payer.lower() and dst == pay_to.lower() and value == int(atomic):
                saw_transfer = True
        elif topics[0] == _AUTH_USED:
            authorizer = "0x" + topics[1][-40:]
            if authorizer == payer.lower() and _bytes32(topics[2]) == nonce_topic:
                saw_auth = True
    return saw_transfer and saw_auth


def _rpc(url: str, method: str, params) -> dict:
    found = exchange({
        "url": url,
        "method": "POST",
        "json": {"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        "headers": {"Content-Type": "application/json", "User-Agent": RPC_UA},
    })
    if int(found.get("status") or 0) != 200:
        raise ValueError("Betty could not check this payment on Base.")
    body = found.get("body") if isinstance(found.get("body"), dict) else {}
    if body.get("error") or "result" not in body:
        raise ValueError("Betty could not check this payment on Base.")
    return body


def _rpc_wait(url: str, method: str, params) -> dict:
    last = ValueError("Betty could not check this payment on Base.")
    for attempt in range(_PROOF_TRIES):
        try:
            return _rpc(url, method, params)
        except ValueError as exc:
            last = exc
            if attempt + 1 < _PROOF_TRIES:
                time.sleep(_PROOF_WAIT)
    raise last


def _receipt(url: str, tx_hash: str) -> dict | None:
    """A new Base payment can be missing from the first read. Look again, then stop."""
    for attempt in range(_PROOF_TRIES):
        try:
            body = _rpc(url, "eth_getTransactionReceipt", [tx_hash])
        except ValueError:
            body = {}
        receipt = body.get("result")
        if isinstance(receipt, dict):
            return receipt
        if attempt + 1 < _PROOF_TRIES:
            time.sleep(_PROOF_WAIT)
    return None


def _find_transfer(payer: str, pay_to: str, atomic: int, nonce: str) -> tuple[str, str]:
    """Find the transaction that used this authorization nonce. An equal transfer is not enough."""
    del pay_to, atomic
    nonce_topic = _bytes32(nonce)
    if not nonce_topic:
        return "", "The signed payment has no nonce."
    payer_topic = "0x" + payer.lower().replace("0x", "").rjust(64, "0")
    for url in RPCS:
        try:
            latest_body = _rpc_wait(url, "eth_blockNumber", [])
            latest = int(str(latest_body.get("result") or "0x0"), 16)
            start = max(0, latest - 450)
            logs_body = _rpc_wait(url, "eth_getLogs", [{
                "fromBlock": hex(start),
                "toBlock": "latest",
                "address": BASE_USDC,
                "topics": [_AUTH_USED, payer_topic, nonce_topic],
            }])
        except Exception:
            logging.getLogger("outbound").exception("authorization lookup skipped")
            continue
        matches = []
        for log in logs_body.get("result") or []:
            if not isinstance(log, dict):
                continue
            topics = [str(topic).lower() for topic in (log.get("topics") or [])]
            if len(topics) < 3 or topics[0] != _AUTH_USED or _bytes32(topics[2]) != nonce_topic:
                continue
            if "0x" + topics[1][-40:] != payer.lower():
                continue
            hashed = str(log.get("transactionHash") or "")
            if hashed.startswith("0x") and hashed not in matches:
                matches.append(hashed)
        if len(matches) != 1:
            return "", "The agent did not give a payment, and Betty could not find one matching payment on Base."
        return matches[0], ""
    return "", "Betty could not check this payment on Base."


def prove_payment(tx_hash: str, payer: str, pay_to: str, atomic: int, nonce: str) -> tuple[str, str]:
    """Both Base RPCs must show this authorization nonce and its USDC transfer. Returns (hash, problem)."""
    hashed = str(tx_hash or "")
    if not _bytes32(nonce):
        return "", "The signed payment has no nonce."
    if not hashed:
        hashed, problem = _find_transfer(payer, pay_to, atomic, nonce)
        if problem:
            return "", problem
    receipts = []
    for url in RPCS:
        receipt = _receipt(url, hashed)
        if not isinstance(receipt, dict):
            return hashed, "Betty could not check this payment on Base."
        receipts.append(receipt)
    if not all(transfer_ok(receipt, payer, pay_to, atomic, nonce) for receipt in receipts):
        return hashed, "The payment on Base does not match this quote."
    return hashed, ""


def public_settings(row: dict | None) -> dict:
    row = row or {}
    daily = row.get("daily_cap_cents")
    if daily is None:
        daily = DAY_CAP_CENTS
    return {
        "truck_check": int(row.get("truck_check") or 0),
        "outside_on": int(row.get("outside_on") or 0),
        "daily_cap_cents": int(daily),
    }


def settings_row(db, business_id: str) -> dict:
    ensure(db)
    row = _row(db, "SELECT * FROM agent_settings WHERE business_id=?", (business_id,))
    return public_settings(row)


def save_settings(db, business_id: str, body: dict) -> dict:
    ensure(db)
    current = _row(db, "SELECT * FROM agent_settings WHERE business_id=?", (business_id,)) or {}
    truck = 1 if body.get("truck_check") else 0
    if "outside_on" in body:
        outside = 1 if body.get("outside_on") else 0
    else:
        outside = int(current.get("outside_on") or 0)
    if "daily_cap" in body or "daily_cap_cents" in body:
        if "daily_cap_cents" in body:
            try:
                daily = int(body.get("daily_cap_cents"))
            except (TypeError, ValueError):
                raise ValueError("The daily cap is not a number.")
        else:
            parsed = dollars_to_cents(body.get("daily_cap"))
            if parsed is None:
                raise ValueError("The daily cap is not a number.")
            daily = parsed
        if daily < 0 or daily > DAY_CAP_CENTS:
            raise ValueError("The daily cap cannot be higher than $0.25.")
    else:
        daily = int(current.get("daily_cap_cents") if current.get("daily_cap_cents") is not None else DAY_CAP_CENTS)
    _exec(
        db,
        """INSERT INTO agent_settings(business_id, truck_check, sanctions_check, outside_on, daily_cap_cents)
           VALUES(?,?,0,?,?)
           ON CONFLICT(business_id) DO UPDATE SET
             truck_check=excluded.truck_check,
             outside_on=excluded.outside_on,
             daily_cap_cents=excluded.daily_cap_cents""",
        (business_id, truck, outside, daily),
    )
    return settings_row(db, business_id)


def _public_agent(row: dict) -> dict:
    return {
        "id": row["id"],
        "name": row.get("name") or "",
        "skill_id": row.get("skill_id") or "",
        "skill_name": row.get("skill_name") or "",
        "call_cap_cents": int(row.get("call_cap_cents") or 0),
        "card_url": row.get("card_url") or "",
    }


def list_agents(db, business_id: str) -> list:
    ensure(db)
    return [_public_agent(row) for row in _rows(db, "SELECT * FROM outside_agents WHERE business_id=? ORDER BY created_at", (business_id,))]


def list_pays(db, business_id: str) -> list:
    ensure(db)
    rows = _rows(db, "SELECT * FROM outside_pays WHERE business_id=? ORDER BY created_at DESC LIMIT 20", (business_id,))
    out = []
    for row in rows:
        tx = row.get("tx_hash") or ""
        status = str(row.get("status") or "proved")
        if status in {"released", "failed"}:
            continue
        proved = tx if status == "proved" else ""
        checked = checked_reply(
            row.get("answer") or "", row.get("agent_host") or "", proved, row.get("receipt") or "",
        )
        amount = "Practice" if status == "Practice" else usd_of(int(row.get("amount_atomic") or 0))
        out.append({
            "id": row["id"],
            "bill_id": row.get("bill_id") or "",
            "agent_name": row.get("agent_name") or "",
            "skill_id": row.get("skill_id") or "",
            "amount": amount,
            "pay_to": row.get("pay_to") or "",
            "tx_hash": tx,
            "basescan": f"https://basescan.org/tx/{tx}" if checked["link_tx"] else "",
            "answer": row.get("answer") or "",
            "answer_sha": row.get("answer_sha") or "",
            "receipt": row.get("receipt") or "",
            "status": status,
            "created_at": row.get("created_at") or "",
            "link_receipt": checked["link_receipt"],
            "link_tx": checked["link_tx"],
        })
    return out


def read_card(url: str) -> dict:
    import demopolicy
    if demopolicy.is_demo():
        from demopractice import ADD_REFUSAL
        raise ValueError(ADD_REFUSAL)
    demopolicy.require_real_money()
    problem = public_https(url)
    if problem:
        raise ValueError(problem)
    found = exchange({"url": url, "method": "GET", "headers": {"Accept": "application/json"}})
    if found.get("status") != 200 or not isinstance(found.get("body"), dict):
        raise ValueError("Betty could not read that agent card.")
    if not (found["body"].get("skills") or found["body"].get("name")):
        raise ValueError("Betty could not read that agent card.")
    return found["body"]


def card_view(card: dict) -> dict:
    skills = []
    for skill in card.get("skills") or []:
        if not isinstance(skill, dict) or not skill.get("id"):
            continue
        cents = stated_price_cents(skill)
        skills.append({
            "id": str(skill.get("id")),
            "name": str(skill.get("name") or skill.get("id")),
            "price": cents_label(cents) if cents is not None else "",
        })
    return {"name": str(card.get("name") or ""), "skills": skills}


def remember_card(db, agent_id: str, card: dict, skill: dict) -> None:
    _exec(
        db,
        "UPDATE outside_agents SET name=?, skill_name=? WHERE id=?",
        (str(card.get("name") or "")[:120], str(skill.get("name") or "")[:120], agent_id),
    )


def add_agent(db, business_id: str, card_url: str, skill_id: str, call_cap_cents: int) -> dict:
    import demopolicy
    if demopolicy.is_demo():
        from demopractice import ADD_REFUSAL
        raise ValueError(ADD_REFUSAL)
    demopolicy.require_real_money()
    ensure(db)
    if int(call_cap_cents) < 0 or int(call_cap_cents) > CALL_CAP_CENTS:
        raise ValueError("The per-call cap cannot be higher than $0.05.")
    card = read_card(card_url)
    skill = skill_by_id(card, skill_id)
    if not skill:
        raise ValueError("That agent card does not list this skill.")
    agent_id = "oa-" + secrets.token_hex(8)
    from db import now_iso
    _exec(
        db,
        """INSERT INTO outside_agents(id, business_id, card_url, name, skill_id, skill_name, call_cap_cents, created_at)
           VALUES(?,?,?,?,?,?,?,?)""",
        (
            agent_id,
            business_id,
            card_url.strip(),
            str(card.get("name") or "")[:120],
            str(skill.get("id")),
            str(skill.get("name") or "")[:120],
            int(call_cap_cents),
            now_iso(),
        ),
    )
    return _public_agent(_row(db, "SELECT * FROM outside_agents WHERE id=?", (agent_id,)))


def remove_agent(db, business_id: str, agent_id: str) -> None:
    _exec(db, "DELETE FROM outside_agents WHERE id=? AND business_id=?", (agent_id, business_id))


def _practice_seed() -> dict | None:
    """The built-in practice agent. A seed that names any other card is ignored."""
    from demopractice import PRACTICE_CARD, PRACTICE_SKILL
    if not SEED_FILE.is_file():
        return None
    try:
        raw = json.loads(SEED_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(raw, dict):
        return None
    card_url = str(raw.get("card_url") or "").strip()
    skill_id = str(raw.get("skill_id") or "").strip()
    if card_url != PRACTICE_CARD or skill_id != PRACTICE_SKILL or public_https(card_url):
        return None
    return raw


def seed_demo(db, business_id: str) -> None:
    """Keep one practice agent. A real agent already on the company is replaced.

    The seed marker still means a removed agent stays removed.
    """
    from demopractice import PRACTICE_CARD, PRACTICE_NAME, PRACTICE_SKILL, PRACTICE_SKILL_NAME
    ensure(db)
    if _practice_seed() is None:
        return
    rows = _rows(db, "SELECT * FROM outside_agents WHERE business_id=? ORDER BY created_at", (business_id,))
    keep = ""
    for row in rows:
        same = str(row.get("card_url") or "") == PRACTICE_CARD and str(row.get("skill_id") or "") == PRACTICE_SKILL
        if keep:
            _exec(db, "DELETE FROM outside_agents WHERE id=? AND business_id=?", (row["id"], business_id))
            continue
        _exec(
            db,
            """UPDATE outside_agents SET card_url=?, name=?, skill_id=?, skill_name=? WHERE id=? AND business_id=?""",
            (PRACTICE_CARD, PRACTICE_NAME, PRACTICE_SKILL, PRACTICE_SKILL_NAME, row["id"], business_id),
        )
        keep = str(row["id"])
    if _row(db, "SELECT business_id FROM outside_seed WHERE business_id=?", (business_id,)):
        return
    if not keep:
        from db import now_iso
        _exec(
            db,
            """INSERT INTO outside_agents(id, business_id, card_url, name, skill_id, skill_name, call_cap_cents, created_at)
               VALUES(?,?,?,?,?,?,?,?)""",
            (
                "oa-" + secrets.token_hex(8), business_id, PRACTICE_CARD, PRACTICE_NAME,
                PRACTICE_SKILL, PRACTICE_SKILL_NAME, CALL_CAP_CENTS, now_iso(),
            ),
        )
    _exec(db, "INSERT INTO outside_seed(business_id) VALUES(?)", (business_id,))


def _day() -> str:
    from dates import cap_day
    return cap_day()


def spent_atomic(db, business_id: str) -> int:
    """Pending and unknown payments still count. A released row does not."""
    row = _row(
        db,
        """SELECT COALESCE(SUM(amount_atomic), 0) AS n FROM outside_pays
           WHERE business_id=? AND day=? AND status NOT IN ('failed', 'released')""",
        (business_id, _day()),
    )
    return int(row["n"] if row else 0)


def _interpret(found: dict) -> dict | None:
    return read_quote(int(found.get("status") or 0), found.get("headers") or {}, found.get("body"))


def fetch_price(card: dict, skill: dict, owner_text: str, call_cap_cents: int, day_left_atomic: int) -> dict:
    iface = pick_interface(card)
    text, data, shown = message_parts(skill, owner_text)
    extension = extension_uri(card)
    metadata = {"skill": str(skill.get("id") or "")}
    payload = build_rpc(iface["version"], text, data, metadata)
    headers = a2a_headers(iface["version"], extension)
    request = {"url": iface["url"], "method": "POST", "json": payload, "headers": headers}
    found = exchange(request)
    try:
        quoted = _interpret(found)
    except ValueError:
        raise
    if quoted is None:
        link = example_https(skill)
        if link and not public_https(link):
            request = {"url": link, "method": "GET", "headers": {"Accept": "application/json"}}
            found = exchange(request)
            quoted = _interpret(found)
    if quoted is None:
        raise ValueError("The outside agent did not ask for a payment.")
    chosen, problem = pick_accept(quoted["accepts"])
    if problem or not chosen:
        raise ValueError(problem or NO_PRICE)
    stated = stated_price_cents(skill)
    problem = check_accept(chosen, call_cap_cents, day_left_atomic, stated)
    if problem:
        raise ValueError(problem)
    version = 1
    required = quoted.get("required") if isinstance(quoted.get("required"), dict) else {}
    if required.get("x402Version"):
        try:
            version = int(required.get("x402Version"))
        except (TypeError, ValueError):
            version = 1
    # The signed wrapper for v2 must repeat this object unchanged. The copy used
    # for the wallet can gain the amount field the signer already understands.
    accepted = json.loads(json.dumps(chosen))
    chosen = dict(chosen)
    chosen["x402Version"] = version
    if chosen.get("maxAmountRequired") in (None, ""):
        chosen["maxAmountRequired"] = str(atomic_of(chosen))
    resource = required.get("resource") if isinstance(required.get("resource"), dict) else {}
    return {
        "form": quoted["form"],
        "task_id": quoted.get("task_id") or "",
        "accept": chosen,
        "accepted": accepted,
        "resource": resource,
        "shown": shown,
        "text": text,
        "data": data,
        "version": iface["version"],
        "extension": extension,
        "url": iface["url"],
        "request": {"url": request["url"], "method": request["method"], "json": request.get("json"), "headers": headers},
        "agent_name": str(card.get("name") or "")[:120],
        "skill_id": str(skill.get("id") or ""),
        "skill_name": str(skill.get("name") or "")[:120],
    }


def practice_quote(db, business_id: str, agent_id: str, bill_id: str, owner_text: str) -> dict:
    """A stored practice price. No card is fetched and no payee is returned."""
    del owner_text
    from demopractice import PRACTICE, PRACTICE_CARD, PRACTICE_NAME, PRACTICE_SKILL, PRACTICE_SKILL_NAME, practice_answer
    ensure(db)
    seed_demo(db, business_id)
    settings = settings_row(db, business_id)
    if not settings["outside_on"]:
        raise ValueError("Sending text to another AI agent is off.")
    agent = _row(db, "SELECT * FROM outside_agents WHERE id=? AND business_id=?", (agent_id, business_id))
    if not agent:
        raise ValueError("That agent is not saved on this business.")
    if str(agent.get("card_url") or "") != PRACTICE_CARD:
        from demopractice import ADD_REFUSAL
        raise ValueError(ADD_REFUSAL)
    answer = practice_answer()
    if not answer.startswith(PRACTICE):
        answer = practice_answer()
    stored = {
        "practice": True,
        "answer": answer,
        "agent_name": PRACTICE_NAME,
        "skill_id": PRACTICE_SKILL,
        "skill_name": PRACTICE_SKILL_NAME,
        "shown": answer,
    }
    quote_id = "oq-" + secrets.token_hex(8)
    _exec(
        db,
        """INSERT INTO outside_quotes(id, business_id, agent_id, bill_id, shown, quote_json, created_at, used)
           VALUES(?,?,?,?,?,?,?,0)""",
        (quote_id, business_id, agent["id"], str(bill_id or "")[:80], answer, json.dumps(stored), time.time()),
    )
    return {
        "quote_id": quote_id,
        "practice": True,
        "agent": PRACTICE_NAME,
        "skill": PRACTICE_SKILL_NAME,
        "skill_id": PRACTICE_SKILL,
        "text": answer,
        "price": PRACTICE,
        "payee": "",
        "network": "",
        "answer": answer,
        "activity": answer,
    }


def practice_settle(db, business_id: str, quote_id: str) -> dict:
    """Mark the practice quote used and store a Practice row. No payment is sent."""
    from db import now_iso
    from demopractice import PRACTICE, practice_answer
    row, stored = _load_quote(db, business_id, quote_id)
    if not stored.get("practice"):
        import demopolicy
        raise ValueError(demopolicy.REFUSE_MONEY)
    answer = str(stored.get("answer") or "")
    if PRACTICE not in answer:
        answer = practice_answer()
    digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
    ensure(db)
    pay_id = "op-" + secrets.token_hex(8)
    with db.lock:
        current = db.conn.execute(
            "SELECT used, created_at FROM outside_quotes WHERE id=? AND business_id=?",
            (quote_id, business_id),
        ).fetchone()
        if not current:
            raise ValueError("That price is no longer here. Ask again.")
        if int(current["used"] or 0):
            raise ValueError("This price was already used.")
        if time.time() - float(current["created_at"] or 0) > QUOTE_TTL:
            raise ValueError("This price expired. Ask again.")
        cur = db.conn.execute("UPDATE outside_quotes SET used=1 WHERE id=? AND used=0", (quote_id,))
        if cur.rowcount != 1:
            db.conn.rollback()
            raise ValueError("This price was already used.")
        db.conn.execute(
            """INSERT INTO outside_pays(id, business_id, bill_id, agent_name, skill_id, amount_atomic, pay_to, tx_hash,
                 answer, answer_sha, receipt, flagged, day, created_at, status)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                pay_id,
                business_id,
                row.get("bill_id") or "",
                stored.get("agent_name") or "",
                stored.get("skill_id") or "",
                0,
                "",
                "",
                answer,
                digest,
                "",
                0,
                _day(),
                now_iso(),
                PRACTICE,
            ),
        )
        db.conn.commit()
    return {
        "practice": True,
        "answer": answer,
        "sha256": digest,
        "tx_hash": "",
        "basescan": "",
        "link_receipt": "",
        "link_tx": "",
        "price": PRACTICE,
        "payee": "",
        "agent": stored.get("agent_name") or "",
        "skill": stored.get("skill_name") or stored.get("skill_id") or "",
        "receipt": "",
        "activity": answer,
    }


def quote_for(db, business_id: str, agent_id: str, bill_id: str, owner_text: str, mode=None) -> dict:
    import demopolicy
    if demopolicy.is_demo(mode):
        return practice_quote(db, business_id, agent_id, bill_id, owner_text)
    demopolicy.require_real_money()
    ensure(db)
    settings = settings_row(db, business_id)
    if not settings["outside_on"]:
        raise ValueError("Sending text to another AI agent is off.")
    agent = _row(db, "SELECT * FROM outside_agents WHERE id=? AND business_id=?", (agent_id, business_id))
    if not agent:
        raise ValueError("That agent is not saved on this business.")
    card = read_card(agent["card_url"])
    skill = skill_by_id(card, agent["skill_id"])
    if not skill:
        raise ValueError("That agent card no longer lists this skill.")
    remember_card(db, agent["id"], card, skill)
    left = settings["daily_cap_cents"] * 10_000 - spent_atomic(db, business_id)
    priced = fetch_price(card, skill, owner_text, int(agent["call_cap_cents"]), left)
    quote_id = "oq-" + secrets.token_hex(8)
    _exec(
        db,
        """INSERT INTO outside_quotes(id, business_id, agent_id, bill_id, shown, quote_json, created_at, used)
           VALUES(?,?,?,?,?,?,?,0)""",
        (quote_id, business_id, agent["id"], str(bill_id or "")[:80], priced["shown"], json.dumps(priced), time.time()),
    )
    accept = priced["accept"]
    return {
        "quote_id": quote_id,
        "agent": priced["agent_name"],
        "skill": priced["skill_name"] or priced["skill_id"],
        "skill_id": priced["skill_id"],
        "text": priced["shown"],
        "price": usd_of(atomic_of(accept)),
        "payee": accept.get("payTo") or "",
        "network": "Base",
        "accept": accept,
    }


def _load_quote(db, business_id: str, quote_id: str) -> tuple[dict, dict]:
    row = _row(db, "SELECT * FROM outside_quotes WHERE id=? AND business_id=?", (quote_id, business_id))
    if not row:
        raise ValueError("That price is no longer here. Ask again.")
    if int(row.get("used") or 0):
        raise ValueError("This price was already used.")
    if time.time() - float(row.get("created_at") or 0) > QUOTE_TTL:
        raise ValueError("This price expired. Ask again.")
    stored = json.loads(row["quote_json"])
    return row, stored


def _reserve_pay(db, business_id: str, quote_id: str, row: dict, stored: dict, atomic: int, pay_to: str) -> str:
    """The quote is used and the pending row is written together, before the authorization is sent."""
    from db import now_iso

    ensure(db)
    pay_id = "op-" + secrets.token_hex(8)
    with db.lock:
        current = db.conn.execute(
            "SELECT used, created_at FROM outside_quotes WHERE id=? AND business_id=?",
            (quote_id, business_id),
        ).fetchone()
        if not current:
            raise ValueError("That price is no longer here. Ask again.")
        if int(current["used"] or 0):
            raise ValueError("This price was already used.")
        if time.time() - float(current["created_at"] or 0) > QUOTE_TTL:
            raise ValueError("This price expired. Ask again.")
        settings = db.conn.execute(
            "SELECT daily_cap_cents FROM agent_settings WHERE business_id=?",
            (business_id,),
        ).fetchone()
        daily = DAY_CAP_CENTS
        if settings is not None and settings["daily_cap_cents"] is not None:
            daily = int(settings["daily_cap_cents"])
        spent_row = db.conn.execute(
            """SELECT COALESCE(SUM(amount_atomic), 0) AS n FROM outside_pays
               WHERE business_id=? AND day=? AND status NOT IN ('failed', 'released')""",
            (business_id, _day()),
        ).fetchone()
        spent = int(spent_row["n"] if spent_row else 0)
        if int(atomic) > int(daily) * 10_000 - spent:
            raise ValueError("This price is over the daily cap.")
        try:
            cur = db.conn.execute("UPDATE outside_quotes SET used=1 WHERE id=? AND used=0", (quote_id,))
            if cur.rowcount != 1:
                db.conn.rollback()
                raise ValueError("This price was already used.")
            db.conn.execute(
                """INSERT INTO outside_pays(id, business_id, bill_id, agent_name, skill_id, amount_atomic, pay_to, tx_hash,
                     answer, answer_sha, receipt, flagged, day, created_at, status)
                   VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    pay_id,
                    business_id,
                    row.get("bill_id") or "",
                    stored.get("agent_name") or "",
                    stored.get("skill_id") or "",
                    int(atomic),
                    pay_to,
                    "",
                    "",
                    "",
                    "",
                    0,
                    _day(),
                    now_iso(),
                    "pending",
                ),
            )
            db.conn.commit()
        except ValueError:
            raise
        except Exception:
            db.conn.rollback()
            raise
    return pay_id


def _set_pay_status(db, pay_id: str, status: str) -> None:
    _exec(db, "UPDATE outside_pays SET status=? WHERE id=?", (status, pay_id))


def _clear_refusal(sent: dict) -> str:
    """A clear no on HTTP 200. A transport error after the authorization left is not a no."""
    if int(sent.get("status") or 0) >= 400:
        return ""
    problem = rpc_error(sent.get("body"))
    if problem:
        return problem
    failed = settlement_failure(sent.get("body"))
    if failed:
        return failed
    lowered = {str(key).lower(): value for key, value in (sent.get("headers") or {}).items()}
    header_receipt = str(lowered.get("payment-response") or lowered.get("x-payment-response") or "")
    if not header_receipt:
        return ""
    try:
        parsed = _b64_json(header_receipt)
    except Exception:
        return ""
    if isinstance(parsed, dict) and (parsed.get("success") is False or str(parsed.get("success")).lower() == "false"):
        return str(parsed.get("errorReason") or "The agent did not accept the payment.")[:300]
    return ""


def _header_tx(sent: dict) -> str:
    lowered = {str(key).lower(): value for key, value in (sent.get("headers") or {}).items()}
    header_receipt = str(lowered.get("payment-response") or lowered.get("x-payment-response") or "")
    if not header_receipt:
        return ""
    try:
        parsed = _b64_json(header_receipt)
    except Exception:
        return ""
    if not isinstance(parsed, dict):
        return ""
    if parsed.get("success") is False or str(parsed.get("success")).lower() == "false":
        return ""
    return str(parsed.get("transaction") or parsed.get("txHash") or "")


def _unknown_pay(db, pay_id: str) -> None:
    _set_pay_status(db, pay_id, "unknown")
    raise ValueError(MAYBE_ON_BASE)


def _agent_host(db, business_id: str, agent_id: str) -> str:
    agent = _row(db, "SELECT card_url FROM outside_agents WHERE id=? AND business_id=?", (agent_id, business_id))
    if not agent:
        return ""
    card = str(agent.get("card_url") or "")
    if public_https(card):
        return ""
    return (urlparse(card).hostname or "").lower().rstrip(".")


def _prove_row(db, pay_id: str, proved: str, answer: str, digest: str, receipt: str, flagged: int, agent_host: str) -> None:
    with db.lock:
        try:
            db.conn.execute(
                """UPDATE outside_pays SET tx_hash=?, status='proved', answer=?, answer_sha=?, receipt=?, flagged=?, agent_host=?
                   WHERE id=?""",
                (proved, answer, digest, receipt, flagged, agent_host, pay_id),
            )
            db.conn.commit()
        except sqlite3.IntegrityError:
            db.conn.rollback()
            db.conn.execute("UPDATE outside_pays SET status='unknown' WHERE id=?", (pay_id,))
            db.conn.commit()
            raise ValueError(MAYBE_ON_BASE)


def settle_for(db, business_id: str, quote_id: str, payment_b64: str, echo: dict) -> dict:
    import demopolicy
    demopolicy.require_real_money()
    row, stored = _load_quote(db, business_id, quote_id)
    accept = stored["accept"]
    if echo_differs(accept, echo):
        raise ValueError("That price does not match the one Betty fetched.")
    payload = decode_payment(payment_b64)
    problem = payload_problem(payload, accept)
    if problem:
        raise ValueError(problem)
    atomic = atomic_of(accept)
    pay_to = str(accept.get("payTo") or "")
    pay_id = _reserve_pay(db, business_id, quote_id, row, stored, atomic, pay_to)
    prepared = prepare_payload(payload, stored)
    request = dict(stored.get("request") or {})
    headers = dict(request.get("headers") or {})
    try:
        if stored.get("form") == "in-band":
            follow = build_rpc(
                stored.get("version") or "1.0",
                stored.get("text") or "",
                stored.get("data"),
                {"x402.payment.status": "payment-submitted", "x402.payment.payload": prepared},
                task_id=stored.get("task_id") or "",
            )
            sent = exchange({"url": stored.get("url") or request.get("url"), "method": "POST", "json": follow, "headers": headers})
        else:
            header_name = "PAYMENT-SIGNATURE" if stored.get("form") == "v2" else "X-PAYMENT"
            headers[header_name] = base64.b64encode(json.dumps(prepared, separators=(",", ":")).encode()).decode()
            sent = exchange({
                "url": request.get("url"),
                "method": request.get("method") or "POST",
                "json": request.get("json"),
                "headers": headers,
            })
    except ValueError as exc:
        import outbound
        if str(exc) == outbound.REFUSED_REDIRECT:
            _set_pay_status(db, pay_id, "unknown")
            raise
        _unknown_pay(db, pay_id)
    if int(sent.get("status") or 0) >= 400:
        _unknown_pay(db, pay_id)
    reason = _clear_refusal(sent)
    if reason:
        _set_pay_status(db, pay_id, "released")
        raise ValueError(reason)
    bundle = answer_bundle(sent.get("body"))
    tx_hash = bundle["tx_hash"] or _header_tx(sent)
    auth = _authorization(payload)
    proved, chain_problem = prove_payment(
        tx_hash,
        str(auth.get("from") or ""),
        pay_to,
        atomic,
        str(auth.get("nonce") or ""),
    )
    if chain_problem or not proved:
        _unknown_pay(db, pay_id)
    answer = (bundle["answer"] or "").strip()
    if len(answer) > ANSWER_MAX:
        answer = answer[:ANSWER_MAX]
    if not answer:
        answer = "No answer text."
    flagged = 0
    digest = hashlib.sha256(answer.encode("utf-8")).hexdigest()
    receipt = bundle["receipt"]
    host = _agent_host(db, business_id, str(row.get("agent_id") or ""))
    _prove_row(db, pay_id, proved, answer, digest, receipt, flagged, host)
    checked = checked_reply(answer, host, proved, receipt)
    link = f"https://basescan.org/tx/{proved}" if checked["link_tx"] else ""
    return {
        "answer": answer,
        "sha256": digest,
        "tx_hash": proved,
        "basescan": link,
        "link_receipt": checked["link_receipt"],
        "link_tx": checked["link_tx"],
        "price": usd_of(atomic_of(accept)),
        "payee": accept.get("payTo") or "",
        "agent": stored.get("agent_name") or "",
        "skill": stored.get("skill_name") or stored.get("skill_id") or "",
        "receipt": receipt,
        "activity": (
            f"{stored.get('agent_name') or ''} · {stored.get('skill_id') or ''} · ${usd_of(atomic_of(accept))} · "
            f"{accept.get('payTo') or ''} · {proved} · {link} · {digest} · {answer[:160]}"
        ),
    }
