#!/usr/bin/env python3
"""Verify the six pinned Śvetāśvatara chapters and add their route crosswalk."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
MANIFEST = DATA / "wikisource-sanskrit-sources.json"
OUTPUT = DATA / "svetasvatara-source-additions.json"
ROUTE_ID = "svetasvatara-upanisad/sanskrit-text"
OUTLINE_IDS = {str(number): f"chapter-{number}-entry" for number in range(1, 7)}
EXPECTED = {
    "1": ("प्रथमः अध्यायः", 16),
    "2": ("द्वितीयः अध्यायः", 17),
    "3": ("तृतीयः अध्यायः", 21),
    "4": ("चतुर्थः अध्यायः", 22),
    "5": ("पञ्चमः अध्यायः", 14),
    "6": ("षष्ठः अध्यायः", 23),
}
ASCII_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def verify() -> dict:
    manifest = read_json(MANIFEST)
    route = manifest["routes"][ROUTE_ID]
    pages = route.get("pages", {})
    if set(pages) != set(EXPECTED):
        raise RuntimeError(f"Expected exactly six chapter records; found {sorted(pages)}")

    for chapter, (heading, verse_count) in EXPECTED.items():
        record = pages[chapter]
        if not record.get("revisionId") or not record.get("revisionUrl"):
            raise RuntimeError(f"Chapter {chapter} is missing pinned Wikisource revision provenance")
        if not record["revisionUrl"].endswith(f"oldid={record['revisionId']}"):
            raise RuntimeError(f"Chapter {chapter} revision URL and revisionId disagree")
        if not record.get("license", route.get("license")):
            raise RuntimeError(f"Chapter {chapter} has no license provenance")
        source_path = DATA / record["file"]
        if not source_path.is_file():
            raise RuntimeError(f"Chapter {chapter} source file is missing: {source_path}")
        content_bytes = source_path.read_bytes()
        if hashlib.sha256(content_bytes).hexdigest() != record.get("sha256"):
            raise RuntimeError(f"Chapter {chapter} local source hash does not match the manifest")

        source_text = content_bytes.decode("utf-8")
        if heading not in record.get("title", ""):
            raise RuntimeError(f"Chapter {chapter} source title does not name {heading}")
        verse_numbers = [
            int(match.group(1).translate(ASCII_DIGITS))
            for match in re.finditer(r"॥\s*([०-९0-9]+)\s*॥", source_text)
        ]
        if verse_numbers != list(range(1, verse_count + 1)):
            raise RuntimeError(
                f"Chapter {chapter} should contain verses 1–{verse_count}; "
                f"found {verse_numbers[:3]}…{verse_numbers[-3:]} ({len(verse_numbers)} total)"
            )
        print(f"Verified adhyāya {chapter}: revision {record['revisionId']}, {verse_count} verses")

    return {
        "schemaVersion": 1,
        "source": route.get("source", "Sanskrit Wikisource"),
        "license": route.get("license", manifest.get("license", "")),
        "sourcePageRevisionIds": {
            ROUTE_ID: {chapter: pages[chapter]["revisionId"] for chapter in EXPECTED}
        },
        "routes": {
            ROUTE_ID: {
                "source": route.get("source", "Sanskrit Wikisource"),
                "sourcePageByOutlineId": {
                    OUTLINE_IDS[chapter]: chapter for chapter in EXPECTED
                },
            }
        },
    }


def main() -> None:
    additions = verify()
    OUTPUT.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote verified six-chapter route crosswalk to {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
