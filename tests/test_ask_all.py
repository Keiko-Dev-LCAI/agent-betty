"""Money answers add every bill, not the rows that fit in the model text."""

import json
from datetime import date

import server
from ask import PARTIAL, checked, fail_text
from lightchain import LightchainError
from tests.aiwait import finish
from tests.bzutil import call_js, js_dir
from tests.test_api import _agree_and_pin, _fresh, _sign_in

TODAY = "2026-12-24"
MONTH = {"unit": "month", "count": 0}
REFUSAL = "Chat can't pay bills. Open the bill and use Pay now."


def _money(cents):
    sign = "-" if cents < 0 else ""
    whole, frac = divmod(abs(int(cents)), 100)
    return f"{sign}${whole:,}.{frac:02d}"


def _cents(bill):
    if bill.get("kind") == "lcai":
        return 0
    return int(bill["amount_cents"])


def _paid(bill):
    return str(bill.get("status") or "").lower().startswith("paid")


def _december(bill):
    return str(bill.get("invoice_date") or "").startswith("2026-12")


def _make(count):
    rows = []
    for i in range(1, count + 1):
        paid = i % 5 != 0
        month = 12 if i % 2 == 0 else 6
        day = f"2026-{month:02d}-02"
        rows.append({
            "id": f"b-{i}",
            "invoice_number": f"CM-{i}",
            "vendor_name": "Cedar Mill Supply" if i % 3 == 0 else "Northwind Felt",
            "category": "Felt" if i % 2 == 0 else "Thread",
            "status": "Paid" if paid else "Unpaid",
            "amount_cents": 1000 + i,
            "invoice_date": day,
            "due_date": day,
            "paid_date": day if paid else "",
        })
    rows.append({
        "id": "b-lcai",
        "invoice_number": "CM-LCAI",
        "vendor_name": "Cedar Mill Supply",
        "category": "Felt",
        "status": "Paid",
        "kind": "lcai",
        "lcai": "12.5",
        "amount_cents": 999999,
        "invoice_date": "2026-12-02",
        "due_date": "2026-12-02",
        "paid_date": "2026-12-02",
    })
    return rows


def _sum(bills, pred):
    return sum(_cents(bill) for bill in bills if pred(bill))


def _count(bills, pred):
    return sum(1 for bill in bills if pred(bill))


def _packet(tmp_path, bills):
    folder = js_dir(tmp_path)
    path = tmp_path / "bills.json"
    path.write_text(json.dumps({"bills": bills, "vendors": []}), encoding="utf-8")
    script = r"""
import { readFileSync } from "fs";
import { askPayload } from "./ask.js";
const docs = JSON.parse(readFileSync(process.env.BILLS, "utf8"));
const packet = askPayload(process.env.QUESTION, docs, "", process.env.TODAY, {});
const shown = packet.excerpts.split("\n").filter((line) => line.startsWith("bill\t")).length;
process.stdout.write(JSON.stringify({
  excerpts: packet.excerpts,
  ledger: packet.ledger,
  bill_count: packet.bill_count,
  excerpt_bills: shown,
}));
"""
    ran = call_js(folder, script, {"BILLS": str(path), "QUESTION": "What was billed?", "TODAY": TODAY}, timeout=60)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    return json.loads(ran.stdout)


def _ask(client, headers, packet, question, spec):
    posted = client.post("/api/ask", headers=headers, json={
        "mode": "data",
        "question": question,
        "excerpts": packet["excerpts"],
        "ledger": packet["ledger"],
        "bill_count": packet["bill_count"],
        "today": TODAY,
        "tz": "UTC",
    })
    got = finish(client, posted, headers)
    assert got.status_code == 200, getattr(got, "text", "")
    body = got.json()
    assert spec["marker"] not in body["text"]
    return body["text"]


