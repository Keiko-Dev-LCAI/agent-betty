"""A bad field is named from the control on the page. A cancelled browser box is quiet."""

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELD = ROOT / "static" / "js" / "fielderror.js"

SCRIPT = r"""
import { pathToFileURL } from "url";

const { invalidField, browserErrorText } = await import(pathToFileURL(process.env.FIELD_FILE).href);

function control(labelText, name, id) {
  const label = { textContent: labelText };
  const node = {
    tagName: "INPUT",
    name,
    id,
    attrs: {},
    focused: false,
    ownerDocument: null,
    setAttribute(key, value) { this.attrs[key] = value; },
    focus() { this.focused = true; },
    closest(sel) { return sel === "label" ? label : null; },
  };
  return node;
}

function formWith(node) {
  return {
    elements: {
      namedItem(name) { return name === node.name ? node : null; },
    },
  };
}

const due = control("Due date", "due_date", "due-date");
const note = { id: "", textContent: "" };
const root = {
  forms: [formWith(due)],
  note,
  querySelectorAll() { return this.forms; },
  querySelector(sel) { return sel === "[data-field-error]" ? this.note : null; },
};

const named = invalidField(root, "due_date", false);
if (named.text !== "Check Due date." || named.named !== true) throw new Error("label");
const placed = invalidField(root, "due_date", true);
if (placed.text !== "Check Due date.") throw new Error("place text");
if (due.attrs["aria-invalid"] !== "true" || due.attrs["aria-describedby"] !== "field-error") throw new Error("link");
if (note.id !== "field-error" || due.focused !== true) throw new Error("cursor");

due.focused = false;
const kept = invalidField(root, "due_date", "keep");
if (kept.text !== "Check Due date." || due.focused !== false || due.attrs["aria-invalid"] !== "true") {
  throw new Error("keep focus");
}

const missing = invalidField(root, "no_such_field", true);
if (missing.text !== "Something on this page could not be saved. Nothing was changed." || missing.named !== false) {
  throw new Error("missing");
}

const bare = control("", "title", "title");
const bareRoot = {
  forms: [formWith(bare)],
  querySelectorAll() { return this.forms; },
  querySelector() { return null; },
};
const unlabeled = invalidField(bareRoot, "title", true);
if (unlabeled.text !== "Something on this page could not be saved. Nothing was changed." || unlabeled.named !== false) {
  throw new Error("unlabeled");
}

const menu = {
  nodeName: "SELECT",
  tagName: "SELECT",
  textContent: "FastSlow",
  childNodes: [
    { nodeName: "OPTION", textContent: "Fast" },
    { nodeName: "OPTION", textContent: "Slow" },
  ],
};
const modelLabel = {
  textContent: "ModelFastSlow",
  childNodes: [{ nodeName: "#text", textContent: "Model" }, menu],
};
const model = {
  tagName: "SELECT",
  name: "model",
  id: "model",
  attrs: {},
  closest() { return modelLabel; },
  setAttribute() {},
  focus() {},
};
const modelForm = formWith(model);
const listed = invalidField(modelForm, "model", false);
if (listed.text !== "Check Model." || listed.text.includes("Fast") || listed.text.includes("Slow")) {
  throw new Error("list label");
}

const other = control("Vendor", "model", "other-model");
const page = {
  querySelectorAll() { return [formWith(other), modelForm]; },
  querySelector() { return null; },
};
const first = invalidField(page, "model", false);
if (first.text !== "Check Vendor.") throw new Error("first form");
const sent = invalidField(modelForm, "model", false);
if (sent.text !== "Check Model.") throw new Error("sent form");

const cancel = new DOMException("Failed to execute 'showDirectoryPicker' on 'Window': The user aborted a request.", "AbortError");
if (browserErrorText(cancel) !== "") throw new Error("cancel");
const blocked = new DOMException("Failed to execute 'showDirectoryPicker' on 'Window'.", "NotAllowedError");
const quiet = browserErrorText(blocked);
if (quiet !== "Something went wrong." || quiet.includes("showDirectoryPicker")) throw new Error("raw");
if (browserErrorText(new Error("Enter a date as YYYY-MM-DD.")) !== null) throw new Error("own sentence");
if (browserErrorText({ name: "AbortError", status: 422, message: "nope" }) !== null) throw new Error("status");

console.log("ok");
"""


def test_a_bad_field_uses_the_label_and_a_cancel_is_quiet():
    ran = subprocess.run(  # noqa: S603
        ["node", "--input-type=module", "-e", SCRIPT],  # noqa: S607
        check=False,
        capture_output=True,
        text=True,
        env={**os.environ, "FIELD_FILE": str(FIELD)},
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
