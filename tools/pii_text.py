#!/usr/bin/env python3
"""One reader for the personal-info check.

Prints the file name and the text it can see. Office files, zip files,
and gz files are archives of text. Pictures and PDFs contribute their
text parts. A file this reader cannot open exits 1 with one plain line.
"""

from __future__ import annotations

import gzip
import io
import re
import sys
import zipfile
import zlib
from pathlib import Path

REFUSE = "This check cannot read that file."
_ZIP = {".xlsx", ".docx", ".pptx", ".zip"}
_IMAGE = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


class Unreadable(Exception):
    """The bytes are not the kind of file the name claims."""


def _strings(data: bytes) -> str:
    return "\n".join(raw.decode("ascii") for raw in re.findall(rb"[\x20-\x7e]{4,}", data))


def _zip_text(data: bytes) -> str:
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile as exc:
        raise Unreadable(REFUSE) from exc
    chunks = []
    for info in archive.infolist():
        chunks.append(info.filename)
        try:
            payload = archive.read(info)
        except (RuntimeError, zipfile.BadZipFile, OSError) as exc:
            raise Unreadable(REFUSE) from exc
        chunks.append(payload.decode("utf-8", errors="replace"))
        chunks.append(_strings(payload))
    return "\n".join(chunks)


def _gz_text(data: bytes) -> str:
    try:
        raw = gzip.decompress(data)
    except (OSError, EOFError, gzip.BadGzipFile) as exc:
        raise Unreadable(REFUSE) from exc
    if raw.startswith(b"PK"):
        return _zip_text(raw)
    return raw.decode("utf-8", errors="replace") + "\n" + _strings(raw)


def _pdf_literal(raw: bytes) -> str:
    text = raw.replace(b"\\n", b"\n").replace(b"\\r", b"\r")
    text = text.replace(b"\\(", b"(").replace(b"\\)", b")").replace(b"\\\\", b"\\")
    return text.decode("latin-1", errors="replace")


def _pdf_text(data: bytes) -> str:
    if not data.startswith(b"%PDF"):
        raise Unreadable(REFUSE)
    blobs = [data]
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", data, re.S):
        stream = match.group(1).strip(b"\r\n")
        window = data[max(0, match.start() - 120):match.start()]
        if b"FlateDecode" in window:
            try:
                blobs.append(zlib.decompress(stream))
            except zlib.error as exc:
                raise Unreadable(REFUSE) from exc
        else:
            blobs.append(stream)
    parts = []
    for blob in blobs:
        parts.append(_strings(blob))
        for lit in re.findall(rb"\((?:\\.|[^\\)])*\)", blob):
            parts.append(_pdf_literal(lit[1:-1]))
    return "\n".join(parts)


def _png_text(data: bytes) -> str:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise Unreadable(REFUSE)
    pos = 8
    parts = [_strings(data)]
    while pos + 8 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        kind = data[pos + 4:pos + 8]
        start = pos + 8
        end = start + length
        if end + 4 > len(data):
            raise Unreadable(REFUSE)
        chunk = data[start:end]
        if kind in {b"tEXt", b"iTXt"}:
            parts.append(chunk.decode("latin-1", errors="replace"))
        elif kind == b"zTXt" and b"\x00" in chunk:
            _head, rest = chunk.split(b"\x00", 1)
            if rest[:1] == b"\x00":
                try:
                    parts.append(zlib.decompress(rest[1:]).decode("utf-8", errors="replace"))
                except zlib.error as exc:
                    raise Unreadable(REFUSE) from exc
        pos = end + 4
        if kind == b"IEND":
            break
    return "\n".join(parts)


def _image_text(data: bytes, suffix: str) -> str:
    if suffix == ".png":
        return _png_text(data)
    if suffix in {".jpg", ".jpeg"} and data.startswith(b"\xff\xd8"):
        return _strings(data)
    if suffix == ".gif" and data.startswith((b"GIF87a", b"GIF89a")):
        return _strings(data)
    if suffix == ".webp" and data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return _strings(data)
    raise Unreadable(REFUSE)


def text_of(name: str, data: bytes) -> str:
    suffix = Path(name).suffix.lower()
    if suffix in _ZIP:
        body = _zip_text(data)
    elif suffix == ".gz":
        body = _gz_text(data)
    elif suffix == ".pdf":
        body = _pdf_text(data)
    elif suffix in _IMAGE:
        body = _image_text(data, suffix)
    else:
        body = data.decode("utf-8", errors="replace") + "\n" + _strings(data)
    return name + "\n" + body


_KEY_TOKEN = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9_-]{32,80}(?![A-Za-z0-9_-])")
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def _key_shaped(token: str) -> bool:
    """A value that is a key, not a sentence of words and not a public id."""
    if _UUID.fullmatch(token):
        return False
    if "-" not in token and "_" not in token:
        return False
    if not any(ch.isdecimal() for ch in token) or not any(ch.isalpha() for ch in token):
        return False
    parts = [part for part in re.split(r"[-_]+", token) if part]
    if len(parts) < 2:
        return False
    mixed = [part for part in parts if any(ch.isalpha() for ch in part) and any(ch.isdecimal() for ch in part)]
    if any(len(part) >= 16 for part in mixed):
        return True
    return len(mixed) >= 2 and len(mixed) * 2 >= len(parts)


def key_line_numbers(text: str) -> list[int]:
    """Line numbers of a key-shaped value. The words around it do not matter."""
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        for match in _KEY_TOKEN.finditer(line):
            if _key_shaped(match.group(0)):
                found.append(number)
                break
    return found


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[1] == "--keys":
        for number in key_line_numbers(sys.stdin.read()):
            print(number)
        return 0
    if len(argv) != 3 or argv[1] != "--name":
        print(REFUSE, file=sys.stderr)
        return 1
    try:
        sys.stdout.write(text_of(argv[2], sys.stdin.buffer.read()))
    except Unreadable:
        print(REFUSE, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
