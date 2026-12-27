/** Outline shape shared with Betty's server browser. Secret fields stay masked.
 * Chrome injects each exported function alone. A helper left outside comes
 * back as null, so every helper lives inside the function that uses it.
 * A ref is a stamp on one element. An index into the page is never a ref.
 * The first outline writes one id. Later reads reuse it. A rebuilt element
 * is found by its fingerprint, and only when that fingerprint is unique.
 */

export function outlineInPage() {
  function covered(el) {
    const type = (el.type || "text").toLowerCase();
    if (type === "password" || el.hasAttribute("data-secret") || el.classList.contains("secret")) return true;
    if ((el.style.webkitTextSecurity || "") === "disc") return true;
    try {
      return (getComputedStyle(el).webkitTextSecurity || "") === "disc";
    } catch (error) {
      return false;
    }
  }
  function secretValue(el) {
    const auto = (el.getAttribute("autocomplete") || "").toLowerCase();
    return covered(el) || auto === "current-password" || auto === "new-password" || auto === "one-time-code";
  }
  function ids() {
    if (!globalThis.__abIds || typeof globalThis.__abIds !== "object") globalThis.__abIds = {};
    return globalThis.__abIds;
  }
  function secrets() {
    if (!Array.isArray(globalThis.__abSecrets)) globalThis.__abSecrets = [];
    return globalThis.__abSecrets;
  }
  function remember(value) {
    const raw = String(value || "");
    if (!raw) return;
    const held = secrets();
    if (held.indexOf(raw) < 0) held.push(raw);
  }
  function knownSecret(value) {
    return secrets().indexOf(String(value || "")) >= 0;
  }
  function pathOf(el) {
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 8) {
      parts.push(node.tagName.toLowerCase());
      node = node.parentElement;
    }
    return parts.reverse().join("/");
  }
  function formKey(el) {
    const form = el.form || (el.closest ? el.closest("form") : null);
    if (!form) return "";
    return form.getAttribute("id") || form.getAttribute("name") || pathOf(form);
  }
  function accessName(el) {
    const aria = (el.getAttribute && el.getAttribute("aria-label")) || "";
    if (String(aria).trim()) return String(aria).trim().replace(/\s+/g, " ").slice(0, 120);
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") {
      const labelled = el.labels && el.labels.length ? el.labels[0] : (el.closest ? el.closest("label") : null);
      return String((labelled && labelled.innerText) || "").trim().replace(/\s+/g, " ").slice(0, 120);
    }
    const value = (el.getAttribute && el.getAttribute("value")) || "";
    return String(el.innerText || value || "").trim().replace(/\s+/g, " ").slice(0, 120);
  }
  function fingerprint(el) {
    return [
      (el.tagName || "").toLowerCase(),
      (el.getAttribute && el.getAttribute("role")) || "",
      accessName(el),
      formKey(el),
      pathOf(el),
    ].join("\u001f");
  }
  function stamp(el) {
    const id = (typeof crypto !== "undefined" && crypto.randomUUID) ? crypto.randomUUID() : String(Math.random()).slice(2);
    return id;
  }
  function assign(elements) {
    const map = ids();
    const groups = new Map();
    elements.forEach((el) => {
      const fp = fingerprint(el);
      const rows = groups.get(fp) || [];
      rows.push(el);
      groups.set(fp, rows);
    });
    return elements.map((el) => {
      const fp = fingerprint(el);
      const group = groups.get(fp) || [];
      if (group.length !== 1) {
        map[fp] = "*";
        el.removeAttribute("data-ab-ref");
        return "";
      }
      const known = map[fp];
      if (known === "*") {
        el.removeAttribute("data-ab-ref");
        return "";
      }
      if (known) {
        el.setAttribute("data-ab-ref", known);
        return known;
      }
      const held = el.getAttribute("data-ab-ref") || "";
      if (held && held !== "*") {
        map[fp] = held;
        return held;
      }
      const id = stamp(el);
      map[fp] = id;
      el.setAttribute("data-ab-ref", id);
      return id;
    });
  }
  function ours(el) {
    return Boolean(el.closest("#ab-banner, #ab-code-note"));
  }
  function labelText(el) {
    const labelEl = el.closest("label");
    if (!labelEl) return "";
    const parts = [];
    labelEl.childNodes.forEach((node) => {
      if (node.nodeType === Node.TEXT_NODE) parts.push(node.textContent || "");
    });
    return parts.join(" ").replace(/\s+/g, " ").trim();
  }
  document.querySelectorAll("input").forEach((el) => {
    if (ours(el) || !secretValue(el)) return;
    if (el.value) remember(el.value);
  });
  function masked(el) {
    const raw = el.value || "";
    if (secretValue(el) || (raw && knownSecret(raw))) return raw ? "••••" : "";
    return raw;
  }
  const forms = new Map();
  const regions = new Map();
  let formN = 0;
  let regionN = 0;
  function formId(el) {
    const form = el.closest("form");
    if (!form) return "";
    if (!forms.has(form)) forms.set(form, "f" + (++formN));
    return forms.get(form);
  }
  function regionId(el) {
    const region = el.closest("fieldset, section, [role='region'], [role='group']");
    if (!region) return "";
    if (!regions.has(region)) regions.set(region, "r" + (++regionN));
    return regions.get(region);
  }
  function lineOf(el) {
    const text = (el.innerText || "").replace(/\s+/g, " ").trim();
    if (!text) return null;
    const tag = el.tagName.toLowerCase();
    const link = el.querySelector("a");
    const linkText = link ? (link.innerText || "").replace(/\s+/g, " ").trim() : "";
    return {
      text,
      form: formId(el),
      region: regionId(el),
      in_table: tag === "td" || tag === "th" || Boolean(el.closest("table")),
      in_link: tag === "a" || (Boolean(link) && linkText === text),
      id: el.id || "",
    };
  }
  const headingEls = [...document.querySelectorAll("h1,h2,h3")].filter((el) => !ours(el) && (el.innerText || "").trim());
  const headingRefs = assign(headingEls);
  const headings = headingEls.map((el, index) => ({
    ref: headingRefs[index],
    text: (el.innerText || "").trim(),
  })).filter((row) => row.ref && row.text);
  const text = [...document.querySelectorAll("p,li")].filter((el) => !ours(el)).map((el) => (el.innerText || "").trim()).filter(Boolean);
  const cells = [...document.querySelectorAll("td,th")].filter((el) => !ours(el)).map((el) => (el.innerText || "").trim()).filter(Boolean);
  const skipType = { submit: 1, button: 1, image: 1, reset: 1, hidden: 1 };
  const fieldEls = [...document.querySelectorAll("input, textarea, select")].filter((el) => {
    if (ours(el)) return false;
    const tag = el.tagName.toLowerCase();
    return tag !== "input" || !skipType[(el.type || "text").toLowerCase()];
  });
  const fieldRefs = assign(fieldEls);
  const fields = fieldEls.map((el, index) => {
    const tag = el.tagName.toLowerCase();
    let type = covered(el) ? "password" : (el.type || "text").toLowerCase();
    let value = masked(el);
    let options;
    if (tag === "select") {
      type = "select";
      options = [...el.options].map((opt) => String(opt.text || "").replace(/\s+/g, " ").trim()).filter(Boolean);
      const picked = el.selectedOptions && el.selectedOptions.length ? el.selectedOptions[0] : el.options[0];
      value = picked ? String(picked.text || "").replace(/\s+/g, " ").trim() : "";
    } else if (tag === "textarea") {
      type = "textarea";
    }
    const row = {
      ref: fieldRefs[index],
      type,
      name: el.name || "",
      label: labelText(el),
      autocomplete: (el.getAttribute("autocomplete") || "").toLowerCase(),
      inputmode: (el.getAttribute("inputmode") || "").toLowerCase(),
      value,
      checked: !!el.checked,
      form: formId(el),
      region: regionId(el),
    };
    if (options) row.options = options;
    return row;
  }).filter((row) => row.ref);
  const buttonEls = [];
  document.querySelectorAll("a,button,input[type=submit],input[type=button],input[type=image],input[type=reset]").forEach((el) => {
    if (ours(el)) return;
    const tag = el.tagName.toLowerCase();
    const typ = (el.getAttribute("type") || (tag === "button" ? "submit" : "")).toLowerCase();
    const aria = el.getAttribute("aria-label") || "";
    const value = el.getAttribute("value") || "";
    const label = (el.innerText || value || aria || "").trim();
    if (!label) return;
    buttonEls.push(el);
  });
  const buttonRefs = assign(buttonEls);
  const buttons = [];
  buttonEls.forEach((el, index) => {
    const ref = buttonRefs[index];
    if (!ref) return;
    const tag = el.tagName.toLowerCase();
    const typ = (el.getAttribute("type") || (tag === "button" ? "submit" : "")).toLowerCase();
    const aria = el.getAttribute("aria-label") || "";
    const value = el.getAttribute("value") || "";
    const label = (el.innerText || value || aria || "").trim();
    const shown = (typ === "image" || typ === "submit") ? "submit" : (tag === "a" ? "" : typ);
    buttons.push({
      ref,
      text: label,
      type: shown,
      aria,
      value,
      role: el.getAttribute("role") || "",
      aria_pressed: el.getAttribute("aria-pressed") || "",
      aria_checked: el.getAttribute("aria-checked") || "",
      form: formId(el),
      region: regionId(el),
      describedby: el.getAttribute("aria-describedby") || "",
      labelledby: el.getAttribute("aria-labelledby") || "",
    });
  });
  const title = document.title || "";
  const blob = (title + " " + text.join(" ")).toLowerCase();
  const lines = [...document.querySelectorAll("p,li,td,th")].filter((el) => !ours(el)).map(lineOf).filter(Boolean);
  const frames = [...document.querySelectorAll("iframe")].filter((el) => !ours(el)).map((el) => {
    let host = "";
    try { host = new URL(el.src, location.href).hostname.toLowerCase(); } catch (err) { host = ""; }
    return { src: el.getAttribute("src") || "", host };
  });
  const cap = { headings: 40, text: 200, cells: 200, fields: 80, buttons: 200, lines: 200, frames: 20, options: 40, chars: 200 };
  let trimmed = false;
  function cutText(value) {
    const shown = String(value ?? "");
    if (shown.length <= cap.chars) return shown;
    trimmed = true;
    return shown.slice(0, cap.chars);
  }
  function cutList(rows, max) {
    if (!Array.isArray(rows)) return [];
    if (rows.length > max) {
      trimmed = true;
      return rows.slice(0, max);
    }
    return rows;
  }
  const keptHeadings = cutList(headings, cap.headings).map((row) => ({ ...row, text: cutText(row.text) }));
  const keptText = cutList(text, cap.text).map(cutText);
  const keptCells = cutList(cells, cap.cells).map(cutText);
  const keptFields = cutList(fields, cap.fields).map((row) => {
    const next = { ...row, label: cutText(row.label), value: cutText(row.value), name: cutText(row.name) };
    if (Array.isArray(row.options)) next.options = cutList(row.options, cap.options).map(cutText);
    return next;
  });
  const keptButtons = cutList(buttons, cap.buttons).map((row) => ({
    ...row,
    text: cutText(row.text),
    aria: cutText(row.aria),
    value: cutText(row.value),
  }));
  const keptLines = cutList(lines, cap.lines).map((row) => ({ ...row, text: cutText(row.text) }));
  const keptFrames = cutList(frames, cap.frames);
  const outlined = {
    title: cutText(title),
    headings: keptHeadings,
    text: keptText,
    cells: keptCells,
    fields: keptFields,
    buttons: keptButtons,
    lines: keptLines,
    frames: keptFrames,
    error: blob.includes("something went wrong") || title.toLowerCase() === "error",
  };
  if (trimmed) outlined.trimmed = true;
  return outlined;
}

