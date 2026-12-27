"""Push subscriptions stay on real browser push services."""

import base64
import os

from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

import outbound
import server
from tests.test_api import _agree_and_pin, _fresh, _sign_in

FCM = "https://fcm.googleapis.com/wp/kiln-4418"
MOZILLA = "https://updates.push.services.mozilla.com/wpush/v2/kiln-4418"
WNS = "https://wns2-pn1p.notify.windows.com/w/?token=kiln-4418"
APPLE = "https://web.push.apple.com/3/device/kiln-4418"
LOOP = "https://127.1:8703/hook"


def _keys():
    recv = ec.generate_private_key(ec.SECP256R1(), default_backend())
    p256dh = base64.urlsafe_b64encode(
        recv.public_key().public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )
    ).decode().strip("=")
    auth = base64.urlsafe_b64encode(os.urandom(16)).decode().strip("=")
    return p256dh, auth


def test_subscribe_keeps_only_browser_push_services(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers).json()
    keys = {"p256dh": "desk-key", "auth": "desk-auth"}
    for url in (
        LOOP,
        "https://calendar.example/notify",
        "http://fcm.googleapis.com/wp/kiln-4418",
        "https://fcm.googleapis.com.evil.example/wp/kiln-4418",
        "https://wns.notify.windows.com.evil.example/w",
        "https://user:secret-token-zz@fcm.googleapis.com/wp/kiln-4418",
        "https://fcm.googleapis.com:8703/wp/kiln-4418",
    ):
        refused = client.post("/api/push/subscribe", headers=headers, json={"endpoint": url, "keys": keys})
        assert refused.status_code == 400, refused.text
        assert "127.1" not in refused.text
        assert "secret-token-zz" not in refused.text
        assert "8703" not in refused.text
    for url in (FCM, MOZILLA, WNS, APPLE):
        made = client.post("/api/push/subscribe", headers=headers, json={"endpoint": url, "keys": keys})
        assert made.status_code == 200, made.text
    stored = {row["endpoint"] for row in server.app.state.box.db.push_subs(me["business_id"], me["wallet"])}
    assert stored == {FCM, MOZILLA, WNS, APPLE}
    client.close()


def test_a_push_post_uses_the_guarded_fetch(monkeypatch, tmp_path):
    sent = []

    class Reply:
        status_code = 201
        text = ""
        headers = {}
        reason_phrase = "Created"

    def fake_send(method, url, **kwargs):
        sent.append((method, url, kwargs.get("content") or b""))
        return Reply()

    monkeypatch.setattr(outbound, "send", fake_send)
    client = _fresh(monkeypatch, tmp_path)
    box = server.app.state.box
    box.request_origin = "https://desk.example"
    p256dh, auth = _keys()
    wallet = "0x" + "ab" * 20
    bid = box.db.create_business(
        box.mode, box.limit_cents, "{}",
        {"pay": "auto", "read": "auto", "review": "auto", "chat": "auto"},
    )
    box.db.add_member(bid, wallet, "owner", "active", wallet)
    box.db.save_push(bid, wallet, LOOP, p256dh, auth)
    box.db.save_push(bid, wallet, FCM, p256dh, auth)
    server._ensure_vapid(box)
    server._push(box, bid, wallet, "Kiln door check is due.", "reminder")
    assert outbound.drain(2)
    assert [item[0] for item in sent] == ["POST"]
    assert [item[1] for item in sent] == [FCM]
    assert sent[0][2]
    assert LOOP.encode() not in sent[0][2]
    client.close()
