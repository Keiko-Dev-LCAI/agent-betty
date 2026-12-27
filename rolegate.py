"""One route -> role table for the desk and the A2A routes.

A route with no row is closed. HEAD follows the GET row for the same path.
"""

from __future__ import annotations

from starlette.routing import Match

PUBLIC = "public"
ONBOARD = "onboard"
DESK = "desk"
OWNER = "owner"
OFFICE = "office"
CONTACT = "contact"
REPORT = "report"
CAP = "cap"
ADMIN = "admin"
PREVIEW = "preview"
DEVICE = "device"
PARTNER = "partner"

TABLE: dict[tuple[str, str], str] = {}


def _fill(kind: str, rows: tuple[tuple[str, str], ...]) -> None:
    for method, path in rows:
        TABLE[(method, path)] = kind


_fill(PUBLIC, (
    ("GET", "/api/health"),
    ("GET", "/api/templates"),
    ("GET", "/api/config"),
    ("POST", "/api/auth/nonce"),
    ("POST", "/api/auth/verify"),
    ("POST", "/api/members/invites/nonce"),
    ("POST", "/api/members/invites/accept"),
    ("POST", "/api/members/invites/decline"),
    ("POST", "/api/next/nonce"),
    ("POST", "/api/next/see"),
    ("POST", "/api/next/answer"),
    ("POST", "/api/next/take"),
    ("GET", "/"),
    ("GET", "/LICENSE"),
    ("GET", "/README.md"),
    ("GET", "/SECURITY.md"),
    ("GET", "/cost"),
    ("GET", "/notice"),
    ("GET", "/wallet"),
    ("GET", "/addons"),
    ("GET", "/connect/x"),
    ("GET", "/sitemap.xml"),
    ("GET", "/robots.txt"),
    ("GET", "/.well-known/agent-card.json"),
    ("GET", "/api/push/public-key"),
    ("GET", "/{full_path:path}"),
    ("POST", "/{full_path:path}"),
    ("PUT", "/{full_path:path}"),
    ("PATCH", "/{full_path:path}"),
    ("DELETE", "/{full_path:path}"),
))

_fill(ONBOARD, (
    ("POST", "/api/auth/logout"),
    ("GET", "/api/me"),
    ("GET", "/api/members/invites"),
    ("POST", "/api/terms"),
    ("POST", "/api/pin"),
    ("POST", "/api/pin/check"),
    ("POST", "/api/keys"),
    ("POST", "/api/devices/pin"),
    ("GET", "/api/devices/pin"),
    ("POST", "/api/devices/remove"),
    ("POST", "/api/devices/secret"),
))

# Called from invite accept through Save PINs, before the company key is shared.
# Books, team, and pay stay on DESK.
JOIN = (
    ("POST", "/api/members/invites/nonce"),
    ("POST", "/api/members/invites/accept"),
    ("POST", "/api/auth/nonce"),
    ("POST", "/api/auth/verify"),
    ("GET", "/api/me"),
    ("POST", "/api/terms"),
    ("POST", "/api/keys"),
    ("POST", "/api/pin"),
    ("POST", "/api/devices/secret"),
    ("POST", "/api/devices/pin"),
    ("GET", "/api/devices/pin"),
    ("POST", "/api/devices/remove"),
)

