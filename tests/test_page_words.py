"""The words sent to the model stay the caller's words. A missing control is asked once."""

import copy
import json

from instructor.v2.providers.openai.handlers import OpenAIMDJSONHandler
from lightchain import Lightchain, LightchainError, first_json

import checkedchat
from actions import decide
from replymodels import AskReply, FormPlan, InvoiceRead, PageStep


_LIBRARY = ("json_schema", "genius expert", "codeblock")


def _outline() -> dict:
    return {
        "title": "Rye row",
        "buttons": [
            {"ref": "id:rye-row", "text": "Rye row"},
            {"ref": "id:back", "text": "Back"},
        ],
        "fields": [{"ref": "id:loft-note", "label": "Note"}],
        "links": [],
    }


def _pay_messages() -> list[dict]:
    return [
        {
            "role": "system",
            "content": "Pay the rye invoice. Copy ref from a ref in this outline. Never invent a ref.",
        },
        {"role": "user", "content": json.dumps({"outline": _outline(), "invoice_number": "RYE-441"})},
    ]


def _click(ref: str) -> str:
    return json.dumps({"action": "click", "ref": ref, "text": "", "why": "Open the rye row"})


class Recording(Lightchain):
    def __init__(self, replies: list[str]):
        self.replies = list(replies)
        self.sent: list[list[dict]] = []
        self.api_key = "local"

    def chat(self, job_type, messages, max_tokens=256, require_json=True):
        self.sent.append([dict(row) for row in messages])
        content = self.replies.pop(0) if self.replies else ""
        try:
            parsed = first_json(content)
        except LightchainError:
            parsed = None
        return {
            "ok": True,
            "model": "script",
            "seconds": 0.01,
            "job_id": f"local-{len(self.sent)}",
            "cost_milli": 40,
            "parsed": parsed,
            "content": content,
        }


def _has_library(batches) -> bool:
    text = json.dumps(batches).lower()
    return any(needle in text for needle in _LIBRARY)


def test_the_library_would_add_a_schema_essay():
    messages = _pay_messages()
    _model, prepared = OpenAIMDJSONHandler().prepare_request(
        PageStep, {"messages": copy.deepcopy(messages)},
    )
    added = json.dumps(prepared["messages"])
    assert "json_schema" in added
    assert "codeblock" in added
    assert "genius expert" in added.lower()
    system = prepared["messages"][0]["content"]
    user = prepared["messages"][1]["content"]
    assert system.startswith(messages[0]["content"])
    assert len(system) > len(messages[0]["content"])
    assert messages[1]["content"] in user
    assert "codeblock" in user
    assert "codeblock" not in messages[1]["content"]


def test_a_missing_ref_is_asked_once_with_the_reason():
    messages = _pay_messages()
    client = Recording([_click("id:pay-button"), _click("id:rye-row")])
    done = decide(client, messages)
    assert done["action"] == "click"
    assert done["ref"] == "id:rye-row"
    assert len(client.sent) == 2
    assert client.sent[0] == messages
    assert "that ref is not on the page" in client.sent[1][-1]["content"]
    assert not _has_library(client.sent)


def test_two_missing_refs_stop():
    messages = _pay_messages()
    client = Recording([_click("id:pay-button"), _click("id:missing-row")])
    done = decide(client, messages)
    assert done["action"] == "fail"
    assert done["ref"] == ""
    assert len(client.sent) == 2
    assert "that ref is not on the page" in client.sent[1][-1]["content"]
    assert not _has_library(client.sent)


def test_no_outline_does_not_invent_a_ref_check():
    messages = [{"role": "user", "content": "{}"}]
    client = Recording([_click("id:loft")])
    done = decide(client, messages)
    assert done["action"] == "click"
    assert done["ref"] == "id:loft"
    assert len(client.sent) == 1
    assert client.sent[0] == messages


def _same_words(model, reply: str, messages: list[dict]) -> None:
    client = Recording([reply])
    result = checkedchat.complete(
        client, "chat", messages, max_tokens=200, require_json=False, response_model=model,
    )
    assert result["validated"] is True
    assert client.sent == [messages]
    assert not _has_library(client.sent)


def test_ask_form_and_invoice_keep_the_caller_words():
    ask = [{"role": "user", "content": "Where did the rye loaf go?"}]
    _same_words(AskReply, json.dumps({"answer": "On the high shelf."}), ask)
    form = [{"role": "user", "content": "Fill the rye note from the profile."}]
    _same_words(
        FormPlan,
        json.dumps({
            "action": "fill",
            "fields": [{"ref": "id:loft-note", "label": "Note", "value": "high shelf", "source": "profile"}],
            "why": "The profile already has the note.",
        }),
        form,
    )
    invoice = [{"role": "user", "content": "Read the rye invoice text."}]
    _same_words(
        InvoiceRead,
        json.dumps({"vendor": "Rye loft", "invoice_number": "RYE-441", "total": "18.40"}),
        invoice,
    )
