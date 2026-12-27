"""A file hash is claimed once. A person who cannot add drafts cannot claim it."""

from tests.test_f1 import _open
from tests.test_f2 import _approver
from tests.test_f7 import _person, _switches
from tests.test_request_walk import walk

import permits

SHA = "ab" * 32


def _seen(client, headers, sha=SHA, bill_id="bill-seen-1", **extra):
    body = {"sha256": sha, "bill_id": bill_id}
    body.update(extra)
    return client.post("/api/bills/seen", headers=headers, json=body)


def test_a_dropped_file_is_taken_once_across_people(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert walk(client.app.routes) == []
    assert permits.route_of("POST", "/api/bills/seen") == "drafts"
    first = _seen(client, headers)
    assert first.status_code == 200, first.text
    assert first.json() == {"taken": False}
    again = _seen(client, headers, bill_id="bill-seen-2")
    assert again.status_code == 200, again.text
    assert again.json() == {"taken": True}

    member_id, aheaders, _account = _person(client, headers, biz, fresh=True)
    closed = _seen(client, aheaders, bill_id="bill-seen-3")
    assert closed.status_code == 403
    assert closed.json()["detail"] == "Not allowed"
    opened = _switches(client, headers, member_id, switches={"drafts": 1})
    assert opened.status_code == 200, opened.text
    shared = _seen(client, aheaders, bill_id="bill-seen-3")
    assert shared.status_code == 200, shared.text
    assert shared.json()["taken"] is True
    stolen = _seen(client, aheaders, bill_id="bill-seen-1", release=True)
    assert stolen.status_code == 200, stolen.text
    assert stolen.json()["taken"] is True
    freed = _seen(client, headers, bill_id="bill-seen-1", release=True)
    assert freed.status_code == 200, freed.text
    assert freed.json()["taken"] is False
    retry = _seen(client, aheaders, bill_id="bill-seen-4")
    assert retry.status_code == 200, retry.text
    assert retry.json()["taken"] is False

    _legacy_id, lheaders = _approver(client, headers, biz)
    legacy = _seen(client, lheaders, sha="cd" * 32, bill_id="bill-seen-5")
    assert legacy.status_code == 403
    assert legacy.json()["detail"] == "Not allowed"
    bad = _seen(client, headers, sha="zz", bill_id="bill-seen-6")
    assert bad.status_code == 422
    extra = client.post("/api/bills/seen", headers=headers, json={"sha256": "ef" * 32, "bill_id": "bill-seen-7", "text": "secret"})
    assert extra.status_code == 422
