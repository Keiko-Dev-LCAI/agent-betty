"""Local OpenAPI check for every route and role. Production does not serve the schema."""

import re
import signal
import socket
import warnings
from urllib.parse import urlsplit

import httpx
import pytest
import schemathesis
from eth_account import Account
from hypothesis.errors import NonInteractiveExampleWarning
from schemathesis.core.result import Ok
from schemathesis.core.transport import Response as CheckedResponse
from starlette.responses import JSONResponse
from starlette.routing import Route

import limits
import rolegate
from tests.test_api import _accept, _agree_and_pin, _fresh, _invite_approver, _share_vault, _sign_in

_OPEN = {rolegate.PUBLIC, rolegate.DEVICE, rolegate.PARTNER}
_OWNER_OK = {
    rolegate.ONBOARD,
    rolegate.DESK,
    rolegate.PREVIEW,
    rolegate.OWNER,
    rolegate.OFFICE,
    rolegate.CONTACT,
    rolegate.REPORT,
}
_MEMBER_OK = {rolegate.ONBOARD, rolegate.DESK}
_HEX = re.compile(r"0x[a-fA-F0-9]{8,}")


def _redact(text: str) -> str:
    line = (text or "").splitlines()[0][:160]
    return _HEX.sub("0x…", line)


def _refuses(kind: str | None, role: str) -> bool:
    """True when this role must not get a 2xx from the route gate."""
    if kind in _OPEN:
        return False
    if role == "signed out":
        return True
    if role == "owner":
        return kind not in _OWNER_OK
    return kind not in _MEMBER_OK


def _insert_schema(app, document: dict) -> Route:
    def page(_request):
        return JSONResponse(document)

    route = Route("/openapi.json", page, methods=["GET"], include_in_schema=False)
    routes = app.router.routes
    slot = next((index for index, item in enumerate(routes) if getattr(item, "path", None) == "/{full_path:path}"), None)
    if slot is None:
        raise AssertionError("the catch-all route is missing")
    routes.insert(slot, route)
    rolegate.TABLE[("GET", "/openapi.json")] = rolegate.PUBLIC
    return route


def _roles(client) -> dict:
    founder = Account.create()
    _owner, owner_headers = _sign_in(client, founder)
    _agree_and_pin(client, owner_headers)
    approver = Account.create()
    invited = _invite_approver(client, owner_headers, approver.address)
    _accept(client, approver, invited["business_id"])
    people = client.get("/api/team", headers=owner_headers).json()["members"]
    approver_id = next(person["id"] for person in people if person["wallet"] == approver.address.lower())
    _share_vault(client, owner_headers, approver_id)
    _who, approver_headers = _sign_in(client, approver)
    _agree_and_pin(client, approver_headers)
    viewer = Account.create()
    viewer_invite = _invite_approver(client, owner_headers, viewer.address)
    _accept(client, viewer, viewer_invite["business_id"])
    people = client.get("/api/team", headers=owner_headers).json()["members"]
    viewer_id = next(person["id"] for person in people if person["wallet"] == viewer.address.lower())
    _share_vault(client, owner_headers, viewer_id)
    _who, viewer_headers = _sign_in(client, viewer)
    _agree_and_pin(client, viewer_headers)
    import server

    server.app.state.box.db.update_member(viewer_id, role="reader")
    return {
        "owner": owner_headers,
        "approver": approver_headers,
        "viewer": viewer_headers,
        "signed out": None,
    }


def _sanity(client, roles: dict) -> None:
    assert client.get("/api/health").status_code == 200
    for name in ("owner", "approver", "viewer"):
        desk = client.get("/api/team", headers=roles[name])
        assert desk.status_code == 200, name
    assert client.get("/api/team").status_code == 401
    assert client.get("/api/extension/browsers", headers=roles["approver"]).status_code == 403


def _block_network(monkeypatch) -> None:
    def _refuse(*_args, **_kwargs):
        raise socket.gaierror("name lookup is off in this test")

    def _closed(*_args, **_kwargs):
        raise OSError("connections are off in this test")

    monkeypatch.setattr(socket, "getaddrinfo", _refuse)
    monkeypatch.setattr(socket, "create_connection", _closed)
    socket.setdefaulttimeout(2)


