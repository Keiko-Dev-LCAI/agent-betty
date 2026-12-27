"""Forms, secrets, help, and policies follow structure."""

import json
import shutil
import subprocess
from pathlib import Path

from contacts import notes_blocked
from forms import _trusted
from practice_ai import next_action, plan_form
from tests.aiwait import finish
from tests.test_api import _agree_and_pin, _fresh, _sign_in

ROOT = Path(__file__).resolve().parents[1]
IBAN = "IBAN des Lieferanten DE89 3704 0044 0532 0130 00"
REFUSAL = "Leave SSN, pay, and bank numbers out of contacts."


def test_login_and_submit_follow_the_control_not_the_label():
    outline = {
        "fields": [
            {"ref": "id:correo", "label": "Correo", "name": "login_mail", "type": "email", "autocomplete": "username"},
            {"ref": "id:clave", "label": "Clave", "name": "secret", "type": "password", "autocomplete": "current-password"},
        ],
        "buttons": [{"ref": "id:weiter", "text": "Weiter", "type": "submit"}],
    }
    typed = next_action(outline, {})
    assert typed["action"] == "type"
    assert typed["ref"] == "id:correo"
    filled = {
        "fields": [
            {**outline["fields"][0], "value": "ada@example.com"},
            {**outline["fields"][1], "value": "kept-out"},
        ],
        "buttons": outline["buttons"],
    }
    clicked = next_action(filled, {})
    assert clicked["action"] == "click"
    assert clicked["ref"] == "id:weiter"


def test_model_can_map_a_field_the_keywords_miss():
    outline = {"fields": [{"ref": "id:org", "label": "Organisation", "name": "org", "type": "text"}]}
    known = {"purpose": "open an account", "profile": {"name": "Harbor Grain"}, "vendor": {}}
    local = plan_form(outline, known)
    assert local["fields"] == []
    assert local["needs"] == [{"ref": "id:org", "label": "Organisation", "kind": "words"}]
    mapped = _trusted(
        {"action": "fill", "fields": [{"ref": "id:org", "value": "Harbor Grain", "source": "profile"}]},
        known,
        outline,
    )
    assert mapped["fields"] == [{
        "ref": "id:org", "label": "Organisation", "value": "Harbor Grain", "source": "profile",
    }]
    assert mapped["needs"] == []
    refused = _trusted(
        {"action": "fill", "fields": [{"ref": "id:org", "value": "Other Mill", "source": "profile"}]},
        known,
        outline,
    )
    assert refused["fields"] == []
    assert refused["needs"][0]["label"] == "Organisation"


def test_iban_note_is_refused_and_a_password_sentence_is_kept(monkeypatch, tmp_path):
    assert notes_blocked(IBAN) is True
    assert notes_blocked("reset contact for password") is False
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    cipher = {"iv": "iviviviviviviviv", "ciphertext": "bm90LWJsb2NrZWQ="}
    blocked = client.post("/api/records", headers=headers, json={
        "kind": "contact",
        "id": "c-iban",
        "name": "Marta Klein",
        "notes": IBAN,
        **cipher,
    })
    assert blocked.status_code == 400, blocked.text
    assert blocked.json()["detail"] == REFUSAL
    assert "3704" not in blocked.text
    kept = client.post("/api/records", headers=headers, json={
        "kind": "contact",
        "id": "c-reset",
        "name": "Marta Klein",
        "notes": "reset contact for password",
        **cipher,
    })
    assert kept.status_code == 200, kept.text
    assert "password" not in kept.text
    assert b"3704" not in (tmp_path / "agentbetty.db").read_bytes()


def test_french_category_is_an_id_until_the_browser(monkeypatch, tmp_path):
    calls = []

    class Spy:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            calls.append(json.dumps(messages))
            return {"ok": True, "content": "c0 was the largest share.", "model": "practice", "job_type": job}

    client = _fresh(monkeypatch, tmp_path, mode="demo", BETTY_AI="mock")
    import server
    monkeypatch.setattr(server, "PracticeAI", Spy)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    turned = client.post("/api/settings/report-take", headers=headers, json={"payment_pin": "482913", "take": True})
    assert turned.status_code == 200, turned.text
    spoken = finish(client, client.post("/api/reports/take", headers=headers, json={
        "totals": {"spend_cents": 42000, "open_cents": 0},
        "categories": [{"name": "Fournitures", "cents": 42000}],
        "vendors": [{"name": "Atelier Nord", "cents": 42000}],
    }), headers)
    assert spoken.status_code == 200, spoken.text
    assert calls
    assert "Fournitures" not in calls[0]
    assert "Atelier" not in calls[0]
    assert "c0" in calls[0]
    assert "v0" in calls[0]


