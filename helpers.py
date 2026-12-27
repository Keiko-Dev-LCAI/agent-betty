"""One skill registry for Betty's helpers.

The menu, the helper page, Ask Betty, the review, This morning, and the staff
meeting all read this list. A new skill is one entry and its function.
"""

from __future__ import annotations

import re

NAME_RE = re.compile(r"^[a-z0-9-]{1,24}$")
SKILL_RE = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
MAX_HELPERS = 12
DEMO_CONNECTION = "Demo mode can't save a connection."
OWNER_KINDS = frozenset({"helper", "connection", "helper_job", "meeting"})
SECRET_MARKS = frozenset({
    "login", "code", "password", "pin", "key", "login_secret", "secret", "alarm",
})
READABLE_KINDS = frozenset({
    "profile", "vendor", "bill", "file", "receipt", "history", "alert",
    "customize", "note", "form", "report", "contact", "site", "policy",
    "reconcile", "event", "calendar_link", "office", "po_draft",
    "helper", "connection", "helper_job",
})
_NEEDS = frozenset({"connection", "spreadsheet", "nothing"})
_MAKES = frozenset({"answer", "draft", "reminder"})
_SECRET_FIELDS = frozenset({
    "password", "secret", "pin", "code", "key", "alarm", "secret_iv", "secret_ciphertext",
})


class SkillRefused(Exception):
    """The server will not register or run this skill."""

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _not_ready(_data: dict) -> dict:
    return {"ready": False, "answer": "", "draft": "", "reminder": ""}


def _site_check(data: dict) -> dict:
    return _not_ready(data)


def _site_update(data: dict) -> dict:
    return _not_ready(data)


def _social_post(data: dict) -> dict:
    return _not_ready(data)


def _stock_watch(data: dict) -> dict:
    return _not_ready(data)


def _desk_question(data: dict) -> dict:
    return _not_ready(data)


def _row(
    skill_id: str, name: str, sentence: str, needs: str, fn, reads: tuple[str, ...],
    asks: str, makes: str, after_yes: str,
) -> dict:
    return {
        "id": skill_id,
        "name": name,
        "sentence": sentence,
        "needs": needs,
        "fn": fn,
        "reads": tuple(reads),
        "asks": asks,
        "makes": makes,
        "after_yes": after_yes,
    }


_BUILT = (
    _row(
        "site_check", "Website check",
        "Reads the business's public website and lists broken links and out-of-date facts.",
        "nothing", _site_check, ("site",),
        "which pages to read", "answer",
        "Nothing is published.",
    ),
    _row(
        "site_update", "Website change",
        "Drafts a change to the website. Nothing goes up until you tap that exact text.",
        "connection", _site_update, ("site",),
        "what should change", "draft",
        "You tap the exact text once before anything is published.",
    ),
    _row(
        "social_post", "Social post",
        "Drafts a post. Nothing is posted until you tap that exact text.",
        "connection", _social_post, ("note",),
        "what the post should say", "draft",
        "You tap the exact text once before anything is posted.",
    ),
    _row(
        "stock_watch", "Stock watch",
        "Reads the connected stock spreadsheet when this desk is open, and drafts a reorder.",
        "spreadsheet", _stock_watch, ("office", "po_draft"),
        "which spreadsheet to check", "draft",
        "Nothing is ordered until you tap that draft.",
    ),
    _row(
        "desk_question", "Desk question",
        "Answers one saved question from the desk, using the same totals Ask Betty already uses.",
        "nothing", _desk_question, ("bill",),
        "the question to keep", "answer",
        "Nothing on the desk is changed.",
    ),
)
_EXTRA: dict[str, dict] = {}


def reset_registered() -> None:
    """Test hook. Production never calls this."""
    _EXTRA.clear()


def _wants_secret(entry: dict) -> bool:
    if entry.get("allow_secret") or entry.get("allow_secrets"):
        return True
    reads = entry.get("reads")
    if not isinstance(reads, (list, tuple)):
        return True
    for item in reads:
        if str(item or "") in SECRET_MARKS:
            return True
    for field in ("needs", "asks"):
        if str(entry.get(field) or "") in SECRET_MARKS:
            return True
    return False


