"""A late refusal from an old sign-in must not wipe the sign-in that replaced it."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import { pathToFileURL } from "url";
function memory() {
  const data = new Map();
  return {
    getItem: (key) => (data.has(key) ? data.get(key) : null),
    setItem: (key, value) => data.set(key, String(value)),
    removeItem: (key) => data.delete(key),
  };
}
globalThis.localStorage = memory();
globalThis.sessionStorage = memory();
let releaseWait;
const wait = new Promise((resolve) => { releaseWait = resolve; });
let started;
const startedWait = new Promise((resolve) => { started = resolve; });
globalThis.fetch = async (_path, options) => {
  const sent = options && options.headers && options.headers.get
    ? (options.headers.get("Authorization") || "")
    : "";
  if (sent === "Bearer old-session") {
    started();
    await wait;
  }
  return {
    ok: false,
    status: 401,
    headers: { get: () => null },
    text: async () => "{\"detail\":\"Sign in again\"}",
  };
};
const api = await import(pathToFileURL(process.env.API_FILE).href);
let lost = 0;
api.bindAuthLost(() => { lost += 1; });
api.setToken("old-session");
const pending = api.api("/api/me");
await startedWait;
api.setToken("new-session");
releaseWait();
const stale = await pending;
if (stale.status !== 401) throw new Error("stale status " + stale.status);
if (api.getToken() !== "new-session") throw new Error("wiped the new sign-in");
if (lost !== 0) throw new Error("old refusal signed out");
const live = await api.api("/api/me");
if (live.status !== 401) throw new Error("live status " + live.status);
if (api.getToken() !== "") throw new Error("kept a refused sign-in");
if (lost !== 1) throw new Error("lost " + lost);
process.stdout.write("ok");
"""


def test_an_old_refusal_does_not_sign_out_the_new_session():
    ran = subprocess.run(  # noqa: S603
        ["node", "--input-type=module", "-e", SCRIPT],  # noqa: S607
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "API_FILE": str(ROOT / "static" / "js" / "api.js")},
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
