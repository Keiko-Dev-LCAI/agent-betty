"""One press runs a control's action once. The kind of control picks click or change."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTIONS = ROOT / "static" / "js" / "actions.js"

SCRIPT = r"""
import { pathToFileURL } from "url";

const listeners = { click: [], submit: [], change: [], input: [] };
globalThis.document = {
  addEventListener(type, fn) {
    (listeners[type] ||= []).push(fn);
  },
};

const { registerActions } = await import(pathToFileURL(process.env.ACTIONS_FILE).href);
const runs = [];
registerActions({
  once: () => runs.push("once"),
  live: () => runs.push("live"),
});

function control(tag, type) {
  return {
    tagName: tag,
    type: type || "",
    dataset: { action: "once" },
    closest(sel) {
      return sel === "[data-action]" ? this : null;
    },
  };
}

function fire(type, node) {
  const event = { type, target: node, submitter: null, preventDefault() {} };
  for (const fn of listeners[type] || []) fn(event);
}

function count(label, node, types) {
  const before = runs.length;
  for (const type of types) fire(type, node);
  const added = runs.length - before;
  if (added !== 1) throw new Error(label + " ran " + added);
}

count("tick mouse", control("INPUT", "checkbox"), ["click", "change"]);
count("tick keyboard", control("INPUT", "checkbox"), ["click", "change"]);
count("radio mouse", control("INPUT", "radio"), ["click", "change"]);
count("radio keyboard", control("INPUT", "radio"), ["click", "change"]);
count("list mouse", control("SELECT", ""), ["click", "change"]);
count("list keyboard", control("SELECT", ""), ["change"]);
count("text keyboard", control("INPUT", "text"), ["change"]);
count("date keyboard", control("INPUT", "date"), ["change"]);
count("button mouse", control("BUTTON", "button"), ["click"]);
count("button keyboard", control("BUTTON", "button"), ["click"]);
count("link mouse", control("A", ""), ["click"]);
count("link keyboard", control("A", ""), ["click"]);
count("file keyboard", control("INPUT", "file"), ["change"]);

const text = control("INPUT", "text");
const beforeClick = runs.length;
fire("click", text);
if (runs.length !== beforeClick) throw new Error("text click ran");
fire("change", text);
if (runs.length !== beforeClick + 1) throw new Error("text change missed");

const date = control("INPUT", "date");
const beforeDate = runs.length;
fire("click", date);
if (runs.length !== beforeDate) throw new Error("date click ran");
fire("change", date);
if (runs.length !== beforeDate + 1) throw new Error("date change missed");

const file = control("INPUT", "file");
const beforeFile = runs.length;
fire("click", file);
if (runs.length !== beforeFile) throw new Error("file click ran");

const button = control("BUTTON", "button");
const beforeButton = runs.length;
fire("change", button);
if (runs.length !== beforeButton) throw new Error("button change ran");

const live = {
  tagName: "INPUT",
  type: "text",
  dataset: { action: "live", live: "1" },
  closest(sel) {
    if (sel === "[data-live]" || sel === "[data-action]") return this;
    return null;
  },
};
const beforeLive = runs.length;
fire("input", live);
fire("change", live);
if (runs.length !== beforeLive + 2) throw new Error("filter " + (runs.length - beforeLive));

process.stdout.write("ok");
"""


def test_one_press_runs_each_control_once():
    ran = subprocess.run(  # noqa: S603
        ["node", "--input-type=module", "-e", SCRIPT],  # noqa: S607
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "ACTIONS_FILE": str(ACTIONS)},
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
