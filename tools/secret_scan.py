#!/usr/bin/env python3
"""Scan with gitleaks. Public chain ids stay in the allowlist. Owner details do not.

tools/chain-allowlist.txt is one exact public value per line. The same line
carries a comment and a public http source. A line with no comment fails.
Owner patterns are read from the PII guard file at run time, written into a
temp config outside the repo, and that file is removed when the scan ends.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ALLOW_NAME = "tools/chain-allowlist.txt"
BASE_NAME = ".gitleaks.toml"
APP_ROOT = Path(__file__).resolve().parents[1]
VALUE_RE = re.compile(r"0x(?:[0-9a-fA-F]{64}|[0-9a-fA-F]{40})\Z")
BINARY = re.compile(r"\.(?:png|jpe?g|gif|webp|ico|woff2?|pdf|db|sqlite|zip|gz)\Z", re.I)


def repo_root(source: str) -> str:
    if source and not os.path.isdir(os.path.join(source, ".git")) and source.endswith(".git"):
        return source
    return subprocess.check_output(  # noqa: S603  argument list is written here; the shell is not used
        ["git", "-C", source or ".", "rev-parse", "--show-toplevel"],  # noqa: S607  the program name is a fixed tool, not a request value
        text=True,
    ).strip()


def parse_allowlist(text: str) -> tuple[list[str], str]:
    values: list[str] = []
    for number, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "#" not in stripped:
            return [], f"allowlist line {number} has no comment"
        raw_value, comment = stripped.split("#", 1)
        value = raw_value.strip()
        note = comment.strip()
        if any(mark in value for mark in "*?[]()|+\\") or not VALUE_RE.fullmatch(value):
            return [], f"allowlist line {number} is not an exact public chain id"
        if "http" not in note.lower():
            return [], f"allowlist line {number} has no public source"
        values.append(value)
    if not values:
        return [], "allowlist has no public chain id"
    return values, ""


def load_allowlist(root: str) -> tuple[list[str], str]:
    path = os.path.join(root, ALLOW_NAME)
    if os.path.isfile(path):
        return parse_allowlist(Path(path).read_text(encoding="utf-8", errors="replace"))
    raw = ""
    try:
        raw = subprocess.check_output(  # noqa: S603  argument list is written here; the shell is not used
            ["git", "-C", root, "show", f"HEAD:{ALLOW_NAME}"],  # noqa: S607  the program name is a fixed tool, not a request value
            text=True,
            stderr=subprocess.DEVNULL,
        )
    except subprocess.CalledProcessError:
        raw = ""
    if raw:
        return parse_allowlist(raw)
    app = APP_ROOT / ALLOW_NAME
    if app.is_file() and Path(root).resolve() != APP_ROOT.resolve():
        return parse_allowlist(app.read_text(encoding="utf-8", errors="replace"))
    return [], "allowlist has no public chain id"


def base_config(root: str) -> Path | None:
    candidate = Path(root) / BASE_NAME
    if candidate.is_file():
        return candidate
    app = APP_ROOT / BASE_NAME
    if app.is_file():
        return app
    return None


def pattern_lines() -> tuple[list[str], str]:
    path = os.environ.get("PII_GUARD_PATTERNS", str(Path.home() / ".config/pii-guard/patterns"))
    if not os.path.isfile(path):
        return [], "the patterns file is missing"
    lines = []
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "'''" in stripped:
            return [], "a local pattern cannot be loaded"
        lines.append(stripped)
    if not lines:
        return [], "the patterns file is missing"
    return lines, ""


def write_config(base: Path, allowed: list[str], patterns: list[str], dest: Path) -> None:
    words = ",\n".join(f'  "{item}"' for item in allowed)
    rules = []
    for index, pattern in enumerate(patterns):
        rules.append(
            "\n".join(
                [
                    "[[rules]]",
                    f'id = "owner-detail-{index}"',
                    'description = "Owner detail from the local pattern file"',
                    f"regex = '''(?i:{pattern})'''",
                    "keywords = []",
                ]
            )
        )
    text = (
        "title = \"betty run\"\n"
        "[extend]\n"
        f'path = "{base}"\n\n'
        "[allowlist]\n"
        "stopwords = [\n"
        f"{words}\n"
        "]\n\n"
        + "\n\n".join(rules)
        + "\n"
    )
    dest.write_text(text, encoding="utf-8")


def gitleaks(source: str, config: Path, history: bool, worktree: bool) -> tuple[int, str]:
    binary = os.environ.get("GITLEAKS_BIN", "/tmp/ab-gitleaks/gitleaks")  # noqa: S108  the binary is the named scratch copy of the official release
    if not os.path.isfile(binary) or not os.access(binary, os.X_OK):
        return 2, "gitleaks is not installed"
    cmd = [
        binary, "detect",
        "--source", source,
        "--config", str(config),
        "--no-banner",
        "--redact",
        "--log-level", "error",
        "--max-decode-depth", "0",
        "--report-format", "json",
        "--report-path", str(config.with_suffix(".json")),
        "--exit-code", "1",
    ]
    if worktree or not history:
        cmd.append("--no-git")
    elif history:
        cmd.extend(["--log-opts", "--all"])
    done = subprocess.run(cmd, check=False, capture_output=True, text=True)  # noqa: S603  argument list is written here; the shell is not used
    return done.returncode, done.stderr


def materialize(root: str, names: list[str], staged: bool, dest: Path) -> None:
    for name in names:
        if not name or BINARY.search(name):
            continue
        spec = f":{name}" if staged else f"HEAD:{name}"
        try:
            data = subprocess.check_output(  # noqa: S603  argument list is written here; the shell is not used
                ["git", "-C", root, "show", spec],  # noqa: S607  the program name is a fixed tool, not a request value
                stderr=subprocess.DEVNULL,
            )
        except subprocess.CalledProcessError:
            continue
        if b"\0" in data[:8000]:
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def names_for(root: str, staged: bool) -> list[str]:
    if staged:
        cmd = ["git", "-C", root, "diff", "--cached", "--name-only", "--diff-filter=ACMR"]
    else:
        cmd = ["git", "-C", root, "ls-files"]
    return subprocess.check_output(cmd, text=True).splitlines()  # noqa: S603  argument list is written here; the shell is not used


def worktree_names(root: str) -> list[str]:
    cmd = ["git", "-C", root, "ls-files", "-c", "-o", "--exclude-standard"]
    return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).splitlines()  # noqa: S603  argument list is written here; the shell is not used


def copy_worktree(root: str, names: list[str], dest: Path) -> None:
    base = Path(root)
    for name in names:
        if not name or BINARY.search(name):
            continue
        src = base / name
        if not src.is_file():
            continue
        data = src.read_bytes()
        if b"\0" in data[:8000]:
            continue
        target = dest / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)


def report(findings: Path) -> None:
    if not findings.is_file():
        return
    try:
        import json
        rows = json.loads(findings.read_text(encoding="utf-8") or "[]")
    except (OSError, ValueError):
        print("[PII-GUARD BLOCKED] secret scan could not read its report", file=sys.stderr)
        return
    for row in rows:
        rule = str(row.get("RuleID") or "rule")
        path = str(row.get("File") or "file")
        marker = f"{os.sep}tree{os.sep}"
        if marker in path:
            path = path.split(marker, 1)[1]
        print(f"[PII-GUARD BLOCKED] {rule} in {path}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--head", action="store_true")
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--worktree", action="store_true")
    parser.add_argument("--message")
    parser.add_argument("--stdin", action="store_true")
    parser.add_argument("--source", default="")
    parser.add_argument("--label", default="text")
    args = parser.parse_args()
    source = args.source or os.getcwd()
    try:
        root = repo_root(source)
    except subprocess.CalledProcessError:
        root = source
    allowed, err = load_allowlist(root)
    if err:
        print(f"[PII-GUARD BLOCKED] {err}", file=sys.stderr)
        return 1
    patterns, err = pattern_lines()
    if err:
        print(f"[PII-GUARD BLOCKED] {err}", file=sys.stderr)
        return 1
    base = base_config(root)
    if base is None:
        print("[PII-GUARD BLOCKED] the gitleaks config is missing", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory(prefix="ab-secret-", dir="/tmp") as folder:  # noqa: S108  the temp config must stay outside the repo
        folder_path = Path(folder)
        config = folder_path / "run.toml"
        write_config(base.resolve(), allowed, patterns, config)
        if args.stdin or args.message:
            text = sys.stdin.read() if args.stdin else Path(args.message).read_text(encoding="utf-8", errors="replace")
            target = folder_path / "message.txt"
            target.write_text(text, encoding="utf-8")
            code, _err = gitleaks(str(folder_path), config, history=False, worktree=True)
        elif args.history:
            code, _err = gitleaks(source, config, history=True, worktree=False)
        elif args.worktree:
            try:
                listed = worktree_names(root)
            except subprocess.CalledProcessError:
                print("[PII-GUARD BLOCKED] gitleaks could not finish the scan", file=sys.stderr)
                return 1
            if not listed:
                return 0
            tree = folder_path / "tree"
            tree.mkdir()
            copy_worktree(root, listed, tree)
            code, _err = gitleaks(str(tree), config, history=False, worktree=True)
        elif args.staged or args.head:
            listed = names_for(root, staged=args.staged and not args.head)
            if not listed:
                return 0
            tree = folder_path / "tree"
            tree.mkdir()
            materialize(root, listed, staged=args.staged and not args.head, dest=tree)
            code, _err = gitleaks(str(tree), config, history=False, worktree=True)
        else:
            print("[PII-GUARD BLOCKED] secret scan needs a mode", file=sys.stderr)
            return 1
        if code == 1:
            report(config.with_suffix(".json"))
            return 1
        if code != 0:
            print("[PII-GUARD BLOCKED] gitleaks could not finish the scan", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
