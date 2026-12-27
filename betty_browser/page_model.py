"""One page model. Playwright and the add-on both produce this shape.

A ref is role, accessible name, form, and region. It is not a node id.
Two elements that share that key get a document-order suffix.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from pathlib import Path

SCHEMA_PATH = Path(__file__).with_name("page_model.schema.json")

INCLUDED = frozenset({
    "button", "link", "textbox", "checkbox", "radio", "combobox", "heading",
    "cell", "rowheader", "columnheader", "term", "definition", "img", "iframe",
    "group", "switch",
})
CHECKABLE = frozenset({"checkbox", "radio", "switch"})
VALUED = frozenset({"textbox", "combobox"})
REQUIREABLE = frozenset({"textbox", "checkbox", "radio", "combobox"})
LANDMARKS = frozenset({"main", "navigation", "banner", "contentinfo", "region", "complementary"})
KEYS = (
    "ref", "role", "name", "value", "checked", "required",
    "form", "region", "heading", "amount_label",
)

_LINE = re.compile(
    r"^(?P<indent> *)- (?P<role>[A-Za-z0-9]+)"
    r"(?: \"(?P<qname>(?:\\.|[^\"])*)\")?"
    r"(?P<attrs>(?: \[[^\]]+\])*)"
    r"(?::(?P<rest>.*))?$"
)
_VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "source", "track", "wbr",
})
_FORM_JS = """el => {
  const form = el.form || (el.closest ? el.closest("form") : null);
  if (!form) return "";
  return form.getAttribute("id") || form.getAttribute("name") || "";
}"""


@dataclass
class PageElement:
    ref: str
    role: str
    name: str
    value: str
    checked: bool | None
    required: bool
    form: str
    region: str
    heading: str
    amount_label: str


@dataclass
class PageModel:
    elements: list[PageElement]

    def as_dict(self) -> dict:
        return {"elements": [asdict(el) for el in self.elements]}


def clean(text: str) -> str:
    return " ".join(str(text or "").split())


def _digit(text: str) -> bool:
    return any(ch.isdigit() for ch in text)


def _blank(role: str, name: str, value: str, checked, required: bool, form: str, region: str, heading: str, amount: str) -> dict:
    return {
        "ref": "",
        "role": role,
        "name": name[:120],
        "value": value if role in VALUED else "",
        "checked": checked if role in CHECKABLE else None,
        "required": bool(required) if role in REQUIREABLE else False,
        "form": form,
        "region": region,
        "heading": "" if role == "heading" else heading,
        "amount_label": amount,
    }


def assign_refs(elements: list[dict]) -> None:
    keys = [
        "\n".join((el["role"], el["name"], el["form"], el["region"]))
        for el in elements
    ]
    counts: dict[str, int] = {}
    for key in keys:
        counts[key] = counts.get(key, 0) + 1
    seen: dict[str, int] = {}
    for el, key in zip(elements, keys):
        if counts[key] == 1:
            el["ref"] = key
            continue
        seen[key] = seen.get(key, 0) + 1
        el["ref"] = key + "\n" + str(seen[key])


def model_matches_schema(data: dict) -> bool:
    if not isinstance(data, dict) or set(data) != {"elements"}:
        return False
    rows = data["elements"]
    if not isinstance(rows, list):
        return False
    for row in rows:
        if not isinstance(row, dict) or set(row) != set(KEYS):
            return False
        for key in KEYS:
            if key in {"checked", "required"}:
                continue
            if not isinstance(row[key], str):
                return False
        if not isinstance(row["required"], bool):
            return False
        if row["checked"] is not None and not isinstance(row["checked"], bool):
            return False
        if row["role"] not in INCLUDED:
            return False
    raw = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    listed = raw["properties"]["elements"]["items"]["required"]
    return list(listed) == list(KEYS)


def _finish(elements: list[dict]) -> PageModel:
    assign_refs(elements)
    for el in elements:
        el.pop("_frame", None)
    return PageModel(elements=[PageElement(**el) for el in elements])


def _parse_snapshot(text: str) -> list[dict]:
    rows = []
    for raw in (text or "").splitlines():
        if not raw.strip():
            continue
        matched = _LINE.match(raw.rstrip())
        if not matched:
            continue
        name = (matched.group("qname") or "").replace('\\"', '"')
        attrs = matched.group("attrs") or ""
        rest = matched.group("rest")
        value = ""
        if rest is not None:
            body = rest.strip()
            if body and not name:
                name = body
            elif body:
                value = body
        checked = None
        if "[checked=false]" in attrs or "[checked=mixed]" in attrs:
            checked = False
        elif "[checked]" in attrs or "[checked=true]" in attrs:
            checked = True
        rows.append({
            "indent": len(matched.group("indent")),
            "role": matched.group("role"),
            "name": clean(name),
            "value": clean(value),
            "required": "[required]" in attrs or "[required=true]" in attrs,
            "checked": checked,
            "children": [],
        })
    root = {"indent": -1, "children": []}
    stack = [root]
    for row in rows:
        while stack[-1]["indent"] >= row["indent"]:
            stack.pop()
        stack[-1]["children"].append(row)
        stack.append(row)
    return root["children"]


def _patch_iframes(nodes: list[dict], titles: list[str]) -> None:
    index = 0

    def walk(items: list[dict]) -> None:
        nonlocal index
        for node in items:
            if node["role"] == "iframe" and not node["name"] and index < len(titles):
                node["name"] = titles[index]
                index += 1
            walk(node["children"])

    walk(nodes)


def _walk_snapshot(nodes, region, heading, out, force, frame, rowheader) -> None:
    term = ""
    current = heading
    for node in nodes:
        role = node["role"]
        name = node["name"]
        if role == "row":
            header = ""
            for child in node["children"]:
                if child["role"] == "rowheader":
                    header = child["name"]
                _walk_snapshot([child], region, current, out, force, frame, header)
            continue
        if role in INCLUDED and (name or role == "iframe"):
            amount = ""
            if role == "cell" and _digit(name) and rowheader:
                amount = rowheader
            if role == "definition" and _digit(name) and term:
                amount = term
            checked = None
            if role in CHECKABLE:
                checked = bool(node["checked"])
            out.append(_blank(
                role, name, node["value"], checked, node["required"], "", region, current, amount,
            ))
            out[-1]["_frame"] = frame
        if role == "term":
            term = name
        if role == "heading":
            current = name
        child_region = region
        if role in LANDMARKS and force is None:
            child_region = name or role
        elif role == "group":
            child_region = name or region
        child_heading = current
        if node["children"]:
            _walk_snapshot(node["children"], child_region, child_heading, out, force, frame, rowheader)


def elements_from_snapshot(text: str, *, iframe_names: list[str] | None = None, force_region: str | None = None, frame: str = "") -> list[dict]:
    nodes = _parse_snapshot(text)
    if iframe_names:
        _patch_iframes(nodes, iframe_names)
    region = "" if force_region is None else force_region
    out: list[dict] = []
    _walk_snapshot(nodes, region, "", out, force_region, frame, "")
    return out


def _iframe_titles(page) -> list[str]:
    return page.evaluate("""() => [...document.querySelectorAll("iframe")].map((el) =>
      (el.getAttribute("aria-label") || el.getAttribute("title") || "").replace(/\\s+/g, " ").trim()
    )""")


def _frame_label(frame) -> str:
    try:
        owner = frame.frame_element()
    except Exception:
        return ""
    return clean(owner.get_attribute("aria-label") or owner.get_attribute("title") or "")


def _frame_named(page, title: str):
    for frame in page.frames:
        if frame == page.main_frame:
            continue
        label = _frame_label(frame)
        if label == title:
            return frame
    return None


def _locator(page, role: str, name: str, region: str):
    if region in LANDMARKS:
        return page.get_by_role(region).get_by_role(role, name=name, exact=True)
    framed = _frame_named(page, region) if region else None
    if framed is not None:
        return framed.get_by_role(role, name=name, exact=True)
    if region:
        return page.get_by_role("group", name=region, exact=True).get_by_role(role, name=name, exact=True)
    return page.get_by_role(role, name=name, exact=True)


def _read_form(locator) -> str:
    try:
        if locator.count() != 1:
            return ""
        return locator.evaluate(_FORM_JS) or ""
    except Exception:
        return ""


def _iframe_form(page, name: str) -> str:
    try:
        return page.evaluate("""(wanted) => {
          const el = [...document.querySelectorAll("iframe")].find((node) => {
            const title = (node.getAttribute("aria-label") || node.getAttribute("title") || "").replace(/\\s+/g, " ").trim();
            return title === wanted;
          });
          if (!el) return "";
          const form = el.closest("form");
          if (!form) return "";
          return form.getAttribute("id") || form.getAttribute("name") || "";
        }""", name) or ""
    except Exception:
        return ""


def _attach_forms(page, elements: list[dict]) -> None:
    for el in elements:
        frame_name = el.get("_frame") or ""
        if el["role"] == "iframe":
            el["form"] = _iframe_form(page, el["name"])
            continue
        if frame_name:
            frame = _frame_named(page, frame_name)
            locator = frame.get_by_role(el["role"], name=el["name"], exact=True) if frame is not None else None
        else:
            locator = _locator(page, el["role"], el["name"], el["region"])
        el["form"] = _read_form(locator) if locator is not None else ""


def model_from_playwright(page) -> PageModel:
    titles = [clean(item) for item in _iframe_titles(page)]
    elements = elements_from_snapshot(page.locator("body").aria_snapshot(), iframe_names=titles)
    frames = [frame for frame in page.frames if frame != page.main_frame]
    merged: list[dict] = []
    index = 0
    for el in elements:
        merged.append(el)
        if el["role"] != "iframe":
            continue
        if index >= len(frames):
            continue
        frame = frames[index]
        index += 1
        try:
            owner = frame.frame_element()
            title = clean(owner.get_attribute("aria-label") or owner.get_attribute("title") or "")
            inner = elements_from_snapshot(
                frame.locator("body").aria_snapshot(),
                force_region=title,
                frame=title,
            )
        except Exception:
            inner = []
        merged.extend(inner)
    _attach_forms(page, merged)
    return _finish(merged)


def locate(page, ref: str):
    """The role and name inside the ref's region. None unless that is one element."""
    parts = str(ref or "").split("\n")
    if len(parts) < 4:
        return None
    role, name, form, region = parts[0], parts[1], parts[2], parts[3]
    if role == "iframe":
        return None
    locator = _locator(page, role, name, region)
    try:
        if locator.count() != 1:
            return None
        if (_read_form(locator) or "") != form:
            return None
    except Exception:
        return None
    return locator


