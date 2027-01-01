#!/usr/bin/env python3
"""Verify static Purāṇa chapter routes and source-gap pages in a built site."""
from __future__ import annotations

from pathlib import Path
import gzip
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
        if "library-paired-work-page" not in work_html:
            errors.append(f"{work_id}: work page is not in the paired English | Sanskrit layout")
        if 'class="library-bhashya-pair"' not in work_html:
            errors.append(f"{work_id}: work page lacks the paired root English | Sanskrit row")
        if f'{work_id}/sanskrit-text/' not in work_html:
            errors.append(f"{work_id}: work page lacks the Sanskrit contents link")
        commentaries = works.get(work_id, {}).get("commentaries", [])
        if not commentaries and ">Bhāṣyas<" in work_html:
            errors.append(f"{work_id}: work page shows a Bhāṣyas section without published commentaries")
        if re.search(r"wikisource|gretil|wikipedia|wisdomlib", work_html, re.IGNORECASE):
            errors.append(f"{work_id}: work page references or links to an external source site")
        contents_route = work_dir / "sanskrit-text" / "index.html"
        if not contents_route.is_file():
            errors.append(f"{work_id}: missing Sanskrit contents route")
        else:
            contents_html = contents_route.read_text(encoding="utf-8")
            if "library-purana-sanskrit-contents" not in contents_html:
                errors.append(f"{work_id}: Sanskrit route is not a Purāṇa contents page")
            if "library-template-unit" in contents_html:
                errors.append(f"{work_id}: Sanskrit contents page still embeds all chapters")
            if re.search(r"wikisource|gretil|wikipedia|wisdomlib", contents_html, re.IGNORECASE):
                errors.append(f"{work_id}: Sanskrit contents references an external source site")
        for chapter in purana["chapters"]:
            total += 1
            route = work_dir / chapter["route"] / "index.html"
            if not route.is_file():
                errors.append(f"{work_id} chapter {chapter['chapter']}: missing route {route}")
                continue
            html = route.read_text(encoding="utf-8")
            if re.search(r"wikisource|gretil|wikipedia|wisdomlib", html, re.IGNORECASE):
                errors.append(f"{work_id} chapter {chapter['chapter']}: references an external source site")
            if work_id != "brahma-purana":
                if "library-purana-chapter-page" not in html:
                    errors.append(f"{work_id} chapter {chapter['chapter']}: missing static chapter page class")
            if chapter["status"] != "available":
                if "Source gap" not in html:
                    errors.append(f"{work_id} chapter {chapter['chapter']}: gap page does not disclose the gap")
                continue
            if work_id == "brahma-purana":
                sanskrit_chapter = work_dir / "sanskrit-text" / chapter["route"] / "index.html"
                if not sanskrit_chapter.is_file():
                    errors.append(f"{work_id} chapter {chapter['chapter']}: missing Sanskrit-only chapter route")
                else:
                    sanskrit_html = sanskrit_chapter.read_text(encoding="utf-8")
                    if "library-purana-sanskrit-chapter-page" not in sanskrit_html:
                        errors.append(f"{work_id} chapter {chapter['chapter']}: Sanskrit-only marker missing")
                    if "library-brahma-iast" in sanskrit_html or "library-brahma-translation" in sanskrit_html:
                        errors.append(f"{work_id} chapter {chapter['chapter']}: Sanskrit route includes translation/IAST")
                    if 'class="library-purana-verse"' not in sanskrit_html or 'class="library-purana-line"' not in sanskrit_html:
                        errors.append(f"{work_id} chapter {chapter['chapter']}: Sanskrit route lacks formatted śloka verses")
                continue
            if "लोड्यते…" in html or "अन्विष्यते…" in html:
                errors.append(f"{work_id} chapter {chapter['chapter']}: still shows a loading placeholder")
                continue
            if not re.search(r"[\u0900-\u097f]", html):
                errors.append(f"{work_id} chapter {chapter['chapter']}: no Devanāgarī chapter text")
            if 'lang="sa-Deva"' not in html:
                errors.append(f"{work_id} chapter {chapter['chapter']}: missing sa-Deva language marker")
            if 'class="library-purana-verse"' not in html or 'class="library-purana-line"' not in html:
                errors.append(f"{work_id} chapter {chapter['chapter']}: lacks formatted śloka verses")
        # Verify imported commentary routes and local chapter data. A
        # witness is published only when it covers a complete division or at
        # least 40% of the work's available chapters.
        division_keys: dict[str, set[str]] = {}
        for chapter in purana["chapters"]:
            if chapter.get("status") == "available":
                division_keys.setdefault(str(chapter.get("division_id")), set()).add(
                    str(chapter.get("source_key"))
                )
        all_keys = set().union(*division_keys.values()) if division_keys else set()
        for commentary in works.get(work_id, {}).get("commentaries", []):
            commentary_id = commentary["id"]
            data_file = COMMENTARIES / work_id / f"{commentary_id}.json.gz"
            if not data_file.is_file():
                errors.append(f"{work_id}/{commentary_id}: missing local commentary data file")
                continue
            commentary_data = json.loads(gzip.decompress(data_file.read_bytes()).decode("utf-8"))
            covered = set(commentary_data.get("chapters") or {})
            covered_available = covered & all_keys
            coverage_fraction = len(covered_available) / max(1, len(all_keys))
            complete_division = any(keys and keys <= covered for keys in division_keys.values())
            if coverage_fraction < 0.40 and not complete_division:
                errors.append(
                    f"{work_id}/{commentary_id}: commentary covers only "
                    f"{coverage_fraction:.0%} of the work and no complete division"
                )
            for key, entry in (commentary_data.get("chapters") or {}).items():
                if not entry.get("units"):
                    errors.append(f"{work_id}/{commentary_id}: chapter {key} has no verse-level units")
            expected_chapters = len(commentary_data.get("chapters") or {})
            route = work_dir / f"sanskrit-with-{commentary_id}-bhashya" / "index.html"
            if not route.is_file():
                errors.append(f"{work_id}/{commentary_id}: missing Sanskrit commentary contents route")
                continue
            route_html = route.read_text(encoding="utf-8")
            if "library-purana-sanskrit-contents" not in route_html:
                errors.append(f"{work_id}/{commentary_id}: Sanskrit commentary route is not contents-only")
            if re.search(r"wikisource|gretil|wikipedia|wisdomlib", route_html, re.IGNORECASE):
                errors.append(f"{work_id}/{commentary_id}: commentary contents references an external source site")
            actual_chapters = route_html.count('class="library-unit-link"')
            if actual_chapters != expected_chapters:
                errors.append(
                    f"{work_id}/{commentary_id}: Sanskrit commentary contents cover "
                    f"{actual_chapters} chapters; expected {expected_chapters}"
                )
            for chapter_file in (work_dir / f"sanskrit-with-{commentary_id}-bhashya").glob("chapter-*/index.html"):
                chapter_html = chapter_file.read_text(encoding="utf-8")
                if "library-sanskrit-bhashya-edition" not in chapter_html:
                    errors.append(f"{work_id}/{commentary_id}: commentary chapter is missing bhāṣya page marker")
                if "library-purana-commentary-text" not in chapter_html:
                    errors.append(f"{work_id}/{commentary_id}: commentary chapter has no rendered bhāṣya text")
                if 'class="library-purana-root-verse"' not in chapter_html:
                    errors.append(f"{work_id}/{commentary_id}: commentary chapter has no root verse block")
                if 'class="library-purana-bhashya"' not in chapter_html:
                    errors.append(f"{work_id}/{commentary_id}: commentary chapter has no verse-level bhāṣya block")
                if re.search(r"wikisource|gretil|wikipedia|wisdomlib", chapter_html, re.IGNORECASE):
                    errors.append(f"{work_id}/{commentary_id}: commentary chapter references an external source site")
    if errors:
        print(f"Purāṇa chapter reader verification failed with {len(errors)} error(s):")
        for error in errors[:100]:
            print(f"- {error}")
        return 1
    print(f"Validated {len(index)} Purāṇa chapter readers and {total} chapter routes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
