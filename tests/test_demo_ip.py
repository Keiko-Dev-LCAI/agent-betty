"""One network cannot empty the public demo, and the last slice stays reserved."""

import gateway
import limits
import quota
from db import DB

NET = "203.0.113.44"
OTHER_NET = "203.0.113.45"
PUBLIC = ["0x" + ("a1", "a4", "a7", "a8", "a9", "aa")[i] * 20 for i in range(6)]
TESTER = "0x" + "b2" * 20
ADMIN = "0x" + "b3" * 20
OWNER = "0x" + "c4" * 20


class Box:
    def __init__(self, database, **over):
        self.db = database
        self.mode = "demo"
        self.ai_mode = "live"
        self.owner_wallet = ""
        self.demo_admins = set()
        self.demo_job_cap = 20
        self.demo_ask_cap = 10
        self.demo_lcai_cap = 8
        self.tester_job_cap = 5
        self.tester_lcai_cap = 20
        self.demo_summary_cap = 2
        self.demo_form_cap = 3
        self.demo_pay_cap = 3
        self.demo_runs_cap = 1
        self.demo_ip_cap = 3
        self.demo_reserved = 0
        for key, value in over.items():
            setattr(self, key, value)


def _box(tmp_path, **over):
    database = DB(tmp_path / "ip.db")
    return Box(database, **over), database


def _ip_n(database, day, ip):
    row = database._one("SELECT n FROM demo_ip_jobs WHERE day=? AND ip=?", (day, ip))
    return int(row["n"]) if row else 0


def _scope(peer, **headers):
    raw = [(name.lower().encode(), value.encode()) for name, value in headers.items()]
    return {"client": (peer, 443), "headers": raw}


def test_one_network_stops_before_the_public_day_is_empty(tmp_path):
    box, database = _box(tmp_path)
    database.add_tester(TESTER)
    day = quota.pay_day()
    holds = []
    for wallet in PUBLIC[:3]:
        reason, hold = gateway.take(box, wallet, "office", NET)
        assert reason == ""
        assert hold["ip"] == NET
        holds.append(hold)
    assert database.job_total(day) == 3
    assert _ip_n(database, day, NET) == 3
    for wallet in PUBLIC[3:5]:
        blocked, empty = gateway.take(box, wallet, "office", NET)
        assert blocked == "ip"
        assert empty is None
    assert database.job_total(day) == 3
    assert _ip_n(database, day, NET) == 3
    office = quota.cap_message("office", "ip")
    assert office.startswith("This free demo allows a set number of tries a day for each internet connection.")
    assert "People who share a connection share that number." in office
    assert "It works again on" in office
    pay = quota.cap_message("pay", "ip")
    assert pay.startswith("This free demo allows a set number of practice payments a day for each internet connection.")
    assert "People who share a connection share that number." in pay
    assert quota.STILL_CAN in pay
    reason, _hold = gateway.take(box, PUBLIC[5], "office", OTHER_NET)
    assert reason == ""
    assert database.job_total(day) == 4
    assert _ip_n(database, day, OTHER_NET) == 1
    reason, tester_hold = gateway.take(box, TESTER, "office", NET)
    assert reason == ""
    assert "ip" not in tester_hold
    assert database.job_total(day) == 4
    assert database.job_total(day, "tester_jobs") == 1
    assert _ip_n(database, day, NET) == 3
    database.release_counted(
        holds[0]["day"], holds[0]["wallet"], holds[0]["kind"], holds[0]["budget"], holds[0]["ip"],
    )
    assert _ip_n(database, day, NET) == 2
    assert database.job_total(day) == 3
    reason, again = gateway.take(box, PUBLIC[3], "office", NET)
    assert reason == ""
    assert again["ip"] == NET
    assert _ip_n(database, day, NET) == 3


def test_a_failed_job_take_does_not_keep_the_network_slot(tmp_path):
    box, database = _box(tmp_path, demo_job_cap=2, demo_ip_cap=8)
    day = quota.pay_day()
    assert gateway.take(box, PUBLIC[0], "office", NET)[0] == ""
    assert gateway.take(box, PUBLIC[1], "office", NET)[0] == ""
    blocked, empty = gateway.take(box, PUBLIC[2], "office", NET)
    assert blocked == "daily"
    assert empty is None
    assert database.job_total(day) == 2
    assert _ip_n(database, day, NET) == 2


def test_the_same_ipv6_prefix_shares_one_bucket(tmp_path):
    box, database = _box(tmp_path, demo_ip_cap=1, demo_job_cap=10)
    day = quota.pay_day()
    first = "2001:db8:44::1"
    second = "2001:db8:44::ab"
    other = "2001:db8:55::1"
    bucket = limits.bucket_key(first)
    assert bucket == limits.bucket_key(second)
    assert bucket.endswith("/64")
    assert limits.bucket_key(other) != bucket
    reason, hold = gateway.take(box, PUBLIC[0], "office", first)
    assert reason == ""
    assert hold["ip"] == bucket
    blocked, empty = gateway.take(box, PUBLIC[1], "office", second)
    assert blocked == "ip"
    assert empty is None
    assert _ip_n(database, day, bucket) == 1
    reason, other_hold = gateway.take(box, PUBLIC[2], "office", other)
    assert reason == ""
    assert other_hold["ip"] == limits.bucket_key(other)
    assert limits.count_key(bucket) == bucket


