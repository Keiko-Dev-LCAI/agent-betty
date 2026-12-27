"""Every body or query route has one strict model and one role-table row.

A body method with no parameter still accepts JSON through the handler, so the
walk does not treat a missing parameter as "no body". Named exceptions are the
handlers that do not read a JSON object, the two file bodies, the static
catch-all, and the two a2a library routes (their own models, not ours).
"""

import types
import typing

from fastapi.routing import APIRoute

import reqmodels
from tests.test_api import _fresh

_BODY = {"POST", "PUT", "PATCH", "DELETE"}
_CATCH_ALL = "/{full_path:path}"
_RAW = "/api/o2b-scratch-raw"
_OPEN = "/api/o2b-scratch-open"

# Handlers that do not read a JSON object. Confirmed in the route function.
_NO_JSON = {
    ("POST", "/api/reconcile/sample"),
    ("POST", "/api/auth/logout"),
    ("DELETE", "/api/messages/{mid}"),
    ("DELETE", "/api/drawers/{drawer_id}"),
    ("DELETE", "/api/hurry/groups/{group_id}"),
    ("DELETE", "/api/hurry/cards/{card_id}"),
    ("DELETE", "/api/codes/{code_id}"),
    ("POST", "/api/lightchain/test"),
    ("POST", "/api/forms/{form_id}/cancel"),
    ("POST", "/api/runs/{run_id}/cancel"),
    ("POST", "/api/agents/partners/{partner_id}/revoke"),
    ("POST", "/api/agents/outside/{agent_id}/remove"),
}

# Zip bytes and a multipart file. The size gate still applies.
_FILE = {
    ("POST", "/api/backup/preview"),
    ("POST", "/api/backup/restore"),
}

# Starlette routes from the a2a library. Not APIRoute, not our models.
_LIBRARY = {
    ("GET", "/.well-known/agent-card.json"),
    ("POST", "/a2a"),
}


def _annotation(field):
    info = getattr(field, "field_info", None)
    if info is not None and getattr(info, "annotation", None) is not None:
        return info.annotation
    return getattr(field, "type_", None)


def _model_type(annotation):
    if annotation is None:
        return None
    origin = typing.get_origin(annotation)
    if origin is typing.Annotated:
        return _model_type(typing.get_args(annotation)[0])
    if origin in (typing.Union, types.UnionType):
        args = [item for item in typing.get_args(annotation) if item is not type(None)]
        if len(args) == 1:
            return _model_type(args[0])
        return None
    if isinstance(annotation, type) and issubclass(annotation, reqmodels.APIModel):
        return annotation
    return None


def _body_params(route):
    dependant = getattr(route, "dependant", None)
    if dependant is None:
        return []
    return list(dependant.body_params or [])


def _query_params(route):
    dependant = getattr(route, "dependant", None)
    if dependant is None:
        return []
    return list(dependant.query_params or [])


def _needs_model(method: str, path: str) -> bool:
    if method not in _BODY:
        return False
    if path == _CATCH_ALL:
        return False
    return (method, path) not in _NO_JSON and (method, path) not in _FILE


def walk(routes) -> list[str]:
    """Missing models and missing role rows. Empty means the desk is covered."""
    import rolegate

    found = [f"no role gate: {gap}" for gap in rolegate.gaps(routes)]
    for route in routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None) or set()
        if not path:
            continue
        if not isinstance(route, APIRoute):
            for method in sorted(methods):
                if method in _BODY and (method, path) not in _LIBRARY:
                    found.append(f"no model: {method} {path}")
            continue
        for field in _query_params(route):
            if _model_type(_annotation(field)) is None:
                found.append(f"query is not a model: {getattr(field, 'name', '?')} {path}")
        params = _body_params(route)
        modeled = bool(params) and all(_model_type(_annotation(field)) is not None for field in params)
        raw = any(_model_type(_annotation(field)) is None for field in params)
        for method in sorted(methods):
            if method == "HEAD" or method not in _BODY:
                continue
            if raw or (_needs_model(method, path) and not modeled):
                found.append(f"no model: {method} {path}")
    return found


def _drop(app, path: str) -> None:
    app.router.routes[:] = [route for route in app.router.routes if getattr(route, "path", None) != path]


def _raw_body_route(body: dict) -> dict:
    return {"ok": True}


def _open_route() -> dict:
    return {"ok": True}


def test_every_body_and_query_route_has_a_model_and_a_role(monkeypatch, tmp_path):
    import rolegate

    client = _fresh(monkeypatch, tmp_path)
    app = client.app
    assert walk(app.router.routes) == []

    def raw(body: dict) -> dict:
        return _raw_body_route(body)

    app.add_api_route(_RAW, raw, methods=["POST"])
    rolegate.TABLE[("POST", _RAW)] = rolegate.PUBLIC
    try:
        found = walk(app.router.routes)
        assert found == [f"no model: POST {_RAW}"], found
    finally:
        rolegate.TABLE.pop(("POST", _RAW), None)
        _drop(app, _RAW)
    assert walk(app.router.routes) == []
    assert ("POST", _RAW) not in rolegate.TABLE

    def open_route() -> dict:
        return _open_route()

    app.add_api_route(_OPEN, open_route, methods=["GET"])
    try:
        found = walk(app.router.routes)
        assert found, found
        assert all("no role gate" in item and _OPEN in item for item in found), found
        assert not any("no model" in item for item in found), found
    finally:
        _drop(app, _OPEN)
    assert walk(app.router.routes) == []
    assert all(getattr(route, "path", None) not in {_RAW, _OPEN} for route in app.router.routes)