class _Node:
    def __init__(self, tag: str, attrs: dict):
        self.tag = tag
        self.attrs = attrs
        self.parent = None
        self.children: list[_Node] = []
        self.text_parts: list[str] = []

    def inner_text(self) -> str:
        parts = list(self.text_parts)
        for child in self.children:
            parts.append(child.inner_text())
        return clean(" ".join(parts))


class _DomParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node("", {})
        self.stack = [self.root]
        self.skip = ""

    def handle_starttag(self, tag, attrs):
        if self.skip:
            return
        node = _Node(tag.lower(), {key.lower(): value or "" for key, value in attrs})
        node.parent = self.stack[-1]
        self.stack[-1].children.append(node)
        if node.tag in {"script", "style"}:
            self.skip = node.tag
            return
        if node.tag not in _VOID:
            self.stack.append(node)

    def handle_endtag(self, tag):
        tag = tag.lower()
        if self.skip:
            if tag == self.skip:
                self.skip = ""
            return
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if self.skip or not data:
            return
        self.stack[-1].text_parts.append(data)


def _parse_html(html: str) -> _Node:
    parser = _DomParser()
    parser.feed(html or "")
    parser.close()
    return parser.root


def _find_id(node: _Node, wanted: str) -> _Node | None:
    if node.attrs.get("id") == wanted:
        return node
    for child in node.children:
        found = _find_id(child, wanted)
        if found is not None:
            return found
    return None


