"""Two records keep both contents when their ids would otherwise collide."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = (ROOT / "static" / "js" / "app.js").read_text(encoding="utf-8")
FAILOPEN = ROOT / "static" / "js" / "failopen.js"


def _body(text, name):
    marker = f"function {name}("
    start = text.index(marker)
    rest = text[start:]
    end = len(rest)
    for needle in ("\nasync function ", "\nfunction ", "\nexport async function ", "\nexport function "):
        at = rest.find(needle, 1)
        if at != -1:
            end = min(end, at)
    return rest[:end]


def _id_call(body):
    for kind in ("importRowId", "clientRecordId", "ensureOpenedId"):
        at = body.find(f"{kind}(")
        if at == -1:
            continue
        depth = 0
        for index in range(at, len(body)):
            char = body[index]
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth == 0:
                    return body[at:index + 1]
    raise AssertionError("no id call")


def _release_line(body):
    match = re.search(r"releaseImportRow\([^;]*\);", body)
    if match:
        return match.group(0)
    match = re.search(r"releaseFreshId\([^;]*\);", body)
    if match:
        return match.group(0)
    return ""


def _helpers():
    parts = []
    for name in ("ensureOpenedId", "importRowId", "releaseImportRow", "formImportPlace", "idFromControl", "releaseStampedId", "stampOpenIds"):
        if f"function {name}(" in APP:
            parts.append(_body(APP, name))
    return "\n".join(parts)


def _node(script):
    ran = subprocess.run(  # noqa: S603
        ["node", "--input-type=module", "-e", script],  # noqa: S607
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        env={**dict(subprocess.os.environ), "FAILOPEN": str(FAILOPEN)},
    )
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"


def _script(inner):
    return f"""
import {{ pathToFileURL }} from "url";
const fail = await import(pathToFileURL(process.env.FAILOPEN).href);
const clientRecordId = fail.clientRecordId;
const releaseFreshId = fail.releaseFreshId;
const S = {{ openedIds: {{}}, formPlaces: 0 }};
{_helpers()}
{inner}
process.stdout.write("ok");
"""


def test_two_logins_for_one_site_keep_both_passwords():
    save = _body(APP, "saveImportedLogins")
    expr = re.search(r"const id = (prev \? prev\.id : .+);", save).group(1)
    _node(_script(f"""
const chosen = [
  {{ label: "Bank", url: "https://bank.example/login", username: "ada", password: "pw-ada" }},
  {{ label: "Bank", url: "https://bank.example/login", username: "bea", password: "pw-bea" }},
];
const saved = new Map();
for (const [index, row] of chosen.entries()) {{
  const prev = null;
  const id = {expr};
  saved.set(id, {{ username: row.username, password: row.password }});
}}
if (saved.size !== 2) throw new Error("logins " + saved.size);
const names = [...saved.values()].map((row) => row.username).sort().join(",");
if (names !== "ada,bea") throw new Error(names);
const words = [...saved.values()].map((row) => row.password).sort().join(",");
if (words !== "pw-ada,pw-bea") throw new Error(words);
"""))


def test_two_office_vendors_of_one_name_keep_both_accounts():
    body = _body(APP, "importOfficeVendors")
    expr = _id_call(body)
    _node(_script(f"""
const chosen = [
  {{ vendor_name: "Mill", account_number: "111", phone: "555-0101" }},
  {{ vendor_name: "Mill", account_number: "222", phone: "555-0102" }},
];
const saved = new Map();
for (const [index, row] of chosen.entries()) {{
  const id = {expr};
  saved.set(id, {{ account: row.account_number, phone: row.phone }});
}}
if (saved.size !== 2) throw new Error("office vendors " + saved.size);
const accounts = [...saved.values()].map((row) => row.account).sort().join(",");
if (accounts !== "111,222") throw new Error(accounts);
const phones = [...saved.values()].map((row) => row.phone).sort().join(",");
if (phones !== "555-0101,555-0102") throw new Error(phones);
"""))


def test_two_setup_vendors_of_one_name_keep_both_accounts():
    body = _body(APP, "saveSetupVendors")
    expr = _id_call(body)
    _node(_script(f"""
const chosen = [
  {{ legal_name: "Mill", pay_site: "https://mill.example", account_number: "111" }},
  {{ legal_name: "Mill", pay_site: "https://mill.example", account_number: "222" }},
];
const saved = new Map();
for (const [index, row] of chosen.entries()) {{
  const id = {expr};
  saved.set(id, {{ account: row.account_number, site: row.pay_site }});
}}
if (saved.size !== 2) throw new Error("setup vendors " + saved.size);
const accounts = [...saved.values()].map((row) => row.account).sort().join(",");
if (accounts !== "111,222") throw new Error(accounts);
"""))


def test_same_reorder_twice_keeps_the_changed_draft():
    body = _body(APP, "draftReorder")
    expr = _id_call(body)
    release = _release_line(body)
    _node(_script(f"""