def _headers(raw, auth) -> dict:
    headers = {}
    for key, value in dict(raw or {}).items():
        if str(key).lower() == "authorization":
            continue
        text_key = str(key)
        text_value = value if isinstance(value, str) else str(value)
        if any(ch in text_key or ch in text_value for ch in "\r\n\x00"):
            continue
        try:
            text_key.encode("latin-1")
            text_value.encode("latin-1")
        except UnicodeEncodeError:
            continue
        headers[text_key] = text_value
    if auth:
        headers["Authorization"] = auth["Authorization"]
    return headers


class _Slow(Exception):
    pass


def _on_alarm(_signum, _frame):
    raise _Slow("this route did not answer")


def _send(client, case, auth):
    data = case.as_transport_kwargs(base_url="http://test")
    split = urlsplit(str(data.get("url") or "/"))
    path = split.path or "/"
    if not path.startswith("/"):
        path = "/" + path
    extra = {}
    if data.get("json") is not None:
        extra["json"] = data["json"]
    elif "data" in data:
        extra["data"] = data["data"]
    if data.get("files"):
        extra["files"] = data["files"]
    params = data.get("params") or None
    kwargs = {
        "headers": _headers(data.get("headers"), auth),
        "params": params,
        **extra,
    }
    cookies = data.get("cookies")
    if isinstance(cookies, dict) and cookies:
        kwargs["cookies"] = cookies
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.alarm(5)
    try:
        return client.request(data["method"], path, **kwargs)
    finally:
        signal.alarm(0)


def _operations(loaded):
    found = []
    broken = []
    for item in loaded.get_all_operations():
        if isinstance(item, Ok):
            found.append(item.ok())
        else:
            broken.append(_redact(str(item.err())))
    return found, broken


def _walk(client, app, loaded, roles: dict) -> dict:
    operations, broken = _operations(loaded)
    sent = {}
    not_sent = []
    gate = []
    server = []
    shape = []
    for operation in operations:
        label = f"{operation.method.upper()} {operation.path}"
        for role, auth in roles.items():
            try:
                case = loaded.get_case_strategy(operation).example()
            except Exception as exc:
                not_sent.append(f"{label} {role} case {_redact(type(exc).__name__ + ': ' + str(exc))}")
                continue
            try:
                response = _send(client, case, auth)
            except (httpx.InvalidURL, httpx.LocalProtocolError, httpx.UnsupportedProtocol, UnicodeError) as exc:
                not_sent.append(f"{label} {role} not sent {_redact(type(exc).__name__)}")
                continue
            except _Slow:
                server.append(f"{label} {role} slow")
                continue
            except Exception as exc:
                server.append(f"{label} {role} {_redact(type(exc).__name__ + ': ' + str(exc))}")
                continue
            sent[label] = sent.get(label, 0) + 1
            path = urlsplit(str(response.request.url)).path or "/"
            kind = rolegate.kind_for(app.router.routes, response.request.method, path)
            if _refuses(kind, role) and 200 <= response.status_code < 300:
                gate.append(f"{label} {role} {response.status_code} {kind}")
            if response.status_code >= 500:
                server.append(f"{label} {role} {response.status_code}")
                continue
            try:
                loaded.validate_response(operation, CheckedResponse.from_any(response))
            except Exception as exc:
                shape.append(f"{label} {role} {response.status_code} {_redact(type(exc).__name__ + ': ' + str(exc))}")
    return {
        "routes": len(operations),
        "broken": broken,
        "sent": sent,
        "not_sent": not_sent,
        "gate": gate,
        "server": server,
        "shape": shape,
    }