def _role_of(node: _Node) -> str:
    explicit = clean(node.attrs.get("role") or "").lower()
    if explicit:
        return explicit
    tag = node.tag
    if tag == "a" and "href" in node.attrs:
        return "link"
    if tag == "button":
        return "button"
    if tag == "textarea":
        return "textbox"
    if tag == "select":
        return "combobox"
    if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        return "heading"
    if tag == "td":
        return "cell"
    if tag == "th":
        scope = (node.attrs.get("scope") or "").lower()
        if scope in {"col", "colgroup"}:
            return "columnheader"
        return "rowheader"
    if tag == "dt":
        return "term"
    if tag == "dd":
        return "definition"
    if tag == "img":
        return "img"
    if tag == "iframe":
        return "iframe"
    if tag == "fieldset":
        return "group"
    if tag == "main":
        return "main"
    if tag == "nav":
        return "navigation"
    if tag == "header":
        return "banner"
    if tag == "footer":
        return "contentinfo"
    if tag == "aside":
        return "complementary"
    if tag == "section" and (clean(node.attrs.get("aria-label") or "") or clean(node.attrs.get("aria-labelledby") or "")):
        return "region"
    if tag != "input":
        return ""
    kind = (node.attrs.get("type") or "text").lower()
    if kind == "checkbox":
        return "checkbox"
    if kind == "radio":
        return "radio"
    if kind in {"button", "submit", "reset", "image"}:
        return "button"
    if kind == "hidden":
        return ""
    return "textbox"


