"""One bounded pool for CPU work. Route handlers call it and wait. They do not run it inline."""

from __future__ import annotations

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor

_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="betty-cpu")


def _on_pool() -> bool:
    return threading.current_thread().name.startswith("betty-cpu")


def call(fn, *args, **kwargs):
    """Run fn on the pool. A worker already on this pool runs fn itself."""
    if _on_pool():
        return fn(*args, **kwargs)
    return _POOL.submit(fn, *args, **kwargs).result()


async def call_async(fn, *args, **kwargs):
    """Same pool, awaited. An async handler does not block the event loop on the wait."""
    if _on_pool():
        return fn(*args, **kwargs)
    return await asyncio.get_running_loop().run_in_executor(
        _POOL, lambda: fn(*args, **kwargs),
    )