def _print_result(result: dict) -> None:
    sent = result["sent"]
    total = sum(sent.values())
    print(
        f"O1E_SCHEMA routes={result['routes']} sent={total} "
        f"not_sent={len(result['not_sent'])} gate={len(result['gate'])} "
        f"server={len(result['server'])} shape={len(result['shape'])} broken={len(result['broken'])}"
    )
    short = [label for label, count in sorted(sent.items()) if count != 4]
    if short:
        print("O1E_SCHEMA_SHORT " + ", ".join(f"{label}={sent[label]}" for label in short[:40]))
    for name in ("broken", "not_sent", "gate", "server", "shape"):
        rows = result[name]
        for line in rows[:25]:
            print(f"O1E_SCHEMA_{name.upper()} {line}")
        if len(rows) > 25:
            print(f"O1E_SCHEMA_{name.upper()} and {len(rows) - 25} more")


def test_routes_answer_for_each_role_without_a_server_error(monkeypatch, tmp_path):
    warnings.filterwarnings("ignore", message="Duplicate Operation ID")
    warnings.filterwarnings("ignore", category=NonInteractiveExampleWarning)
    client = _fresh(monkeypatch, tmp_path, mode="demo")
    app = client.app
    assert app.openapi_url is None
    assert app.docs_url is None
    assert app.redoc_url is None
    document = app.openapi()
    assert "/openapi.json" not in document.get("paths", {})
    route = _insert_schema(app, document)
    monkeypatch.setattr(limits.Buckets, "take_all", lambda self, pairs: 0)
    try:
        roles = _roles(client)
        _sanity(client, roles)
        _block_network(monkeypatch)
        loaded = schemathesis.openapi.from_dict(document)
        result = _walk(client, app, loaded, roles)
        _print_result(result)
        assert result["broken"] == []
        assert result["gate"] == []
        assert result["server"] == []
        assert result["shape"] == []
        assert result["routes"] > 0
        assert sum(result["sent"].values()) > 0
    finally:
        rolegate.TABLE.pop(("GET", "/openapi.json"), None)
        if route in app.router.routes:
            app.router.routes.remove(route)
        signal.alarm(0)
        assert app.openapi_url is None


def _closed_object(schema: dict, components: dict) -> bool:
    if "$ref" in schema:
        name = str(schema["$ref"]).rsplit("/", 1)[-1]
        target = components.get(name) or {}
        return target.get("additionalProperties") is False
    choices = schema.get("anyOf") or schema.get("oneOf")
    if choices:
        refs = [item for item in choices if isinstance(item, dict) and "$ref" in item]
        return len(refs) == 1 and _closed_object(refs[0], components)
    return schema.get("additionalProperties") is False


def _query_schema(document: dict, path: str, name: str) -> dict:
    params = document["paths"][path]["get"]["parameters"]
    found = [item["schema"] for item in params if item.get("in") == "query" and item.get("name") == name]
    assert len(found) == 1, (path, name)
    return found[0]


def test_request_models_are_in_the_schema(monkeypatch, tmp_path):
    import reqmodels

    client = _fresh(monkeypatch, tmp_path)
    app = client.app
    assert app.openapi_url is None
    document = app.openapi()
    assert "/openapi.json" not in document.get("paths", {})
    components = (document.get("components") or {}).get("schemas") or {}
    missing = []
    for method, path in reqmodels.BODY_MODELS:
        node = (document.get("paths") or {}).get(path, {}).get(method.lower()) or {}
        content = ((node.get("requestBody") or {}).get("content") or {}).get("application/json") or {}
        schema = content.get("schema") or {}
        if not _closed_object(schema, components):
            missing.append(f"{method} {path}")
    assert missing == [], missing
    since = _query_schema(document, "/api/desk/changes", "since")
    assert since["anyOf"][0]["maxLength"] == 40
    device = _query_schema(document, "/api/devices/pin", "device_id")
    assert device["maxLength"] == 80
    kind = _query_schema(document, "/api/records", "kind")
    assert "bill" in kind["anyOf"][0]["enum"]
    assert _query_schema(document, "/api/records", "since")["anyOf"][0]["maxLength"] == 40
    assert app.openapi_url is None


@pytest.fixture(autouse=True)
def _clear_alarm():
    yield
    signal.alarm(0)
