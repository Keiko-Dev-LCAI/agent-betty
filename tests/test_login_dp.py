"""A login stays read-only until the owner marks it payable. The sign-in path is kept."""

import re
import subprocess
from pathlib import Path

import payrun
from hosts import https_page, page_host
from payrun import open_login_site
from tests.test_api import _agree_and_pin, _ensure_bill, _fresh, _sign_in
from tests.test_s5 import mark_finished

ROOT = Path(__file__).resolve().parents[1]
PIN = "528417"
PAYEE = "North Window Supply"


def test_import_keeps_the_path_and_does_not_guess_a_kind(tmp_path):
    source = (ROOT / "static/js/login-import.js").read_text()
    source, swapped = re.subn(
        r'import \{ madeUpLine \} from "\./format\.js\?v=[^"]+";',
        'const madeUpLine = () => "";',
        source,
        count=1,
    )
    assert swapped == 1
    harness = tmp_path / "check.mjs"
    harness.write_text(source + r"""
const csv = [
  "name,url,username,password,note",
  "Rive,https://banque.rive-claire.example/compte,clerk,door-rive-5284,no",
  "Loma,https://banco.loma-quieta.example/acceso,clerk,door-loma-5284,no",
  "Matsu,https://ginko.matsu-kura.example/login,clerk,door-matsu-5284,no",
  "Wharf,https://mill.cedar-wharf.example/business/signin,clerk,door-wharf-5284,no",
  "Willow,https://northbank.willow-pier.example/door,clerk,door-willow-5284,no",
  "Drop,https://clerk:not-kept@mill.cedar-wharf.example/business/signin,clerk,door-drop-5284,no",
].join("\n");
const parsed = parseLoginCsv(csv);
if (parsed.rows.length !== 5) throw new Error("rows " + parsed.rows.length);
const hosts = parsed.rows.map((row) => row.host);
if (hosts.includes("mill.cedar-wharf.example") !== true) throw new Error("vendor host");
for (const row of parsed.rows) {
  if (row.kind !== "") throw new Error("guessed " + row.host);
  if (!row.url.startsWith("https://" + row.host + "/")) throw new Error("url " + row.host);
}
const wharf = parsed.rows.find((row) => row.host === "mill.cedar-wharf.example");
if (wharf.url !== "https://mill.cedar-wharf.example/business/signin") throw new Error("path");
const willow = parsed.rows.find((row) => row.host === "northbank.willow-pier.example");
if (!willow || willow.kind !== "") throw new Error("word");
wharf.checked = true;
const plan = savePlan([wharf]);
if (plan.length !== 1 || plan[0].kind !== "" || !plan[0].url.endsWith("/business/signin")) throw new Error("plan");
const posted = JSON.stringify(postedBodies(plan, "528417"));
if (posted.includes("door-wharf-5284") || posted.includes("clerk")) throw new Error("plaintext");
if (!posted.includes("mill.cedar-wharf.example") || !posted.includes("/business/signin")) throw new Error("policy");
console.log("ok");
""")
    done = subprocess.run(["node", str(harness)], check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_https_page_keeps_a_public_path_only():
    kept = https_page("https://mill.cedar-wharf.example/business/signin")
    assert kept.endswith("/business/signin")
    assert page_host(kept) == "mill.cedar-wharf.example"
    assert https_page("https://clerk:not-kept@mill.cedar-wharf.example/business/signin") == ""
    assert https_page("http://mill.cedar-wharf.example/business/signin") == ""
    assert open_login_site("https://mill.cedar-wharf.example/pay", kept) == kept
    assert open_login_site("https://other-window.example/pay", kept) == "https://other-window.example/pay"
    assert open_login_site(
        "https://mill.cedar-wharf.example/pay",
        "https://mill.cedar-wharf.example",
    ) == "https://mill.cedar-wharf.example/pay"


def _save(client, headers, login_id, url, kind=""):
    body = {"host": url, "url": url}
    if kind != "":
        body["kind"] = kind
    saved = client.post(f"/api/logins/{login_id}/policy", headers=headers, json=body)
    assert saved.status_code == 200, saved.text
    assert saved.json()["kind"] == kind
    return saved


def _run(client, headers, login_id, url, bill_id, invoice):
    _ensure_bill(client, headers, bill_id)
    return client.post("/api/runs", headers=headers, json={
        "bill_id": bill_id,
        "vendor_site": url,
        "amount_cents": 5284,
        "payee": PAYEE,
        "invoice_number": invoice,
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "d4" * 8,
        "login_id": login_id,
    })


def test_four_logins_stay_read_only_until_one_is_marked(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers, PIN)
    rows = [
        ("login-rive-5284", "https://banque.rive-claire.example/compte", "b-rive-5284", "RC-5284"),
        ("login-loma-5284", "https://banco.loma-quieta.example/acceso", "b-loma-5284", "LQ-5284"),
        ("login-matsu-5284", "https://ginko.matsu-kura.example/login", "b-matsu-5284", "MK-5284"),
        ("login-wharf-5284", "https://mill.cedar-wharf.example/business/signin", "b-wharf-5284", "CW-5284"),
    ]
    for login_id, url, _bill, _invoice in rows:
        _save(client, headers, login_id, url)
    _save(client, headers, "login-willow-5284", "https://northbank.willow-pier.example/door")
    listed = client.get("/api/logins/policy", headers=headers).json()["policies"]
    assert len(listed) == 5
    assert all(row["kind"] == "" and row["pay_allowed"] == 0 for row in listed)
    for login_id, url, bill_id, invoice in rows:
        refused = _run(client, headers, login_id, url, bill_id, invoice)
        assert refused.status_code == 403, refused.text
        assert "read-only" in refused.json()["detail"]
    word = _run(
        client, headers, "login-willow-5284",
        "https://northbank.willow-pier.example/door", "b-willow-5284", "WP-5284",
    )
    assert word.status_code == 403, word.text
    assert "read-only" in word.json()["detail"]
    mark_finished(client, headers)
    marked = client.post("/api/logins/login-wharf-5284/allow-pay", headers=headers, json={"payment_pin": PIN})
    assert marked.status_code == 200, marked.text
    opened = _run(
        client, headers, "login-wharf-5284",
        "https://mill.cedar-wharf.example/pay", "b-wharf-5284", "CW-5284",
    )
    assert opened.status_code == 409, opened.text
    assert opened.json()["detail"] == "Waiting for your Chrome."
    still = _run(
        client, headers, "login-rive-5284",
        "https://banque.rive-claire.example/compte", "b-rive-5284", "RC-5284",
    )
    assert still.status_code == 403, still.text
    assert "read-only" in still.json()["detail"]
    import server
    business_id = client.get("/api/me", headers=headers).json()["business_id"]
    stored = server.app.state.box.db.login_policy(business_id, "login-wharf-5284")
    assert stored["login_url"].endswith("/business/signin")
    assert stored["host"] == "mill.cedar-wharf.example"
    assert stored["pay_allowed"] == 1
    mismatched = client.post("/api/logins/login-split-5284/policy", headers=headers, json={
        "host": "https://split-window.example/pay",
        "url": "https://not-that-window.example/business/signin",
        "kind": "",
    })
    assert mismatched.status_code == 200, mismatched.text
    split = server.app.state.box.db.login_policy(business_id, "login-split-5284")
    assert split["login_url"] == ""
    assert split["host"] == "split-window.example"
    captured = {}

    def grab(_db, spec):
        captured["spec"] = spec
        return {"id": "held-5284", "status": "starting"}

    monkeypatch.setattr(payrun, "launch", grab)
    sent = client.post("/api/runs", headers=headers, json={
        "bill_id": "b-wharf-open-5284",
        "vendor_site": "https://mill.cedar-wharf.example/pay",
        "amount_cents": 5284,
        "payee": PAYEE,
        "invoice_number": "CW-OPEN",
        "status": "Approved, waiting for Betty",
        "browser_mode": "chrome",
        "device_id": "d4" * 8,
        "login_id": "login-wharf-5284",
    })
    assert sent.status_code == 200, sent.text
    spec = captured["spec"]
    assert spec["vendor_site"].endswith("/pay")
    assert spec["login_url"].endswith("/business/signin")
    assert open_login_site(spec["vendor_site"], spec["login_url"]) == spec["login_url"]
