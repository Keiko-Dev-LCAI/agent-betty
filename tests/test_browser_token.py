"""A blank or default browser token cannot start a pay run."""

import pytest

import payrun
from payrun import PayError


def test_default_and_blank_browser_tokens_are_refused():
    ready = {"browser_mode": "server", "browser_url": "http://betty-browser:3000", "browser_token": "local-browser-token"}
    with pytest.raises(PayError) as caught:
        payrun._browser_ready(ready)
    assert caught.value.status == 400
    assert "default token" in caught.value.message
    with pytest.raises(PayError):
        payrun._browser_ready({**ready, "browser_token": "  "})
    with pytest.raises(PayError):
        payrun._browser_ready({**ready, "browser_token": "a-real-token"})
    payrun._browser_ready({**ready, "browser_token": "browser-test-token"})
    payrun._browser_ready({**ready, "browser_mode": "chrome", "browser_token": ""})
