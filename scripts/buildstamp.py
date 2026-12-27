"""One build number. Stamp it, then refuse a deploy that skipped it.

build.txt is the only source. stamp writes that number into the shipped
copies. check stops the deploy when a shipped file changed since the last
deployed commit and the number did not, or when any shipped file still
carries a different number. This file does not deploy.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "build.txt"
BASELINE = ROOT / "deployed.commit"
NUMBER = re.compile(r"\d{8}-\d+")
TEXT = {".py", ".js", ".mjs", ".css", ".html", ".json", ".svg", ".md", ".txt", ".toml"}
ROOT_NAMES = {
    "requirements.txt", "LICENSE", "NOTICE.md", "SECURITY.md",
    "SECURITY-AUDIT-2026-12.md", "README.md", "HANDOFF.md",
}
DIRS = ("sample_biller", "betty_browser", "static", "seeds", "lists", "extension")


def read_number(root: Path = ROOT) -> str:
    text = (root / "build.txt").read_text(encoding="utf-8").strip()
    if not NUMBER.fullmatch(text):
        raise SystemExit("build.txt is not a build number")
    return text


def is_shipped(path: str) -> bool:
    name = path.replace("\\", "/")
    if name in ROOT_NAMES or Path(name).name in ROOT_NAMES and "/" not in name:
        return True
    if "/" not in name and name.endswith(".py"):
        return True
    return any(name.startswith(folder + "/") for folder in DIRS)


def shipped_files(root: Path = ROOT) -> list[Path]:
    found = []
    for name in ROOT_NAMES:
        path = root / name
        if path.is_file():
            found.append(path)
    for path in root.glob("*.py"):
        if path.is_file():
            found.append(path)
    for folder in DIRS:
        base = root / folder
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            if path.is_file() and path.suffix.lower() in TEXT:
                found.append(path)
    return found


def stamp_text(text: str, number: str) -> str:
    text = re.sub(r"\?v=\d{8}-\d+", lambda _m: "?v=" + number, text)
    text = re.sub(
        r'(BUILD = ")\d{8}-\d+(")',
        lambda m: m.group(1) + number + m.group(2),
        text,
    )
    text = re.sub(
        r'(const CACHE = "ab-)\d{8}-\d+(")',
        lambda m: m.group(1) + number + m.group(2),
        text,
    )
    text = re.sub(
        r"(This build \()\d{8}-\d+(\))",
        lambda m: m.group(1) + number + m.group(2),
        text,
    )
    return text


def tokens(text: str) -> list[str]:
    found = re.findall(r"\?v=(\d{8}-\d+)", text)
    found += re.findall(r'BUILD = "(\d{8}-\d+)"', text)
    found += re.findall(r'const CACHE = "ab-(\d{8}-\d+)"', text)
    found += re.findall(r"This build \((\d{8}-\d+)\)", text)
    return found


def audit(number: str, baseline_number: str, files: list[tuple[str, str]], changed: set[str]) -> list[str]:
    problems = []
    for path, text in files:
        for token in tokens(text):
            if token != number:
                problems.append(f"{path} still says {token}")
    shipped_changed = sorted(path for path in changed if is_shipped(path))
    if shipped_changed and number == baseline_number:
        problems.append(
            f"{len(shipped_changed)} shipped files changed and the build number is still {number}"
        )
    return problems


PASS_FILE = "real-life.passed"


def passed_run(text: str) -> tuple[str, str]:
    commit = ""
    when = ""
    for line in str(text or "").splitlines():
        if line.startswith("commit "):
            commit = line.split(" ", 1)[1].strip()
        elif line.startswith("time "):
            when = line.split(" ", 1)[1].strip()
    return commit, when


def real_life_problems(head: str, record: str) -> list[str]:
    """A stamp needs a passed real-life run written down for this same commit."""
    commit, when = passed_run(record)
    if not head or commit != head or not when:
        shown = head or "this commit"
        return [f"no passed real-life run for {shown}"]
    return []


def head_commit(root: Path) -> str:
    try:
        return _git(root, "rev-parse", "HEAD").strip()
    except (subprocess.CalledProcessError, FileNotFoundError, OSError):
        return ""


def real_life_block(root: Path) -> list[str]:
    head = head_commit(root)
    if not head:
        return []
    path = root / PASS_FILE
    record = path.read_text(encoding="utf-8") if path.is_file() else ""
    return real_life_problems(head, record)


def stamp(root: Path = ROOT) -> int:
    blocked = real_life_block(root)
    if blocked:
        raise SystemExit(blocked[0])
    number = read_number(root)
    written = 0
    for path in shipped_files(root):
        raw = path.read_text(encoding="utf-8")
        nxt = stamp_text(raw, number)
        if nxt != raw:
            path.write_text(nxt, encoding="utf-8")
            written += 1
    return written


def _git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value


def changed_since(root: Path, baseline: str) -> set[str]:
    names = set()
    for args in (
        ("diff", "--name-only", baseline, "HEAD"),
        ("diff", "--name-only", "HEAD"),
        ("ls-files", "--others", "--exclude-standard"),
    ):
        for line in _git(root, *args).splitlines():
            if line.strip():
                names.add(line.strip())
    return names


def baseline_number(root: Path = ROOT) -> str:
    rev = (root / "deployed.commit").read_text(encoding="utf-8").strip()
    text = _git(root, "show", f"{rev}:server.py")
    found = re.search(r'BUILD = "(\d{8}-\d+)"', text)
    if not found:
        raise SystemExit("the deployed commit has no build number")
    return found.group(1)


def check(root: Path = ROOT) -> list[str]:
    number = read_number(root)
    files = []
    for path in shipped_files(root):
        files.append((path.relative_to(root).as_posix(), path.read_text(encoding="utf-8")))
    problems = audit(number, baseline_number(root), files, changed_since(root, (root / "deployed.commit").read_text(encoding="utf-8").strip()))
    return problems + real_life_block(root)


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in {"stamp", "check"}:
        print("Use: python scripts/buildstamp.py stamp|check")
        return 2
    if argv[1] == "stamp":
        print(f"stamped {stamp()} files")
        return 0
    problems = check()
    if problems:
        for line in problems:
            print(line)
        return 1
    print("build number ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
