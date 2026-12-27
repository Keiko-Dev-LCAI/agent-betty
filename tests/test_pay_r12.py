"""A changed pay detail is named. Shared endings are not the same vendor."""

import importlib
import json
import shutil
import subprocess
from pathlib import Path

from hosts import registrable
from tests.buildnum import strip_build

ROOT = Path(__file__).resolve().parents[1]
HOSTS = (
    "shop.example.co.za",
    "other.co.za",
    "www.ck",
    "other.ck",
    "kelp.github.io",
    "other.github.io",
    "marlowtiles.co.uk",
    "quickbilling.co.uk",
    "shop.marlowtiles.co.uk",
    "pay.marlowtiles.example.quickbilling.example",
)


def test_payment_notes_name_a_changed_pay_detail():
    done = subprocess.run(
        ["node", "tests/intake.mjs"],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "INTAKE_OK" in done.stdout


def test_pay_sites_use_the_public_suffix_list():
    script = (
        "import { ensureSuffixRules, registrableHost } from './static/js/intake.js';\n"
        "await ensureSuffixRules();\n"
        "const hosts = JSON.parse(process.argv[1]);\n"
        "const out = {};\n"
        "for (const host of hosts) out[host] = registrableHost(host);\n"
        "process.stdout.write(JSON.stringify(out));\n"
    )
    done = subprocess.run(
        ["node", "--input-type=module", "--eval", script, json.dumps(HOSTS)],  # noqa: S603, S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    got = json.loads(done.stdout)
    for host in HOSTS:
        assert got[host] == registrable(host), host


def test_the_desk_module_opens_when_the_list_is_missing(tmp_path):
    folder = tmp_path / "js"
    folder.mkdir()
    (folder / "intake.js").write_text(strip_build((ROOT / "static" / "js" / "intake.js").read_text(encoding="utf-8")), encoding="utf-8")
    shutil.copy(ROOT / "static" / "js" / "program.js", folder / "program.js")
    script = (
        "import { planIntake } from './intake.js';\n"
        "const plan = await planIntake({ guess: { vendor: 'Harbor', invoice: 'HS-1', amount: '5.00' }, text: 'Harbor\\nInvoice HS-1\\nAmount $5.00', failed: false, vendors: [] });\n"
        "if (!plan || plan.kind !== 'draft') throw new Error(plan && plan.kind || 'blank');\n"
        "process.stdout.write('ok');\n"
    )
    done = subprocess.run(
        ["node", "--input-type=module", "--eval", script],  # noqa: S603, S607
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "ok"


def test_the_page_reads_the_same_suffix_file(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    import server
    from fastapi.testclient import TestClient

    client = TestClient(importlib.reload(server).app)
    response = client.get("/lists/public_suffix_list.dat")
    assert response.status_code == 200
    listed = (ROOT / "lists" / "public_suffix_list.dat").read_bytes()
    assert response.content == listed