_fill(DESK, (
    ("GET", "/api/desk"),
    ("GET", "/api/desk/changes"),
    ("GET", "/api/records"),
    ("POST", "/api/records"),
    ("PUT", "/api/records/{rec_id}"),
    ("DELETE", "/api/records/{rec_id}"),
    ("GET", "/api/messages"),
    ("POST", "/api/messages"),
    ("PUT", "/api/messages/{mid}"),
    ("DELETE", "/api/messages/{mid}"),
    ("POST", "/api/settings/notifications"),
    ("POST", "/api/bills/{rec_id}/act"),
    ("POST", "/api/bills/{rec_id}/throw"),
    ("POST", "/api/bills/seen"),
    ("GET", "/api/team"),
    ("POST", "/api/members/invite"),
    ("POST", "/api/members/{member_id}/switches"),
    ("POST", "/api/members/{member_id}/lockout"),
    ("GET", "/api/activity"),
    ("POST", "/api/activity"),
    ("GET", "/api/alerts/security"),
    ("POST", "/api/alerts/security/{alert_id}"),
    ("POST", "/api/settings/briefing-mute"),
    ("GET", "/api/reports/schedules"),
    ("POST", "/api/ask"),
    ("POST", "/api/read"),
    ("GET", "/api/ai-jobs/open"),
    ("GET", "/api/ai-jobs/{job_id}"),
    ("POST", "/api/ai-jobs/{job_id}/saved"),
    ("POST", "/api/briefing/summary"),
    ("GET", "/api/anchors"),
    ("POST", "/api/anchors"),
    ("POST", "/api/calendar/fetch"),
    ("POST", "/api/calendar/read"),
    ("POST", "/api/calendar/ics"),
    ("POST", "/api/when/read"),
    ("POST", "/api/settings/lock"),
    ("GET", "/api/browser"),
    ("GET", "/api/autoapprove"),
    ("POST", "/api/bills/{rec_id}/auto"),
    ("POST", "/api/autopay/check"),
    ("POST", "/api/autopay/remind"),
    ("GET", "/api/ai/budget"),
    ("POST", "/api/push/subscribe"),
    ("POST", "/api/reminders"),
    ("POST", "/api/forms/start"),
    ("GET", "/api/forms/open"),
    ("GET", "/api/forms/{form_id}"),
    ("POST", "/api/forms/{form_id}/answers"),
    ("POST", "/api/forms/{form_id}/submit"),
    ("POST", "/api/forms/{form_id}/cancel"),
    ("GET", "/api/logins/policy"),
    ("POST", "/api/logins/{login_id}/show"),
    ("GET", "/api/runs"),
    ("POST", "/api/runs"),
    ("POST", "/api/runs/check"),
    ("GET", "/api/runs/{run_id}"),
    ("POST", "/api/runs/{run_id}/code"),
    ("POST", "/api/runs/{run_id}/confirm"),
    ("POST", "/api/runs/{run_id}/cancel"),
    ("POST", "/api/runs/{run_id}/stop"),
    ("GET", "/api/agents/inbox"),
    ("POST", "/api/agents/bills/{bill_id}/source"),
    ("GET", "/api/drawers"),
    ("GET", "/api/papers/text"),
    ("GET", "/api/papers"),
    ("POST", "/api/papers"),
    ("PUT", "/api/papers/{paper_id}/pieces/{part}/{n}"),
    ("GET", "/api/papers/{paper_id}/progress"),
    ("GET", "/api/papers/{paper_id}/content"),
    ("POST", "/api/papers/{paper_id}/finish"),
    ("PUT", "/api/papers/{paper_id}/text"),
    ("GET", "/api/hurry"),
    ("GET", "/api/codes"),
    ("POST", "/api/codes/{code_id}/show"),
))

