"""Page drivers. The HTML driver is for tests. Production uses Chromium."""

from __future__ import annotations

import json
import logging
import os
import queue
import re
import secrets
import struct
import threading
import zlib
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urljoin

import httpx

from betty_browser.page_model import locate, model_from_html, model_from_playwright
from hosts import page_host, private_host, same_site
from outlinecap import bound_outline


def _site_host(value: str) -> str:
    return page_host(value)


def private_allowed(host: str) -> bool:
    """A private address opens only when the operator named it or turned the switch on."""
    name = page_host(host)
    if not name:
        return False
    if os.environ.get("BROWSER_ALLOW_PRIVATE") == "1":
        return True
    sample = page_host(os.environ.get("SAMPLE_BILLER_HOST") or "")
    if sample and name == sample:
        return True
    raw = os.environ.get("ALLOWED_HOSTS") or ""
    allowed = {page_host(part) for part in raw.split(",") if page_host(part)}
    return name in allowed


def _host_permitted(url: str, allow_host: str, pinned=None) -> bool:
    host = page_host(url)
    if not host:
        return False
    if private_host(host) and not private_allowed(host):
        return False
    allow = page_host(allow_host)
    if allow and (host == allow or same_site(host, allow)):
        return True
    for item in pinned or []:
        pinned_host = page_host(item)
        if pinned_host and host == pinned_host:
            return True
    return False


def tiny_png() -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"\x00\xff\xff\xff"
    ihdr = struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


class DriverError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status


def _bare_host(value: str) -> str:
    return page_host(value)


def clean_company_id(value: str) -> str:
    text = str(value or "").strip().lower()
    if re.fullmatch(r"[a-f0-9]{32}", text):
        return text
    return ""


