"""A demo reset drops this company's inbox, including Betty messages."""

import server
from tests.test_api import _agree_and_pin, _fresh, _sign_in

PIN = "482913"


def test_reset_clears_this_inbox_and_leaves_the_other_company(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path, mode="demo", owner="")
    _owner_a, headers_a = _sign_in(client, "0x" + "7c" * 32)
    _agree_and_pin(client, headers_a, PIN)
    me_a = client.get("/api/me", headers=headers_a).json()
    _owner_b, headers_b = _sign_in(client, "0x" + "8e" * 32)
    _agree_and_pin(client, headers_b, PIN)
    me_b = client.get("/api/me", headers=headers_b).json()
    box = server.app.state.box
    box.db.add_message(
        me_a["business_id"], "betty", "betty", "", "", "", "", "",
        "noted", "b-loom-7731", "run-loom-7731",
    )
    box.db.add_message(
        me_a["business_id"], "team", me_a["member_id"], "",
        "iviviviviviviviv", "loom-team-ct", "", "", "", "", "",
    )
    hidden = box.db.add_message(
        me_a["business_id"], "team", me_a["member_id"], "",
        "iviviviviviviviv", "loom-old-ct", "", "", "", "", "",
    )
    assert box.db.delete_message(me_a["business_id"], hidden["id"])
    box.db.add_message(
        me_b["business_id"], "betty", "betty", "", "", "", "", "",
        "noted", "b-reed-2204", "",
    )
    kept = box.db.add_message(
        me_b["business_id"], "team", me_b["member_id"], "",
        "iviviviviviviviv", "reed-team-ct", "", "", "", "", "",
    )
    reset = client.post("/api/demo/reset", headers=headers_a, json={"payment_pin": PIN})
    assert reset.status_code == 200, reset.text
    assert list(box.db.messages(me_a["business_id"])) == []
    left = list(box.db.messages(me_b["business_id"]))
    assert kept["id"] in {row["id"] for row in left}
    assert len(left) == 2
    assert any(row["channel"] == "betty" and row["event_bill"] == "b-reed-2204" for row in left)
    assert box.db.members(me_a["business_id"])
    actions = [row["action"] for row in box.db.activity(me_a["business_id"])]
    assert actions == ["demo_reset"]
    client.close()