def _name_of(node: _Node) -> str:
    aria = clean(node.attrs.get("aria-label") or "")
    if aria:
        return aria
    labelled = clean(node.attrs.get("aria-labelledby") or "")
    if labelled:
        root = node
        while root.parent is not None:
            root = root.parent
        parts = []
        for id_ in labelled.split():
            found = _find_id(root, id_)
            if found is not None:
                parts.append(found.inner_text())
        if parts:
            return clean(" ".join(parts))
    tag = node.tag
    if tag == "fieldset":
        for child in node.children:
            if child.tag == "legend":
                return clean(child.inner_text())
        return ""
    if tag in {"input", "textarea", "select"}:
        kind = (node.attrs.get("type") or "").lower()
        if tag == "input" and kind in {"button", "submit", "reset", "image"}:
            return clean(node.attrs.get("value") or node.attrs.get("alt") or "")
        if node.parent is not None and node.parent.tag == "label":
            return clean(" ".join(node.parent.text_parts))
        id_ = node.attrs.get("id") or ""
        if id_ and node.parent is not None:
            root = node
            while root.parent is not None:
                root = root.parent
            label = _find_for(root, id_)
            if label is not None:
                return clean(" ".join(label.text_parts))
    if tag == "iframe":
        return clean(node.attrs.get("aria-label") or node.attrs.get("title") or "")
    if tag == "img":
        return clean(node.attrs.get("alt") or "")
    if tag == "input":
        return clean(node.attrs.get("value") or node.attrs.get("alt") or "")
    return node.inner_text()


def _find_for(node: _Node, wanted: str) -> _Node | None:
    if node.tag == "label" and node.attrs.get("for") == wanted:
        return node
    for child in node.children:
        found = _find_for(child, wanted)
        if found is not None:
            return found
    return None


def _form_of(node: _Node) -> str:
    current = node.parent
    while current is not None:
        if current.tag == "form":
            return current.attrs.get("id") or current.attrs.get("name") or ""
        current = current.parent
    return ""


def _checked_of(node: _Node, role: str):
    if role not in CHECKABLE:
        return None
    if "checked" in node.attrs:
        return True
    aria = (node.attrs.get("aria-checked") or "").lower()
    if aria == "true":
        return True
    return False


def _required_of(node: _Node) -> bool:
    if "required" in node.attrs:
        return True
    return (node.attrs.get("aria-required") or "").lower() == "true"


def _value_of(node: _Node, role: str) -> str:
    if role not in VALUED:
        return ""
    if node.tag == "textarea":
        return clean("".join(node.text_parts))
    return node.attrs.get("value") or ""


def _walk_html(parent: _Node, region: str, heading: str, out: list[dict], locked: bool) -> None:
    term = ""
    current = heading
    for node in parent.children:
        if node.tag in {"script", "style"}:
            continue
        if node.tag == "tr":
            header = ""
            for cell in node.children:
                if _role_of(cell) == "rowheader":
                    header = _name_of(cell)
                _emit_html(cell, region, current, out, locked, header, term)
            continue
        role = _role_of(node)
        name = _name_of(node) if role else ""
        _emit_html(node, region, current, out, locked, "", term)
        if role == "term":
            term = name
        if role == "heading":
            current = name


def _emit_html(node: _Node, region: str, heading: str, out: list[dict], locked: bool, rowheader: str, term: str) -> None:
    role = _role_of(node)
    name = _name_of(node) if role else ""
    if role in INCLUDED and (name or role == "iframe"):
        amount = ""
        if role == "cell" and _digit(name) and rowheader:
            amount = rowheader
        if role == "definition" and _digit(name) and term:
            amount = term
        out.append(_blank(
            role, name, _value_of(node, role), _checked_of(node, role),
            _required_of(node), _form_of(node), region, heading, amount,
        ))
    if role == "iframe":
        srcdoc = node.attrs.get("srcdoc") or ""
        if srcdoc:
            _walk_html(_parse_html(srcdoc), name, "", out, True)
        return
    child_region = region
    if role == "group":
        child_region = name or region
    elif not locked and role in LANDMARKS:
        named = clean(node.attrs.get("aria-label") or "") or clean(node.attrs.get("aria-labelledby") or "")
        child_region = name if named else role
    child_heading = name if role == "heading" else heading
    _walk_html(node, child_region, child_heading, out, locked)


def model_from_html(html: str) -> PageModel:
    elements: list[dict] = []
    _walk_html(_parse_html(html), "", "", elements, False)
    return _finish(elements)
