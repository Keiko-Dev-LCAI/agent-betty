"""In-memory command queue for a paired Chrome. Passwords never enter this queue."""

from __future__ import annotations

import asyncio
import secrets
import threading
import time


class Hub:
    def __init__(self):
        self._cv = threading.Condition()
        self._seen: dict[str, float] = {}
        self._waiting: set[str] = set()
        self._queue: dict[str, list] = {}
        self._pending: dict[str, dict] = {}
        self._async: dict[str, tuple] = {}
        self._generation: dict[str, int] = {}
        self._dead: dict[str, float] = {}

    def online(self, device_id: str, window: float = 25.0) -> bool:
        with self._cv:
            if device_id in self._waiting:
                return True
            seen = self._seen.get(device_id) or 0.0
        return bool(seen) and (time.monotonic() - seen) <= window

    def poll(self, device_id: str, timeout: float = 22.0):
        deadline = time.monotonic() + max(0.0, timeout)
        with self._cv:
            while True:
                self._seen[device_id] = time.monotonic()
                self._waiting.add(device_id)
                queued = self._take(device_id)
                if queued is not None:
                    self._waiting.discard(device_id)
                    return queued
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    self._waiting.discard(device_id)
                    return None
                self._cv.wait(remaining)

    async def apoll(self, device_id: str, wait_seconds: float = 22.0):
        """Wait without a worker thread. A newer poll for this device ends this one."""
        loop = asyncio.get_running_loop()
        event = asyncio.Event()
        with self._cv:
            self._seen[device_id] = time.monotonic()
            generation = self._generation.get(device_id, 0) + 1
            self._generation[device_id] = generation
            previous = self._async.get(device_id)
            self._async[device_id] = (loop, event, generation)
            self._waiting.add(device_id)
            queued = self._take(device_id)
        self._wake(previous)
        if queued is not None:
            self._clear_async(device_id, generation)
            return queued
        try:
            await asyncio.wait_for(event.wait(), max(0.0, wait_seconds))
        except asyncio.TimeoutError:
            self._clear_async(device_id, generation)
            return None
        with self._cv:
            current = self._async.get(device_id)
            if not current or current[2] != generation:
                self._waiting.discard(device_id)
                return None
            queued = self._take(device_id)
        self._clear_async(device_id, generation)
        return queued

    def _take(self, device_id: str):
        queue = self._queue.get(device_id) or []
        now = time.time()
        while queue:
            command = queue.pop(0)
            run_id = str(command.get("run_id") or "")
            if run_id and self._dead_hit(run_id) and str(command.get("op") or "") not in {"close", "wipe"}:
                self._fail_locked(command, "run")
                continue
            remaining = float(command.get("expires_at") or 0) - now
            if remaining <= 0:
                self._fail_locked(command, "expired")
                continue
            command["ttl_s"] = remaining
            return command
        return None

    def _fail_locked(self, command: dict, rule: str) -> None:
        pending = self._pending.get(str(command.get("id") or ""))
        if not pending:
            return
        pending["result"] = {"ok": False, "error": "blocked", "rule": rule}
        pending["event"].set()

    def _clear_async(self, device_id: str, generation: int) -> None:
        with self._cv:
            current = self._async.get(device_id)
            if current and current[2] == generation:
                self._async.pop(device_id, None)
                self._waiting.discard(device_id)

    def _wake(self, waiter) -> None:
        if not waiter:
            return
        loop, event, _generation = waiter
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is loop:
            event.set()
        else:
            loop.call_soon_threadsafe(event.set)

    def push(self, device_id: str, op: str, payload: dict, run_id: str = "", ttl: float = 120.0) -> str:
        command_id = secrets.token_hex(8)
        run = run_id or str((payload or {}).get("run_id") or "")
        command = {
            "id": command_id,
            "op": op,
            "payload": payload or {},
            "run_id": run,
            "expires_at": time.time() + float(ttl),
        }
        with self._cv:
            pending = {"device": device_id, "event": threading.Event(), "result": None}
            self._pending[command_id] = pending
            if run and self._dead_hit(run) and op not in {"close", "wipe"}:
                pending["result"] = {"ok": False, "error": "blocked", "rule": "run"}
                pending["event"].set()
                waiter = None
            else:
                self._queue.setdefault(device_id, []).append(command)
                waiter = self._async.get(device_id)
                self._cv.notify_all()
        self._wake(waiter)
        return command_id

    def drop_run(self, run_id: str) -> None:
        if not run_id:
            return
        with self._cv:
            self._dead[run_id] = time.time() + 900.0
            for queue in self._queue.values():
                kept = []
                for command in list(queue):
                    same = str(command.get("run_id") or "") == run_id
                    if same and str(command.get("op") or "") not in {"close", "wipe"}:
                        self._fail_locked(command, "run")
                    else:
                        kept.append(command)
                queue[:] = kept
            self._cv.notify_all()

    def _dead_hit(self, run_id, now=None) -> bool:
        if not run_id:
            return False
        moment = time.time() if now is None else now
        expires = self._dead.get(run_id)
        if expires is None:
            return False
        if expires <= moment:
            self._dead.pop(run_id, None)
            return False
        return True

    def sweep_dead(self, now=None) -> None:
        moment = time.time() if now is None else now
        with self._cv:
            stale = [key for key, exp in self._dead.items() if exp <= moment]
            for key in stale:
                self._dead.pop(key, None)

    def wait_result(self, command_id: str, timeout: float):
        with self._cv:
            pending = self._pending.get(command_id)
        if not pending:
            return None
        if not pending["event"].wait(timeout):
            with self._cv:
                self._pending.pop(command_id, None)
                for queue in self._queue.values():
                    queue[:] = [item for item in queue if item.get("id") != command_id]
            return None
        with self._cv:
            result = pending.get("result")
            self._pending.pop(command_id, None)
        return result

    def reply(self, device_id: str, command_id: str, body: dict) -> bool:
        with self._cv:
            pending = self._pending.get(command_id)
            if not pending or pending["device"] != device_id:
                return False
            pending["result"] = body
            pending["event"].set()
        return True
