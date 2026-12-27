"""Files made to hurt: they are refused or read as plain words, the page stays alive, and nothing in them runs."""

import base64
import importlib
import importlib.util
import io
import json
import struct
import threading
import time
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import Path

import pytest

FORM = Path(__file__).with_name("test_form_keep_page.py")
HARNESS = Path(__file__).with_name("test_duplicate_page.py")
PLAYWRIGHT = Path("/tmp/ab-venv/lib/python3.14/site-packages/playwright/__init__.py")  # noqa: S108  this path is the named scratch file for this check
SLOWEST = 45
TAG = "<img src=x onerror=window.__hit=1>"
SCRIPT = "<script>window.__hit=2</script>"
READ = """async ([raw, name]) => {
  const { readPaper } = await import("/js/papers.js");
  const bytes = Uint8Array.from(atob(raw), (ch) => ch.charCodeAt(0));
  const began = performance.now();
  let out;
  try {
    const got = await readPaper(bytes, name);
    out = { type: got.type, count: got.count, pages: got.pages.length, text: got.pages.map((page) => page.text).join("\\n").slice(0, 400), size: got.pages.reduce((all, page) => all + page.text.length, 0) };
  } catch (error) { out = { error: String(error.message) }; }
  out.ms = Math.round(performance.now() - began);
  return out;
}"""
KINDS = '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/></Types>'
BOOK = '<?xml version="1.0"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="{name}" sheetId="1" r:id="rId1"/></sheets></workbook>'
RELS = '<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>'
WORD = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>'
SHEET = '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><dimension ref="{ref}"/><sheetData>{rows}</sheetData></worksheet>'


def _load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _zip(parts):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, body in parts:
            archive.writestr(name, body)
    return out.getvalue()


def _book(ref="A1:B2", rows="", name="Sheet1", extra=()):
    return _zip([
        ("[Content_Types].xml", KINDS), ("xl/workbook.xml", BOOK.format(name=name)), ("xl/_rels/workbook.xml.rels", RELS),
        ("xl/worksheets/sheet1.xml", SHEET.format(ref=ref, rows=rows)), *extra,
    ])


def _understate(raw, name, size):
    """Write a small unpacked size over the true one, in both places the size is written."""
    data = bytearray(raw)
    want = name.encode()
    for mark, size_at, name_at in ((b"PK\x03\x04", 22, 30), (b"PK\x01\x02", 24, 46)):
        at = data.find(mark)
        while at >= 0:
            if data[at + name_at:at + name_at + len(want)] == want:
                struct.pack_into("<I", data, at + size_at, size)
            at = data.find(mark, at + 4)
    return bytes(data)


def _png(width, height):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    head = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(b"\0" * 5000)) + chunk(b"IEND", b"")