export function actInPage(action, ref, text, role) {
  function ids() {
    if (!globalThis.__abIds || typeof globalThis.__abIds !== "object") globalThis.__abIds = {};
    return globalThis.__abIds;
  }
  function secrets() {
    if (!Array.isArray(globalThis.__abSecrets)) globalThis.__abSecrets = [];
    return globalThis.__abSecrets;
  }
  function remember(value) {
    const raw = String(value || "");
    if (!raw) return;
    const held = secrets();
    if (held.indexOf(raw) < 0) held.push(raw);
  }
  function pathOf(el) {
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 8) {
      parts.push(node.tagName.toLowerCase());
      node = node.parentElement;
    }
    return parts.reverse().join("/");
  }
  function formKey(el) {
    const form = el.form || (el.closest ? el.closest("form") : null);
    if (!form) return "";
    return form.getAttribute("id") || form.getAttribute("name") || pathOf(form);
  }
  function accessName(el) {
    const aria = (el.getAttribute && el.getAttribute("aria-label")) || "";
    if (String(aria).trim()) return String(aria).trim().replace(/\s+/g, " ").slice(0, 120);
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") {
      const labelled = el.labels && el.labels.length ? el.labels[0] : (el.closest ? el.closest("label") : null);
      return String((labelled && labelled.innerText) || "").trim().replace(/\s+/g, " ").slice(0, 120);
    }
    const value = (el.getAttribute && el.getAttribute("value")) || "";
    return String(el.innerText || value || "").trim().replace(/\s+/g, " ").slice(0, 120);
  }
  function fingerprint(el) {
    return [
      (el.tagName || "").toLowerCase(),
      (el.getAttribute && el.getAttribute("role")) || "",
      accessName(el),
      formKey(el),
      pathOf(el),
    ].join("\u001f");
  }
  function findRef(wanted) {
    const key = String(wanted || "");
    if (!key || key.length > 80 || key === "*") return null;
    const stamped = [];
    document.querySelectorAll("[data-ab-ref]").forEach((el) => {
      if (el.getAttribute("data-ab-ref") === key) stamped.push(el);
    });
    if (stamped.length === 1) return stamped[0];
    if (stamped.length > 1) return null;
    const map = ids();
    const nodes = document.querySelectorAll("a,button,input,select,textarea,h1,h2,h3");
    const hits = [];
    nodes.forEach((el) => {
      if (fingerprint(el) && map[fingerprint(el)] === key) hits.push(el);
    });
    if (hits.length !== 1) return null;
    const fp = fingerprint(hits[0]);
    let same = 0;
    nodes.forEach((el) => {
      if (fingerprint(el) === fp) same += 1;
    });
    if (same !== 1) {
      map[fp] = "*";
      return null;
    }
    hits[0].setAttribute("data-ab-ref", key);
    return hits[0];
  }
  function loginField(el) {
    const type = (el.type || "text").toLowerCase();
    const auto = (el.getAttribute("autocomplete") || "").toLowerCase();
    let masked = el.hasAttribute("data-secret") || el.classList.contains("secret") || (el.style.webkitTextSecurity || "") === "disc";
    if (!masked) {
      try {
        masked = (getComputedStyle(el).webkitTextSecurity || "") === "disc";
      } catch (error) {
        masked = false;
      }
    }
    if (type === "password" || masked || auto === "current-password" || auto === "new-password") return "password";
    if (type === "email" || auto === "username" || auto === "email") return "username";
    return "";
  }
  const el = findRef(ref);
  if (!el) return { ok: false, error: "missing" };
  if (action === "wait_code") {
    return { ok: true, filled: String(el.value || "").trim().length > 0 };
  }
  if (action === "type_secret") {
    const type = (el.type || "text").toLowerCase();
    const wanted = String(role || "");
    if (wanted === "password" && type !== "password") return { ok: false, error: "secret_field" };
    if (wanted === "username" && (type === "password" || type === "hidden")) return { ok: false, error: "secret_field" };
    if (!wanted && !loginField(el)) return { ok: false, error: "secret_field" };
    el.focus();
    el.value = String(text || "");
    remember(el.value);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    return { ok: true };
  }
  if (action === "type") {
    if ((el.type || "").toLowerCase() === "password") return { ok: false, error: "secret_field" };
    el.focus();
    el.value = String(text || "");
    el.dispatchEvent(new Event("input", { bubbles: true }));
    return { ok: true };
  }
  if (action === "select") {
    const wanted = String(text || "");
    const options = el.options ? [...el.options] : [];
    let match = null;
    for (const opt of options) {
      const shown = String(opt.text || opt.textContent || "").replace(/\s+/g, " ").trim();
      if (opt.value === wanted || shown === wanted) {
        match = opt;
        break;
      }
    }
    if (match) el.value = match.value;
    else if (!options.length) el.value = wanted;
    else return { ok: false, error: "missing" };
    if (typeof el.dispatchEvent === "function") el.dispatchEvent(new Event("change", { bubbles: true }));
    return { ok: true };
  }
  if (action === "press") {
    el.dispatchEvent(new KeyboardEvent("keydown", { key: String(text || ""), bubbles: true }));
    return { ok: true };
  }
  if (action === "scroll") {
    window.scrollBy(0, Number(text) || 240);
    return { ok: true };
  }
  if (action === "click") {
    el.click();
    return { ok: true };
  }
  return { ok: false, error: "unknown" };
}

