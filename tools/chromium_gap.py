"""Fail when the bundled Chromium is more than one major behind stable Chrome.

The bundled major is Playwright 1.66.1's browsers.json browserVersion
161.0.8219.4 (release-1.66, read 2026-12-25). Stable Chrome is the Linux
channel from chromiumdash.
"""

import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "betty_browser" / "chromium_major.txt"
STABLE_URL = (
    "https://chromiumdash.appspot.com/fetch_releases"
    "?channel=Stable&platform=Linux&num=1"
)


def bundled_major() -> int:
    return int(PIN.read_text(encoding="utf-8").strip())


def stable_major(text: str) -> int:
    data = json.loads(text)
    version = data[0]["version"]
    return int(str(version).split(".", 1)[0])


def too_far(bundled: int, stable: int) -> bool:
    """True when bundled is more than one major behind stable."""
    return stable - bundled > 1


def main() -> int:
    bundled = bundled_major()
    with urllib.request.urlopen(STABLE_URL, timeout=30) as resp:
        stable = stable_major(resp.read().decode("utf-8"))
    if too_far(bundled, stable):
        print(f"Chromium {bundled} is more than one major behind stable {stable}", file=sys.stderr)
        return 1
    print(f"Chromium {bundled} is within one major of stable {stable}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
