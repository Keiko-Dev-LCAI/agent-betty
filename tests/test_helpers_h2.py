"""Ask Betty drafts a helper or hands work over. A bad id is dropped."""

from datetime import date

from ask import checked, system_prompt
from replymodels import AskReply

SAVED = [
    {"name": "social", "skills": ["social_post"]},
    {"name": "site", "skills": ["site_update", "site_check"]},
]


def test_a_new_helper_is_a_draft_until_the_tap():
    text, card, used = checked({
        "kind": "new_helper",
        "helper": {"name": "stock", "job": "Watch the stock sheets", "skills": ["stock_watch"]},
    }, "", saved=[])
    assert used == []
    assert card["kind"] == "new_helper"
    assert card["shown"] == "stock.betty"
    assert card["skills"] == ["stock_watch"]
    assert "Nothing is saved" in text
    reply = AskReply.model_validate({
        "kind": "new_helper",
        "helper": {"name": "stock", "job": "Watch the stock sheets", "skills": ["stock_watch"]},
    })
    assert reply.kind == "new_helper"


def test_a_wrong_skill_or_name_drops_the_answer():
    text, card, _used = checked({
        "kind": "new_helper",
        "helper": {"name": "stock", "job": "Watch stock", "skills": ["pay_bills"]},
    }, "", saved=[])
    assert card is None
    assert "Website check" in text
    assert "pay_bills" not in text
    taken, taken_card, _used = checked({
        "kind": "new_helper",
        "helper": {"name": "social", "job": "Post the hours", "skills": ["social_post"]},
    }, "", saved=SAVED)
    assert taken_card is None
    assert "Helpers can do" in taken
    task_text, task_card, _used = checked({
        "kind": "helper_task",
        "tasks": [
            {"name": "social", "request": "Post the holiday hours"},
            {"name": "missing", "request": "Update the site"},
        ],
    }, "", saved=SAVED)
    assert task_card is None
    assert "Helpers can do" in task_text


def test_two_saved_helpers_each_get_their_own_request():
    text, card, used = checked({
        "kind": "helper_task",
        "tasks": [
            {"name": "site", "request": "Put the holiday hours on the website"},
            {"name": "social", "request": "Post about the holiday hours"},
        ],
    }, "", saved=SAVED)
    assert used == []
    assert card["kind"] == "helper_task"
    assert [row["name"] for row in card["tasks"]] == ["site", "social"]
    assert "Nothing is published" in text
    assert len(card["tasks"]) == 2


def test_pay_is_still_a_refusal_and_the_prompt_lists_skills():
    text, card, _used = checked({"kind": "refuse", "action": "pay", "record": ""}, "")
    assert card is None
    assert text
    prompt = system_prompt(date(2026, 12, 25), "UTC", SAVED)
    assert "new_helper" in prompt
    assert "helper_task" in prompt
    assert "site_check" in prompt
    assert "social.betty" in prompt
    assert "kind refuse" in prompt or "kind is refuse" in prompt or '"refuse"' in prompt