const item = {{ vendorId: "v-mill", amountCents: 1800, notes: "Flour x 2" }};
const index = 0;
const first = {expr};
const retry = {expr};
if (first !== retry) throw new Error("retry lost the id");
{release}
item.notes = "Flour x 3";
const later = {expr};
if (later === first) throw new Error("later draft reused the id");
const saved = new Map();
saved.set(first, "Flour x 2");
saved.set(later, item.notes);
if (saved.size !== 2) throw new Error("reorders " + saved.size);
const notes = [...saved.values()].sort().join(",");
if (notes !== "Flour x 2,Flour x 3") throw new Error(notes);
"""))
    assert "saveNew(" in body
    assert body.index("saveNew(") < body.index("releaseImportRow(")


def test_two_forms_without_a_run_id_keep_both():
    body = _body(APP, "keepSubmittedForm")
    expr = _id_call(body)
    _node(_script(f"""
const results = [
  {{ host: "ada.example", fields: "Ada" }},
  {{ host: "bea.example", fields: "Bea" }},
];
const saved = new Map();
for (const result of results) {{
  const id = {expr};
  saved.set(id, {{ host: result.host, fields: result.fields }});
}}
if (saved.size !== 2) throw new Error("forms " + saved.size);
const hosts = [...saved.values()].map((row) => row.host).sort().join(",");
if (hosts !== "ada.example,bea.example") throw new Error(hosts);
const again = results[0];
const retry = {expr.replace("result", "again")};
if (retry !== saved.keys().next().value) throw new Error("form retry lost the id");
"""))
    assert '|| "one"' not in body


def test_two_notes_without_leaving_the_page_keep_both():
    note = _body(APP, "saveNote")
    expr = re.search(r"const id = (.+);", note).group(1)
    releases = "\n".join(re.findall(r"^.*\brelease\w*\(.*\);", note, re.M))
    _node(_script(f"""
const el = {{ dataset: {{ action: "save-note", newPrefix: "note" }} }};
const root = {{ querySelectorAll() {{ return [el]; }} }};
stampOpenIds(root);
const first = {expr};
const retry = {expr};
if (!first || first !== retry) throw new Error("retry lost the id");
{releases}
stampOpenIds(root);
const second = {expr};
if (second === first) throw new Error("second note reused the id");
const saved = new Map();
saved.set(first, {{ title: "Milk delivery", body: "Tuesday" }});
saved.set(second, {{ title: "Call the mill", body: "Ask about flour" }});
if (saved.size !== 2) throw new Error("notes " + saved.size);
const titles = [...saved.values()].map((row) => row.title).sort().join(",");
if (titles !== "Call the mill,Milk delivery") throw new Error(titles);
const bodies = [...saved.values()].map((row) => row.body).sort().join(",");
if (bodies !== "Ask about flour,Tuesday") throw new Error(bodies);
"""))
    assert note.index("saveNew(") < note.index("release")


def test_one_opened_form_gives_its_id_back_after_the_save():
    bill = _body(APP, "saveBill")
    releases = "\n".join(re.findall(r"^.*\brelease\w*\(.*\);", bill, re.M))
    _node(_script(f"""
const el = {{ dataset: {{ action: "save-bill", newPrefix: "b" }}, form: {{ id: "bill-form" }} }};
const root = {{ querySelectorAll() {{ return [el]; }} }};
stampOpenIds(root);
const first = idFromControl(el, "b");
const retry = idFromControl(el, "b");
if (!first || first !== retry) throw new Error("retry lost the id");
{releases}
stampOpenIds(root);
const second = idFromControl(el, "b");
if (second === first) throw new Error("opened form kept its id");
const saved = new Map();
saved.set(first, {{ invoice: "M-1", amount: "12.50" }});
saved.set(second, {{ invoice: "M-2", amount: "40.00" }});
if (saved.size !== 2) throw new Error("bills " + saved.size);
const invoices = [...saved.values()].map((row) => row.invoice).sort().join(",");
if (invoices !== "M-1,M-2") throw new Error(invoices);
const amounts = [...saved.values()].map((row) => row.amount).sort().join(",");
if (amounts !== "12.50,40.00") throw new Error(amounts);
"""))
    assert "function ensureOpenedId(" not in APP
    login = _body(APP, "saveLogin")
    vendor = _body(APP, "saveVendor")
    assert bill.index("saveNew(") < bill.index("releaseStampedId(")
    assert login.index("saveNew(") < login.index("releaseStampedId(")
    assert vendor.index("commitVendor(") < vendor.index("releaseStampedId(")


def test_two_rows_pressed_quickly_keep_both():
    guard = _body(APP, "guard")
    assert "pressKey(el)" in guard
    _node(_script(f"""
let pressedAction = "";
const pressing = new Set();
{_body(APP, "pressKey")}
{guard}
const rows = [
  {{ key: "vendor", name: "Mill" }},
  {{ key: "amount", name: "Harbor" }},
];
const saved = [];
let release;
const gate = new Promise((resolve) => {{ release = resolve; }});
const buttons = rows.map((row) => ({{
  dataset: {{ action: "sheet-sort", key: row.key }},
  setAttribute() {{}},
  removeAttribute() {{}},
  row,
}}));
const run = guard(async (el) => {{
  saved.push({{ key: el.dataset.key, name: el.row.name }});
  await gate;
}});
const pending = Promise.all(buttons.map((el) => run(el)));
await Promise.resolve();
if (saved.length !== 2) throw new Error("presses " + saved.length);
release();
await pending;
const names = saved.map((row) => row.name).sort().join(",");
if (names !== "Harbor,Mill") throw new Error(names);
const keys = saved.map((row) => row.key).sort().join(",");
if (keys !== "amount,vendor") throw new Error(keys);
"""))