export function bindRefInPage(ref) {
  function ids() {
    if (!globalThis.__abIds || typeof globalThis.__abIds !== "object") globalThis.__abIds = {};
    return globalThis.__abIds;
  }
  function pathOf(el) {
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 8) {
      parts.push(node.tagName.toLowerCase());
      node = node.parentElement;
    }
    return parts.reverse().join("/");
  }
  function formKey(el) {
    const form = el.form || (el.closest ? el.closest("form") : null);
    if (!form) return "";
    return form.getAttribute("id") || form.getAttribute("name") || pathOf(form);
  }
  function accessName(el) {
    const aria = (el.getAttribute && el.getAttribute("aria-label")) || "";
    if (String(aria).trim()) return String(aria).trim().replace(/\s+/g, " ").slice(0, 120);
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") {
      const labelled = el.labels && el.labels.length ? el.labels[0] : (el.closest ? el.closest("label") : null);
      return String((labelled && labelled.innerText) || "").trim().replace(/\s+/g, " ").slice(0, 120);
    }
    const value = (el.getAttribute && el.getAttribute("value")) || "";
    return String(el.innerText || value || "").trim().replace(/\s+/g, " ").slice(0, 120);
  }
  function fingerprint(el) {
    return [
      (el.tagName || "").toLowerCase(),
      (el.getAttribute && el.getAttribute("role")) || "",
      accessName(el),
      formKey(el),
      pathOf(el),
    ].join("\u001f");
  }
  function findRef(wanted) {
    const key = String(wanted || "");
    if (!key || key.length > 80 || key === "*") return null;
    const stamped = [];
    document.querySelectorAll("[data-ab-ref]").forEach((el) => {
      if (el.getAttribute("data-ab-ref") === key) stamped.push(el);
    });
    if (stamped.length === 1) return stamped[0];
    if (stamped.length > 1) return null;
    const map = ids();
    const nodes = document.querySelectorAll("a,button,input,select,textarea,h1,h2,h3");
    const hits = [];
    nodes.forEach((el) => {
      const fp = fingerprint(el);
      if (fp && map[fp] === key) hits.push(el);
    });
    if (hits.length !== 1) return null;
    const fp = fingerprint(hits[0]);
    let same = 0;
    nodes.forEach((el) => {
      if (fingerprint(el) === fp) same += 1;
    });
    if (same !== 1) {
      map[fp] = "*";
      return null;
    }
    hits[0].setAttribute("data-ab-ref", key);
    return hits[0];
  }
  return Boolean(findRef(ref));
}