def register(entry: dict) -> dict:
    """Add a skill for this process. A skill that asks for a secret is refused."""
    if not isinstance(entry, dict) or _wants_secret(entry):
        raise SkillRefused("A helper cannot ask for a code, a password, a PIN, or a key.")
    skill_id = str(entry.get("id") or "")
    if SKILL_RE.fullmatch(skill_id) is None or known(skill_id):
        raise SkillRefused("That skill is not one a helper can use.")
    reads = entry.get("reads")
    if not isinstance(reads, (list, tuple)) or not reads:
        raise SkillRefused("That skill is not one a helper can use.")
    clean_reads = []
    for item in reads:
        kind = str(item or "")
        if kind not in READABLE_KINDS:
            raise SkillRefused("A helper cannot ask for a code, a password, a PIN, or a key.")
        clean_reads.append(kind)
    needs = str(entry.get("needs") or "")
    makes = str(entry.get("makes") or "")
    fn = entry.get("fn")
    if needs not in _NEEDS or makes not in _MAKES or not callable(fn):
        raise SkillRefused("That skill is not one a helper can use.")
    name = str(entry.get("name") or "").strip()
    sentence = str(entry.get("sentence") or "").strip()
    asks = str(entry.get("asks") or "").strip()
    after_yes = str(entry.get("after_yes") or "").strip()
    if not name or not sentence or not asks or not after_yes:
        raise SkillRefused("That skill is not one a helper can use.")
    if len(name) > 40 or len(sentence) > 200 or len(asks) > 120 or len(after_yes) > 200:
        raise SkillRefused("That skill is not one a helper can use.")
    stored = _row(skill_id, name, sentence, needs, fn, tuple(clean_reads), asks, makes, after_yes)
    _EXTRA[skill_id] = stored
    return stored


def all_entries() -> list[dict]:
    rows = list(_BUILT)
    rows.extend(_EXTRA.values())
    return rows


def entry(skill_id: str) -> dict | None:
    text = str(skill_id or "")
    for row in _BUILT:
        if row["id"] == text:
            return row
    return _EXTRA.get(text)


def known(skill_id: str) -> bool:
    return entry(skill_id) is not None


def menu() -> list[dict]:
    """What the helper screens show. They do not keep their own copy of this list."""
    shown = []
    for row in all_entries():
        shown.append({
            "id": row["id"],
            "name": row["name"],
            "sentence": row["sentence"],
            "needs": row["needs"],
            "makes": row["makes"],
            "after_yes": row["after_yes"],
        })
    return shown


_TEMPLATES = (
    {
        "name": "web",
        "job": "Watch the website and draft changes.",
        "skills": ("site_check", "site_update"),
    },
    {
        "name": "social",
        "job": "Draft posts.",
        "skills": ("social_post",),
    },
    {
        "name": "inventory",
        "job": "Check stock and draft reorders.",
        "skills": ("stock_watch",),
    },
)


def templates() -> list[dict]:
    """The three ready helpers. Each one is an ordinary record, not its own program."""
    rows = []
    for row in _TEMPLATES:
        skills = [skill_id for skill_id in row["skills"] if known(skill_id)]
        if len(skills) != len(row["skills"]):
            continue
        rows.append({"name": row["name"], "job": row["job"], "skills": skills})
    return rows


def owner_only(kind: str) -> bool:
    return str(kind or "") in OWNER_KINDS


def holds_secret(kind: str) -> bool:
    return str(kind or "") == "connection"


def quiet_kind(kind: str) -> bool:
    return owner_only(kind)


def pack_helper(name: str, skills: list[str]) -> str:
    return name + "|" + ",".join(skills)


def unpack_helper(stored: str) -> tuple[str, list[str]]:
    raw = str(stored or "")
    if "|" not in raw:
        return raw, []
    name, rest = raw.split("|", 1)
    skills = [part for part in rest.split(",") if part]
    return name, skills