def test_browser_help_policy_and_labels():
    node = shutil.which("node")
    assert node
    script = r"""
import { pickHelp, dataExcerpts } from "./static/js/ask.js";
import { notesBlocked } from "./static/js/contacts.js";
import { moneyLimitCents, policyNote } from "./static/js/policies.js";
import { applyReportLabels, publicTake, reportLabels, reportPack } from "./static/js/reports.js";
import { spokenText } from "./static/js/briefing.js";

const help = pickHelp("¿Cómo invito a un aprobador?", "## Team\n\nAdd an Approver from Team.\n\n## Bills\n\nPay now\n");
if (!help.includes("## Team") || !help.includes("## Bills")) process.exit(2);
if (help.includes("Add an Approver")) process.exit(3);
const english = pickHelp("How do I add an Approver?", "## Team\n\nAdd an Approver from Team.\n\n## Bills\n\nPay now\n");
if (!english.includes("Add an Approver")) process.exit(4);

const policy = [{ title: "Facturas", tags: ["spending"], body: "Facturas de más de $350 necesitan al dueño" }];
const high = { amount_cents: 42000, status: "Unpaid", category: "Office" };
if (!policyNote(policy, high, {}).includes("Facturas")) process.exit(5);
if (policyNote(policy, { amount_cents: 20000, status: "Unpaid" }, {}) !== "") process.exit(6);
const bare = [{ title: "Spend", tags: ["spending"], body: "Ask the owner first." }];
if (policyNote(bare, { amount_cents: 500000, status: "Unpaid" }, {}) !== "") process.exit(7);
if (moneyLimitCents(policy[0]) !== 35000) process.exit(8);
const drafted = [{ title: "Facturas", tags: ["spending"], draft: true, limit_cents: 35000, body: policy[0].body }];
if (policyNote(drafted, high, {}) !== "") process.exit(9);
const words = [{ title: "Approval policy", tags: ["approvals"], body: "Edit me. An Approver reviews the bill." }];
if (!policyNote(words, { status: "Waiting approval", amount_cents: 1200 }, {}).includes("Approval policy")) process.exit(10);

if (!notesBlocked("Kontonummer DE89 3704 0044 0532 0130 00 bleibt draußen")) process.exit(11);
if (notesBlocked("reset contact for password")) process.exit(12);

const excerpt = dataExcerpts("notice", { bills: [], vendors: [], contacts: [], policies: [
  { title: "Notice", body: "The tax id stays on the form." },
  { title: "Notice", body: "Use DE89 3704 0044 0532 0130 00" },
]});
if (!excerpt.includes("tax id")) process.exit(13);
if (excerpt.includes("DE89")) process.exit(14);

const said = spokenText("Ring DE89 3704 0044 0532 0130 00 after lunch.");
if (said.includes("DE89") || said.includes("3704")) process.exit(15);
if (!said.toLowerCase().includes("lunch")) process.exit(16);

const pack = reportPack({
  bills: [{ id: "f", vendor_id: "v", status: "Paid", paid_date: "2026-12-02", amount_cents: 42000, category: "Fournitures", due_date: "2026-12-01" }],
  vendors: [{ id: "v", legal_name: "Atelier Nord" }],
  activity: [{ action: "bill_paid", target: "f" }], runs: [], today: "2026-12-19", from: "2026-12-01", to: "2026-12-19",
});
const posted = JSON.stringify(publicTake(pack));
if (posted.includes("Fournitures") || posted.includes("Atelier")) process.exit(17);
const labels = reportLabels(pack);
if (labels.c0 !== "Fournitures") process.exit(18);
if (applyReportLabels("c0 led the period.", labels) !== "Fournitures led the period.") process.exit(19);
console.log("ok");
"""
    ran = subprocess.run([node, "--input-type=module", "--eval", script], cwd=ROOT, capture_output=True, text=True, check=False)  # noqa: S603  argument list is written here; the shell is not used
    assert ran.returncode == 0, ran.stderr + ran.stdout
    assert ran.stdout.strip() == "ok"