_fill(OWNER, (
    ("POST", "/api/reconcile/sample"),
    ("POST", "/api/setup"),
    ("POST", "/api/rekey"),
    ("GET", "/api/next"),
    ("POST", "/api/next"),
    ("POST", "/api/next/order"),
    ("POST", "/api/next/copies"),
    ("POST", "/api/next/{next_id}/remove"),
    ("POST", "/api/next/pretend"),
    ("GET", "/api/handover"),
    ("POST", "/api/handover"),
    ("POST", "/api/handover/tick"),
    ("POST", "/api/handover/proof"),
    ("POST", "/api/records/{rec_id}/restore"),
    ("POST", "/api/members/{member_id}/role"),
    ("POST", "/api/members/{member_id}/signout"),
    ("POST", "/api/members/{member_id}/switches/yes"),
    ("POST", "/api/members/{member_id}/switches/undo"),
    ("POST", "/api/members/see"),
    ("POST", "/api/bills/{rec_id}/confirm"),
    ("POST", "/api/members/wrap"),
    ("POST", "/api/alerts/bill/{alert_id}"),
    ("POST", "/api/settings/limit"),
    ("POST", "/api/settings/sign-host"),
    ("POST", "/api/settings/anchor"),
    ("POST", "/api/settings/customize"),
    ("POST", "/api/settings/briefing"),
    ("POST", "/api/settings/report-take"),
    ("POST", "/api/settings/report-roles"),
    ("POST", "/api/reports/take"),
    ("POST", "/api/settings/rules"),
    ("POST", "/api/settings/calendar"),
    ("POST", "/api/calendar/sync"),
    ("POST", "/api/calendar/sync/connect"),
    ("POST", "/api/calendar/sync/list"),
    ("POST", "/api/settings/awake"),
    ("POST", "/api/settings/contacts"),
    ("POST", "/api/autoapprove"),
    ("POST", "/api/autopay/setup"),
    ("POST", "/api/settings/models"),
    ("POST", "/api/demo/reset"),
    ("GET", "/api/lightchain/models"),
    ("POST", "/api/lightchain/model-check"),
    ("POST", "/api/settings/ai-budget"),
    ("POST", "/api/lightchain/test"),
    ("POST", "/api/logins/{login_id}/policy"),
    ("POST", "/api/logins/{login_id}/allow-pay"),
    ("POST", "/api/connections/{connection_id}/show"),
    ("POST", "/api/helpers/site-check"),
    ("POST", "/api/helpers/site-words/stop"),
    ("POST", "/api/helpers/site-edit"),
    ("POST", "/api/helpers/site-live"),
    ("POST", "/api/helpers/post-draft"),
    ("POST", "/api/helpers/post-live"),
    ("POST", "/api/helpers/practice-stock"),
    ("POST", "/api/helpers/meeting"),
    ("POST", "/api/backup"),
    ("POST", "/api/backup/preview"),
    ("POST", "/api/backup/restore"),
    ("GET", "/api/papers/usage"),
    ("GET", "/api/papers/deleted"),
    ("DELETE", "/api/papers/{paper_id}"),
    ("POST", "/api/papers/{paper_id}/move"),
    ("POST", "/api/papers/{paper_id}/putback"),
    ("POST", "/api/papers/{paper_id}/current"),
    ("PUT", "/api/papers/{paper_id}/card"),
    ("POST", "/api/drawers"),
    ("POST", "/api/drawers/order"),
    ("PUT", "/api/drawers/{drawer_id}"),
    ("DELETE", "/api/drawers/{drawer_id}"),
    ("GET", "/api/drawers/{drawer_id}/keys"),
    ("POST", "/api/drawers/{drawer_id}/ask"),
    ("POST", "/api/drawers/{drawer_id}/access"),
    ("POST", "/api/hurry/groups"),
    ("POST", "/api/hurry/groups/order"),
    ("PUT", "/api/hurry/groups/{group_id}"),
    ("DELETE", "/api/hurry/groups/{group_id}"),
    ("POST", "/api/hurry/cards"),
    ("PUT", "/api/hurry/cards/{card_id}"),
    ("DELETE", "/api/hurry/cards/{card_id}"),
    ("POST", "/api/hurry/cards/{card_id}/pin"),
    ("POST", "/api/codes"),
    ("PUT", "/api/codes/{code_id}"),
    ("DELETE", "/api/codes/{code_id}"),
    ("POST", "/api/runs/{run_id}/resolve"),
    ("POST", "/api/runs/{run_id}/accept-check"),
    ("POST", "/api/extension/pair"),
    ("GET", "/api/extension/browsers"),
    ("POST", "/api/extension/revoke"),
    ("POST", "/api/settings/pay-test"),
    ("GET", "/api/agents/partners"),
    ("POST", "/api/agents/partners"),
    ("POST", "/api/agents/partners/{partner_id}/revoke"),
    ("POST", "/api/agents/settings"),
    ("POST", "/api/agents/lcai/prepare"),
    ("POST", "/api/agents/lcai/record"),
    ("POST", "/api/agents/outside/card"),
    ("POST", "/api/agents/outside"),
    ("POST", "/api/agents/outside/{agent_id}/remove"),
    ("POST", "/api/agents/outside/quote"),
    ("POST", "/api/agents/outside/settle"),
))

