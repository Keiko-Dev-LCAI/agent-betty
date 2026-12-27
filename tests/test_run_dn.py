"""Confirm, the site code, cancel, and stop stay with the starter or the pay gate."""

from eth_account import Account

import payrun
from tests.test_api import _accept, _agree_and_pin, _fresh, _sign_in

OWNER_PIN = "261840"
APPROVER_PIN = "803517"
KEYED_PIN = "640281"
CO_PIN = "194628"
BILL = "b-flint-5509"


def _invite(client, headers, account, role):
    invited = client.post("/api/members/invite", headers=headers, json={
        "wallet": account.address,
        "role": role,
        "payment_pin": OWNER_PIN,
    })
    assert invited.status_code == 200, invited.text
    return invited.json()


def _seat(client, business_id, account, pin):
    _account, headers = _sign_in(client, account, business_id)
    _agree_and_pin(client, headers, pin)
    return headers


def _acted(entries, action, wallet):
    wanted = wallet.lower()
    return [
        row for row in entries
        if row["action"] == action and row["wallet"] == wanted
    ]


def test_a_stranger_cannot_finish_someone_elses_run(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    _owner, owner_headers = _sign_in(client)
    _agree_and_pin(client, owner_headers, OWNER_PIN)
    me = client.get("/api/me", headers=owner_headers).json()
    business_id = me["business_id"]
    approver = Account.create()
    _invite(client, owner_headers, approver, "approver")
    _accept(client, approver, business_id)
    approver_headers = _seat(client, business_id, approver, APPROVER_PIN)
    keyed = Account.create()
    keyed_seat = _invite(client, owner_headers, keyed, "approver")
    _accept(client, keyed, business_id)
    partner = Account.create()
    shared = _invite(client, owner_headers, partner, "owner")
    _accept(client, partner, business_id)
    wrapped = client.post("/api/members/wrap", headers=owner_headers, json={
        "payment_pin": OWNER_PIN,
        "wraps": [
            {"member_id": keyed_seat["id"], "wrapped_bdk": "wrapped-key-blob!!"},
            {"member_id": shared["id"], "wrapped_bdk": "wrapped-key-blob!!"},
        ],
    })
    assert wrapped.status_code == 200, wrapped.text
    assert wrapped.json()["shared"] == 2
    keyed_headers = _seat(client, business_id, keyed, KEYED_PIN)
    partner_headers = _seat(client, business_id, partner, CO_PIN)
    import server

    database = server.app.state.box.db
    run_id = database.create_run(business_id, BILL, me["wallet"], 3, False)
    assert run_id
    database.update_run(run_id, status="confirm")
    payrun._CONTROLS[run_id] = payrun.Control()
    payrun._PUBLIC[run_id] = {
        "steps": [],
        "review": {"page_payee": "Flint Harbor Supply", "page_amount_cents": 5509},
    }
    try:
        for path, body in (
            ("confirm", {"payment_pin": APPROVER_PIN}),
            ("code", {"code": "550194"}),
            ("cancel", {}),
            ("stop", {"reason": "the screen locked"}),
        ):
            refused = client.post(f"/api/runs/{run_id}/{path}", headers=approver_headers, json=body)
            assert refused.status_code == 403, refused.text
            assert refused.json()["detail"] == "Not allowed"
        assert database.get_run(business_id, run_id)["status"] == "confirm"
        approver_me = client.get("/api/me", headers=approver_headers).json()
        assert approver_me["pay_fails"] == 0
        for path, body in (
            ("cancel", {}),
            ("stop", {"reason": "the screen locked"}),
        ):
            refused = client.post(f"/api/runs/{run_id}/{path}", headers=keyed_headers, json=body)
            assert refused.status_code == 403, refused.text
            assert refused.json()["detail"] == "Not allowed"
        coded = client.post(
            f"/api/runs/{run_id}/code", headers=keyed_headers, json={"code": "550194"},
        )
        assert coded.status_code == 409, coded.text
        assert database.get_run(business_id, run_id)["status"] == "confirm"
        missing = client.post("/api/runs/" + "cd" * 16 + "/cancel", headers=owner_headers, json={})
        assert missing.status_code == 404, missing.text
        confirmed = client.post(
            f"/api/runs/{run_id}/confirm",
            headers=partner_headers,
            json={"payment_pin": CO_PIN},
        )
        assert confirmed.status_code == 200, confirmed.text
        entries = client.get("/api/activity", headers=owner_headers).json()["entries"]
        assert _acted(entries, "pay_confirm", partner.address)
        assert not _acted(entries, "pay_confirm", approver.address)
        assert not _acted(entries, "pay_code", approver.address)
        assert not _acted(entries, "pay_cancel", approver.address)
        assert not _acted(entries, "pay_stop", approver.address)
        cancelled = client.post(f"/api/runs/{run_id}/cancel", headers=owner_headers, json={})
        assert cancelled.status_code == 200, cancelled.text
        entries = client.get("/api/activity", headers=owner_headers).json()["entries"]
        assert _acted(entries, "pay_cancel", me["wallet"])
        assert database.get_run(business_id, run_id)["status"] == "cancelled"
    finally:
        payrun._CONTROLS.pop(run_id, None)
        payrun._PUBLIC.pop(run_id, None)
        client.close()