def _pdf(objects):
    out = bytearray(b"%PDF-1.7\n")
    places = []
    for number, body in enumerate(objects, 1):
        places.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    table = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for place in places:
        out += f"{place:010d} 00000 n \n".encode()
    return bytes(out + f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{table}\n%%EOF".encode())


def _stream(body, extra=b""):
    packed = zlib.compress(body, 9)
    return b"<< /Length " + str(len(packed)).encode() + b" /Filter /FlateDecode " + extra + b">>\nstream\n" + packed + b"\nendstream"


FONT = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"


def _one_page(content, page=b"/MediaBox [0 0 612 792]", catalog=b"", extra=()):
    return _pdf([
        b"<< /Type /Catalog /Pages 2 0 R " + catalog + b">>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R " + page + b" /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> /XObject << /X 6 0 R >> >> >>",
        _stream(content), FONT, *extra,
    ])


def _files():
    """Name, bytes, and what must be true of the answer."""
    huge = b"\0" * (120 * 1024 * 1024)
    laughs = '<!DOCTYPE a [<!ENTITY a "haha">' + "".join(
        f'<!ENTITY {chr(98 + n)} "{("&" + chr(97 + n) + ";") * 10}">' for n in range(9)) + "]>"
    words = b"BT /F1 24 Tf 72 700 Td (Harbor Salt invoice HS-1 amount 48.20 dollars) Tj ET"
    loop = b"<< /Type /XObject /Subtype /Form /BBox [0 0 612 792] /Resources << /XObject << /X 6 0 R >> >> /Length 5 >>\nstream\n/X Do\nendstream"
    book_bomb = _book(extra=[("xl/media/a.bin", huge)])
    word_bomb = _zip([("[Content_Types].xml", KINDS), ("word/document.xml", huge)])
    refused = lambda got: "error" in got  # noqa: E731  a short rule beside its file
    calm = lambda got: got.get("size", 0) <= 2_100_000  # noqa: E731  a short rule beside its file
    return [
        ("sheet that unpacks to 120 MB", "a.xlsx", book_bomb, refused),
        ("the same, with a false small size", "b.xlsx", _understate(book_bomb, "xl/media/a.bin", 10), refused),
        ("Word file that unpacks to 120 MB", "c.docx", word_bomb, refused),
        ("the same, with a false small size", "d.docx", _understate(word_bomb, "word/document.xml", 10), refused),
        ("sheet with 5,000 parts", "e.xlsx", _book(extra=[(f"xl/x{n}.xml", "a") for n in range(5000)]), refused),
        ("Word file whose words multiply", "f.docx", _zip([("word/document.xml", laughs + WORD.format(text="&j;"))]), refused),
        ("sheet whose words multiply", "g.xlsx", _book(extra=[("xl/sharedStrings.xml", laughs + "<sst><si><t>&j;</t></si></sst>")], rows='<row r="1"><c r="A1" t="s"><v>0</v></c></row>'), calm),
        ("sheet that says it has 17 billion cells", "h.xlsx", _book(ref="A1:XFD1048576", rows='<row r="1048576"><c r="XFD1048576"><v>1</v></c></row>'), refused),
        ("sheet with a formula that calls out", "i.xlsx", _book(rows='<row r="1"><c r="A1" t="str"><f>WEBSERVICE("http://hostile.invalid/x")</f><v>HS-9 quiet</v></c></row>'), lambda got: "HS-9 quiet" in got["text"]),
        ("sheet named __proto__", "j.xlsx", _book(name="__proto__", rows='<row r="1"><c r="A1"><v>7</v></c></row>'), calm),
        ("picture that says 60,000 by 60,000", "k.png", _png(60000, 60000), refused),
        ("picture that says 0 by 0", "l.png", _png(0, 0), refused),
        ("picture with nothing in it", "m.jpg", b"\xff\xd8\xff\xe0" + b"\xff" * 2_000_000, refused),
        ("PDF whose page list loops", "n.pdf", _pdf([b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [2 0 R] /Count 900000 >>"]), calm),
        ("PDF that draws itself forever", "o.pdf", _one_page(b"/X Do " + words, extra=[loop]), calm),
        ("PDF with a page a mile wide", "p.pdf", _one_page(b"0 0 9 9 re f", page=b"/MediaBox [0 0 9000000 9000000]"), calm),
        ("PDF page with 400,000 shapes", "q.pdf", _one_page(b"0 0 9 9 re f " * 400_000), calm),
        ("PDF that carries a program", "r.pdf", _one_page(words, catalog=b"/OpenAction << /S /JavaScript /JS (window.__hit=3;app.alert(1)) >> "), lambda got: "HS-1" in got["text"]),
        ("text of 24 MB in one line", "s.txt", b"a" * (24 * 1024 * 1024), calm),
        ("table of 24 MB of commas", "t.csv", b"," * (24 * 1024 * 1024), calm),
        ("table of 24 MB of quotes", "u.csv", b'"' * (24 * 1024 * 1024), calm),
        ("text over the 25 MB limit", "v.txt", b"a" * (26 * 1024 * 1024), refused),
        ("web page", "w.html", (SCRIPT + TAG).encode(), calm),
        ("drawing with a program in it", "x.svg", b"<svg xmlns='http://www.w3.org/2000/svg' onload='window.__hit=4'></svg>", calm),
        ("program named as a bill", "bill.pdf", b"MZ\x90\0" + b"\0" * 5000, refused),
        ("nothing at all", "y.pdf", b"", calm),
    ]


def _sly():
    """A real bill from a vendor whose name is a tag."""
    return _one_page(b"BT /F1 9 Tf 20 700 Td (Harbor <img src=x onerror=window.__hit=1> Invoice HS-1 Date 2026-03-02 Due 2026-03-30 Amount 48.20) Tj ET")


class _Hostile:
    """The model gives back whatever the bill says, tags and all."""

    def chat(self, job, messages, max_tokens=256, require_json=True):
        row = {"vendor": "Harbor " + TAG, "invoice": "HS-1", "date": "2026-03-02", "due": "2026-03-30", "amount": "48.20", "date_line": "Date 2026-03-02", "due_line": "Due 2026-03-30"}
        return {"content": json.dumps(row), "job_id": "chatcmpl-hostile"}


def _start(monkeypatch, tmp_path, harness):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "live")
    monkeypatch.setenv("DEMO_PUBLIC", "1")
    monkeypatch.setenv("DEMO_ASK_PER_WALLET_PER_DAY", "40")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "test-key")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server

    monkeypatch.setattr(server, "_client", lambda *_args, **_kwargs: _Hostile())
    app = importlib.reload(server).app
    monkeypatch.setattr(server, "_client", lambda *_args, **_kwargs: _Hostile())
    port = harness._port()
    running = harness._serve(app, port)
    origin = f"http://127.0.0.1:{port}"
    harness._wait_url(origin + "/api/health")
    return running, origin


def _alive(page):
    began = time.monotonic()
    assert page.evaluate("1 + 1") == 2
    assert time.monotonic() - began < 5
    assert page.evaluate("window.__hit") is None


def test_files_made_to_hurt_do_not_stop_the_page_or_run(monkeypatch, tmp_path):
    if not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load(HARNESS, "ab_hostile_harness")
    form = _load(FORM, "ab_hostile_form")
    person = harness._person()
    running, origin = _start(monkeypatch, tmp_path, harness)
    from playwright.sync_api import sync_playwright

    wrong = []
    try:
        with sync_playwright() as play:
            browser = form._launch(play)
            try:
                page = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block").new_page()
                outside, boxes, crashes = [], [], []
                page.on("request", lambda ask: None if ask.url.startswith((origin, "data:", "blob:")) else outside.append(ask.url))
                page.on("dialog", lambda box: (boxes.append(box.message), box.dismiss()))
                page.on("crash", lambda *_: crashes.append(1))
                harness._settle(page, person["account"])
                harness._open(page, origin, person)
                page.set_default_timeout(120000)
                for what, name, raw, right in _files():
                    began = time.monotonic()
                    got = page.evaluate(READ, [base64.b64encode(raw).decode(), name])
                    took = time.monotonic() - began
                    print(f"{what}: {took:.1f}s {got}", flush=True)
                    if not right(got) or got["ms"] > SLOWEST * 1000:
                        wrong.append((what, got))
                    _alive(page)
                assert not wrong, wrong

                page.evaluate("location.hash = '#/bills'")
                page.locator("label.btn", has_text="Choose files").wait_for(timeout=30000)
                bad_name = TAG + ".pdf"
                bill = _one_page(b"BT /F1 24 Tf 72 700 Td (Harbor Salt HS-1 Date 2026-03-02 Due 2026-03-30 48.20 dollars) Tj ET")
                notes = [
                    {"name": "sly.pdf", "mimeType": "application/pdf", "buffer": _sly()},
                    {"name": bad_name, "mimeType": "application/pdf", "buffer": bill},
                    {"name": "note.txt", "mimeType": "text/plain", "buffer": (SCRIPT + TAG + " a quiet note for the drawer").encode()},
                    {"name": "page.html", "mimeType": "text/html", "buffer": (SCRIPT + TAG).encode()},
                    {"name": "x.svg", "mimeType": "image/svg+xml", "buffer": b"<svg xmlns='http://www.w3.org/2000/svg' onload='window.__hit=4'/>"},
                ]
                page.locator("label.btn", has_text="Choose files").locator('input[type="file"]').set_input_files(notes)
                page.locator(".drafts-to-check li", has_text="onerror").first.wait_for(timeout=60000)
                page.wait_for_timeout(8000)
                print(page.locator("#app").inner_text()[:1500], flush=True)
                planted = "document.querySelectorAll('img[src=\"x\"], #app script, #app svg[onload]').length"
                assert page.evaluate(planted) == 0
                _alive(page)
                row = page.locator(".drafts-to-check li", has_text="onerror").first
                if row.locator("a", has_text="Check").count():
                    row.locator("a", has_text="Check").click()
                    page.locator('input[name="invoice_number"]').wait_for(timeout=30000)
                    page.wait_for_timeout(1000)
                    assert page.evaluate(planted) == 0
                    _alive(page)
                harness._reload(page, person)
                for place in ("#/bills", "#/papers", "#/vendors", "#/activity", "#/"):
                    page.evaluate("(to) => { location.hash = to; }", place)
                    page.wait_for_timeout(1500)
                    assert page.evaluate(planted) == 0, place
                    _alive(page)
                assert outside == [] and boxes == [] and crashes == []
            finally:
                browser.close()
    finally:
        running.should_exit = True


def _crash(page):
    """End the page the way a paper that eats all its memory does: no goodbye from the page."""
    with pytest.raises(Exception, match="(?i)crash"):
        page.goto("chrome://crash", timeout=10000)
    page.close()


def test_a_paper_that_brings_the_page_down_is_left_alone(monkeypatch, tmp_path):
    if not PLAYWRIGHT.is_file():
        pytest.skip("not run: no browser in the test env")
    harness = _load(HARNESS, "ab_hostile_crash")
    form = _load(FORM, "ab_hostile_crash_form")
    person = harness._person()
    running, origin = _start(monkeypatch, tmp_path, harness)
    from playwright.sync_api import sync_playwright

    bill = _sly()
    try:
        with sync_playwright() as play:
            browser = form._launch(play)
            try:
                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                stuck = [True]
                context.route("**/pdf.worker.min.mjs", lambda way: None if stuck[0] else way.continue_())

                def visit():
                    page = context.new_page()
                    harness._settle(page, person["account"])
                    harness._open(page, origin, person)
                    page.evaluate("location.hash = '#/bills'")
                    page.locator("label.btn", has_text="Choose files").wait_for(timeout=30000)
                    return page

                def opening(page, count):
                    page.wait_for_function("(n) => Object.values(JSON.parse(localStorage.getItem('ab.opening') || '{}')).includes(n)", arg=count, timeout=30000)

                page = visit()
                page.locator("label.btn", has_text="Choose files").locator('input[type="file"]').set_input_files(
                    {"name": "heavy.pdf", "mimeType": "application/pdf", "buffer": bill})
                opening(page, 1)
                # A plain refresh is not a crash and is never counted.
                harness._reload(page, person)
                opening(page, 1)
                _crash(page)
                page = visit()
                opening(page, 2)
                _crash(page)
                page = visit()
                page.locator("text=closed the page while Betty was opening it").first.wait_for(timeout=30000)
                assert page.locator("text=Read it again").count() == 1
                harness._reload(page, person)
                page.evaluate("location.hash = '#/bills'")
                page.locator("text=closed the page while Betty was opening it").first.wait_for(timeout=30000)
                # By hand it is tried again, and a paper that does open is read as usual.
                stuck[0] = False
                page.locator("text=Read it again").first.click()
                page.locator(".drafts-to-check li", has_text="heavy.pdf").filter(has_text="$48.20").wait_for(timeout=60000)
                assert page.evaluate("localStorage.getItem('ab.opening')") == "{}"
            finally:
                browser.close()
    finally:
        running.should_exit = True


def test_big_and_broken_posts_leave_the_server_answering(monkeypatch, tmp_path):
    harness = _load(HARNESS, "ab_hostile_posts")
    running, origin = _start(monkeypatch, tmp_path, harness)
    deep = b"[" * 60000
    bomb = _zip([(name, b"0" * (40 * 1024 * 1024)) for name in ("manifest.json", "records.json")])
    tricky = _zip([("../../etc/x", b"a"), ("/etc/y", b"b"), ("manifest.json", b"{}")])
    rule = b"BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nUID:1\r\nDTSTART:19700101T000000Z\r\nRRULE:FREQ=SECONDLY;COUNT=999999999\r\nSUMMARY:x\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
    asks = [
        ("/api/intake", b"x" * 70000), ("/api/ask", b"x" * 3_200_000), ("/api/ask", deep), ("/api/ask", b'{"a":' * 9000),
        ("/api/backup/preview", bomb), ("/api/backup/preview", tricky), ("/api/backup/restore", b"PK\x05\x06" + b"\0" * 18),
        ("/api/calendar/read", rule), ("/api/calendar/ics", b"\0" * 5_000_000), ("/api/office/map", deep),
    ]
    codes, slow = [], []

    def send(path, body):
        ask = urllib.request.Request(origin + path, data=body, method="POST", headers={"Content-Type": "application/json", "Origin": origin})  # noqa: S310  this is the test's own server
        try:
            with urllib.request.urlopen(ask, timeout=60) as back:  # noqa: S310  this is the test's own server
                codes.append((path, back.status))
        except urllib.error.HTTPError as error:
            codes.append((path, error.code))
        except (urllib.error.URLError, ConnectionError):
            codes.append((path, 0))

    def health():
        began = time.monotonic()
        with urllib.request.urlopen(origin + "/api/health", timeout=30) as back:  # noqa: S310  this is the test's own server
            assert back.status == 200
        slow.append(time.monotonic() - began)

    try:
        for _round in range(4):
            crowd = [threading.Thread(target=send, args=pair) for pair in asks]
            for one in crowd:
                one.start()
            while any(one.is_alive() for one in crowd):
                health()
                time.sleep(0.05)
        health()
        print(sorted(set(codes)), f"slowest health {max(slow):.2f}s", flush=True)
        assert not [pair for pair in codes if pair[1] >= 500]
        assert max(slow) < 5
        assert not list(Path(tmp_path).rglob("x")) and not Path("/etc/x").exists() and not Path("/etc/y").exists()
    finally:
        running.should_exit = True