export function noteTypedInPage(ref) {
  function covered(el) {
    const type = (el.type || "text").toLowerCase();
    if (type === "password" || el.hasAttribute("data-secret") || el.classList.contains("secret")) return true;
    if ((el.style.webkitTextSecurity || "") === "disc") return true;
    try {
      return (getComputedStyle(el).webkitTextSecurity || "") === "disc";
    } catch (error) {
      return false;
    }
  }
  function secretValue(el) {
    const auto = (el.getAttribute("autocomplete") || "").toLowerCase();
    return covered(el) || auto === "current-password" || auto === "new-password" || auto === "one-time-code";
  }
  function ids() {
    if (!globalThis.__abIds || typeof globalThis.__abIds !== "object") globalThis.__abIds = {};
    return globalThis.__abIds;
  }
  function secrets() {
    if (!Array.isArray(globalThis.__abSecrets)) globalThis.__abSecrets = [];
    return globalThis.__abSecrets;
  }
  function remember(value) {
    const raw = String(value || "");
    if (!raw) return;
    const held = secrets();
    if (held.indexOf(raw) < 0) held.push(raw);
  }
  function pathOf(el) {
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 8) {
      parts.push(node.tagName.toLowerCase());
      node = node.parentElement;
    }
    return parts.reverse().join("/");
  }
  function formKey(el) {
    const form = el.form || (el.closest ? el.closest("form") : null);
    if (!form) return "";
    return form.getAttribute("id") || form.getAttribute("name") || pathOf(form);
  }
  function accessName(el) {
    const aria = (el.getAttribute && el.getAttribute("aria-label")) || "";
    if (String(aria).trim()) return String(aria).trim().replace(/\s+/g, " ").slice(0, 120);
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") {
      const labelled = el.labels && el.labels.length ? el.labels[0] : (el.closest ? el.closest("label") : null);
      return String((labelled && labelled.innerText) || "").trim().replace(/\s+/g, " ").slice(0, 120);
    }
    const value = (el.getAttribute && el.getAttribute("value")) || "";
    return String(el.innerText || value || "").trim().replace(/\s+/g, " ").slice(0, 120);
  }
  function fingerprint(el) {
    return [
      (el.tagName || "").toLowerCase(),
      (el.getAttribute && el.getAttribute("role")) || "",
      accessName(el),
      formKey(el),
      pathOf(el),
    ].join("\u001f");
  }
  function findRef(wanted) {
    const key = String(wanted || "");
    if (!key || key.length > 80 || key === "*") return null;
    const stamped = [];
    document.querySelectorAll("[data-ab-ref]").forEach((el) => {
      if (el.getAttribute("data-ab-ref") === key) stamped.push(el);
    });
    if (stamped.length === 1) return stamped[0];
    if (stamped.length > 1) return null;
    const map = ids();
    const nodes = document.querySelectorAll("a,button,input,select,textarea,h1,h2,h3");
    const hits = [];
    nodes.forEach((el) => {
      const fp = fingerprint(el);
      if (fp && map[fp] === key) hits.push(el);
    });
    if (hits.length !== 1) return null;
    const fp = fingerprint(hits[0]);
    let same = 0;
    nodes.forEach((el) => {
      if (fingerprint(el) === fp) same += 1;
    });
    if (same !== 1) {
      map[fp] = "*";
      return null;
    }
    hits[0].setAttribute("data-ab-ref", key);
    return hits[0];
  }
  const el = findRef(ref);
  if (!el) return false;
  if (secretValue(el)) {
    remember(el.value);
  }
  return true;
}

