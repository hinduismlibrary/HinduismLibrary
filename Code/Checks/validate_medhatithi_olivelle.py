"""Validate the pinned Medhātithi Devanāgarī source bundle and coverage."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
import import_medhatithi_olivelle as importer  # noqa: E402


def marker_numbers(source_excerpt: str, chapter: int) -> set[int]:
    numbers: set[int] = set()
    for raw in importer.VERSE_MARKER_RE.findall(source_excerpt):
        if raw.startswith("V"):
            continue
        match = re.fullmatch(r"(\d+)\.(\d+)(?:[–-](\d+))?", raw)
        if not match or int(match.group(1)) != chapter:
            continue
        start = int(match.group(2))
        numbers.add(start)
        if match.group(3):
            end = int(match.group(3))
            if end < start:
                end = start // 100 * 100 + end
            numbers.update(range(start, end + 1))
    return numbers


def main() -> None:
    manifest = json.loads(importer.MANIFEST.read_text(encoding="utf-8"))
    if manifest["sourceCommit"] != importer.COMMIT:
        raise AssertionError("Manifest does not pin the expected ILX source commit.")
    if manifest["licenseUrl"] != importer.LICENSE_URL:
        raise AssertionError("Manifest CC BY 4.0 license URL changed.")
    chapter_keys = list(manifest["coverage"]["chapters"])
    if chapter_keys != [str(number) for number in range(1, 13)]:
        raise AssertionError(f"Expected 12 ordered chapters, got {chapter_keys}.")
    if len(manifest["sourceHashes"]) != 15:
        raise AssertionError("Expected 15 pinned source files, including four chapter-8 parts.")
    route_id = "manu/sanskrit-with-medhatithi-bhashya"
    route = manifest.get("routes", {}).get(route_id, {})
    route_pages = route.get("pages", {})
    if list(route_pages) != [str(number) for number in range(1, 13)]:
        raise AssertionError(f"Expected 12 ordered production route pages for {route_id}.")
    if route.get("licenseUrl") != importer.LICENSE_URL:
        raise AssertionError("Production route lost its CC BY 4.0 attribution record.")

    expected_ch8 = importer.PART_COVERAGE
    actual_ch8: dict[str, set[int]] = {}
    for chapter, names in importer.FILES.items():
        iast_parts: list[str] = []
        deva_parts: list[str] = []
        recorded_citations: list[str] = []
        notes: list[str] = []
        for name in names:
            source_path = importer.SOURCE_DIR / name.replace("/", "_")
            if not source_path.is_file():
                raise AssertionError(f"Pinned source snapshot is missing: {source_path}")
            raw = source_path.read_bytes()
            source_text, digest, _date = importer.validate_source_header(name, raw)
            if digest != manifest["sourceHashes"].get(name):
                raise AssertionError(f"Manifest/source hash mismatch: {name}")
            source_excerpt, editorial_notes, body, _body_start = importer.chapter_body(source_text, chapter)
            deva, citations = importer.iast_to_devanagari_preserving_citations(body)
            iast_parts.append(body)
            deva_parts.append(deva)
            recorded_citations.extend(citations)
            notes.extend(editorial_notes)
            if chapter == 8:
                actual_ch8[name] = marker_numbers(source_excerpt, chapter)

        chapter_record = manifest["coverage"]["chapters"][str(chapter)]
        output = importer.READER_DIR / f"chapter-{chapter:02d}.txt"
        expected_text = "\n\n".join(deva_parts).rstrip() + "\n"
        actual_text = output.read_text(encoding="utf-8")
        if actual_text != expected_text:
            raise AssertionError(f"Generated chapter {chapter} no longer matches pinned source conversion.")
        if hashlib.sha256(output.read_bytes()).hexdigest() != chapter_record["readerSha256"]:
            raise AssertionError(f"Reader file hash mismatch for chapter {chapter}.")
        route_record = route_pages[str(chapter)]
        if route_record.get("file") != output.relative_to(ROOT / "Scriptures/Data").as_posix():
            raise AssertionError(f"Chapter {chapter} is not connected to its local production source file.")
        if route_record.get("sha256") != chapter_record["readerSha256"]:
            raise AssertionError(f"Route/source hash mismatch for chapter {chapter}.")
        if chapter_record["citationLocatorCount"] != len(recorded_citations):
            raise AssertionError(f"Citation locator count mismatch for chapter {chapter}.")
        if chapter_record["editorialNotesOmittedFromReader"] != notes:
            raise AssertionError(f"Editorial-note metadata mismatch for chapter {chapter}.")

    for name, (lower, upper) in expected_ch8.items():
        expected = set(range(lower, upper + 1))
        actual = actual_ch8.get(name, set())
        if actual != expected:
            missing = sorted(expected - actual)
            extra = sorted(actual - expected)
            raise AssertionError(f"Chapter 8 {name}: marker coverage mismatch; missing={missing}, extra={extra}")
    union = set().union(*actual_ch8.values())
    if union != set(range(1, 421)):
        raise AssertionError("Chapter 8 part markers do not cover 8.1–8.420 exactly once as a union.")

    ch3 = manifest["coverage"]["chapters"]["3"]
    if not ch3["editorialNotesOmittedFromReader"] or "V3.57–V3.65" not in ch3["sourceFiles"][0]["note"]:
        raise AssertionError("Chapter 3 omission note and printed V-marker policy are not recorded.")
    ch9 = manifest["coverage"]["chapters"]["9"]
    if not ch9["editorialNotesOmittedFromReader"]:
        raise AssertionError("Chapter 9 English corruption note must be recorded outside Sanskrit text.")

    print("Medhātithi source validation passed: 12 chapters, 15 pinned source files, exact 8.1–8.420 part coverage.")


if __name__ == "__main__":
    main()
