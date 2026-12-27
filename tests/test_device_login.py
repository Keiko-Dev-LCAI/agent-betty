"""The login PIN lock lives in the wrap and on the server."""

import shutil
import subprocess
from pathlib import Path

from tests.test_api import _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
DEVICE = "device-am"
OTHER = "device-am-b"
VERIFIER = "verifier-correct1"


def _secret(client, headers, body):
    response = client.post("/api/devices/secret", headers=headers, json=body)
    return response


def test_five_wrong_proofs_lock_until_the_next_wallet_sign_in(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    enrolled = _secret(client, headers, {"device_id": DEVICE, "verifier": VERIFIER, "reset": True})
    assert enrolled.status_code == 200, enrolled.text
    secret = enrolled.json()["secret"]
    assert isinstance(secret, str) and len(secret) > 20

    for _ in range(6):
        blank = _secret(client, headers, {"device_id": DEVICE, "proof": ""})
        assert blank.status_code == 400, blank.text
        assert "Enter your login PIN" in blank.text
        assert secret not in blank.text

    for index in range(4):
        bad = _secret(client, headers, {"device_id": DEVICE, "proof": f"wrong-proof-{index}-xxxx"})
        assert bad.status_code == 403, bad.text
        assert "didn't match" in bad.text
        assert "secret" not in bad.json()

    fifth = _secret(client, headers, {"device_id": DEVICE, "proof": "wrong-proof-4-xxxx"})
    assert fifth.status_code == 403, fifth.text
    assert "Five wrong login PINs" in fifth.text
    assert "secret" not in fifth.json()

    correct = _secret(client, headers, {"device_id": DEVICE, "proof": VERIFIER})
    assert correct.status_code == 403, correct.text
    assert "Five wrong login PINs" in correct.text
    assert secret not in correct.text

    other = _secret(client, headers, {"device_id": OTHER, "verifier": VERIFIER, "reset": True})
    assert other.status_code == 200, other.text
    assert other.json()["secret"] != secret

    _account, headers = _sign_in(client)
    opened = _secret(client, headers, {"device_id": DEVICE, "proof": VERIFIER})
    assert opened.status_code == 200, opened.text
    assert opened.json()["secret"] == secret


def test_a_new_tab_sees_the_fourth_miss_and_the_fifth_deletes_the_wrap(tmp_path):
    node = shutil.which("node")
    assert node
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    unlock = app[app.index("async function unlock"):app.index("async function openDesk")]
    counted = app[app.index("async function keepPinFailure"):app.index("async function unlock")]
    assert "ab.pintries" not in app
    assert "sessionStorage" not in unlock
    assert "keepPinFailure" in unlock
    assert "applyPinFailure" in counted
    assert "saveDeviceWrap" in counted
    assert "proofForSavedPin" in unlock
    crypto = (ROOT / "static" / "js" / "crypto.js").read_text(encoding="utf-8")
    assert 'scheme: "pin+device"' in crypto
    folder = tmp_path / "js"
    folder.mkdir()
    (folder / "crypto.js").write_text(crypto, encoding="utf-8")
    script = r"""
const memory = new Map();
function later(fn) { queueMicrotask(fn); }
globalThis.indexedDB = {
  open() {
    const request = {};
    const db = {
      createObjectStore() {},
      transaction() {
        const tx = {
          objectStore() {
            return {
              put(value, key) { memory.set(key, structuredClone(value)); },
              get(key) {
                const req = {};
                later(() => {
                  req.result = memory.has(key) ? structuredClone(memory.get(key)) : undefined;
                  if (req.onsuccess) req.onsuccess();
                });
                return req;
              },
              delete(key) { memory.delete(key); },
            };
          },
        };
        later(() => { if (tx.oncomplete) tx.oncomplete(); });
        return tx;
      },
      close() {},
    };
    later(() => {
      request.result = db;
      if (request.onupgradeneeded) request.onupgradeneeded();
      if (request.onsuccess) request.onsuccess();
    });
    return request;
  },
};
const cryptoJs = await import("./crypto.js");
const {
  applyPinFailure, deleteDeviceWrap, loadDeviceWrap, prepareLoginPin, saveDeviceWrap,
  unwrapKekWithPin, wrapKekWithPin,
} = cryptoJs;
const secret = "server-side-device-secret";
const kek = await globalThis.crypto.subtle.generateKey(
  { name: "AES-GCM", length: 256 }, true, ["encrypt", "decrypt"],
);
const prepared = await prepareLoginPin("482913");
const saved = await wrapKekWithPin("482913", kek, secret, prepared);
if (JSON.stringify(saved).includes(secret)) process.exit(2);
await saveDeviceWrap(saved);
const opened = await unwrapKekWithPin("482913", saved, secret, prepared.pinBits);
const raw = (key) => globalThis.crypto.subtle.exportKey("raw", key).then((buf) => new Uint8Array(buf).join(","));
if (await raw(kek) !== await raw(opened)) process.exit(3);
let blocked = false;
try { await unwrapKekWithPin("482913", saved, "other-device-secret", prepared.pinBits); }
catch { blocked = true; }
if (!blocked) process.exit(4);
let wrongPin = false;
try { await unwrapKekWithPin("000000", saved, secret); }
catch { wrongPin = true; }
if (!wrongPin) process.exit(5);
let current = await loadDeviceWrap();
for (let i = 0; i < 4; i += 1) {
  const next = applyPinFailure(current);
  if (!next || next.fails !== i + 1) process.exit(6);
  await saveDeviceWrap(next);
  current = next;
}
const otherTab = await loadDeviceWrap();
if (!otherTab || otherTab.fails !== 4) process.exit(7);
if (applyPinFailure(otherTab) !== null) process.exit(8);
await deleteDeviceWrap();
if (await loadDeviceWrap()) process.exit(9);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert "ok" in ran.stdout


def _pin_fails(tmp_path, device):
    import sqlite3
    con = sqlite3.connect(tmp_path / "agentbetty.db")
    try:
        row = con.execute(
            "SELECT fails FROM device_login WHERE device_id=?",
            (device,),
        ).fetchone()
    finally:
        con.close()
    return None if row is None else int(row[0])


def test_log_off_leaves_five_wrong_pins(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    enrolled = _secret(client, headers, {"device_id": DEVICE, "verifier": VERIFIER, "reset": True})
    assert enrolled.status_code == 200
    for index in range(5):
        bad = _secret(client, headers, {"device_id": DEVICE, "proof": f"wrong-proof-{index}-xxxx"})
        assert bad.status_code == 403
    logged = client.post("/api/auth/logout", headers=headers)
    assert logged.status_code == 200
    assert _pin_fails(tmp_path, DEVICE) == 5


def test_remove_computer_drops_only_that_device(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _account, headers = _sign_in(client)
    first = _secret(client, headers, {"device_id": DEVICE, "verifier": VERIFIER, "reset": True})
    second = _secret(client, headers, {"device_id": OTHER, "verifier": VERIFIER, "reset": True})
    assert first.status_code == 200
    assert second.status_code == 200
    marked = client.post("/api/devices/pin", headers=headers, json={"device_id": DEVICE, "has_pin": True})
    assert marked.status_code == 200
    mine = client.get("/api/devices/pin", headers=headers, params={"device_id": DEVICE})
    assert mine.status_code == 200
    assert mine.json() == {"has_pin": True}
    absent = client.get("/api/devices/pin", headers=headers, params={"device_id": "device-none"})
    assert absent.status_code == 200
    assert absent.json()["has_pin"] is False
    for index in range(5):
        bad = _secret(client, headers, {"device_id": OTHER, "proof": f"wrong-proof-{index}-xxxx"})
        assert bad.status_code == 403
    removed = client.post("/api/devices/remove", headers=headers, json={"device_id": DEVICE})
    assert removed.status_code == 200
    assert removed.json() == {"ok": True}
    gone = client.get("/api/devices/pin", headers=headers, params={"device_id": DEVICE})
    assert gone.json()["has_pin"] is False
    assert _pin_fails(tmp_path, OTHER) == 5
    assert _pin_fails(tmp_path, DEVICE) is None
    missing = _secret(client, headers, {"device_id": DEVICE, "proof": VERIFIER})
    assert missing.status_code == 400
    locked = _secret(client, headers, {"device_id": OTHER, "proof": VERIFIER})
    assert locked.status_code == 403


def test_unlock_posts_the_device_saved_on_that_wrap():
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    body = app[app.index("async function unlock"):app.index("async function openDesk")]
    assert "saved.device_id" in body


def test_log_off_keeps_the_pin_setup_in_the_page():
    app = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
    body = app[app.index("export async function logOff"):app.index("async function removeComputer")]
    assert "deleteDeviceWrap" not in body
    view = (ROOT / "static" / "js" / "view.js").read_text(encoding="utf-8")
    assert "Log off wipes" not in view
    assert "keeps your PIN on this computer" in view
    assert "Remove this computer" in view
    assert 'data-action="remove-computer"' in view


def test_a_saved_wrap_stays_with_one_person_and_does_not_open_offline(tmp_path):
    node = shutil.which("node")
    assert node
    crypto = (ROOT / "static" / "js" / "crypto.js").read_text(encoding="utf-8")
    folder = tmp_path / "js"
    folder.mkdir()
    (folder / "crypto.js").write_text(crypto, encoding="utf-8")
    script = r"""
const memory = new Map();
function later(fn) { queueMicrotask(fn); }
globalThis.indexedDB = {
  open() {
    const request = {};
    const db = {
      createObjectStore() {},
      transaction() {
        const tx = {
          objectStore() {
            return {
              put(value, key) { memory.set(key, structuredClone(value)); },
              get(key) {
                const req = {};
                later(() => {
                  req.result = memory.has(key) ? structuredClone(memory.get(key)) : undefined;
                  if (req.onsuccess) req.onsuccess();
                });
                return req;
              },
              delete(key) { memory.delete(key); },
              getAll() {
                const req = {};
                later(() => {
                  req.result = [...memory.values()].map((row) => structuredClone(row));
                  if (req.onsuccess) req.onsuccess();
                });
                return req;
              },
            };
          },
        };
        later(() => { if (tx.oncomplete) tx.oncomplete(); });
        return tx;
      },
      close() {},
    };
    later(() => {
      request.result = db;
      if (request.onupgradeneeded) request.onupgradeneeded();
      if (request.onsuccess) request.onsuccess();
    });
    return request;
  },
};
const {
  claimLegacyWrap, loadDeviceWrap, prepareLoginPin, saveDeviceWrap, unwrapKekWithPin, wrapKekWithPin, wrapSlot,
} = await import("./crypto.js");
const secret = "server-side-device-secret";
const kek = await globalThis.crypto.subtle.generateKey(
  { name: "AES-GCM", length: 256 }, true, ["encrypt", "decrypt"],
);
const prepared = await prepareLoginPin("482913");
const saved = await wrapKekWithPin("482913", kek, secret, prepared);
if (JSON.stringify(saved).includes(secret)) process.exit(2);
await saveDeviceWrap(saved);
const owner = wrapSlot("a".repeat(32), "b".repeat(32));
const other = wrapSlot("a".repeat(32), "c".repeat(32));
if (!owner || !other || owner === other) process.exit(3);
if (await claimLegacyWrap(other, false)) process.exit(4);
if (!(await loadDeviceWrap())) process.exit(5);
if (await loadDeviceWrap(other)) process.exit(6);
const moved = await claimLegacyWrap(owner, true);
if (!moved || moved.slot !== owner) process.exit(7);
if (await loadDeviceWrap()) process.exit(8);
if (!(await loadDeviceWrap(owner))) process.exit(9);
if (await loadDeviceWrap(other)) process.exit(10);
await saveDeviceWrap({ ...saved, device_id: "desk-other" }, other);
if ((await loadDeviceWrap(owner)).device_id === "desk-other") process.exit(11);
let offline = false;
try { await unwrapKekWithPin("482913", await loadDeviceWrap(owner), ""); }
catch (error) { offline = String(error && error.message || "").includes("Sign with your wallet again."); }
if (!offline) process.exit(12);
console.log("ok");
"""
    ran = subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        [node, "--input-type=module", "--eval", script],
        cwd=folder, capture_output=True, text=True, check=False,
    )
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
