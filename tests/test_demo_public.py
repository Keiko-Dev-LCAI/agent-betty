"""A demo copy with a key does not open a company for every wallet."""

from eth_account import Account

from tests.test_api import _fresh, _try_sign_in


def test_a_keyed_demo_refuses_a_new_wallet_unless_it_is_public(monkeypatch, tmp_path):
    closed = _fresh(monkeypatch, tmp_path / "closed", mode="demo", owner="", key="fake-key")
    refused = _try_sign_in(closed, "0x" + "44" * 32)
    assert refused.status_code == 403, refused.text
    assert refused.json()["detail"] == "This copy does not open a new company for that wallet."
    assert closed.app.state.box.db.business_count() == 0

    opened = _fresh(monkeypatch, tmp_path / "open", mode="demo", owner="", key="fake-key", DEMO_PUBLIC="1")
    allowed = _try_sign_in(opened, "0x" + "44" * 32)
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["created_business"] is True
    assert opened.app.state.box.db.business_count() == 1


def test_owner_tester_and_admin_can_open_a_keyed_demo(monkeypatch, tmp_path):
    owner = Account.from_key("0x" + "11" * 32)
    admin = Account.from_key("0x" + "33" * 32)
    tester = Account.from_key("0x" + "55" * 32)
    client = _fresh(
        monkeypatch,
        tmp_path,
        mode="demo",
        owner=owner.address,
        key="fake-key",
        DEMO_ADMIN_WALLETS=admin.address,
        BETTY_TESTER_WALLETS=tester.address,
    )
    stranger = _try_sign_in(client, "0x" + "44" * 32)
    assert stranger.status_code == 403, stranger.text
    assert client.app.state.box.db.business_count() == 0
    for key in ("0x" + "11" * 32, "0x" + "33" * 32, "0x" + "55" * 32):
        opened = _try_sign_in(client, key)
        assert opened.status_code == 200, opened.text
        assert opened.json()["created_business"] is True
    assert client.app.state.box.db.business_count() == 3