_fill(OFFICE, (
    ("POST", "/api/office/map"),
))

_fill(CONTACT, (
    ("POST", "/api/contacts/export"),
))

_fill(REPORT, (
    ("POST", "/api/reports/saved"),
    ("POST", "/api/reports/schedule"),
))

_fill(CAP, (
    ("GET", "/api/settings/demo-caps"),
    ("POST", "/api/settings/demo-caps"),
))

_fill(ADMIN, (
    ("GET", "/api/admin/usage"),
))

_fill(PREVIEW, (
    ("POST", "/api/demo/preview"),
))

_fill(DEVICE, (
    ("GET", "/api/extension/next"),
    ("POST", "/api/extension/reply"),
    ("POST", "/api/extension/stop"),
))

_fill(PARTNER, (
    ("POST", "/a2a"),
))


# Kinds the README says the Owner keeps. A private event is an event with audience "owner".
OWNER_KEPT = frozenset({"note", "helper", "connection", "helper_job", "meeting"})


def owner_kept(kind: str, audience: str = "") -> bool:
    """True when this row is listed only to an owner."""
    if kind in OWNER_KEPT:
        return True
    return kind == "event" and audience == "owner"


# Kinds a desk already lists to someone who is not the owner. A kind that is
# not in this set, and is not a saved login, is closed.
OPEN_KINDS = frozenset({
    "profile", "vendor", "bill", "file", "receipt", "history", "alert",
    "customize", "form", "report", "contact", "site", "policy", "reconcile",
    "event", "calendar_link", "office", "po_draft",
})


def listed_for(role: str, kind: str, audience: str = "") -> bool:
    """The same role table as the routes: owner-kept rows stay with the owner.

    A saved login is listed to the owner and an approver. Other roles do not
    receive it. The password itself is not in this list; the show route releases it.
    A kind that is not named is closed.
    """
    if owner_kept(kind, audience):
        return role == "owner"
    if kind == "login":
        return role in {"owner", "approver"}
    if kind not in OPEN_KINDS:
        return False
    return True


def gaps(routes) -> list[str]:
    """Registered routes that the table does not name."""
    missing = []
    for route in routes:
        path = getattr(route, "path", None)
        methods = getattr(route, "methods", None)
        if not path or not methods:
            missing.append(type(route).__name__)
            continue
        for method in sorted(methods):
            if method == "HEAD" and ("GET", path) in TABLE:
                continue
            if (method, path) not in TABLE:
                missing.append(f"{method} {path}")
    return missing


def kind_for(routes, method: str, path: str) -> str | None:
    """The table row for the first route that matches this request."""
    scope = {
        "type": "http",
        "method": method.upper(),
        "path": path,
        "root_path": "",
        "scheme": "https",
        "headers": [],
        "query_string": b"",
    }
    wanted = method.upper()
    for route in routes:
        match, _child = route.matches(scope)
        if match != Match.FULL:
            continue
        template = getattr(route, "path", "")
        found = TABLE.get((wanted, template))
        if found is None and wanted == "HEAD":
            found = TABLE.get(("GET", template))
        return found
    return None


def template_for(routes, method: str, path: str) -> str:
    """The path template of the first route that matches this request."""
    scope = {
        "type": "http",
        "method": method.upper(),
        "path": path,
        "root_path": "",
        "scheme": "https",
        "headers": [],
        "query_string": b"",
    }
    for route in routes:
        match, _child = route.matches(scope)
        if match != Match.FULL:
            continue
        return str(getattr(route, "path", "") or "")
    return ""
