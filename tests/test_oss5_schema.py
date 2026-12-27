"""Schema checks for model replies. No network. New inputs, not copied from a task file."""

import json

from lightchain import Lightchain, LightchainError, first_json

import checkedchat
from actions import validate_action
from replymodels import AskReply, when_ok


def _ask(**kwargs) -> str:
    body = {
        "answer": "",
        "query": {
            "measure": "", "detail": "", "group_by": "none", "pick": "",
            "vendor": "", "category": "", "status": "",
        },
        "kind": "question",
        "action": "",
        "record": "",
        "when": None,
        "event": None,
        "sources": None,
        "bills_used": [],
        "total_cents": None,
        "rows_used": [],
        "on_hand": None,
        "on_order": None,
        "percent": None,
    }
    body.update(kwargs)
    return json.dumps(body)


class Scripted(Lightchain):
    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.calls = 0
        self.api_key = "local"

    def chat(self, job_type, messages, max_tokens=256, require_json=True):
        self.calls += 1
        content = self.replies.pop(0) if self.replies else ""
        try:
            parsed = first_json(content)
        except LightchainError:
            parsed = None
        return {
            "ok": True,
            "model": "script",
            "seconds": 0.01,
            "job_id": f"local-{self.calls}",
            "cost_milli": 50,
            "parsed": parsed,
            "content": content,
        }


def _run(replies: list[str]) -> tuple[Scripted, dict]:
    client = Scripted(replies)
    result = checkedchat.complete(
        client,
        "chat",
        [{"role": "user", "content": "Where is the rye?"}],
        max_tokens=200,
        response_model=AskReply,
        context={"known_ids": ["b-pebble-552"]},
    )
    return client, result


def test_a_valid_reply_is_one_job():
    client, result = _run([_ask(answer="The rye is in the loft.")])
    assert client.calls == 1
    assert result["validated"] is True
    assert result["parsed"]["answer"] == "The rye is in the loft."
    assert result["calls"] <= 2


def test_an_unknown_id_retries_once_and_drops_the_figure():
    bad = _ask(answer="Pebblejar owes $88.00.", bills_used=["b-not-real"])
    client, result = _run([bad, bad])
    assert client.calls == 2
    assert result["validated"] is False
    assert result["parsed"] is None
    assert "88" not in str(result.get("content") or "")
    assert result["calls"] <= 2


def test_two_objects_keep_the_first():
    raw = _ask(answer="First loaf.") + _ask(answer="Second loaf.")
    client, result = _run([raw])
    assert client.calls == 1
    assert result["parsed"]["answer"] == "First loaf."


def test_json_inside_a_code_fence():
    raw = "```json\n" + _ask(answer="Fenced loaf.") + "\n```"
    _client, result = _run([raw])
    assert result["validated"] is True
    assert result["parsed"]["answer"] == "Fenced loaf."


def test_truncated_json_and_prose_fall_back():
    client, result = _run(['{"answer": "cut"', '{"answer": "still cut"'])
    assert client.calls == 2
    assert result["validated"] is False
    client, result = _run(["The loft is full of rye.", "Still no JSON here."])
    assert client.calls == 2
    assert result["validated"] is False
    assert result["content"] == ""


def test_an_impossible_day_is_refused():
    when = {
        "unit": "day", "count": 0, "weekday": "", "nth": 0,
        "day_of_month": 31, "month": 2, "year": 2026,
        "edge": "", "plus_days": 0, "side": "",
    }
    bad = _ask(kind="add_event", when=when, event={"title": "Kiln delivery", "start": "", "with": ""})
    try:
        when_ok(when)
        raised = False
    except ValueError:
        raised = True
    assert raised
    client, result = _run([bad, bad])
    assert client.calls == 2
    assert result["validated"] is False


def test_a_page_step_rejects_an_extra_field():
    ok, reason = validate_action({"action": "click", "ref": "pay", "text": "", "why": "Pay the rye bill"})
    assert reason == ""
    assert ok["action"] == "click"
    refused, why = validate_action({"action": "click", "ref": "pay", "text": "", "why": "Pay", "extra": 1})
    assert refused is None
    assert why
