"""Opening the page must not use up the API read budget."""

import asyncio

from limits import Buckets, RequestGate, route_class


def test_a_page_file_is_not_an_api_read():
    assert route_class("GET", "/") == "shell"
    assert route_class("HEAD", "/") == "shell"
    assert route_class("GET", "/js/app.js") == "shell"
    assert route_class("GET", "/css/app.css") == "shell"
    assert route_class("GET", "/sw.js") == "shell"
    assert route_class("GET", "/lists/public_suffix_list.dat") == "shell"
    assert route_class("HEAD", "/lists/public_suffix_list.dat") == "shell"
    assert route_class("POST", "/lists/public_suffix_list.dat") == "write"
    assert route_class("GET", "/api/me") == "read"
    assert route_class("POST", "/") == "write"
    assert route_class("POST", "/api/keys") == "write"


def test_shell_loads_leave_the_read_budget():
    seen = []

    async def app(scope, receive, send):
        seen.append(scope["path"])

    box = type("Box", (), {"limits": Buckets()})()
    gate = RequestGate(app, box)

    async def once(path):
        sent = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            sent.append(message)

        await gate({
            "type": "http",
            "method": "GET",
            "path": path,
            "headers": [],
            "query_string": b"",
        }, receive, send)
        return sent

    async def run():
        for _ in range(120):
            await once("/js/app.js")
            await once("/")
        sent = await once("/api/me")
        return sent

    sent = asyncio.run(run())
    assert seen.count("/js/app.js") == 120
    assert seen.count("/") == 120
    assert seen[-1] == "/api/me"
    assert not any(message.get("status") == 429 for message in sent)