def test_a_missing_address_does_not_share_one_bucket(tmp_path):
    box, database = _box(tmp_path, demo_ip_cap=1)
    day = quota.pay_day()
    for wallet, raw in ((PUBLIC[0], ""), (PUBLIC[1], "not-an-address"), (PUBLIC[2], "unknown")):
        reason, hold = gateway.take(box, wallet, "office", raw)
        assert reason == ""
        assert "ip" not in (hold or {})
    assert database.job_total(day) == 3
    assert database._one("SELECT COUNT(*) AS n FROM demo_ip_jobs")["n"] == 0


def test_the_public_cannot_take_the_reserved_slice(tmp_path):
    box, database = _box(tmp_path, demo_job_cap=10, demo_reserved=2, demo_ip_cap=4, owner_wallet=OWNER)
    box.demo_admins = {ADMIN}
    database.add_tester(TESTER)
    day = quota.pay_day()
    assert quota.public_ceiling(10, 2) == 8
    assert quota.public_ceiling(1, 12) == 1
    assert quota.public_ceiling(60, 12) == 48
    for index in range(8):
        wallet = "0x" + f"{index + 1:02x}" * 20
        ip = f"203.0.113.{index + 10}"
        reason, hold = gateway.take(box, wallet, "office", ip)
        assert reason == ""
        assert hold["budget"] == "public"
    ninth = "0x" + "0a" * 20
    blocked, empty = gateway.take(box, ninth, "office", "203.0.113.30")
    assert blocked == "daily"
    assert empty is None
    assert database.job_total(day) == 8
    used_ip = "203.0.113.10"
    assert _ip_n(database, day, used_ip) == 1
    for wallet in (TESTER, ADMIN, OWNER):
        reason, hold = gateway.take(box, wallet, "office", used_ip)
        assert reason == ""
        assert hold["budget"] == "tester"
        assert "ip" not in hold
    assert database.job_total(day) == 8
    assert database.job_total(day, "tester_jobs") == 3
    assert _ip_n(database, day, used_ip) == 1


def test_a_cap_of_one_still_allows_the_first_public_job(tmp_path):
    box, database = _box(tmp_path, demo_job_cap=1)
    del box.demo_reserved
    day = quota.pay_day()
    reason, hold = gateway.take(box, PUBLIC[0], "pay")
    assert reason == ""
    assert database.job_total(day) == 1
    blocked, empty = gateway.take(box, PUBLIC[1], "pay")
    assert blocked == "daily"
    assert empty is None
    database.release_counted(hold["day"], hold["wallet"], hold["kind"], hold["budget"])
    assert database.job_total(day) == 0


def test_a_missed_job_returns_the_network_slot(tmp_path):
    box, database = _box(tmp_path, demo_ip_cap=1)
    day = quota.pay_day()
    reason, hold = gateway.take(box, PUBLIC[0], "office", NET)
    assert reason == ""
    assert _ip_n(database, day, NET) == 1
    row = database.create_ai_job("biz-net-w", "office", hold)
    database.finish_ai_job(
        row["id"],
        status="failed",
        result={"ok": False, "text": "The office job did not finish.", "delivered": False},
        lightchain_job="",
        model="",
        cost_milli=0,
        keep_quota=False,
    )
    assert _ip_n(database, day, NET) == 0
    assert database.job_total(day) == 0
    reason, again = gateway.take(box, PUBLIC[1], "office", NET)
    assert reason == ""
    assert again["ip"] == NET
    restart = database.create_ai_job("biz-net-w", "office", again)
    stored = database._one("SELECT quota_ip, quota_open FROM ai_jobs WHERE id=?", (restart["id"],))
    assert stored["quota_ip"] == NET
    assert int(stored["quota_open"]) == 1
    database.release_open_ai_jobs()
    assert _ip_n(database, day, NET) == 0
    assert gateway.take(box, PUBLIC[2], "office", NET)[0] == ""


def test_a_partner_read_does_not_take_a_network_slot(tmp_path):
    box, database = _box(tmp_path, demo_ip_cap=1, partner_read_cap=2)
    day = quota.pay_day()
    reason, hold = gateway.take(box, "partner-quill", "read", NET)
    assert reason == ""
    assert hold["budget"] == "partner"
    assert "ip" not in hold
    assert database._one("SELECT COUNT(*) AS n FROM demo_ip_jobs")["n"] == 0
    assert database.job_total(day) == 0
    reason, second = gateway.take(box, "partner-quill", "read", NET)
    assert reason == ""
    blocked, empty = gateway.take(box, "partner-quill", "read", NET)
    assert blocked == "partner"
    assert empty is None
    database.release_counted(second["day"], second["wallet"], second["kind"], second["budget"])
    assert gateway.take(box, "partner-quill", "read", NET)[0] == ""


def test_cloudflare_is_the_only_forwarded_address(monkeypatch):
    monkeypatch.delenv("HOSTING_PROXY_NETS", raising=False)
    visitor = "203.0.113.50"
    forged = "198.51.100.8"
    peer = "203.0.113.44"
    direct = limits.count_key(limits.client_key(_scope(
        peer,
        **{"cf-connecting-ip": visitor, "x-forwarded-for": forged},
    )))
    assert direct == peer
    cloudflare_peer = "173.245.48.9"
    forwarded = limits.count_key(limits.client_key(_scope(
        cloudflare_peer,
        **{"cf-connecting-ip": visitor, "x-forwarded-for": forged},
    )))
    assert forwarded == visitor
    assert limits.count_key("") == ""
    assert limits.count_key("unknown") == ""
