"""Turn a page model into the one shape the pay and form checks read.

An outline that already has fields or buttons is left as it is.
A model is the element list from betty_browser.page_model.
"""

from __future__ import annotations


_OUTLINE_KEYS = ("buttons", "fields", "text", "lines", "cells", "frames")


def present(page: dict | None) -> dict:
    """The page the pay checks read. A model becomes buttons, fields, lines, and frames."""
    if not isinstance(page, dict):
        return {}
    if any(page.get(key) for key in _OUTLINE_KEYS):
        return page
    elements = page.get("elements")
    if not isinstance(elements, list):
        model = page.get("model")
        elements = model.get("elements") if isinstance(model, dict) else None
    if not isinstance(elements, list):
        return page
    built = _from_elements(elements)
    for key in ("host", "url", "title"):
        if page.get(key) and not built.get(key):
            built[key] = page[key]
    return built


def _from_elements(elements: list) -> dict:
    buttons = []
    fields = []
    lines = []
    text = []
    cells = []
    headings = []
    frames = []
    for el in elements:
        if not isinstance(el, dict):
            continue
        role = str(el.get("role") or "")
        name = str(el.get("name") or "")
        ref = str(el.get("ref") or "")
        form = str(el.get("form") or "")
        region = str(el.get("region") or "")
        if role in {"button", "switch", "link"}:
            buttons.append(_button(el, role, name, ref, form, region))
            continue
        if role in {"textbox", "checkbox", "radio", "combobox"}:
            fields.append(_field(el, role, name, ref, form, region))
            if role == "textbox" and str(el.get("value") or "").strip():
                shown = _line(f"{name} {el.get('value') or ''}", form, region, False)
                lines.append(shown)
                text.append(shown["text"])
            continue
        if role == "heading" and name:
            headings.append({"ref": ref, "text": name})
            continue
        if role in {"cell", "definition"} and name:
            label = str(el.get("amount_label") or "")
            shown = f"{label} {name}".strip() if label else name
            lines.append(_line(shown, form, region, role == "cell"))
            if role == "cell":
                cells.append(name)
            else:
                text.append(shown)
            continue
        if role == "iframe":
            host = name if "." in name else ""
            frames.append({"src": "", "host": host, "region": region})
    title = headings[0]["text"] if headings else ""
    return {
        "title": title,
        "host": "",
        "url": "",
        "headings": headings,
        "text": text,
        "cells": cells,
        "fields": fields,
        "buttons": buttons,
        "lines": lines,
        "frames": frames,
    }


def _button(el: dict, role: str, name: str, ref: str, form: str, region: str) -> dict:
    checked = el.get("checked")
    pressed = ""
    if role == "switch" and isinstance(checked, bool):
        pressed = "true" if checked else "false"
    return {
        "ref": ref,
        "text": name,
        "type": "" if role == "link" else ("button" if role == "switch" else "submit"),
        "aria": "",
        "value": "",
        "role": "" if role == "link" else role,
        "aria_pressed": pressed,
        "aria_checked": pressed,
        "form": form,
        "region": region,
        "checked": checked if isinstance(checked, bool) else None,
    }


def _field(el: dict, role: str, name: str, ref: str, form: str, region: str) -> dict:
    kind = {"textbox": "text", "checkbox": "checkbox", "radio": "radio", "combobox": "select-one"}[role]
    checked = el.get("checked")
    return {
        "ref": ref,
        "type": kind,
        "name": name,
        "label": name,
        "autocomplete": str(el.get("autocomplete") or ""),
        "inputmode": "",
        "value": str(el.get("value") or ""),
        "checked": bool(checked) if isinstance(checked, bool) else False,
        "form": form,
        "region": region,
    }


def _line(text: str, form: str, region: str, in_table: bool) -> dict:
    return {
        "text": " ".join(str(text or "").split()),
        "form": form,
        "region": region,
        "in_table": in_table,
        "in_link": False,
        "id": "",
    }
