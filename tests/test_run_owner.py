"""A confirmation cannot count a pay run that belongs to another business."""

import server
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"


def _pins(row):
    return int(row["pins_checked"] or 0)


def test_another_business_cannot_count_a_confirmation(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    owner_a, headers_a = _sign_in(client, "0x" + "6d" * 32)
    _agree_and_pin(client, headers_a, PIN)
    me_a = client.get("/api/me", headers=headers_a).json()
    _owner_b, headers_b = _sign_in(client, "0x" + "2e" * 32)
    _agree_and_pin(client, headers_b, PIN)
    box = server.app.state.box
    run_id = box.db.create_run(me_a["business_id"], "b-kiln-4418", owner_a.address, 5, False)
    assert run_id
    foreign = client.post(
        f"/api/runs/{run_id}/confirm",
        headers=headers_b,
        json={"payment_pin": PIN},
    )
    assert foreign.status_code == 404, foreign.text
    assert "kiln" not in foreign.text.lower()
    row = box.db.get_run(me_a["business_id"], run_id)
    assert _pins(row) == 0
    own = client.post(
        f"/api/runs/{run_id}/confirm",
        headers=headers_a,
        json={"payment_pin": PIN},
    )
    assert own.status_code == 409, own.text
    assert _pins(box.db.get_run(me_a["business_id"], run_id)) == 1
    client.close()