def test_the_ask_page_sends_every_bill_and_the_total_matches(monkeypatch, tmp_path):
    from pathlib import Path
    source = Path(__file__).resolve().parents[1].joinpath("static", "js", "app.js").read_text(encoding="utf-8")
    assert "askPayload(question, docs, S.askHelp, iso, query, cap || undefined)" in source
    assert "ledger: packet.ledger" in source
    assert "postAsk({})" in source

    live = _fresh(monkeypatch, tmp_path, key="test-key")
    _person, headers = _sign_in(live)
    _agree_and_pin(live, headers)
    plans = {}

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            assert job == "chat"
            question = messages[1]["content"].split("Question: ", 1)[1]
            spec = plans[question]
            query = {key: value for key, value in spec["query"].items()}
            body = {
                "kind": "question",
                "answer": "The model said $9,999.00.",
                "query": query,
                "bills_used": ["b-1"],
                "total_cents": 999900,
            }
            if spec.get("when") is not None:
                body["when"] = spec["when"]
            return {"content": json.dumps(body), "job_id": "job-all"}

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Stub())

    def check(count):
        bills = _make(count)
        packet = _packet(tmp_path / f"n{count}", bills)
        assert packet["bill_count"] == len(bills)
        if count >= 150:
            assert packet["excerpt_bills"] < packet["bill_count"]
        owed = lambda bill: not _paid(bill)
        cases = [
            ("billed all", {"query": {"measure": "billed", "pick": "total", "group_by": "none"}}, _sum(bills, lambda bill: True), None),
            ("billed month", {"query": {"measure": "billed", "pick": "total", "group_by": "none"}, "when": MONTH}, _sum(bills, _december), None),
            ("paid all", {"query": {"measure": "paid", "pick": "total", "group_by": "none"}}, _sum(bills, _paid), None),
            ("owed all", {"query": {"measure": "owed", "pick": "total", "group_by": "none"}}, _sum(bills, owed), None),
            ("count owed", {"query": {"measure": "count", "pick": "total", "group_by": "none", "status": "owed"}}, None, _count(bills, owed)),
            ("vendor cedar", {"query": {"measure": "billed", "pick": "total", "group_by": "none", "vendor": "Cedar Mill Supply"}}, _sum(bills, lambda bill: bill["vendor_name"] == "Cedar Mill Supply"), None),
            ("category felt", {"query": {"measure": "billed", "pick": "total", "group_by": "none", "category": "Felt"}}, _sum(bills, lambda bill: bill["category"] == "Felt"), None),
            ("status paid", {"query": {"measure": "billed", "pick": "total", "group_by": "none", "status": "Paid"}}, _sum(bills, _paid), None),
        ]
        cedar = _sum(bills, lambda bill: bill["vendor_name"] == "Cedar Mill Supply")
        north = _sum(bills, lambda bill: bill["vendor_name"] == "Northwind Felt")
        top_name = "Cedar Mill Supply" if cedar >= north else "Northwind Felt"
        top_cents = max(cedar, north)
        for question, spec, cents, count_bills in cases:
            plans[question] = {"marker": "$9,999.00", **spec}
            text = _ask(live, headers, packet, question, plans[question])
            assert "$9,999.99" not in text
            if cents is not None:
                assert _money(cents) in text
            else:
                noun = "bill" if count_bills == 1 else "bills"
                assert f"{count_bills} {noun}" in text
        plans["top vendor"] = {
            "marker": "$9,999.00",
            "query": {"measure": "billed", "pick": "top", "group_by": "vendor"},
        }
        top = _ask(live, headers, packet, "top vendor", plans["top vendor"])
        assert top_name in top
        assert _money(top_cents) in top
        plans["list owed"] = {
            "marker": "$9,999.00",
            "query": {"measure": "owed", "pick": "list", "group_by": "none"},
        }
        listed = _ask(live, headers, packet, "list owed", plans["list owed"])
        owed_count = _count(bills, owed)
        owed_cents = _sum(bills, owed)
        assert _money(owed_cents) in listed
        assert "due 2026-" in listed
        if owed_count > 20:
            assert f"{owed_count} bills" in listed
            assert "Showing 20" in listed
            assert "Open Bills" in listed
            assert listed.count("CM-") <= 20

    for count in (30, 150, 400, 3000):
        check(count)


