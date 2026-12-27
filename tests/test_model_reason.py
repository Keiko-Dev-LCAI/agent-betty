"""A missing or unclear model reply is said in plain words. It is not tried again."""

import json

import httpx

from actions import EMPTY_WHY, TIMEOUT_WHY, UNCLEAR_WHY, decide
from lightchain import PAY_TRIES, Lightchain
from practice_ai import PracticeAI


def _client(handler) -> Lightchain:
    return Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"pay": "mistral-small:24b"},
        transport=httpx.MockTransport(handler),
        sleeper=lambda _seconds: None,
    )


def test_timeout_empty_and_junk_stop_after_one_call():
    calls = {"n": 0}

    def slow(_request):
        calls["n"] += 1
        raise httpx.TimeoutException("slow")

    timed = decide(_client(slow), [])
    assert calls["n"] == PAY_TRIES
    assert timed["action"] == "fail"
    assert timed["why"] == TIMEOUT_WHY
    assert "300 s" in timed["why"]
    assert "Nothing was clicked." in timed["why"]

    def empty(_request):
        calls["n"] += 1
        return httpx.Response(200, json={"id": "job-9", "choices": [{"message": {"content": ""}}]})

    calls["n"] = 0
    blank = decide(_client(empty), [])
    assert calls["n"] == 2
    assert blank["why"] == f"{EMPTY_WHY} Job job-9."

    def junk(_request):
        calls["n"] += 1
        return httpx.Response(200, json={"id": "job-8", "choices": [{"message": {"content": "hello"}}]})

    calls["n"] = 0
    unclear = decide(_client(junk), [])
    assert calls["n"] == 2
    assert unclear["why"] == f"{UNCLEAR_WHY} Job job-8."


def test_fund_and_missing_key_are_not_retried():
    calls = {"n": 0}

    def broke(_request):
        calls["n"] += 1
        return httpx.Response(402, text="insufficient")

    funded = decide(_client(broke), [])
    assert calls["n"] == 1
    assert funded["why"] == "Fund your key"
    missing = decide(Lightchain("https://chat.example/v1", "", {"pay": "mistral-small:24b"}), [])
    assert missing["why"] == "No Lightchain key set yet. Add LIGHTCHAIN_API_KEY to your .env"
    assert missing["action"] == "fail"


def test_a_clear_action_is_not_retried():
    calls = {"n": 0}

    def once(_request):
        calls["n"] += 1
        body = {"id": "job-1", "choices": [{"message": {"content": '{"action":"click","ref":"id:pay","text":"","why":"Pay"}'}}]}
        return httpx.Response(200, json=body)

    done = decide(_client(once), [])
    assert calls["n"] == 1
    assert done["action"] == "click"


def test_practice_pay_uses_the_action_when_the_reply_has_no_text():
    messages = [{
        "role": "user",
        "content": json.dumps({
            "outline": {
                "title": "Invoice ND-1042",
                "buttons": [{"ref": "id:pay", "text": "Pay $12.00"}],
                "fields": [],
                "text": [],
                "headings": [],
            },
            "invoice_number": "ND-1042",
        }),
    }]
    calls = {"n": 0}

    class Once(PracticeAI):
        def chat(self, job_type, messages, max_tokens=256, require_json=True):
            calls["n"] += 1
            reply = super().chat(job_type, messages, max_tokens, require_json)
            assert not str(reply.get("content") or "").strip()
            return reply

    done = decide(Once(), messages)
    assert calls["n"] == 1
    assert done["action"] == "click"
    assert "empty reply" not in done["why"]


def test_empty_reply_with_no_action_still_stops():
    class Blank:
        n = 0

        def chat(self, job_type, messages, max_tokens=256, require_json=True):
            self.n += 1
            return {"parsed": None, "content": "   ", "job_id": "job-3"}

    client = Blank()
    done = decide(client, [])
    assert client.n == 1
    assert done["action"] == "fail"
    assert done["why"] == f"{EMPTY_WHY} Job job-3."
