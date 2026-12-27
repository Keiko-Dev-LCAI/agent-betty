"""A draft is not filled in by accident, and Confirm waits for the fields."""

from pathlib import Path

from tests.test_f1 import _open
from tests.test_f7 import _pin, _record

ROOT = Path(__file__).resolve().parents[1]


def _body(source, name):
    for marker in (f"async function {name}(", f"function {name}("):
        start = source.find(marker)
        if start != -1:
            break
    else:
        raise AssertionError(name)
    ends = [source.find(token, start + len(marker)) for token in ("\nfunction ", "\nasync function ")]
    ends = [at for at in ends if at != -1]
    return source[start:min(ends) if ends else len(source)]


def test_a_blank_draft_does_not_pick_a_vendor_or_today():
    view = (ROOT / "static/js/view.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    form = _body(view, "billForm")
    named = _body(view, "addedByName")
    confirm = _body(app, "confirmDraft")
    draft = _body(app, "saveIntakeDraft")
    assert 'Choose a vendor' in form
    assert 'value=""' in form
    assert 'picked ? "" : " selected"' in form
    assert "invoice_date || s.today" not in form
    assert 'value.invoice_date || ""' in form
    assert "addedByName(s, value.added_by" in form
    assert "shortWallet(value.added_by" not in form
    assert "member_wallet" in named
    assert 'return "You"' in named
    assert "added_by:" in draft
    assert 'S.error = "Fill in every field."' in confirm
    assert confirm.index("Fill in every field.") < confirm.index('bill.status = "Unpaid"')
    assert "due_date" in confirm
    assert "amount_cents" in confirm


def test_the_server_refuses_confirm_until_the_fields_are_there(monkeypatch, tmp_path):
    client, headers, _biz = _open(monkeypatch, tmp_path)
    made = _record(client, headers, "bill", "b-empty", draft=True, file_name="scan.pdf")
    assert made.status_code == 200, made.text
    full = {
        "payment_pin": _pin(),
        "amount_cents": 1200,
        "vendor_id": "vendor-1",
        "invoice_number": "INV-9",
        "due_date": "2026-12-20",
    }
    for key in ("vendor_id", "invoice_number", "due_date"):
        bad = dict(full)
        bad[key] = ""
        refused = client.post("/api/bills/b-empty/confirm", headers=headers, json=bad)
        assert refused.status_code == 400
        assert refused.json()["detail"] == "Fill in every field."
    zero = dict(full)
    zero["amount_cents"] = 0
    refused = client.post("/api/bills/b-empty/confirm", headers=headers, json=zero)
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Fill in every field."
    blank = dict(full)
    del blank["amount_cents"]
    refused = client.post("/api/bills/b-empty/confirm", headers=headers, json=blank)
    assert refused.status_code == 400
    assert refused.json()["detail"] == "Fill in every field."
    still = client.get("/api/records?kind=bill", headers=headers).json()["records"]
    assert still[0]["id"] == "b-empty"
    assert still[0].get("draft") is True
    done = client.post("/api/bills/b-empty/confirm", headers=headers, json=full)
    assert done.status_code == 200, done.text
    listed = client.get("/api/records?kind=bill", headers=headers).json()["records"]
    row = next(item for item in listed if item["id"] == "b-empty")
    assert row.get("draft") is not True
