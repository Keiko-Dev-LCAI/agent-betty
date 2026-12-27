"""Paired-browser polls must not freeze the server, and a company cannot pair without limit."""

import asyncio
import time

import httpx

import server
from tests.test_api import _agree_and_pin, _fresh, _sign_in


async def _health_ms(http: httpx.AsyncClient) -> list[float]:
    samples = []
    for _turn in range(5):
        started = time.perf_counter()
        response = await http.get("/api/health")
        samples.append((time.perf_counter() - started) * 1000)
        assert response.status_code == 200
    return samples


async def _flood(app, token: str, count: int, *, expect_done: int):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
        async def one():
            return await http.get("/api/extension/next", headers={"Authorization": "Bearer " + token}, timeout=30)

        tasks = [asyncio.create_task(one()) for _turn in range(count)]
        if expect_done:
            pending = set(tasks)
            while pending and sum(task.done() for task in tasks) < expect_done:
                _finished, pending = await asyncio.wait(pending, timeout=2, return_when=asyncio.FIRST_COMPLETED)
            assert sum(task.done() for task in tasks) >= expect_done
        else:
            await asyncio.sleep(0.05)
            assert sum(task.done() for task in tasks) == 0
        samples = await _health_ms(http)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        return samples


def test_sixty_polls_on_one_token_leave_health_fast(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    _owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    paired = client.post("/api/extension/pair", headers=headers, json={"pin": "482913"})
    assert paired.status_code == 200, paired.text
    samples = asyncio.run(_flood(client.app, paired.json()["token"], 60, expect_done=59))
    assert max(samples) < 200


def test_forty_tokens_leave_health_fast(monkeypatch, tmp_path):
    client = _fresh(monkeypatch, tmp_path)
    owner, headers = _sign_in(client)
    _agree_and_pin(client, headers)
    me = client.get("/api/me", headers=headers).json()
    database = client.app.state.box.db
    tokens = []
    for _turn in range(40):
        _device, token, _expires = database.pair_extension(me["business_id"], owner.address)
        tokens.append(token)

    async def run():
        transport = httpx.ASGITransport(app=client.app)
        async with httpx.AsyncClient(transport=transport, base_url="http://betty") as http:
            tasks = [
                asyncio.create_task(http.get(
                    "/api/extension/next",
                    headers={"Authorization": "Bearer " + token},
                    timeout=30,
                ))
                for token in tokens
            ]
            await asyncio.sleep(0.05)
            assert sum(task.done() for task in tasks) == 0
            samples = await _health_ms(http)
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            return samples

    assert max(asyncio.run(run())) < 200


def test_a_fourth_browser_asks_to_remove_one_and_demo_stops_for_the_day(monkeypatch, tmp_path):
    hosted = _fresh(monkeypatch, tmp_path / "hosted")
    _owner, headers = _sign_in(hosted)
    _agree_and_pin(hosted, headers)
    ids = []
    for _turn in range(3):
        paired = hosted.post("/api/extension/pair", headers=headers, json={"pin": "482913"})
        assert paired.status_code == 200, paired.text
        ids.append(paired.json()["device_id"])
    blocked = hosted.post("/api/extension/pair", headers=headers, json={"pin": "482913"})
    assert blocked.status_code == 409
    assert "Remove a paired browser" in blocked.text
    revoked = hosted.post("/api/extension/revoke", headers=headers, json={"device_id": ids[0], "pin": "482913"})
    assert revoked.status_code == 200, revoked.text
    again = hosted.post("/api/extension/pair", headers=headers, json={"pin": "482913"})
    assert again.status_code == 200, again.text

    demo = _fresh(monkeypatch, tmp_path / "demo", mode="demo", owner="")
    person, demo_headers = _sign_in(demo, "0x" + "77" * 32)
    _agree_and_pin(demo, demo_headers)
    made = []
    for _turn in range(3):
        paired = demo.post("/api/extension/pair", headers=demo_headers, json={"pin": "482913"})
        assert paired.status_code == 200, paired.text
        made.append(paired.json()["device_id"])
    full = demo.post("/api/extension/pair", headers=demo_headers, json={"pin": "482913"})
    assert full.status_code == 409
    demo.post("/api/extension/revoke", headers=demo_headers, json={"device_id": made[0], "pin": "482913"})
    day = demo.post("/api/extension/pair", headers=demo_headers, json={"pin": "482913"})
    assert day.status_code == 429
    assert "today" in day.text