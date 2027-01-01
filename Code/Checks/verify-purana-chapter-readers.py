#!/usr/bin/env python3
"""Verify static Purāṇa chapter routes and source-gap pages in a built site."""
from __future__ import annotations

from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
INDEX = ROOT / "Scriptures/Data/purana-chapter-index.json"
CATALOG = ROOT / "Scriptures/Data/library-work-template-catalog.json"
COMMENTARIES = ROOT / "Scriptures/Data/PuranaCommentaries"


def main() -> int:
    index = json.loads(INDEX.read_text(encoding="utf-8"))["works"]
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    works = {work["id"]: work for work in catalog["works"]}
    errors: list[str] = []
    total = 0
    for work_id, purana in index.items():
        work_dir = SITE / "pages" / "library-work" / work_id
        work_page = work_dir / "index.html"
        if not work_page.is_file():
            errors.append(f"{work_id}: missing work page")
            continue
        work_html = work_page.read_text(encoding="utf-8")
        if "Chapter-by-chapter Sanskrit reader" not in work_html:
            errors.append(f"{work_id}: work page lacks chapter reader link")
        for chapter in purana["chapters"]:
            total += 1
            route = work_dir / chapter["route"] / "index.html"
            if not route.is_file():
                errors.append(f"{work_id} chapter {chapter['chapter']}: missing route {route}")
                continue
            html = route.read_text(encoding="utf-8")
            if work_id != "brahma-purana":
                if "library-purana-chapter-page" not in html:
                    errors.append(f"{work_id} chapter {chapter['chapter']}: missing static chapter page class")
            if chapter["status"] != "available":
                if "Source gap" not in html:
                    errors.append(f"{work_id} chapter {chapter['chapter']}: gap page does not disclose the gap")
                continue
            if work_id == "brahma-purana":
                continue
            if "लोड्यते…" in html or "अन्विष्यते…" in html:
                errors.append(f"{work_id} chapter {chapter['chapter']}: still shows a loading placeholder")
                continue
            if not re.search(r"[\u0900-\u097f]", html):
                errors.append(f"{work_id} chapter {chapter['chapter']}: no Devanāgarī chapter text")
            if 'lang="sa-Deva"' not in html:
                errors.append(f"{work_id} chapter {chapter['chapter']}: missing sa-Deva language marker")
        # Verify imported commentary routes and local chapter data.
        for commentary in works.get(work_id, {}).get("commentaries", []):
            commentary_id = commentary["id"]
            data_file = COMMENTARIES / work_id / f"{commentary_id}.json.gz"
            if not data_file.is_file():
                continue
            route = work_dir / f"sanskrit-with-{commentary_id}-bhashya" / "index.html"
            if not route.is_file():
                errors.append(f"{work_id}/{commentary_id}: missing Sanskrit commentary route")
            elif "अस्याध्यायस्य व्याख्यापाठः अस्मिन् उपलब्धस्रोतविन्यासे नास्ति" not in route.read_text(encoding="utf-8") and "library-purana-commentary-text" not in route.read_text(encoding="utf-8"):
                errors.append(f"{work_id}/{commentary_id}: commentary route has no rendered commentary text")
    if errors:
        print(f"Purāṇa chapter reader verification failed with {len(errors)} error(s):")
        for error in errors[:100]:
            print(f"- {error}")
        return 1
    print(f"Validated {len(index)} Purāṇa chapter readers and {total} chapter routes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
