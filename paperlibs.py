"""Fetches the paper reader's libraries at build time, each pinned by its published hash.

They are compiled files, so they are not kept in the repo. Run it once after a clone: python paperlibs.py
"""

import base64
import hashlib
import io
import os
import tarfile
import urllib.request
from pathlib import Path

HOME = Path(__file__).resolve().parent / "static" / "vendor"
SIZE_MAX = 60 * 1024 * 1024

# (address, sha512 from the registry, {file in the package: place in static/vendor}. A star takes every file that starts that way)
PACKAGES = (
    (
        "https://registry.npmjs.org/pdfjs-dist/-/pdfjs-dist-6.5.438.tgz",
        "vg8Pw1x+AFKy4AMDvhuWl5cOYV8d698UoEANoFFhc79hqXDnZQqnOXoxw3HG907WHOg1JYOvLhP756boddFxpA==",
        {
            "legacy/build/pdf.min.mjs": "pdfjs/pdf.min.mjs",
            "legacy/build/pdf.worker.min.mjs": "pdfjs/pdf.worker.min.mjs",
            "LICENSE": "pdfjs/LICENSE",
            "cmaps/*": "pdfjs/cmaps/",
            "iccs/*": "pdfjs/iccs/",
            "standard_fonts/Foxit*": "pdfjs/standard_fonts/Foxit",
            "standard_fonts/LICENSE_FOXIT": "pdfjs/standard_fonts/LICENSE_FOXIT",
            "wasm/jbig2.wasm": "pdfjs/wasm/jbig2.wasm",
            "wasm/openjpeg.wasm": "pdfjs/wasm/openjpeg.wasm",
            "wasm/qcms_bg.wasm": "pdfjs/wasm/qcms_bg.wasm",
            "wasm/LICENSE_*": "pdfjs/wasm/LICENSE_",
        },
    ),
    (
        "https://registry.npmjs.org/tesseract.js/-/tesseract.js-7.0.0.tgz",
        "exPBkd+z+wM1BuMkx/Bjv43OeLBxhL5kKWsz/9JY+DXcXdiBjiAch0V49QR3oAJqCaL5qURE0vx9Eo+G5YE7mA==",
        {
            "dist/tesseract.esm.min.js": "tesseract/tesseract.esm.min.js",
            "dist/worker.min.js": "tesseract/worker.min.js",
            "LICENSE.md": "tesseract/LICENSE",
        },
    ),
    (
        "https://registry.npmjs.org/tesseract.js-core/-/tesseract.js-core-7.0.0.tgz",
        "WnNH518NzmbSq9zgTPeoF8c+xmilS8rFIl1YKbk/ptuuc7p6cLNELNuPAzcmsYw450ca6bLa8j3t0VAtq435Vw==",
        {
            "tesseract-core-simd-lstm.wasm.js": "tesseract/tesseract-core-simd-lstm.wasm.js",
            "LICENSE": "tesseract/LICENSE-core",
        },
    ),
    (
        "https://registry.npmjs.org/@tesseract.js-data/eng/-/eng-1.0.0.tgz",
        "mbTumm6KQPUHyzTPQaF3ObXYnx0SqqfV2nabqFVQBwD6Kl7PhGSLSzOlfFTWy0P3BjghaSKA2W9GB19Jk+ZcTg==",
        {"4.0.0_best_int/eng.traineddata.gz": "tesseract/eng.traineddata.gz"},
    ),
)


def _place(name: str, wanted: dict[str, str]) -> str:
    for start, target in wanted.items():
        if name == start:
            return target
        if start.endswith("*") and name.startswith(start[:-1]):
            return target + name[len(start) - 1:]
    return ""


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=120) as answer:  # noqa: S310  # nosec B310 - fixed https addresses above
        data = answer.read(SIZE_MAX + 1)
    if len(data) > SIZE_MAX:
        raise SystemExit(f"{url} is larger than expected.")
    return data


def unpack(data: bytes, sha512: str, wanted: dict[str, str], home: Path) -> int:
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != sha512:
        raise SystemExit("A library does not match its published hash. Nothing from it was used.")
    root = home.resolve()
    done = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as pack:
        for member in pack:
            place = _place(member.name.split("/", 1)[-1], wanted) if member.isfile() else ""
            if not place:
                continue
            target = (root / place).resolve()
            if not target.is_relative_to(root):
                raise SystemExit("A library names a file outside its folder.")
            target.parent.mkdir(parents=True, exist_ok=True)
            part = target.with_name(target.name + ".part")
            part.write_bytes(pack.extractfile(member).read())
            os.replace(part, target)
            done += 1
    missing = [place for start, place in wanted.items() if not start.endswith("*") and not (root / place).is_file()]
    if missing:
        raise SystemExit(f"Missing from the library: {', '.join(missing)}")
    return done


def main() -> None:
    for url, sha512, wanted in PACKAGES:
        print(url.rsplit("/", 1)[-1], unpack(fetch(url), sha512, wanted, HOME), "files")


if __name__ == "__main__":
    main()
