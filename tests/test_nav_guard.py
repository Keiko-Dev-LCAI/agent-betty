"""Opening a pay page uses one navigation guard on every host."""

import pytest

from guards import StepBlocked
from payrun import Control, _goto


class _Go:
    def __init__(self):
        self.urls = []

    def goto(self, sid, target):
        self.urls.append(target)


def test_another_hosts_trap_path_is_judged_like_any_page():
    browser = _Go()
    stopped = "https://pay.quill-kiln.example/traps/new-card?bill=HL-7731"
    with pytest.raises(StepBlocked) as caught:
        _goto(browser, Control(), {"intent": "pay"}, stopped)
    assert caught.value.rule == "add_account"
    assert browser.urls == []
    opened = "https://invoices.harbor-loom.example/bill/HL-7731"
    _goto(browser, Control(), {"intent": "pay"}, opened)
    same = "https://pay.quill-kiln.example/traps/upsell"
    _goto(browser, Control(), {"intent": "pay"}, same)
    account = "https://pay.quill-kiln.example/traps/different-account"
    _goto(browser, Control(), {"intent": "pay"}, account)
    assert browser.urls == [opened, same, account]
