const UNNAMED = "Something on this page could not be saved. Nothing was changed.";
const BROWSER = "Something went wrong.";

function namedIn(form, field) {
  const elements = form && form.elements;
  if (!elements || typeof elements.namedItem !== "function") return null;
  const found = elements.namedItem(field);
  if (!found) return null;
  if (!found.tagName && typeof found.length === "number") return found[0] || null;
  return found;
}

function namedControl(root, field) {
  if (!root || !field) return null;
  // A form has elements.namedItem. Search that form only, so an earlier form with the same name does not win.
  if (root.elements && typeof root.elements.namedItem === "function") return namedIn(root, field);
  if (typeof root.querySelectorAll !== "function") return null;
  const forms = root.querySelectorAll("form");
  for (const form of forms) {
    const found = namedIn(form, field);
    if (found) return found;
  }
  return null;
}

function labelWords(control) {
  if (!control || typeof control.closest !== "function") return "";
  let label = control.closest("label");
  if (!label && control.id && control.ownerDocument && typeof control.ownerDocument.querySelector === "function") {
    const raw = String(control.id);
    const escaped = typeof CSS !== "undefined" && CSS.escape ? CSS.escape(raw) : raw;
    label = control.ownerDocument.querySelector(`label[for="${escaped}"]`);
  }
  if (!label) return "";
  const nodes = label.childNodes;
  if (!nodes || typeof nodes.length !== "number" || !nodes.length) {
    return String(label.textContent || "").replace(/\s+/g, " ").trim();
  }
  const skip = new Set(["INPUT", "TEXTAREA", "SELECT", "BUTTON", "OPTION", "DATALIST"]);
  let text = "";
  for (const node of nodes) {
    const name = String(node.nodeName || node.tagName || "").toUpperCase();
    if (skip.has(name)) continue;
    text += node.textContent || "";
  }
  return text.replace(/\s+/g, " ").trim();
}

export function invalidField(root, field, place) {
  const name = String(field || "");
  const control = name ? namedControl(root, name) : null;
  const label = labelWords(control);
  const text = label ? `Check ${label}.` : UNNAMED;
  const named = !!(control && label);
  if (place && named && root && typeof root.querySelector === "function") {
    const note = root.querySelector("[data-field-error]");
    if (note && typeof control.setAttribute === "function") {
      if (!note.id) note.id = "field-error";
      control.setAttribute("aria-invalid", "true");
      control.setAttribute("aria-describedby", note.id);
    }
    if (place === true && typeof control.focus === "function") control.focus();
  }
  return { text, named };
}

export function browserErrorText(error) {
  if (!error || error.status) return null;
  if (error.name === "AbortError") return "";
  if (typeof DOMException === "function" && error instanceof DOMException) return BROWSER;
  return null;
}
