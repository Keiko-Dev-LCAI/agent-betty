"""Papers are read, found, and shown on the person's own device, under the page's real rules."""

import base64
import importlib
import importlib.util
import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FORM = Path(__file__).with_name("test_form_keep_page.py")
LIBS = ROOT / "static" / "vendor" / "tesseract" / "worker.min.js"
STYLE = "<style>body{font:16px/1.6 Georgia,serif;margin:50px;background:#fff;color:#111}</style>"
LEASE = "<h1>Commercial Lease</h1><p>Landlord: Brindlewood Holdings</p><p>Rent is $3,475.00 a month.</p>"
RENEW = "<h2 style='page-break-before:always'>Renewal</h2><p>The boiler and chimney are the landlord's job.</p><p>This lease ends on March 31, 2028.</p>"
CLAIM = "<h2>Notice of Unemployment Claim</h2><p>Claim number: UC-77 4410-93</p><p>Employee: Marta Quillfeather</p><p>Please answer by January 14, 2027.</p><p>Weekly benefit amount: $412.00</p>"
READ = """async ([raw, name]) => {
  const { readPaper } = await import("/js/papers.js");
  const bytes = Uint8Array.from(atob(raw), (ch) => ch.charCodeAt(0));
  try { return await readPaper(bytes, name); } catch (error) { return { error: error.message }; }
}"""


def _form():
    spec = importlib.util.spec_from_file_location("ab_paper_form", FORM)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_paper_search_in_node():
    done = subprocess.run(["node", "tests/paper-find.mjs"], cwd=ROOT, capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stderr


def test_only_the_paper_workers_may_run_compiled_code(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    import server
    from fastapi.testclient import TestClient

    client = TestClient(importlib.reload(server).app)
    assert "wasm" not in client.get("/").headers["content-security-policy"]
    assert "wasm" not in client.get("/js/papers.js").headers["content-security-policy"]
    for path in server.PAPER_WORKERS:
        rule = client.get("/" + path).headers["content-security-policy"]
        assert rule == server.PAPER_WORKER_CSP
        assert "unsafe-eval" not in rule.replace("wasm-unsafe-eval", "")
        assert "http" not in rule


def test_a_library_with_the_wrong_hash_is_refused(tmp_path):
    import paperlibs

    with pytest.raises(SystemExit):
        paperlibs.unpack(b"not the library", paperlibs.PACKAGES[0][1], paperlibs.PACKAGES[0][2], tmp_path)
    assert not list(tmp_path.iterdir())


def test_papers_are_read_and_a_policy_pdf_opens(monkeypatch, tmp_path):
    if not LIBS.is_file():
        pytest.skip("not run: python paperlibs.py has not been run")
    form = _form()
    harness = form._load()
    owner = harness._person()
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BETTY_MODE", "demo")
    monkeypatch.setenv("BETTY_AI", "mock")
    monkeypatch.setenv("AB_NO_THREADS", "1")
    monkeypatch.setenv("SESSION_SECRET", __import__("secrets").token_hex(16))
    monkeypatch.setenv("LIGHTCHAIN_API_KEY", "")
    monkeypatch.delenv("OWNER_WALLET", raising=False)
    import server
    from playwright.sync_api import sync_playwright

    app = importlib.reload(server).app
    port = harness._port()
    origin = f"http://127.0.0.1:{port}"
    running = harness._serve(app, port)
    try:
        harness._wait_url(origin + "/api/health")
        with sync_playwright() as play:
            browser = form._launch(play)
            try:
                maker = browser.new_page(viewport={"width": 850, "height": 1100}, device_scale_factor=2)
                maker.set_content(STYLE + LEASE + RENEW)
                lease = maker.pdf(format="Letter")
                maker.set_content(STYLE + CLAIM)
                scan = maker.screenshot(type="png")
                shot = base64.b64encode(scan).decode()
                maker.set_content(f"<body style='margin:0;background:#777'><img src='data:image/png;base64,{shot}' style='position:absolute;width:850px;transform:rotate(180deg)'>")
                maker.wait_for_timeout(300)
                upside = maker.screenshot(type="jpeg", quality=80)
                maker.close()

                context = browser.new_context(viewport={"width": 1280, "height": 900}, service_workers="block")
                page = context.new_page()
                outside = []
                page.on("request", lambda ask: None if ask.url.startswith((origin, "data:", "blob:")) else outside.append(ask.url))
                harness._settle(page, owner["account"])
                harness._open(page, origin, owner)

                def read(data, name):
                    return page.evaluate(READ, [base64.b64encode(data).decode(), name])

                found = read(lease, "lease.pdf")
                assert found["type"] == "pdf" and len(found["pages"]) == 2 and not found["hard"]
                assert "boiler and chimney" in found["pages"][1]["text"]
                for picture, name in ((scan, "claim.png"), (upside, "upside.jpg"), (scan, "wrong-name.txt")):
                    found = read(picture, name)
                    assert found["pages"][0]["how"] == "read", found
                    for words in ("UC-77 4410-93", "January 14, 2027", "$412.00"):
                        assert words in found["pages"][0]["text"], (name, found)
                assert "type of file" in read(b"MZ\x00\x00 not a paper", "bill.pdf")["error"]
                assert "damaged" in read(lease[:700], "cut.pdf")["error"]
                french = read("Le propriétaire répare la chaudière".encode("cp1252"), "bail.txt")
                assert french["pages"][0]["text"] == "Le propriétaire répare la chaudière"

                form._go(page, "#/policies")
                page.locator('input[name="policy_file"]').wait_for(timeout=30000)
                page.locator('input[name="policy_file"]').set_input_files({"name": "lease.pdf", "mimeType": "application/pdf", "buffer": lease})
                page.locator("text=Paste the key parts").first.wait_for(timeout=30000)
                page.locator('input[name="title"]').fill("Shop lease")
                page.locator('[data-action="save-policy"]').click()
                page.locator("a", has_text="Shop lease").first.click()
                page.locator("canvas.paper-page").wait_for(timeout=30000)
                assert page.locator(".paper-bar").inner_text().find("Page 1 of 2") >= 0
                inked = """() => { const c = document.querySelector("canvas.paper-page"); const d = c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
                  let ink = 0; for (let at = 0; at < d.length; at += 4) if (d[at] < 120) ink += 1; return ink; }"""
                first = page.evaluate(inked)
                assert first > 500
                page.locator("button", has_text="Next page").click()
                page.locator("text=Page 2 of 2").wait_for(timeout=15000)
                form._redraw(page)
                assert page.locator("text=Page 2 of 2").count() == 1
                assert page.evaluate(inked) not in (0, first)
                folder = os.environ.get("PAPER_SHOTS")
                if folder:
                    page.screenshot(path=f"{folder}/policy.png")
                assert outside == []
            finally:
                browser.close()
    finally:
        running.should_exit = True
