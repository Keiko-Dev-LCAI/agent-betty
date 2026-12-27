"""HR can share a drawer they can open. The owner key stays."""

from tests.test_api import _agree_and_pin
from tests.test_f1 import IV, OTHER, _open
from tests.test_f2 import _drawer, _grant, _paper, _stored
from tests.test_f7 import _person, _pin, _switches


def _paper_wraps(client, biz, paper_id):
    rows = client.app.state.box.db.conn.execute(
        "SELECT holder, wrapped FROM paper_wraps WHERE business_id=? AND paper_id=? ORDER BY holder",
        (biz, paper_id),
    ).fetchall()
    return [(row["holder"], bytes(row["wrapped"])) for row in rows]


def test_hr_shares_a_drawer_without_replacing_the_owner_key(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    made = _drawer(client, headers, "taxes")
    assert made.status_code == 200, made.text
    _paper(client, headers, "taxpaper1", "taxes")
    hr_id, hr_headers, _hr = _person(client, headers, biz, fresh=True)
    helper_id, helper_headers, _helper = _person(client, headers, biz, fresh=True)
    granted = _grant(client, headers, "taxes", [hr_id], "look", "taxpaper1")
    assert granted.status_code == 200, granted.text
    before = _stored(client, biz, "taxes")
    owner_before = dict(before)["owner"]
    hr_before = dict(before)[hr_id]
    papers_before = _paper_wraps(client, biz, "taxpaper1")
    given = _switches(client, headers, hr_id, switches={"hr": 1, "contacts": 1}, hr_may=["contacts", "drawer:taxes"])
    assert given.status_code == 200, given.text
    added = client.post("/api/drawers/taxes/access", headers=hr_headers, json={
        "payment_pin": _pin(),
        "mode": "look",
        "everyone": False,
        "people": [hr_id, helper_id],
        "wraps": [{"holder": helper_id, "iv": "aXZpdml2aXZpdml2", "wrapped": OTHER}],
    })
    assert added.status_code == 200, added.text
    after = dict(_stored(client, biz, "taxes"))
    assert after["owner"] == owner_before
    assert after[hr_id] == hr_before
    assert helper_id in after
    assert _paper_wraps(client, biz, "taxpaper1") == papers_before
    listed = client.get("/api/drawers", headers=hr_headers).json()["drawers"]
    taxes = next(row for row in listed if row["id"] == "taxes")
    assert hr_id in taxes["people"]
    assert helper_id in taxes["people"]
    helper_list = client.get("/api/drawers", headers=helper_headers).json()["drawers"]
    helper_taxes = next(row for row in helper_list if row["id"] == "taxes")
    assert helper_taxes["people"] == []
    shrink = client.post("/api/drawers/taxes/access", headers=hr_headers, json={
        "payment_pin": _pin(),
        "mode": "look",
        "everyone": False,
        "people": [helper_id],
        "wraps": [{"holder": helper_id, "iv": "aXZpdml2aXZpdml2", "wrapped": OTHER}],
    })
    assert shrink.status_code == 403
    assert shrink.json()["detail"] == "Owner only"
    narrowed = _switches(client, headers, hr_id, switches={"hr": 1}, hr_may=["contacts"])
    assert narrowed.status_code == 200, narrowed.text
    refused = client.post("/api/drawers/taxes/access", headers=hr_headers, json={
        "payment_pin": _pin(),
        "mode": "look",
        "everyone": False,
        "people": [hr_id, helper_id],
        "wraps": [{"holder": helper_id, "iv": "aXZpdml2aXZpdml2", "wrapped": OTHER}],
    })
    assert refused.status_code == 403
    short = client.post("/api/drawers/taxes/access", headers=headers, json={
        "payment_pin": _agree_and_pin.__defaults__[0],
        "mode": "look",
        "everyone": False,
        "people": [hr_id, helper_id],
        "wraps": [
            {"holder": "owner", "iv": IV, "wrapped": OTHER},
            {"holder": hr_id, "iv": IV, "wrapped": OTHER},
            {"holder": helper_id, "iv": IV, "wrapped": OTHER},
        ],
    })
    assert short.status_code == 400
    assert short.json()["detail"] == "Seal every paper in this drawer."
