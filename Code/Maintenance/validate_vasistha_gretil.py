"""Validate the Vāsiṣṭha chapters 22–30 GRETIL addition and all 30 routes."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
ADDITIONS = DATA / "vasistha-gretil-source-additions.json"
BASE_ADDITIONS = DATA / "smriti-source-additions.json"
SOURCE_SHA256 = "6b1d87ac44e385831fb0a36a92142173168c141570667b2f658c1eb268c7ee34"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
LICENSE = "CC BY-NC-SA 4.0"
ROUTE_ID = "vasistha/sanskrit-text"


def fail(message: str) -> None:
    raise SystemExit(f"Vāsiṣṭha GRETIL validation failed: {message}")


def main() -> None:
    additions = json.loads(ADDITIONS.read_text(encoding="utf-8"))
    snapshot = additions.get("sourceSnapshot", {})
    if snapshot.get("sha256") != SOURCE_SHA256:
        fail("pinned source TEI SHA-256 changed")
    snapshot_path = DATA / str(snapshot.get("file", ""))
    if not snapshot_path.is_file() or hashlib.sha256(snapshot_path.read_bytes()).hexdigest() != SOURCE_SHA256:
        fail("local GRETIL TEI snapshot is missing or does not match its pinned hash")
    if additions.get("licenseUrl") != LICENSE_URL or additions.get("license") != LICENSE:
        fail("CC BY-NC-SA 4.0 license metadata is missing")
    route = additions.get("routes", {}).get(ROUTE_ID, {})
    if route.get("sourceSha256") != SOURCE_SHA256 or route.get("licenseUrl") != LICENSE_URL:
        fail("route is missing the pinned source/license")
    if "Bombay Sanskrit and Prakrit Series 23" not in route.get("attribution", ""):
        fail("edition attribution is missing")
    source_credits = route.get("sourceCredits", [])
    if len(source_credits) != 2:
        fail("the mixed Sanskrit Wikisource/GRETIL route must retain two separate source credits")
    if (
        source_credits[0].get("source") != "Sanskrit Wikisource (chapters 1–21)"
        or "CC BY-SA 4.0" not in source_credits[0].get("license", "")
        or source_credits[0].get("licenseUrl") != "https://creativecommons.org/licenses/by-sa/4.0/deed.en"
    ):
        fail("Wikisource chapters 1–21 have incomplete or incorrect license attribution")
    if (
        source_credits[1].get("source") != "GRETIL (chapters 22–30)"
        or source_credits[1].get("license") != LICENSE
        or source_credits[1].get("licenseUrl") != LICENSE_URL
    ):
        fail("GRETIL chapters 22–30 have incomplete or incorrect license attribution")
    pages = route.get("pages", {})
    if set(pages) != {str(number) for number in range(22, 31)}:
        fail(f"expected only chapters 22–30 in the added pages; found {sorted(pages)}")

    base_route = json.loads(BASE_ADDITIONS.read_text(encoding="utf-8")).get("routes", {}).get(ROUTE_ID, {})
    base_pages = base_route.get("pages", {})
    if set(base_pages) != {str(number) for number in range(1, 22)}:
        fail("the 21 existing Wikisource chapters were changed or are incomplete")
    for number, record in pages.items():
        if record.get("sourceSha256") != SOURCE_SHA256 or record.get("license") != LICENSE or record.get("licenseUrl") != LICENSE_URL:
            fail(f"chapter {number} is missing source hash/license metadata")
        if "Bombay Sanskrit and Prakrit Series 23" not in record.get("attribution", ""):
            fail(f"chapter {number} is missing the edition attribution")
        path = DATA / str(record.get("file", ""))
        if not path.is_file():
            fail(f"chapter {number} file is missing")
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != record.get("sha256"):
            fail(f"chapter {number} file SHA-256 does not match its manifest")
        text = content.decode("utf-8")
        if not text.strip() or re.search(r"[A-Za-z^]", text) or not re.search(r"[\u0900-\u097f]", text):
            fail(f"chapter {number} is empty, not Devanāgarī, or retains source markup")

    # Check the current production resolver, not a hand-built approximation:
    # all English Chapter 1–30 units resolve to exactly the intended source.
    expected = {str(n): base_pages[str(n)] for n in range(1, 22)} | pages
    sys.path.insert(0, str(ROOT / "Code/Maintenance"))
    from library_work_templates import _cached_wikisource_records

    for number in range(1, 31):
        records = _cached_wikisource_records(
            "vasistha", "sanskrit-text", f"Chapter {number}", f"vasistha-chapters-chapter-{number}"
        )
        if len(records) != 1 or records[0].get("file") != expected[str(number)].get("file"):
            fail(f"English chapter {number} does not resolve to its exact Sanskrit file")

    print("PASS: pinned GRETIL hash/license/edition, chapters 22–30, preserved Wikisource chapters 1–21, and exact 30-unit resolver mapping.")


if __name__ == "__main__":
    main()
