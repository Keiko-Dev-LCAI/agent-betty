"""The in-flight line. Stand-in answers only. No live Lightchain call."""

import threading
import time

import httpx
import pytest

import lightchain
import runabort
from lightchain import Lightchain, LightchainError


def _answer(token: str) -> httpx.Response:
    return httpx.Response(200, json={
        "id": "job-" + token,
        "choices": [{"message": {"content": token}}],
    })


def _client(handler, company: str, timeout: float = 4) -> Lightchain:
    client = Lightchain(
        "https://chat.example/v1",
        "test-key",
        {"chat": "mistral-small:24b"},
        timeout=timeout,
        transport=httpx.MockTransport(handler),
    )
    client.company = company
    return client


def _wait_until(check, seconds: float = 2) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if check():
            return
        time.sleep(0.01)
    raise AssertionError("the line did not reach the state this test waits for")


def _line() -> list[str]:
    with lightchain._FLIGHT._cv:
        return [str(item["company"]) for item in lightchain._FLIGHT._line]


class _Holder:
    def __init__(self):
        self.cancel = threading.Event()

    def track(self, _client) -> None:
        return None

    def untrack(self, _client) -> None:
        return None


def test_ten_companies_each_get_their_own_answer():
    results = {}
    errors = []
    lock = threading.Lock()

    def ask(index: int) -> None:
        token = f"answer-{index}"

        def handler(_request: httpx.Request) -> httpx.Response:
            return _answer(token)

        client = _client(handler, f"co-{index}", timeout=5)
        try:
            result = client.chat(
                "chat",
                [{"role": "user", "content": "hi"}],
                require_json=False,
            )
            with lock:
                results[index] = result.get("content")
        except Exception as exc:
            with lock:
                errors.append(str(exc))

    threads = [threading.Thread(target=ask, args=(index,)) for index in range(10)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=8)
    assert errors == []
    assert not any(thread.is_alive() for thread in threads)
    assert results == {index: f"answer-{index}" for index in range(10)}
    assert lightchain._FLIGHT._held == 0


def test_a_wait_does_not_hold_the_line_lock():
    release = threading.Event()
    entered = threading.Event()

    def handler(_request: httpx.Request) -> httpx.Response:
        entered.set()
        assert release.wait(timeout=5)
        return _answer('{"ok": true}')

    def hold() -> None:
        _client(handler, "held").chat("chat", [{"role": "user", "content": "hi"}])

    threads = [threading.Thread(target=hold) for _ in range(4)]
    try:
        for thread in threads:
            thread.start()
        _wait_until(lambda: lightchain._FLIGHT._held == 4)
        assert entered.is_set()
        waiting = {}

        def fifth() -> None:
            try:
                _client(handler, "fifth", timeout=4).chat("chat", [{"role": "user", "content": "hi"}])
            except Exception as exc:
                waiting["error"] = exc

        extra = threading.Thread(target=fifth)
        extra.start()
        _wait_until(lambda: "fifth" in _line())
        assert lightchain._FLIGHT._cv.acquire(timeout=1)
        lightchain._FLIGHT._cv.release()
        assert lightchain._FLIGHT._held == 4
    finally:
        release.set()
        for thread in threads:
            thread.join(timeout=5)
        if "extra" in locals():
            extra.join(timeout=5)
    assert lightchain._FLIGHT._held == 0