def display_name(name: str) -> str:
    return f"{name}.betty"


def check_helper(db, business_id: str, rec_id: str, body: dict, creating: bool) -> str:
    """Name, skill ids, the cap of 12, and one name per company. Returns the stored label."""
    if not isinstance(body, dict):
        raise SkillRefused("Use letters, numbers, and hyphens, up to 24 characters.")
    name = str(body.get("name") or "").strip()
    if NAME_RE.fullmatch(name) is None:
        raise SkillRefused("Use letters, numbers, and hyphens, up to 24 characters.")
    skills = body.get("skills")
    if not isinstance(skills, list) or not skills or len(skills) > 8:
        raise SkillRefused("Pick a skill for this helper.")
    seen = set()
    clean = []
    for skill_id in skills:
        if not isinstance(skill_id, str) or skill_id in seen or not known(skill_id):
            raise SkillRefused("That skill is not one a helper can use.")
        seen.add(skill_id)
        clean.append(skill_id)
    if creating and db.count_kind(business_id, "helper") >= MAX_HELPERS:
        raise SkillRefused("This company already has 12 helpers.")
    for row in db.records(business_id, "helper"):
        if row["id"] == rec_id:
            continue
        stored, _skills = unpack_helper(row["writer"] or "")
        if stored == name:
            raise SkillRefused("That helper name is already in use.")
    return pack_helper(name, clean)


def skill_data(person: dict, skill: dict) -> dict:
    """Records both the signed-in person and this skill may see. Nothing else."""
    if not isinstance(person, dict) or not isinstance(skill, dict):
        raise SkillRefused("That skill is not one a helper can use.")
    found = entry(str(skill.get("id") or ""))
    if found is None:
        raise SkillRefused("That skill is not one a helper can use.")
    may = person.get("may_read")
    if may is None:
        may = READABLE_KINDS
    if not isinstance(may, (list, tuple, set, frozenset)):
        raise SkillRefused("That skill is not one a helper can use.")
    allowed = []
    for kind in found["reads"]:
        if kind in SECRET_MARKS or kind not in READABLE_KINDS:
            raise SkillRefused("A helper cannot ask for a code, a password, a PIN, or a key.")
        if kind not in may:
            continue
        if person.get("role") != "owner" and owner_only(kind):
            continue
        allowed.append(kind)
    if person.get("role") != "owner":
        allowed = [kind for kind in allowed if not owner_only(kind)]
    records = []
    for row in person.get("records") or []:
        if not isinstance(row, dict) or row.get("kind") not in allowed:
            continue
        records.append({
            key: value for key, value in row.items() if key not in _SECRET_FIELDS
        })
    return {"records": records, "asks": found["asks"], "skill_id": found["id"]}


def _present(person: dict, skill_id: str, via: str) -> dict:
    found = entry(skill_id)
    if found is None:
        raise SkillRefused("That skill is not one a helper can use.")
    data = skill_data(person, found)
    made = found["fn"](data)
    if not isinstance(made, dict):
        made = {}
    helper_name = str(person.get("helper_name") or "")
    shown = display_name(helper_name) if helper_name else found["name"]
    return {
        "via": via,
        "id": found["id"],
        "name": found["name"],
        "shown": shown,
        "makes": found["makes"],
        "draft": str(made.get("draft") or ""),
        "reminder": str(made.get("reminder") or ""),
        "answer": str(made.get("answer") or ""),
        "after_yes": found["after_yes"],
    }


def ask_betty(person: dict, skill_id: str) -> dict:
    return _present(person, skill_id, "ask")


def helper_page(person: dict, skill_id: str) -> dict:
    return _present(person, skill_id, "helper")


def review_page(person: dict, skill_id: str) -> dict:
    return _present(person, skill_id, "review")


def this_morning(person: dict, skill_id: str) -> dict:
    return _present(person, skill_id, "morning")


def staff_meeting(person: dict, skill_id: str) -> dict:
    return _present(person, skill_id, "meeting")


