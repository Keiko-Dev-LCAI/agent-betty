"""Login CSV import stays in the browser and posts ciphertext only."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_login_import_rules(tmp_path):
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
const formats = {
  chrome: "name,url,username,password,note\nShop,https://shop.example/login,ada,PlainSecret99,hi\n",
  firefox: "url,username,password,httpRealm\nhttps://shop.example/login,ada,PlainSecret99,x\n",
  bitwarden: "login_uri,login_username,login_password,name\nhttps://shop.example/login,ada,PlainSecret99,Shop\n",
  "1password": "Title,Url,Username,Password\nShop,https://shop.example/login,ada,PlainSecret99\n",
  lastpass: "url,username,password,extra,name,grouping\nhttps://shop.example/login,ada,PlainSecret99,note,Shop,work\n",
};
for (const [name, text] of Object.entries(formats)) {
  const parsed = parseLoginCsv(text);
  if (parsed.format !== name) throw new Error("format " + name + " " + parsed.format);
  if (parsed.rows.length !== 1 || parsed.rows[0].host !== "shop.example") throw new Error("row " + name);
  if (parsed.rows[0].checked !== false) throw new Error("ticked " + name);
}
const local = parseLoginCsv("url,username,password\nhttp://shop.example,ada,secret\nhttps://127.0.0.1/login,ada,secret\nhttps://localhost/a,ada,secret\nhttps://shop.example,ada,\nhttps://10.1.1.1/a,ada,secret\n");
if (local.rows.length !== 0) throw new Error("private rows were kept");
const review = markReview(parseLoginCsv(formats.chrome).rows, [{ site: "https://shop.example", username: "ada" }]);
if (!review[0].duplicate || review[0].checked) throw new Error("duplicate");
review[0].checked = true;
if (savePlan(review).length !== 0) throw new Error("duplicate saved");
review[0].replace = true;
if (savePlan(review).length !== 1) throw new Error("replace");
const fresh = markReview(parseLoginCsv(formats.chrome).rows, []);
fresh[0].checked = false;
if (savePlan(fresh).length !== 0) throw new Error("unticked saved");
fresh[0].checked = true;
const bodies = JSON.stringify(postedBodies(savePlan(fresh), "482913"));
if (bodies.includes("PlainSecret99") || bodies.includes("ada")) throw new Error("plaintext posted");
if (!bodies.includes("shop.example")) throw new Error("host missing");
const sample = markReview(parseLoginCsv(sampleLoginCsv("https://biller.example")).rows, [], "https://biller.example");
if (sample.length !== 4 || !sample[0].sample || sample[1].sample) throw new Error("sample flag");
sample.forEach((row) => { row.checked = true; });
const decision = demoDecision(savePlan(sample));
if (decision.ok || decision.message !== "Demo mode can't save real logins.") throw new Error("demo");
const only = sample.map((row) => ({ ...row, checked: row.sample }));
if (!demoDecision(savePlan(only)).ok) throw new Error("sample row");
const state = { rows: fresh.map((row) => ({ ...row })), pending: [["secret"]], text: "PlainSecret99" };
wipeImport(state);
if (state.rows.length !== 0 || state.text !== "" || state.pending.length !== 0 || !state.wiped) throw new Error("wipe");
const html = importHtml({ phase: "review", rows: [{ host: "shop.example", username: "ada", password: "PlainSecret99", kind: "vendor", duplicate: false, checked: false }] }, (value) => String(value));
if (!html.includes(IMPORT_WARNING) || html.includes("PlainSecret99")) throw new Error("html");
if (!html.includes("checkbox") || html.includes(" checked")) throw new Error("boxes");
console.log("ok");
""")
    done = subprocess.run(["node", str(harness)], check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"