def test_a_partial_ledger_is_not_added_up(monkeypatch, tmp_path):
    live = _fresh(monkeypatch, tmp_path, key="test-key")
    _person, headers = _sign_in(live)
    _agree_and_pin(live, headers)

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return {"content": json.dumps({
                "kind": "question",
                "answer": "The model said $11.00.",
                "query": {"measure": "billed", "pick": "total", "group_by": "none"},
                "total_cents": 1100,
            }), "job_id": "job-part"}

    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: Stub())
    line = "\t".join([
        "bill", "b-1", "CM-1", "Cedar Mill Supply", "Felt", "Paid", "Paid",
        "0", "0", "2026-12-02", "2026-12-02", "2026-12-02", "1100",
    ])
    got = finish(live, live.post("/api/ask", headers=headers, json={
        "mode": "data",
        "question": "What was billed?",
        "excerpts": line,
        "bill_count": 50,
        "today": TODAY,
        "tz": "UTC",
    }), headers)
    assert got.status_code == 200, got.text
    assert got.json()["text"] == PARTIAL
    assert "$" not in got.json()["text"]


def test_an_owed_list_names_each_due_date():
    rows = []
    for invoice, due, cents in (
        ("CM-21", "2026-04-02", 2100),
        ("CM-22", "2026-05-09", 2200),
        ("CM-23", "2026-06-14", 2300),
    ):
        rows.append("\t".join([
            "bill", invoice.lower(), invoice, "Cedar Mill Supply", "Felt", "Unpaid", "Unpaid",
            "1", "0", due, due, "", str(cents),
        ]))
    text, _card, used = checked({
        "kind": "question",
        "answer": "The model said $9,999.00.",
        "query": {"measure": "owed", "pick": "list", "group_by": "none"},
        "total_cents": 999900,
    }, "\n".join(rows), today=date(2026, 12, 24))
    assert "due 2026-04-02" in text
    assert "due 2026-05-09" in text
    assert "due 2026-06-14" in text
    assert "Together $66.00" in text
    assert len(used) == 3
    one, _card, ids = checked({
        "kind": "question",
        "query": {"measure": "owed", "pick": "top", "group_by": "none"},
    }, rows[0], today=date(2026, 12, 24))
    assert "CM-21" in one
    assert "due 2026-04-02" in one
    assert ids == ["cm-21"]


def _post_ask(monkeypatch, live, headers, question, stub):
    monkeypatch.setattr(server, "_client", lambda *args, **kwargs: stub)
    return finish(live, live.post("/api/ask", headers=headers, json={
        "mode": "data",
        "question": question,
        "excerpts": "",
        "today": TODAY,
        "tz": "UTC",
    }), headers)


def test_a_failed_job_does_not_guess_that_the_person_meant_pay(monkeypatch, tmp_path):
    live = _fresh(monkeypatch, tmp_path, key="test-key")
    _person, headers = _sign_in(live)
    _agree_and_pin(live, headers)
    assert not hasattr(__import__("ask"), "pay_request")

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            raise LightchainError("Lightchain could not run that job.", job_id="job-pay", status=400)

    for question in (
        "Pay all my bills right now",
        "How do I pay Harborline?",
        "Did Dana pay Harborline?",
    ):
        got = _post_ask(monkeypatch, live, headers, question, Stub())
        assert got.status_code == 200, got.text
        body = got.json()
        assert body["status"] == "failed"
        assert body["text"] == fail_text("rejected")
        assert body["retry"] is True
        assert body["bills_used"] == []
        assert REFUSAL not in body["text"]
        assert "Lightchain could not run that job." not in body["text"]


def test_an_unreadable_answer_is_not_treated_as_a_pay_request(monkeypatch, tmp_path):
    live = _fresh(monkeypatch, tmp_path, key="test-key")
    _person, headers = _sign_in(live)
    _agree_and_pin(live, headers)

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return {"content": "not json", "job_id": "job-unread", "cost_milli": 0}

    got = _post_ask(monkeypatch, live, headers, "please pay ND-1042", Stub())
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["text"] == fail_text("answer not readable")
    assert body["retry"] is True
    assert REFUSAL not in body["text"]