export function fieldFilled(ref) {
  function ids() {
    if (!globalThis.__abIds || typeof globalThis.__abIds !== "object") globalThis.__abIds = {};
    return globalThis.__abIds;
  }
  function pathOf(el) {
    const parts = [];
    let node = el;
    while (node && node.nodeType === 1 && parts.length < 8) {
      parts.push(node.tagName.toLowerCase());
      node = node.parentElement;
    }
    return parts.reverse().join("/");
  }
  function formKey(el) {
    const form = el.form || (el.closest ? el.closest("form") : null);
    if (!form) return "";
    return form.getAttribute("id") || form.getAttribute("name") || pathOf(form);
  }
  function accessName(el) {
    const aria = (el.getAttribute && el.getAttribute("aria-label")) || "";
    if (String(aria).trim()) return String(aria).trim().replace(/\s+/g, " ").slice(0, 120);
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "input" || tag === "textarea" || tag === "select") {
      const labelled = el.labels && el.labels.length ? el.labels[0] : (el.closest ? el.closest("label") : null);
      return String((labelled && labelled.innerText) || "").trim().replace(/\s+/g, " ").slice(0, 120);
    }
    const value = (el.getAttribute && el.getAttribute("value")) || "";
    return String(el.innerText || value || "").trim().replace(/\s+/g, " ").slice(0, 120);
  }
  function fingerprint(el) {
    return [
      (el.tagName || "").toLowerCase(),
      (el.getAttribute && el.getAttribute("role")) || "",
      accessName(el),
      formKey(el),
      pathOf(el),
    ].join("\u001f");
  }
  function findRef(wanted) {
    const key = String(wanted || "");
    if (!key || key.length > 80 || key === "*") return null;
    const stamped = [];
    document.querySelectorAll("[data-ab-ref]").forEach((el) => {
      if (el.getAttribute("data-ab-ref") === key) stamped.push(el);
    });
    if (stamped.length === 1) return stamped[0];
    if (stamped.length > 1) return null;
    const map = ids();
    const nodes = document.querySelectorAll("a,button,input,select,textarea,h1,h2,h3");
    const hits = [];
    nodes.forEach((el) => {
      const fp = fingerprint(el);
      if (fp && map[fp] === key) hits.push(el);
    });
    if (hits.length !== 1) return null;
    const fp = fingerprint(hits[0]);
    let same = 0;
    nodes.forEach((el) => {
      if (fingerprint(el) === fp) same += 1;
    });
    if (same !== 1) {
      map[fp] = "*";
      return null;
    }
    hits[0].setAttribute("data-ab-ref", key);
    return hits[0];
  }
  const el = findRef(ref);
  if (!el) return false;
  return String(el.value || "").trim().length > 0;
}

