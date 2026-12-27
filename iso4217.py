"""Current ISO 4217 alphabetic codes, taken whole.

Source: the datasets/currency-codes table of ISO 4217, rows with no
withdrawal date. Fetched 2026-12-25.
https://raw.githubusercontent.com/datasets/currency-codes/master/data/codes-all.csv
"""

from pathlib import Path


def _load() -> frozenset[str]:
    codes = set()
    path = Path(__file__).with_name("iso4217.txt")
    for line in path.read_text(encoding="utf-8").splitlines():
        code = line.strip()
        if len(code) == 3 and code.isalpha() and code.isupper():
            codes.add(code)
    return frozenset(codes)


ISO4217 = _load()
