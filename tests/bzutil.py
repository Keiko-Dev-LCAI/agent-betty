"""Shared checks for the browser matcher and the pay gate. No network."""

import base64
import json
import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUERY = re.compile(r"\?v=[A-Za-z0-9._-]+")
_NODE = shutil.which("node")
_CACHE: Path | None = None


def strip_query(text: str) -> str:
    return QUERY.sub("", text)


def node() -> str:
    if not _NODE:
        raise AssertionError("node is not installed")
    return _NODE


def vendor_for(js_folder: Path) -> None:
    """ask.js imports ../vendor/minisearch.js. The sibling folder has to exist."""
    src = ROOT / "static" / "vendor" / "minisearch.js"
    if not src.is_file():
        return
    dest = Path(js_folder).parent / "vendor"
    dest.mkdir(parents=True, exist_ok=True)
    text = strip_query(src.read_text(encoding="utf-8"))
    target = dest / "minisearch.js"
    if not target.is_file() or target.read_text(encoding="utf-8") != text:
        target.write_text(text, encoding="utf-8")


def js_dir(parent: Path) -> Path:
    folder = Path(parent) / "js"
    if not (folder.is_dir() and any(folder.glob("*.js"))):
        folder.mkdir(parents=True, exist_ok=True)
        for path in sorted((ROOT / "static" / "js").glob("*.js")):
            (folder / path.name).write_text(strip_query(path.read_text(encoding="utf-8")), encoding="utf-8")
    vendor_for(folder)
    return folder


def _library() -> Path:
    global _CACHE
    if _CACHE and (_CACHE / "reconcile-match.js").is_file():
        return _CACHE
    _CACHE = js_dir(Path(tempfile.mkdtemp(prefix="ab-bz-js-")))
    return _CACHE


def call_js(folder: Path, script: str, env: dict | None = None, timeout: int = 30) -> subprocess.CompletedProcess:
    merged = os.environ.copy()
    if env:
        merged.update({key: str(value) for key, value in env.items()})
    return subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node(), "--input-type=module", "--eval", script],
        cwd=str(folder),
        capture_output=True,
        text=True,
        env=merged,
        check=False,
        timeout=timeout,
    )


def _matcher(script: str, env: dict) -> object:
    done = call_js(_library(), script, env)
    if done.returncode != 0:
        raise AssertionError(done.stderr or done.stdout)
    return json.loads(done.stdout)


def bank_parse(text: str):
    return _matcher(
        'import { parseBank } from "./reconcile-match.js";\n'
        "process.stdout.write(JSON.stringify(parseBank(process.env.BZ_TEXT)));\n",
        {"BZ_TEXT": text},
    )


def bank_ofx(text: str):
    return _matcher(
        'import { parseOfx } from "./reconcile-match.js";\n'
        "process.stdout.write(JSON.stringify(parseOfx(process.env.BZ_TEXT)));\n",
        {"BZ_TEXT": text},
    )


def bank_match(bills, rows, window=None):
    env = {"BZ_BILLS": json.dumps(bills), "BZ_ROWS": json.dumps(rows), "BZ_WINDOW": "" if window is None else str(window)}
    return _matcher(
        """
import { matchRows } from "./reconcile-match.js";
const bills = JSON.parse(process.env.BZ_BILLS);
const rows = JSON.parse(process.env.BZ_ROWS);
const raw = process.env.BZ_WINDOW;
const result = raw === "" ? matchRows(bills, rows) : matchRows(bills, rows, Number(raw));
process.stdout.write(JSON.stringify(result));
""",
        env,
    )


def stored_bytes(path, conn=None) -> bytes:
    """Checkpoint the open database, then read the main file and the WAL pair."""
    path = Path(path)
    own = conn is None
    if own:
        conn = sqlite3.connect(path)
    try:
        conn.execute("PRAGMA wal_checkpoint(FULL)")
    finally:
        if own:
            conn.close()
    blob = path.read_bytes() if path.is_file() else b""
    for suffix in ("-wal", "-shm"):
        side = Path(str(path) + suffix)
        if side.is_file():
            blob += side.read_bytes()
    return blob


def seal_vendor(value) -> dict:
    """Encrypt through the browser cipher and return the raw key for a decrypt check."""
    done = call_js(
        _library(),
        """
import { makeBdk, encryptJson } from "./crypto.js";
const value = JSON.parse(process.env.BZ_VALUE);
const bdk = await makeBdk();
const packed = await encryptJson(bdk, value);
const raw = new Uint8Array(await crypto.subtle.exportKey("raw", bdk));
let text = "";
for (const byte of raw) text += String.fromCharCode(byte);
process.stdout.write(JSON.stringify({ iv: packed.iv, ciphertext: packed.ciphertext, key: btoa(text) }));
""",
        {"BZ_VALUE": json.dumps(value)},
    )
    if done.returncode != 0:
        raise AssertionError(done.stderr or done.stdout)
    return json.loads(done.stdout)