def test_stop_while_waiting_is_not_sent():
    release = threading.Event()
    sent = {"fifth": False}

    def handler(_request: httpx.Request) -> httpx.Response:
        assert release.wait(timeout=5)
        return _answer('{"ok": true}')

    def hold() -> None:
        _client(handler, "held", timeout=5).chat("chat", [{"role": "user", "content": "hi"}])

    def fifth_handler(_request: httpx.Request) -> httpx.Response:
        sent["fifth"] = True
        return _answer('{"ok": true}')

    holder = _Holder()
    seen = {}

    def wait_turn() -> None:
        token = runabort.use(holder)
        try:
            _client(fifth_handler, "waiting", timeout=4).chat("chat", [{"role": "user", "content": "hi"}])
        except LightchainError as exc:
            seen["message"] = exc.message
        finally:
            runabort.done(token)

    threads = [threading.Thread(target=hold) for _ in range(4)]
    extra = threading.Thread(target=wait_turn)
    try:
        for thread in threads:
            thread.start()
        _wait_until(lambda: lightchain._FLIGHT._held == 4)
        extra.start()
        _wait_until(lambda: "waiting" in _line())
        holder.cancel.set()
        extra.join(timeout=2)
        assert seen.get("message") == "Stopped."
        assert sent["fifth"] is False
    finally:
        release.set()
        holder.cancel.set()
        extra.join(timeout=5)
        for thread in threads:
            thread.join(timeout=5)
    assert not extra.is_alive()
    assert lightchain._FLIGHT._held == 0


def test_a_full_company_does_not_keep_the_last_place():
    gates = [threading.Event() for _ in range(4)]
    entered = {"b": False, "again": False}
    errors = []

    def hold(index: int) -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            assert gates[index].wait(timeout=5)
            return _answer('{"ok": true}')

        try:
            _client(handler, "", timeout=5).chat("chat", [{"role": "user", "content": "hi"}])
        except Exception as exc:
            errors.append(exc)

    def again() -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            entered["again"] = True
            return _answer("answer-again")

        try:
            result = _client(handler, "", timeout=5).chat(
                "chat",
                [{"role": "user", "content": "hi"}],
                require_json=False,
            )
            entered["again-text"] = result.get("content")
        except Exception as exc:
            errors.append(exc)

    def other() -> None:
        def handler(_request: httpx.Request) -> httpx.Response:
            entered["b"] = True
            gates[0].wait(timeout=5)
            return _answer("answer-b")

        try:
            result = _client(handler, "co-b", timeout=5).chat(
                "chat",
                [{"role": "user", "content": "hi"}],
                require_json=False,
            )
            entered["b-text"] = result.get("content")
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=hold, args=(index,)) for index in range(4)]
    ahead = threading.Thread(target=again)
    later = threading.Thread(target=other)
    try:
        for thread in threads:
            thread.start()
        _wait_until(lambda: lightchain._FLIGHT._held == 4)
        ahead.start()
        _wait_until(lambda: _line() == [""])
        later.start()
        _wait_until(lambda: _line() == ["", "co-b"])
        gates[1].set()
        _wait_until(lambda: entered["b"])
        assert entered["again"] is False
        gates[0].set()
    finally:
        for gate in gates:
            gate.set()
        for thread in threads:
            thread.join(timeout=5)
        ahead.join(timeout=5)
        later.join(timeout=5)
    assert errors == []
    assert entered["b-text"] == "answer-b"
    assert entered["again-text"] == "answer-again"
    assert not any(thread.is_alive() for thread in threads + [ahead, later])
    assert lightchain._FLIGHT._held == 0


def test_a_wait_that_uses_up_its_time_is_not_a_busy_refusal():
    release = threading.Event()

    def handler(_request: httpx.Request) -> httpx.Response:
        assert release.wait(timeout=5)
        return _answer('{"ok": true}')

    def hold() -> None:
        _client(handler, "held", timeout=5).chat("chat", [{"role": "user", "content": "hi"}])

    threads = [threading.Thread(target=hold) for _ in range(4)]
    try:
        for thread in threads:
            thread.start()
        _wait_until(lambda: lightchain._FLIGHT._held == 4)
        seen = {"sent": False}

        def late(_request: httpx.Request) -> httpx.Response:
            seen["sent"] = True
            return _answer('{"ok": true}')

        with pytest.raises(LightchainError) as caught:
            _client(late, "late", timeout=0.4).chat("chat", [{"role": "user", "content": "hi"}])
        assert caught.value.message == "Lightchain is slow right now"
        assert caught.value.dropped is True
        assert caught.value.local_busy is False
        assert caught.value.status == 0
        assert seen["sent"] is False
    finally:
        release.set()
        for thread in threads:
            thread.join(timeout=5)
    assert lightchain._FLIGHT._held == 0
