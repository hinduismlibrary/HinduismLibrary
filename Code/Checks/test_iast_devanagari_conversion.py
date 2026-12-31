#!/usr/bin/env python3
"""Regression checks for Sanskrit IAST to Devanāgarī conversion."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Code/Maintenance"))

from library_work_templates import _iast_to_devanagari


CASES = {
    "mantrān": "मन्त्रान्",
    "bhagavān": "भगवान्",
    "ātman": "आत्मन्",
    "mantrān, bhagavān.": "मन्त्रान्, भगवान्.",
    "śāstraṃ ca": "शास्त्रं च",
    "rāmaḥ": "रामः",
    "agni": "अग्नि",
}


def main() -> None:
    failures = [
        f"{source!r} → {_iast_to_devanagari(source)!r}; expected {expected!r}"
        for source, expected in CASES.items()
        if _iast_to_devanagari(source) != expected
    ]
    if failures:
        raise SystemExit("IAST conversion regression:\n" + "\n".join(failures))
    print(f"Passed {len(CASES)} IAST-to-Devanāgarī conversion cases, including final virāma.")


if __name__ == "__main__":
    main()