def clean_seed_day(value: str) -> str:
    text = str(value or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text
    return ""


def browser_sample_headers(url: str, company_id: str = "", seed_day: str = "") -> dict:
    """The browser token, company id, and seed day go only to the sample biller."""
    token = os.environ.get("BROWSER_TOKEN") or ""
    sample = os.environ.get("SAMPLE_BILLER_HOST") or ""
    if not token or page_host(url) != page_host(sample):
        return {}
    headers = {"X-Betty-Browser": token}
    company = clean_company_id(company_id)
    if company:
        headers["X-Betty-Company"] = company
        day = clean_seed_day(seed_day)
        if day:
            headers["X-Betty-Seed-Day"] = day
    return headers


def http_exempt(url: str, sample_host: str = "") -> bool:
    """https is still checked by the browser. http is only the exact sample host."""
    text = str(url or "").strip()
    if "://" in text and not text.lower().startswith("http://"):
        return True
    if not text.lower().startswith("http://"):
        return True
    sample = (sample_host or os.environ.get("SAMPLE_BILLER_HOST") or "").strip()
    wanted = _bare_host(sample)
    return bool(wanted) and _bare_host(url) == wanted


def _cert_error(exc: BaseException) -> bool:
    text = str(exc).lower()
    return "err_cert" in text or "certificate" in text or "ssl" in text


class _Parser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.in_title = False
        self.skip = 0
        self.headings = []
        self.paragraphs = []
        self.cells = []
        self.fields = []
        self.clickables = []
        self.forms = []
        self.lines = []
        self.frames = []
        self._form = None
        self._form_n = 0
        self._region_n = 0
        self._regions = []
        self._table = 0
        self._capture = None
        self._select = None
        self._textarea = None
        self._n = 0

    def _form_id(self) -> str:
        return self._form["id"] if self._form else ""

    def _region_id(self) -> str:
        return self._regions[-1][1] if self._regions else ""

    def _line(self, text: str, attr: dict, in_table: bool, in_link: bool) -> dict:
        return {
            "text": text,
            "form": self._form_id(),
            "region": self._region_id(),
            "in_table": in_table,
            "in_link": in_link,
            "id": attr.get("id") or "",
        }

    def _place(self, attr: dict) -> dict:
        return {
            "form": self._form_id(),
            "region": self._region_id(),
            "describedby": attr.get("aria-describedby") or "",
            "labelledby": attr.get("aria-labelledby") or "",
        }

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        attr = {key: value or "" for key, value in attrs}
        if tag in {"script", "style"}:
            self.skip += 1
            return
        if self.skip:
            return
        if tag == "title":
            self.in_title = True
            return
        if tag == "table":
            self._table += 1
        if tag == "iframe":
            self.frames.append({"src": attr.get("src") or ""})
        role = (attr.get("role") or "").lower()
        if tag in {"fieldset", "section"} or role in {"region", "group"}:
            self._region_n += 1
            self._regions.append((tag, f"r{self._region_n}"))
        if tag == "form":
            self._form_n += 1
            self._form = {
                "id": f"f{self._form_n}",
                "action": attr.get("action") or "",
                "method": (attr.get("method") or "get").lower(),
                "fields": [],
                "submits": [],
            }
            self.forms.append(self._form)
            return
        if tag == "select":
            self._select = {"attr": attr, "options": [], "option": None}
            return
        if tag == "option" and self._select is not None:
            self._select["option"] = {"attr": attr, "parts": []}
            return
        if tag == "textarea":
            self._textarea = {"attr": attr, "parts": []}
            return
        if tag in {"h1", "h2", "h3", "p", "li", "a", "button", "label", "td", "th"}:
            self._capture = [tag, [], attr]
            return
        if tag == "input":
            self._input(attr)

    def handle_endtag(self, tag):
        if tag in {"script", "style"} and self.skip:
            self.skip -= 1
            return
        if tag == "title":
            self.in_title = False
            return
        if self._regions and self._regions[-1][0] == tag:
            self._regions.pop()
        if tag == "table" and self._table:
            self._table -= 1
        if tag == "option" and self._select is not None and self._select.get("option") is not None:
            self._finish_option()
            return
        if tag == "select" and self._select is not None:
            self._finish_select()
            return
        if tag == "textarea" and self._textarea is not None:
            self._finish_textarea()
            return
        if tag == "form":
            self._form = None
            return
        if not self._capture or self._capture[0] != tag:
            return
        kind, parts, attr = self._capture
        self._capture = None
        text = " ".join("".join(parts).split())
        if kind in {"h1", "h2", "h3"} and text:
            self.headings.append({"ref": self._ref(attr), "text": text})
        elif kind in {"p", "li"} and text:
            self.paragraphs.append(text)
            self.lines.append(self._line(text, attr, in_table=self._table > 0, in_link=False))
        elif kind in {"td", "th"} and text:
            self.cells.append(text)
            self.lines.append(self._line(text, attr, in_table=True, in_link=False))
        elif kind == "a" and text:
            self.clickables.append({
                "ref": self._ref(attr),
                "text": text,
                "href": attr.get("href") or "",
                "kind": "link",
                "type": "",
                "aria": attr.get("aria-label") or "",
                "value": "",
                "role": attr.get("role") or "",
                "aria_pressed": attr.get("aria-pressed") or "",
                "aria_checked": attr.get("aria-checked") or "",
                **self._place(attr),
            })
        elif kind == "button":
            button_type = (attr.get("type") or "submit").lower()
            item = {
                "ref": self._ref(attr),
                "text": text or attr.get("aria-label") or attr.get("value") or "Button",
                "href": "",
                "kind": "submit" if button_type not in {"button", "reset"} else "button",
                "type": "submit" if button_type not in {"button", "reset"} else button_type,
                "aria": attr.get("aria-label") or "",
                "value": attr.get("value") or "",
                "role": attr.get("role") or "",
                "aria_pressed": attr.get("aria-pressed") or "",
                "aria_checked": attr.get("aria-checked") or "",
                **self._place(attr),
            }
            self.clickables.append(item)
            if self._form is not None and item["kind"] == "submit":
                self._form["submits"].append(item["ref"])
        elif kind == "label":
            self._label = text

    def handle_data(self, data):
        if self.skip:
            return
        if self._select is not None and self._select.get("option") is not None:
            self._select["option"]["parts"].append(data)
            return
        if self._textarea is not None:
            self._textarea["parts"].append(data)
            return
        if self.in_title:
            self.title_parts.append(data)
        if self._capture:
            self._capture[1].append(data)

    def _label_so_far(self) -> str:
        if self._capture and self._capture[0] == "label":
            return " ".join("".join(self._capture[1]).split())
        return ""

    def _finish_option(self) -> None:
        opt = self._select.get("option") or {}
        text = " ".join("".join(opt.get("parts") or []).split())
        self._select["options"].append({"text": text, "selected": "selected" in (opt.get("attr") or {})})
        self._select["option"] = None

    def _finish_select(self) -> None:
        row = self._select
        self._select = None
        chosen = ""
        texts = []
        for item in row["options"]:
            text = item.get("text") or ""
            if not text:
                continue
            texts.append(text)
            if item.get("selected") and not chosen:
                chosen = text
        if not chosen and texts:
            chosen = texts[0]
        self._add_control(row["attr"], "select", self._label_so_far(), chosen, texts)

    def _finish_textarea(self) -> None:
        row = self._textarea
        self._textarea = None
        text = " ".join("".join(row["parts"]).split())
        self._add_control(row["attr"], "textarea", self._label_so_far(), text, None)

    def _add_control(self, attr: dict, kind: str, label: str, value: str, options) -> None:
        ref = self._ref(attr)
        field = {
            "ref": ref,
            "type": kind,
            "name": attr.get("name") or "",
            "label": label,
            "autocomplete": (attr.get("autocomplete") or "").lower(),
            "inputmode": (attr.get("inputmode") or "").lower(),
            "value": value,
            "checked": False,
            "form": self._form_id(),
            "region": self._region_id(),
        }
        if options is not None:
            field["options"] = options
        self.fields.append(field)
        if self._form is not None:
            self._form["fields"].append(ref)

    def _ref(self, _attr: dict) -> str:
        # The stamp is not the element's id. A React id such as ":r7:" is not a selector.
        self._n += 1
        return secrets.token_urlsafe(9)

    def _input(self, attr: dict):
        kind = (attr.get("type") or "text").lower()
        if kind in {"submit", "button", "image", "reset"}:
            label = attr.get("value") or attr.get("aria-label") or "Button"
            ref = self._ref(attr)
            item = {
                "ref": ref,
                "text": label,
                "href": "",
                "kind": "submit" if kind in {"submit", "image"} else "button",
                "type": "submit" if kind in {"submit", "image"} else kind,
                "aria": attr.get("aria-label") or "",
                "value": attr.get("value") or "",
                "role": attr.get("role") or "",
                "aria_pressed": attr.get("aria-pressed") or "",
                "aria_checked": attr.get("aria-checked") or "",
                **self._place(attr),
            }
            self.clickables.append(item)
            if self._form is not None and item["kind"] == "submit":
                self._form["submits"].append(ref)
            return
        label = ""
        if self._capture and self._capture[0] == "label":
            label = " ".join("".join(self._capture[1]).split())
        ref = self._ref(attr)
        style = (attr.get("style") or "").lower().replace(" ", "")
        classes = str(attr.get("class") or "").split()
        if kind != "password" and (
            "data-secret" in attr
            or "secret" in classes
            or "text-security:disc" in style
        ):
            kind = "password"
        field = {
            "ref": ref,
            "type": kind,
            "name": attr.get("name") or "",
            "label": label,
            "autocomplete": (attr.get("autocomplete") or "").lower(),
            "inputmode": (attr.get("inputmode") or "").lower(),
            "value": attr.get("value") or "",
            "checked": "checked" in attr,
            "form": self._form_id(),
            "region": self._region_id(),
        }
        self.fields.append(field)
        if self._form is not None:
            self._form["fields"].append(ref)


class HtmlSession:
    def __init__(self, allow_host: str, pinned=None, company_id: str = "", seed_day: str = ""):
        self.allow_host = allow_host
        self.pinned = list(pinned or [])
        self.company_id = clean_company_id(company_id)
        self.seed_day = clean_seed_day(seed_day) if self.company_id else ""
        self.client = httpx.Client(follow_redirects=False, timeout=30)
        self.url = ""
        self.html = ""
        self.typed: dict[str, str] = {}
        self._parsed = None
        self._parsed_html = None
        self._closed = False

    def close(self):
        self._closed = True
        self.typed.clear()
        self.html = ""
        self._parsed = None
        self._parsed_html = None
        self.client.close()

    def closed(self) -> bool:
        return self._closed

    def goto(self, url: str):
        self._move("GET", url, None)

    def _page_parse(self):
        """One parse per page text. A new document, including one set directly, parses again."""
        if self._parsed is None or self._parsed_html != self.html:
            parsed = _Parser()
            parsed.feed(self.html or "")
            self._parsed = parsed
            self._parsed_html = self.html
        return self._parsed

    def outline(self) -> dict:
        parsed = self._page_parse()
        secrets = set()
        for field in parsed.fields:
            shown = self.typed.get(field["ref"]) or field["value"] or ""
            auto = str(field.get("autocomplete") or "")
            if shown and (field["type"] == "password" or auto in {"current-password", "new-password", "one-time-code"}):
                secrets.add(shown)
        fields = []
        for field in parsed.fields:
            if field["type"] == "hidden":
                continue
            shown = field["value"]
            if field["ref"] in self.typed:
                shown = self.typed[field["ref"]]
            if shown and (field["type"] == "password" or shown in secrets):
                shown = "••••" if shown else ""
            fields.append({
                "ref": field["ref"],
                "type": field["type"],
                "name": field["name"],
                "label": field["label"],
                "autocomplete": field.get("autocomplete") or "",
                "inputmode": field.get("inputmode") or "",
                "value": shown,
                "checked": bool(field.get("checked")),
                "form": field.get("form") or "",
                "region": field.get("region") or "",
            })
            if field.get("options"):
                fields[-1]["options"] = list(field["options"])
        buttons = [
            {
                "ref": item["ref"],
                "text": item["text"],
                "type": item.get("type") or "",
                "aria": item.get("aria") or "",
                "value": item.get("value") or "",
                "role": item.get("role") or "",
                "aria_pressed": item.get("aria_pressed") or "",
                "aria_checked": item.get("aria_checked") or "",
                "form": item.get("form") or "",
                "region": item.get("region") or "",
                "describedby": item.get("describedby") or "",
                "labelledby": item.get("labelledby") or "",
            }
            for item in parsed.clickables
        ]
        title = " ".join("".join(parsed.title_parts).split())
        text = list(parsed.paragraphs)
        blob = " ".join([title, *text]).lower()
        data = {
            "url": self.url,
            "host": page_host(self.url),
            "title": title,
            "headings": parsed.headings,
            "text": text,
            "cells": list(parsed.cells),
            "fields": fields,
            "buttons": buttons,
            "lines": list(parsed.lines),
            "frames": [
                {"src": frame.get("src") or "", "host": page_host(urljoin(self.url or "", frame.get("src") or ""))}
                for frame in parsed.frames
            ],
            "error": "something went wrong" in blob or title.lower() == "error",
        }
        data = bound_outline(data)
        raw = json.dumps(data)
        for field in parsed.fields:
            if field["type"] != "password":
                continue
            secret = self.typed.get(field["ref"]) or ""
            if secret and secret in raw:
                raise DriverError("Outline refused.")
        return data

    def model(self) -> dict:
        return model_from_html(self.html or "").as_dict()

    def act(self, action: str, ref: str, text: str):
        if action == "wait":
            return
        if action == "type":
            self.typed[ref] = text
            return
        if action != "click":
            raise DriverError("Unknown browser action.")
        parsed = self._page_parse()
        for item in parsed.clickables:
            if item["ref"] != ref:
                continue
            if item["kind"] == "link":
                self.goto(urljoin(self.url, item["href"]))
                return
            form = _form_for(parsed, ref)
            payload = []
            for field in parsed.fields:
                if form and field["ref"] not in form["fields"]:
                    continue
                if field["ref"] in self.typed:
                    payload.append((field["name"], self.typed[field["ref"]]))
                elif field["type"] != "password" and field["name"]:
                    payload.append((field["name"], field["value"]))
            action_url = urljoin(self.url, (form or {}).get("action") or self.url)
            method = ((form or {}).get("method") or "post").upper()
            self._move(method, action_url, payload)
            return
        raise DriverError("That control is not on the page.")

    def screenshot(self) -> bytes:
        return tiny_png()

    def _move(self, method: str, url: str, payload):
        current = url
        for _hop in range(6):
            if not _host_permitted(current, self.allow_host, self.pinned):
                raise DriverError("That site is outside this run.")
            extra = browser_sample_headers(current, self.company_id, self.seed_day)
            if method == "GET":
                response = self.client.get(current, headers=extra or None)
            else:
                body = urlencode(payload or [], doseq=True).encode("utf-8")
                headers = {"Content-Type": "application/x-www-form-urlencoded"}
                headers.update(extra)
                response = self.client.request(
                    method,
                    current,
                    content=body,
                    headers=headers,
                )
            if response.status_code in {301, 302, 303, 307, 308}:
                current = urljoin(str(response.url), response.headers.get("location") or "/")
                method = "GET"
                payload = None
                continue
            self.url = str(response.url)
            if not _host_permitted(self.url, self.allow_host, self.pinned):
                self.url = ""
                self.html = ""
                raise DriverError("That site is outside this run.")
            self.html = response.text
            self.typed = {}
            self._parsed = None
            self._parsed_html = None
            return
        raise DriverError("The page redirected too many times.")


def click_and_settle(page, selector: str) -> None:
    """Click and wait until that document is loaded. A same-page button returns at once."""
    page.click(selector, timeout=15000)
    page.wait_for_load_state("domcontentloaded", timeout=10000)


def _form_for(parsed: _Parser, ref: str):
    for form in parsed.forms:
        if ref in form["submits"]:
            return form
    return parsed.forms[-1] if parsed.forms else None


class PlaywrightSession:
    def __init__(self, allow_host: str, browser, pinned=None, pool=None, company_id: str = "", seed_day: str = ""):
        self.allow_host = allow_host
        self.pinned = list(pinned or [])
        self.pool = pool
        self.company_id = clean_company_id(company_id)
        self.seed_day = clean_seed_day(seed_day) if self.company_id else ""
        self.sample_host = (os.environ.get("SAMPLE_BILLER_HOST") or "").strip()
        # Navigation must use route.fallback(), which keeps the context headers.
        # Those headers are set only when this run's host is the sample biller.
        context = {"ignore_https_errors": False, "accept_downloads": False}
        extra = browser_sample_headers(allow_host, self.company_id, self.seed_day)
        if extra:
            context["extra_http_headers"] = extra
        self.context = browser.new_context(**context)
        self.page = self.context.new_page()
        self.page.route("**/*", self._gate)
        self.context.on("page", self._close_extra)
        self.page.on("download", self._drop_download)

    def _on_thread(self, fn):
        pool = getattr(self, "pool", None)
        if pool is None:
            return fn()
        return pool.run(fn, timeout=90)

    def _gate(self, route):
        request = route.request
        if not _host_permitted(request.url, self.allow_host, getattr(self, "pinned", None)) or not http_exempt(request.url, getattr(self, "sample_host", "")):
            route.abort()
            return
        # continue_() and fetch() on a document navigation never finish the
        # load event after a form POST. fallback() sends the browser's own
        # request, so Submit can reach the vendor's next page.
        if request.is_navigation_request():
            route.fallback()
            return
        route.continue_()

    def _close_extra(self, page):
        if page is self.page:
            return
        try:
            page.close()
        except Exception:
            return

    def _drop_download(self, download):
        try:
            download.cancel()
        except Exception:
            return

    def close(self):
        def run():
            try:
                self.context.close()
            except Exception:
                return
        self._on_thread(run)

    def closed(self) -> bool:
        def run():
            try:
                return bool(self.page.is_closed())
            except Exception:
                return True
        return self._on_thread(run)

    def _open_ok(self, url: str) -> None:
        if not _host_permitted(url, self.allow_host, self.pinned):
            raise DriverError("That site is outside this run.")
        if not http_exempt(url, getattr(self, "sample_host", "")):
            raise DriverError("Only the sample biller can be opened over http.")

    def goto(self, url: str):
        self._open_ok(url)

        def run():
            try:
                self.page.goto(url, wait_until="domcontentloaded", timeout=40000)
            except DriverError:
                raise
            except Exception as exc:
                if _cert_error(exc):
                    raise DriverError("This site's certificate is not trusted.") from None
                raise
            final = getattr(self.page, "url", "") or ""
            if final:
                self._open_ok(final)

        self._on_thread(run)

    def outline(self) -> dict:
        def run():
            raw = self.page.evaluate(_OUTLINE_JS)
            raw["url"] = self.page.url
            raw["host"] = page_host(self.page.url)
            return raw
        return self._on_thread(run)

    def model(self) -> dict:
        def run():
            return model_from_playwright(self.page).as_dict()
        return self._on_thread(run)

    def act(self, action: str, ref: str, text: str):
        def run():
            if action == "wait":
                self.page.wait_for_timeout(300)
                return
            if action in {"type", "click"} and "\n" in str(ref or ""):
                found = locate(self.page, ref)
                if found is None:
                    raise DriverError("That control is not on the page.")
                if action == "type":
                    found.fill(text, timeout=10000)
                    return
                found.click(timeout=15000)
                self.page.wait_for_load_state("domcontentloaded", timeout=10000)
                return
            if action in {"type", "click"}:
                if not self.page.evaluate(_BIND_JS, ref):
                    raise DriverError("That control is not on the page.")
            selector = _selector(ref)
            if action == "type":
                self.page.fill(selector, text, timeout=10000)
                self.page.evaluate(_NOTE_JS, ref)
                return
            if action == "click":
                click_and_settle(self.page, selector)
                return
            raise DriverError("Unknown browser action.")
        self._on_thread(run)

    def screenshot(self) -> bytes:
        return self._on_thread(lambda: self.page.screenshot(type="png", full_page=False))


def _selector(ref: str) -> str:
    key = str(ref or "")
    if not key or len(key) > 80 or any(ord(ch) < 32 or ch in '"\\<>' for ch in key):
        raise DriverError("That control is not on the page.")
    return '[data-ab-ref="' + key + '"]'


def _page_source() -> str:
    """The add-on's page.js, with exports removed so the server browser can run it."""
    path = Path(__file__).resolve().parent.parent / "extension" / "page.js"
    return path.read_text(encoding="utf-8").replace("export function ", "function ")


_PAGE_JS = _page_source()
_OUTLINE_JS = "() => {\n" + _PAGE_JS + "\nreturn outlineInPage();\n}"
_MODEL_JS = "() => {\n" + _PAGE_JS + "\nreturn modelInPage();\n}"
_BIND_JS = "(ref) => {\n" + _PAGE_JS + "\nreturn bindRefInPage(ref);\n}"
_NOTE_JS = "(ref) => {\n" + _PAGE_JS + "\nreturn noteTypedInPage(ref);\n}"


class PlaywrightPool:
    """Every Playwright call runs on this one thread. The sync API is bound to the thread that started it."""

    def __init__(self):
        self._play = None
        self._browser = None
        self._queue = queue.Queue()
        self._thread = threading.Thread(target=self._loop, name="betty-playwright", daemon=True)
        self._thread.start()

    def run(self, fn, timeout: float = 90):
        if threading.current_thread() is self._thread:
            return fn()
        box = queue.Queue(1)
        self._queue.put((fn, box))
        try:
            result, exc = box.get(timeout=timeout)
        except queue.Empty:
            raise DriverError("The browser could not do that step.", 502) from None
        if exc is not None:
            raise exc
        return result

    def _loop(self):
        while True:
            item = self._queue.get()
            if item is None:
                return
            fn, box = item
            try:
                box.put((fn(), None))
            except Exception as exc:
                box.put((None, exc))

    def reset(self) -> None:
        self.run(self._reset_here)

    def _reset_here(self) -> None:
        browser, play = self._browser, self._play
        self._browser = None
        self._play = None
        self._stop(browser, play)

    def browser(self):
        return self.run(self._browser_here)

    def _browser_here(self):
        if self._browser is not None:
            try:
                alive = bool(self._browser.is_connected())
            except Exception:
                alive = False
            if not alive:
                browser, play = self._browser, self._play
                self._browser = None
                self._play = None
                self._stop(browser, play)
        if self._browser is None:
            self._play, self._browser = self._start_browser()
        return self._browser

    def _start_browser(self):
        """Sandbox first. A host that cannot sandbox still gets a browser.

        A failed start stops its driver before the next try. Leaving that
        loop running makes the next start look like it was called inside it.
        """
        from playwright.sync_api import sync_playwright
        play = sync_playwright().start()
        try:
            browser = play.chromium.launch(
                headless=True,
                chromium_sandbox=True,
                args=["--disable-dev-shm-usage"],
            )
        except Exception as exc:
            self._stop(None, play)
            if "sandbox" not in str(exc).lower():
                raise
            logging.getLogger("betty.browser").warning("browser sandbox unavailable")
            play = sync_playwright().start()
            try:
                browser = play.chromium.launch(
                    headless=True,
                    chromium_sandbox=False,
                    args=["--disable-dev-shm-usage"],
                )
            except Exception:
                self._stop(None, play)
                raise
        return play, browser

    @staticmethod
    def _stop(browser, play) -> None:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                logging.getLogger("betty.browser").debug("browser close failed", exc_info=True)
        if play is not None:
            try:
                play.stop()
            except Exception:
                logging.getLogger("betty.browser").debug("playwright stop failed", exc_info=True)
