"""The personal-info check reads a spreadsheet, a picture, and a PDF.

The marker in this file is made up. It is not a real name or a real address.
"""

import os
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "tools" / "pii-guard.sh"
MARKER = "quill-marker-8821"


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, check=False, capture_output=True, text=True)  # noqa: S603, S607  argument list is written here; the shell is not used; the program name is a fixed tool, not a request value


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    assert _git(repo, "init").returncode == 0
    assert _git(repo, "config", "user.name", "Pell Writer").returncode == 0
    assert _git(repo, "config", "user.email", "pell.writer@example.test").returncode == 0
    (repo / "ok.txt").write_text("hello\n", encoding="utf-8")
    assert _git(repo, "add", "ok.txt").returncode == 0
    assert _git(repo, "commit", "-m", "start").returncode == 0
    return repo


def _patterns(tmp_path: Path) -> Path:
    path = tmp_path / "patterns"
    path.write_text(MARKER + "\n", encoding="utf-8")
    os.chmod(path, 0o600)
    return path


def _guard(repo: Path, patterns: Path) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["PII_GUARD_PATTERNS"] = str(patterns)
    return subprocess.run(  # noqa: S603  argument list is written here; the shell is not used
        ["bash", str(GUARD), "--staged"],  # noqa: S607  the program name is a fixed tool, not a request value
        cwd=repo, env=env, check=False, capture_output=True, text=True,
    )


def _png(text: bytes) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
    note = chunk(b"tEXt", b"Comment\x00" + text)
    raw = zlib.compress(b"\x00\xff\x00\x00")
    return sig + ihdr + note + chunk(b"IDAT", raw) + chunk(b"IEND", b"")


def _pdf(text: str) -> bytes:
    body = f"BT ({text}) Tj ET".encode("ascii")
    return (
        b"%PDF-1.1\n"
        b"1 0 obj\n<< /Length " + str(len(body)).encode("ascii") + b" >>\nstream\n" + body + b"\nendstream\nendobj\n"
        b"trailer\n<< >>\n%%EOF\n"
    )


def _sheet(text: str) -> bytes:
    import io

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        archive.writestr("xl/sharedStrings.xml", f"<sst><si><t>{text}</t></si></sst>")
    return buf.getvalue()


def _stage(repo: Path, name: str, data: bytes) -> None:
    assert _git(repo, "reset", "-q").returncode == 0
    path = repo / name
    path.write_bytes(data)
    assert _git(repo, "add", "--", name).returncode == 0


def test_office_picture_and_pdf_text_is_checked_and_a_bad_file_is_refused(tmp_path):
    repo = _repo(tmp_path)
    patterns = _patterns(tmp_path)
    cases = {
        "stock.xlsx": _sheet(MARKER),
        "badge.png": _png(MARKER.encode("ascii")),
        "note.pdf": _pdf(MARKER),
    }
    for name, data in cases.items():
        _stage(repo, name, data)
        blocked = _guard(repo, patterns)
        assert blocked.returncode == 1, name + blocked.stdout + blocked.stderr
        assert "personal info" in blocked.stdout
        assert name in blocked.stdout

    _stage(repo, "badge.png", _png(b"plain pixel"))
    named = repo / f"{MARKER}.png"
    named.write_bytes(_png(b"plain pixel"))
    assert _git(repo, "reset", "-q").returncode == 0
    assert _git(repo, "add", "--", named.name).returncode == 0
    by_name = _guard(repo, patterns)
    assert by_name.returncode == 1
    assert "personal info" in by_name.stdout
    assert named.name in by_name.stdout

    _stage(repo, "broken.xlsx", b"this is not a spreadsheet")
    refused = _guard(repo, patterns)
    assert refused.returncode == 1
    assert "This check cannot read that file." in refused.stdout

    _stage(repo, "clean.xlsx", _sheet("flour"))
    clean = _guard(repo, patterns)
    assert "personal info" not in clean.stdout
    assert "cannot read" not in clean.stdout
    # The throwaway repo has no chain scanner. The real repo does.
    assert "secret_scan.py" in clean.stderr
