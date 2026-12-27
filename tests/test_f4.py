"""Words inside a paper can be saved by anyone who can open it."""

import base64

from tests.test_api import _agree_and_pin
from tests.test_f1 import CARD, CARD_IV, _open, _start
from tests.test_f2 import _approver, _drawer, _grant, _paper
from tests.test_request_walk import walk

PIN = _agree_and_pin.__defaults__[0]
TEXT = base64.b64encode(b"words-for-search!!").decode()
NOTE = base64.b64encode(b"words-kept-beside!").decode()


def _words(client, headers, paper_id, blob=TEXT, beside=False):
    body = {"iv": CARD_IV, "ciphertext": blob}
    if beside:
        body["beside"] = True
    return client.put(
        f"/api/papers/{paper_id}/text",
        headers=headers,
        json=body,
    )


def test_a_person_who_can_look_can_save_words(monkeypatch, tmp_path):
    client, headers, biz = _open(monkeypatch, tmp_path)
    assert walk(client.app.routes) == []
    assert _drawer(client, headers, "taxes").status_code == 200
    assert _drawer(client, headers, "leases").status_code == 200
    member_id, aheaders = _approver(client, headers, biz)
    assert _grant(client, headers, "taxes", [member_id], "look", "").status_code == 200
    _paper(client, headers, "paper00c1", "taxes")
    _paper(client, headers, "paper00c2", "leases")
    saved = _words(client, headers, "paper00c1")
    assert saved.status_code == 200, saved.text
    listed = client.get("/api/papers/text", headers=headers).json()["papers"]
    found = [row for row in listed if row["id"] == "paper00c1"][0]
    assert found["pieces"][0]["ciphertext"] == TEXT
    looked = _words(client, aheaders, "paper00c1")
    assert looked.status_code == 404
    kept = [row for row in client.get("/api/papers/text", headers=headers).json()["papers"] if row["id"] == "paper00c1"][0]
    assert kept["pieces"][0]["ciphertext"] == TEXT
    looked = _words(client, aheaders, "paper00c1", blob=NOTE, beside=True)
    assert looked.status_code == 200, looked.text
    kept = [row for row in client.get("/api/papers/text", headers=headers).json()["papers"] if row["id"] == "paper00c1"][0]
    assert kept["pieces"][0]["ciphertext"] == TEXT
    assert kept["note"]["ciphertext"] == NOTE
    hidden = _words(client, aheaders, "paper00c2")
    assert hidden.status_code == 404
    assert hidden.json()["detail"] == "That paper is not in this company."
    theirs = client.get("/api/papers/text", headers=aheaders).json()["papers"]
    assert [row["id"] for row in theirs] == ["paper00c1"]
    card = client.put(
        "/api/papers/paper00c1/card",
        headers=aheaders,
        json={"iv": CARD_IV, "ciphertext": CARD},
    )
    assert card.status_code == 403
    started = _start(client, headers, "paper00c3", drawer_id="taxes")
    assert started.status_code == 200, started.text
    opened = _words(client, headers, "paper00c3")
    assert opened.status_code == 404
    gone = client.request(
        "DELETE", "/api/papers/paper00c1", headers=headers, json={"payment_pin": PIN},
    )
    assert gone.status_code == 200, gone.text
    deleted = _words(client, headers, "paper00c1")
    assert deleted.status_code == 404
    extra = client.put(
        "/api/papers/paper00c2/text",
        headers=headers,
        json={"iv": CARD_IV, "ciphertext": TEXT, "note": "no"},
    )
    assert extra.status_code == 422
    missing = client.put("/api/papers/paper00c9/text", headers=headers, json={"iv": CARD_IV, "ciphertext": TEXT})
    assert missing.status_code == 404
