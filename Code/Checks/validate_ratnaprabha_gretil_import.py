#!/usr/bin/env python3
"""Validate the generated Ratnaprabhā GRETIL Pāda source route."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "Scriptures/Data/ratnaprabha-gretil-source-additions.json"
ROUTE_ID = "brahma-sutras/sanskrit-with-govindananda-bhashya"
ASCII_TRANSLATION = str.maketrans("०१२३४५६७८९", "0123456789")
ROOT_MARKER = re.compile(r"ब्रसू-([०-९0-9]+)\.([०-९0-9]+)\.([०-९0-9]+)")
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
import library_work_templates as templates  # noqa: E402


def fail(message: str) -> None:
    raise SystemExit(f"FAIL: {message}")


def main() -> None:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    route = data.get("routes", {}).get(ROUTE_ID)
    if not route:
        fail(f"missing route {ROUTE_ID}")
    if route.get("license") != "CC BY-NC-SA 4.0":
        fail("missing explicit license declaration")
    if route.get("sourceSha256") != "0b7c313cd5c89c040c237f3f1060fdedc645c373173d28ace7b2776c5f2dd5ba":
        fail("source TEI digest differs from pinned GRETIL witness")
    if route.get("routeStatus") != "pinned-source-witness-not-proofread":
        fail("source quality status must remain not proof-read")

    pages = route.get("pages", {})
    expected_keys = {f"{chapter}.{pada}" for chapter in range(1, 5) for pada in range(1, 5)}
    if set(pages) != expected_keys:
        fail(f"expected exactly sixteen chapter/Pāda source records, got {sorted(pages)}")
    all_locators: list[tuple[int, int, int]] = []
    total_divisions = 0
    for key in sorted(expected_keys, key=lambda value: tuple(map(int, value.split(".")))):
        record = pages[key]
        relative_file = str(record.get("file", ""))
        path = ROOT / "Scriptures/Data" / relative_file
        if not path.is_file():
            fail(f"missing source text for Pāda {key}: {relative_file}")
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != record.get("sha256"):
            fail(f"generated-file digest mismatch for Pāda {key}")
        text = content.decode("utf-8")
        if re.search(r"[A-Za-z]", text):
            fail(f"Latin-script text remains in Devanāgarī Pāda {key}")
        if re.search(r"(?:START|END)\s+BsRp_|BBs_", text):
            fail(f"source locator markup leaked into Pāda {key}")
        chapter, pada = map(int, key.split("."))
        local = [
            tuple(int(part.translate(ASCII_TRANSLATION)) for part in match.groups())
            for match in ROOT_MARKER.finditer(text)
        ]
        if not local:
            fail(f"no root sūtra markers in Pāda {key}")
        if len(local) != len(set(local)):
            fail(f"duplicate root sūtra marker in Pāda {key}")
        if any(locator[:2] != (chapter, pada) for locator in local):
            fail(f"a root sūtra marker crossed into a different Pāda in {key}")
        if len(local) != record.get("rootSutraLocatorOccurrences"):
            fail(f"manifest locator count does not match file for Pāda {key}")
        expected_record_locators = set(record.get("sourceSutraLocators", []))
        actual_record_locators = {".".join(str(part) for part in locator) for locator in local}
        if actual_record_locators != expected_record_locators:
            fail(f"manifest source locator list does not match file for Pāda {key}")
        total_divisions += int(record.get("sourceDivisionCount", 0))
        all_locators.extend(local)

    if len(all_locators) != 555 or len(set(all_locators)) != 555:
        fail(f"expected 555 distinct root locators, got {len(all_locators)} / {len(set(all_locators))}")
    if total_divisions != 539:
        fail(f"expected 539 source divisions, got {total_divisions}")
    coverage = data.get("coverage", {})
    if coverage.get("distinctRootSutraLocators") != 555:
        fail("manifest summary does not declare 555 unique source locators")
    if len(coverage.get("multipleRootSutraSourceDivisions", [])) != 13:
        fail("manifest must disclose the thirteen source divisions with multiple root sūtras")
    for chapter in range(1, 5):
        for pada in range(1, 5):
            expected_file = pages[f"{chapter}.{pada}"]["file"]
            resolved = templates._wikisource_record(
                {"id": "brahma-sutras"},
                {"id": "sanskrit-with-govindananda-bhashya"},
                f"Chapter {chapter} — Section {pada}",
                f"pada-{pada}",
            )
            if not resolved or resolved.get("file") != expected_file:
                fail(f"resolver did not select isolated Pāda {chapter}.{pada}")
    catalog = json.loads((ROOT / "Scriptures/Data/library-work-template-catalog.json").read_text(encoding="utf-8"))
    work = next(item for item in catalog["works"] if item["id"] == "brahma-sutras")
    commentary = next(item for item in work["commentaries"] if item["id"] == "govindananda")
    edition = {
        "id": "sanskrit-with-govindananda-bhashya",
        "kind": "sanskrit-bhashya",
        "commentary": commentary,
    }
    for chapter in range(1, 5):
        reader = templates._text_page(work, edition, (chapter, work["outline"]["divisions"][chapter - 1]))
        rendered_files = re.findall(r'data-source-file="([^"]+)"', reader)
        expected_files = [pages[f"{chapter}.{pada}"]["file"] for pada in range(1, 5)]
        if rendered_files != expected_files:
            fail(f"chapter {chapter} reader does not render exactly its four isolated Pādas")
    print("PASS: 16 isolated Pādas, 539 source divisions, 555 unique root locators, pinned source/license, and Devanāgarī output.")
    print("PASS: all four rendered chapter readers select their four matching local Pāda files.")
    print("SOURCE NOTE: GRETIL labels the transcription not proof-read; the validator does not certify textual correctness.")


if __name__ == "__main__":
    main()