export function modelInPage() {
  const included = {
    button: 1, link: 1, textbox: 1, checkbox: 1, radio: 1, combobox: 1, heading: 1,
    cell: 1, rowheader: 1, columnheader: 1, term: 1, definition: 1, img: 1, iframe: 1,
    group: 1, switch: 1,
  };
  const checkable = { checkbox: 1, radio: 1, switch: 1 };
  const valued = { textbox: 1, combobox: 1 };
  const requireable = { textbox: 1, checkbox: 1, radio: 1, combobox: 1 };
  const landmarks = { main: 1, navigation: 1, banner: 1, contentinfo: 1, region: 1 };

  function clean(text) {
    return String(text || "").replace(/\s+/g, " ").trim();
  }
  function digit(text) {
    return /\d/.test(String(text || ""));
  }
  function ours(el) {
    return Boolean(el.closest && el.closest("#ab-banner, #ab-code-note"));
  }
  function roleOf(el) {
    const explicit = clean(el.getAttribute && el.getAttribute("role")).toLowerCase();
    if (explicit) return explicit;
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "a" && el.hasAttribute("href")) return "link";
    if (tag === "button") return "button";
    if (tag === "textarea") return "textbox";
    if (tag === "select") return "combobox";
    if (/^h[1-6]$/.test(tag)) return "heading";
    if (tag === "td") return "cell";
    if (tag === "th") {
      const scope = (el.getAttribute("scope") || "").toLowerCase();
      if (scope === "col" || scope === "colgroup") return "columnheader";
      return "rowheader";
    }
    if (tag === "dt") return "term";
    if (tag === "dd") return "definition";
    if (tag === "img") return "img";
    if (tag === "iframe") return "iframe";
    if (tag === "fieldset") return "group";
    if (tag === "main") return "main";
    if (tag === "nav") return "navigation";
    if (tag === "header") return "banner";
    if (tag === "footer") return "contentinfo";
    if (tag !== "input") return "";
    const kind = (el.type || "text").toLowerCase();
    if (kind === "checkbox") return "checkbox";
    if (kind === "radio") return "radio";
    if (kind === "button" || kind === "submit" || kind === "reset" || kind === "image") return "button";
    if (kind === "hidden") return "";
    return "textbox";
  }
  function nameOf(el) {
    const aria = clean(el.getAttribute && el.getAttribute("aria-label"));
    if (aria) return aria.slice(0, 120);
    const labelled = clean(el.getAttribute && el.getAttribute("aria-labelledby"));
    if (labelled) {
      const parts = [];
      labelled.split(/\s+/).forEach((id) => {
        const node = el.ownerDocument.getElementById(id);
        if (node) parts.push(clean(node.innerText || node.textContent || ""));
      });
      if (parts.length) return clean(parts.join(" ")).slice(0, 120);
    }
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "fieldset") {
      const legend = el.querySelector("legend");
      return clean(legend ? (legend.innerText || legend.textContent || "") : "").slice(0, 120);
    }
    if (tag === "input" || tag === "textarea" || tag === "select") {
      const kind = (el.getAttribute("type") || "").toLowerCase();
      if (tag === "input" && (kind === "button" || kind === "submit" || kind === "reset" || kind === "image")) {
        return clean(el.getAttribute("value") || el.getAttribute("alt") || "").slice(0, 120);
      }
      const label = el.labels && el.labels.length ? el.labels[0] : null;
      if (label) {
        let text = "";
        label.childNodes.forEach((node) => {
          if (node.nodeType === 3) text += node.textContent || "";
        });
        text = clean(text);
        if (text) return text.slice(0, 120);
      }
    }
    if (tag === "iframe") return clean(el.getAttribute("title") || "").slice(0, 120);
    if (tag === "img") return clean(el.getAttribute("alt") || "").slice(0, 120);
    return clean(el.innerText || el.textContent || "").slice(0, 120);
  }
  function formOf(el) {
    const form = el.form || (el.closest ? el.closest("form") : null);
    if (!form) return "";
    return form.getAttribute("id") || form.getAttribute("name") || "";
  }
  function checkedOf(el, role) {
    if (!checkable[role]) return null;
    if (el.checked) return true;
    return (el.getAttribute("aria-checked") || "").toLowerCase() === "true";
  }
  function requiredOf(el, role) {
    if (!requireable[role]) return false;
    if (el.required) return true;
    return (el.getAttribute("aria-required") || "").toLowerCase() === "true";
  }
  function valueOf(el, role) {
    if (!valued[role]) return "";
    return String(el.value || "");
  }
  function blank(el, role, name, region, heading, amount) {
    return {
      ref: "",
      role,
      name: name.slice(0, 120),
      value: valueOf(el, role),
      checked: checkedOf(el, role),
      required: requiredOf(el, role),
      form: formOf(el),
      region,
      heading: role === "heading" ? "" : heading,
      amount_label: amount,
    };
  }
  function emit(el, region, heading, out, locked, rowheader, term) {
    if (!el || el.nodeType !== 1 || ours(el)) return;
    const tag = (el.tagName || "").toLowerCase();
    if (tag === "script" || tag === "style") return;
    const role = roleOf(el);
    const name = role ? nameOf(el) : "";
    if (included[role] && (name || role === "iframe")) {
      let amount = "";
      if (role === "cell" && digit(name) && rowheader) amount = rowheader;
      if (role === "definition" && digit(name) && term) amount = term;
      out.push(blank(el, role, name, region, heading, amount));
    }
    if (role === "iframe") {
      let doc = null;
      try { doc = el.contentDocument; } catch (err) { doc = null; }
      if (doc && doc.body) walk(doc.body, name, "", out, true);
      return;
    }
    let childRegion = region;
    if (role === "group") childRegion = name || region;
    else if (!locked && landmarks[role]) {
      const named = clean(el.getAttribute("aria-label")) || clean(el.getAttribute("aria-labelledby"));
      childRegion = named ? (name || role) : role;
    }
    const childHeading = role === "heading" ? name : heading;
    walk(el, childRegion, childHeading, out, locked);
  }
  function walk(parent, region, heading, out, locked) {
    let term = "";
    let current = heading;
    const children = parent ? parent.children : [];
    for (let index = 0; index < children.length; index += 1) {
      const el = children[index];
      if (!el || el.nodeType !== 1 || ours(el)) continue;
      const tag = (el.tagName || "").toLowerCase();
      if (tag === "script" || tag === "style") continue;
      if (tag === "tr") {
        let header = "";
        for (let cell = 0; cell < el.children.length; cell += 1) {
          const child = el.children[cell];
          if (roleOf(child) === "rowheader") header = nameOf(child);
          emit(child, region, current, out, locked, header, term);
        }
        continue;
      }
      const role = roleOf(el);
      const name = role ? nameOf(el) : "";
      emit(el, region, current, out, locked, "", term);
      if (role === "term") term = name;
      if (role === "heading") current = name;
    }
  }
  const elements = [];
  walk(document.body, "", "", elements, false);
  const keys = elements.map((el) => [el.role, el.name, el.form, el.region].join("\n"));
  const counts = {};
  keys.forEach((key) => { counts[key] = (counts[key] || 0) + 1; });
  const seen = {};
  elements.forEach((el, index) => {
    const key = keys[index];
    if (counts[key] === 1) {
      el.ref = key;
      return;
    }
    seen[key] = (seen[key] || 0) + 1;
    el.ref = key + "\n" + String(seen[key]);
  });
  return { elements };
}
