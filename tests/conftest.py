"""Session paths are set before collection so the first import does not write the repo."""

import logging
import os
import re
import sys
import tempfile
from pathlib import Path

import pytest

_ROOT = Path(tempfile.mkdtemp(prefix="ab-pytest-"))
_BASELINE = {
    "DATA_DIR": str(_ROOT / "data"),
    "SESSION_SECRET": "test-session-secret",
    "BETTY_MODE": "self-hosted",
    "AB_NO_THREADS": "1",
    "LIGHTCHAIN_API_KEY": "",
    "DEFAULT_SPENDING_LIMIT_USD": "100",
}
_PRIOR: dict[str, str | None] = {}
_CLEAN: dict[str, str] | None = None


class _SlowCallbackLog(logging.Handler):
    def __init__(self):
        super().__init__()
        self.hits = []
        self.bridge = []
        self.short = []
        self.current = ""

    def emit(self, record):
        if record.name != "asyncio":
            return
        message = record.getMessage()
        if not (message.startswith("Executing ") and " took " in message):
            return
        # Playwright's sync bridge runs the test body on its own loop.
        # That wait is not Betty's server loop. A server stall names another frame.
        if "playwright/_impl/_greenlets.py" in message:
            self.bridge.append(message)
            return
        found = re.search(r" took ([0-9]+(?:\.[0-9]+)?) seconds", message)
        if found and float(found.group(1)) < 0.2:
            self.short.append(message)
            return
        self.hits.append(f"{self.current}: {message}")


def _start_suite_clock(config):
    # Every test sees this clock. BETTY_TEST_CLOCK moves the whole run.
    # Tick stays on so a wait still ends. The monotonic bucket clock is separate.
    import time_machine
    from datetime import datetime, timezone

    raw = os.environ.get("BETTY_TEST_CLOCK", "").strip()
    if raw:
        start = datetime.fromisoformat(raw)
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
    else:
        start = datetime.now(timezone.utc)
    traveller = time_machine.travel(start, tick=True)
    traveller.start()
    config._ab_clock = traveller


class _TurnConn:
    """The one database connection, which says when code uses it without the lock.

    Two requests on one connection at the same instant fail with "API misuse".
    A test's own look into the database is left alone.
    """

    def __init__(self, real, lock):
        object.__setattr__(self, "_real", real)
        object.__setattr__(self, "_lock", lock)

    def __setattr__(self, name, value):
        setattr(self._real, name, value)

    def __getattr__(self, name):
        value = getattr(self._real, name)
        if callable(value) and not self._lock._is_owned():
            caller = sys._getframe(1).f_code
            if Path(caller.co_filename).parent == Path(__file__).resolve().parent.parent:
                raise AssertionError(f"{caller.co_filename}: {caller.co_name} uses the database without its turn")
        return value


@pytest.fixture(autouse=True)
def _database_turns(monkeypatch):
    import db

    opened = db.DB.__init__

    def init(self, *args, **kwargs):
        opened(self, *args, **kwargs)
        self.conn = _TurnConn(self.conn, self.lock)

    monkeypatch.setattr(db.DB, "__init__", init)


def pytest_configure(config):
    for key, value in _BASELINE.items():
        _PRIOR[key] = os.environ.get(key)
        os.environ[key] = value
    _start_suite_clock(config)
    if os.environ.get("PYTHONASYNCIODEBUG") == "1":
        import asyncio

        class _SlowLoopPolicy(asyncio.DefaultEventLoopPolicy):
            def new_event_loop(self):
                loop = super().new_event_loop()
                loop.set_debug(True)
                loop.slow_callback_duration = 0.2
                return loop

        # Python 3.14 warns that the policy is deprecated. Some loops still
        # start from the debug env at the 0.1 s default. Force 0.2 on set_debug.
        _set_debug = asyncio.BaseEventLoop.set_debug

        def _set_debug_at_two_tenths(self, enabled):
            _set_debug(self, enabled)
            if enabled:
                self.slow_callback_duration = 0.2

        asyncio.BaseEventLoop.set_debug = _set_debug_at_two_tenths
        asyncio.set_event_loop_policy(_SlowLoopPolicy())
        handler = _SlowCallbackLog()
        logging.getLogger("asyncio").addHandler(handler)
        config._ab_slow_callbacks = handler


def pytest_collection_finish(session):
    # Snapshot after imports, before any test. A test may set the process
    # environment for itself. The next test must see this snapshot again.
    global _CLEAN
    _CLEAN = dict(os.environ)


def restore_process_env() -> None:
    if _CLEAN is None:
        return
    for key in list(os.environ):
        if key not in _CLEAN:
            os.environ.pop(key, None)
    for key, value in _CLEAN.items():
        if os.environ.get(key) != value:
            os.environ[key] = value


def pytest_runtest_setup(item):
    handler = getattr(item.config, "_ab_slow_callbacks", None)
    if handler is not None:
        handler.current = item.nodeid


@pytest.hookimpl(hookwrapper=True, trylast=True)
def pytest_runtest_teardown(item, nextitem):
    outcome = yield
    try:
        outcome.get_result()
    finally:
        restore_process_env()


def pytest_sessionfinish(session, exitstatus):
    handler = getattr(session.config, "_ab_slow_callbacks", None)
    if handler and handler.hits:
        print("slow event-loop callback:")
        for message in handler.hits[:20]:
            print(message)
        session.exitstatus = 1
    if handler and handler.bridge:
        print(f"playwright sync bridge waits ignored: {len(handler.bridge)}")
    if handler and handler.short:
        print(f"event-loop callbacks under 0.2 s ignored: {len(handler.short)}")


def pytest_unconfigure(config):
    traveller = getattr(config, "_ab_clock", None)
    if traveller is not None:
        traveller.stop()
        config._ab_clock = None
    for key, old in _PRIOR.items():
        if old is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = old


@pytest.fixture(autouse=True)
def _close_leftover_browser_sessions():
    """A form left at confirm keeps a browser seat. The next test starts with both seats free."""
    yield
    try:
        import betty_browser.server as server
    except Exception:
        return
    for sid in list(server._SESSIONS):
        server._drop(sid)