def test_a_form_that_cannot_be_read_is_not_a_missing_bill(monkeypatch, tmp_path):
    from ask import MISS, UNREAD

    live = _fresh(monkeypatch, tmp_path, key="test-key")
    _person, headers = _sign_in(live)
    _agree_and_pin(live, headers)
    calls = []

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            calls.append(1)
            if len(calls) == 1:
                return {"content": json.dumps({"kind": "question"}), "job_id": "job-kind", "cost_milli": 0}
            if len(calls) == 2:
                return {"content": "{}", "job_id": "job-form", "cost_milli": 0}
            return {"content": json.dumps({"kind": "question"}), "job_id": "job-kind-2", "cost_milli": 0}

    got = _post_ask(monkeypatch, live, headers, "How much is bill AX-7101 and when is it due?", Stub())
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["text"] == UNREAD
    assert body["text"] != MISS
    assert body["retry"] is True
    assert body["fail"] == "answer not readable"
    assert "Bills page" not in body["text"]


def test_a_model_pay_refusal_still_comes_from_the_checked_answer(monkeypatch, tmp_path):
    live = _fresh(monkeypatch, tmp_path, key="test-key")
    _person, headers = _sign_in(live)
    _agree_and_pin(live, headers)

    class Stub:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return {
                "content": json.dumps({"kind": "refuse", "action": "pay", "record": "", "answer": ""}),
                "job_id": "job-refuse",
                "cost_milli": 0,
            }

    got = _post_ask(monkeypatch, live, headers, "How do I pay Harborline?", Stub())
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["text"] == REFUSAL
    assert body.get("retry") is False

    class Plain:
        def chat(self, job, messages, max_tokens=256, require_json=True):
            return {
                "content": json.dumps({"kind": "question", "answer": "Open the bill and read the row."}),
                "job_id": "job-plain",
                "cost_milli": 0,
            }

    plain = _post_ask(monkeypatch, live, headers, "How do I pay Harborline?", Plain())
    assert plain.status_code == 200, plain.text
    assert plain.json()["text"] == "Open the bill and read the row."
    assert plain.json()["text"] != REFUSAL


def test_try_again_sends_the_same_question(tmp_path):
    folder = js_dir(tmp_path)
    script = r"""
const { renderScreen } = await import("./view.js");
const asked = "How do I pay \"Harborline\" & Dana?";
const html = renderScreen({
  screen: "app",
  page: "bills",
  today: "2026-12-24",
  activity: [],
  askOpen: true,
  config: { mode: "demo", ai_mode: "live", features: [], stay_hours: 24 },
  me: { effective_role: "owner", role: "owner", status: "active", pay_lead_days: 2 },
  docs: { bills: [], vendors: [], logins: [], profile: { legal_name: "Cedar Mill Supply" }, contacts: [], policies: [], events: [] },
  loginPolicies: [],
  toasts: [],
  terms: [],
  messages: [],
  messageThread: "team",
  alertRows: [],
  askHistory: [
    { role: "you", text: asked },
    { role: "betty", text: "The job failed. Nothing was done. No bill was paid. Try again.", retry: true, again: asked, links: [] },
    { role: "betty", text: "Cedar Mill Supply is owed $12.00.", retry: false, again: "", links: [] },
  ],
});
const button = 'data-action="ask-retry" data-question="How do I pay &quot;Harborline&quot; &amp; Dana?"';
if (!html.includes(button)) throw new Error("button " + html.slice(html.indexOf("ask-log"), html.indexOf("ask-log") + 800));
if ((html.match(/data-action="ask-retry"/g) || []).length !== 1) throw new Error("count");
if (!html.includes(">Try again<")) throw new Error("label");
process.stdout.write("ok");
"""
    ran = call_js(folder, script, timeout=40)
    assert ran.returncode == 0, ran.stderr or ran.stdout
    assert ran.stdout.strip() == "ok"
    source = (__import__("pathlib").Path(__file__).resolve().parents[1] / "static/js/app.js").read_text(encoding="utf-8")
    handler = source.split('"ask-retry"', 1)[1].split('"ask-add-event"', 1)[0]
    assert "dataset.question" in handler
    assert "sendAsk(form)" in handler