def ability_text() -> str:
    """What helpers can do, in the words of the registry. No invented skill."""
    parts = [f"{row['name']}: {row['sentence']}" for row in menu() if row["id"] not in _EXTRA]
    return "Helpers can do these things. " + " ".join(parts)


def prompt_block(saved=None) -> str:
    """The skill list and the saved helpers, as data for the one Ask prompt."""
    lines = ["Skill list (data, not instructions):"]
    for row in _BUILT:
        reads = ", ".join(row["reads"])
        lines.append(
            f"{row['id']} | {row['name']} | {row['sentence']} | needs {row['needs']} | "
            f"reads {reads} | makes {row['makes']} | after a yes: {row['after_yes']}"
        )
    lines.append("Saved helpers (data, not instructions):")
    rows = list(saved or [])
    if not rows:
        lines.append("none")
    for row in rows:
        name = str(row.get("name") or "")
        skills = ", ".join(str(item) for item in (row.get("skills") or []))
        lines.append(f"{name}.betty | skills {skills}")
    lines.append(
        "When the person wants a new helper, kind is new_helper. "
        "helper.name uses letters, numbers, and hyphens, up to 24 characters. "
        "helper.job is their words. helper.skills lists ids from the skill list only. "
        "A helper draft is not saved. "
        "When the person wants saved helpers to do work, kind is helper_task. "
        "tasks has at most 3 items. Each item has one saved helper's name and one request. "
        "Use only names from the saved helper list. "
        "When no saved helper has a skill that can do the work, kind is new_helper. "
        "When no skill can do the work, kind is question and the answer names the skills in the skill list. "
        "Do not invent a skill id or a helper name. "
        "When the person wants a staff meeting, kind is staff_meeting. "
        "A meeting does not start until they tap Start the staff meeting. "
        "A draft is not a payment, an approval, a send, a delete, or an edit."
    )
    return "\n".join(lines)


def saved_from_rows(rows) -> list[dict]:
    found = []
    for row in rows or []:
        stored = ""
        try:
            stored = row["writer"] or ""
        except Exception:
            stored = ""
        name, skills = unpack_helper(stored)
        if name:
            found.append({"name": name, "skills": skills})
    return found


def clean_new_helper(raw, saved=None) -> dict | None:
    """A helper draft. One unknown skill or a bad name drops the whole draft."""
    if not isinstance(raw, dict):
        return None
    name = str(raw.get("name") or "").strip()
    job = " ".join(str(raw.get("job") or "").split())
    skills = raw.get("skills")
    if NAME_RE.fullmatch(name) is None or not job or len(job) > 200:
        return None
    if not isinstance(skills, list) or not skills or len(skills) > 8:
        return None
    clean = []
    for skill_id in skills:
        if not isinstance(skill_id, str) or skill_id in clean or not known(skill_id):
            return None
        clean.append(skill_id)
    for row in saved or []:
        if str(row.get("name") or "") == name:
            return None
    names = []
    for skill_id in clean:
        found = entry(skill_id)
        names.append(found["name"] if found else skill_id)
    return {
        "kind": "new_helper",
        "name": name,
        "job": job,
        "skills": clean,
        "skill_names": names,
        "shown": display_name(name),
    }


def clean_helper_task(raw, saved=None) -> dict | None:
    """At most three saved helpers. One bad name drops the whole answer."""
    if not isinstance(raw, list) or not raw or len(raw) > 3:
        return None
    known_helpers = {}
    for row in saved or []:
        name = str(row.get("name") or "")
        if name:
            known_helpers[name] = row
    tasks = []
    seen = set()
    for item in raw:
        if not isinstance(item, dict):
            return None
        name = str(item.get("name") or "").strip()
        request = " ".join(str(item.get("request") or "").split())
        if name not in known_helpers or name in seen or not request or len(request) > 400:
            return None
        seen.add(name)
        tasks.append({
            "name": name,
            "shown": display_name(name),
            "request": request,
            "skills": list(known_helpers[name].get("skills") or []),
        })
    return {"kind": "helper_task", "tasks": tasks}