def open_vendor(key_b64: str, iv_b64: str, cipher_b64: str):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    plain = AESGCM(base64.b64decode(key_b64)).decrypt(
        base64.b64decode(iv_b64),
        base64.b64decode(cipher_b64),
        None,
    )
    return json.loads(plain.decode("utf-8"))


def screen_html(parent: Path, state: dict) -> str:
    done = call_js(
        js_dir(parent),
        """
import { renderScreen } from "./view.js";
import { jobLinkHtml } from "./job-link.js";
const state = JSON.parse(process.env.BZ_STATE);
process.stdout.write(JSON.stringify({
  html: renderScreen(state),
  pending: jobLinkHtml("not-a-job"),
  bare: jobLinkHtml("chatcmpl-"),
  numeric: jobLinkHtml("218889"),
  prefixed: jobLinkHtml("chatcmpl-218889"),
}));
""",
        {"BZ_STATE": json.dumps(state)},
    )
    if done.returncode != 0:
        raise AssertionError(done.stderr or done.stdout)
    return json.loads(done.stdout)


def sample_login_attached(parent: Path) -> dict:
    """Paint and Pay now on a copy of the desk. The copy is the only export."""
    folder = js_dir(parent)
    app = folder / "app.js"
    if "export { render as paintDesk" not in app.read_text(encoding="utf-8"):
        app.write_text(
            app.read_text(encoding="utf-8")
            + "\nexport function stageDesk(next) {\n"
            + "  Object.assign(S, next);\n"
            + "  if (next.docs) S.docs = Object.assign(S.docs || {}, next.docs);\n"
            + "}\n"
            + "export { render as paintDesk, startPay, S as deskState };\n",
            encoding="utf-8",
        )
    done = call_js(
        folder,
        r"""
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
  style: {},
  dataset: {},
  classList: { add() {}, remove() {} },
  children: [],
  setAttribute() {},
  getAttribute() { return ""; },
  addEventListener() {},
  removeEventListener() {},
  append() {},
  appendChild(child) { return child; },
  after() {},
  focus() {},
  querySelector() { return null; },
  querySelectorAll() { return []; },
  closest() { return null; },
  getBoundingClientRect() { return { width: 0, height: 0, top: 0, left: 0 }; },
});
const appNode = el();
Object.defineProperty(appNode, "innerHTML", {
  set(value) { this.html = String(value); this.wrote = true; },
  get() { return this.html || ""; },
});
globalThis.document = {
  getElementById: (id) => (id === "app" ? appNode : (id === "rekey-bar" ? el() : null)),
  activeElement: null,
  createElement: () => el(),
  querySelector: () => null,
  querySelectorAll: () => [],
  addEventListener() {},
  body: el(),
};
globalThis.window = globalThis;
globalThis.addEventListener ||= () => {};
globalThis.requestAnimationFrame = () => 0;
const { paintDesk, startPay, stageDesk, deskState } = await import("./app.js");
stageDesk({
  screen: "app",
  page: "settings",
  today: "2026-12-20",
  activity: [],
  config: { mode: "demo", ai_mode: "mock", sample_biller_url: "http://127.0.0.1:9" },
  me: { effective_role: "owner", role: "owner" },
  docs: { logins: [], bills: [], vendors: [], alerts: [] },
  browserHealth: "down",
});
paintDesk();
const attached = (deskState.docs.logins || []).some((row) => row && row.id === "login-sample");
stageDesk({
  docs: {
    logins: [],
    bills: [{
      id: "b-kiln",
      login_id: "login-sample",
      vendor_id: "v-kiln",
      invoice_number: "HK-4419",
      amount_cents: 2640,
      status: "Approved, waiting for Betty",
    }],
    vendors: [{ id: "v-kiln", sample_site: true, legal_name: "Hearth Kiln" }],
    alerts: [],
  },
});
let payError = "";
try {
  await startPay("b-kiln");
  payError = "started";
} catch (error) {
  payError = String(error && error.message || "");
}
process.stdout.write(JSON.stringify({
  wrote: Boolean(appNode.wrote),
  attached,
  payError,
  stillAttached: (deskState.docs.logins || []).some((row) => row && row.id === "login-sample"),
}));
""",
        timeout=40,
    )
    if done.returncode != 0:
        raise AssertionError(done.stderr or done.stdout)
    return json.loads(done.stdout)
