"""Tests read the build number from build.txt. They do not keep another copy."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_QUERY = re.compile(r"\?v=\d{8}-\d+")


def build_number() -> str:
    return (ROOT / "build.txt").read_text(encoding="utf-8").strip()


def strip_build(text: str) -> str:
    return _QUERY.sub("", text)


_JS = ROOT / "static" / "js"
_LOCAL = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(\s*|\bimport\s+)["']\./([^"'?]+\.js)""")


def copy_imports(folder: Path, *entries: str) -> None:
    """Copy each named script and the local scripts it imports."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    pending = []
    for entry in entries:
        name = entry[2:] if entry.startswith("./") else entry
        name = name.split("?", 1)[0]
        if not name.endswith(".js"):
            name += ".js"
        pending.append(name)
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen or "/" in name or name.startswith("."):
            continue
        seen.add(name)
        text = strip_build((_JS / name).read_text(encoding="utf-8"))
        (folder / name).write_text(text, encoding="utf-8")
        pending.extend(_LOCAL.findall(text))
