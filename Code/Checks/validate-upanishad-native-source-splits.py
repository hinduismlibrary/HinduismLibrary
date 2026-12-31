#!/usr/bin/env python3
"""Validate source-bounded Upaniṣad readers against their pinned witnesses."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
import library_work_templates as library_templates  # noqa: E402


ADDITIONS = DATA / "upanishad-native-source-additions.json"
CATALOG = json.loads((DATA / "library-work-template-catalog.json").read_text(encoding="utf-8"))
WORKS = {work["id"]: work for work in CATALOG["works"]}
EXPECTED_ROUTES = {
    "kena-upanisad/sanskrit-text": 4,
    "kena-upanisad/sanskrit-with-shankara-bhashya": 4,
    "kausitaki-upanisad/sanskrit-text": 4,
    "maitrayaniya-upanisad/sanskrit-text": 7,
}


def fail(message: str) -> None:
    raise SystemExit(message)


def file_text(relative: str) -> str:
    path = DATA / relative
    if not path.is_file():
        fail(f"missing local source file: {relative}")
    return path.read_text(encoding="utf-8")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_records(additions: dict) -> None:
    if set(additions.get("routes", {})) != set(EXPECTED_ROUTES):
        fail("source addition routes differ from the four audited Sanskrit routes")
    merged = library_templates._wikisource_manifest()
    for route_id, expected_count in EXPECTED_ROUTES.items():
        route = additions["routes"][route_id]
        pages = route.get("pages", {})
        expected_keys = {str(number) for number in range(1, expected_count + 1)}
        if set(pages) != expected_keys:
            fail(f"{route_id}: expected page keys {sorted(expected_keys)}, got {sorted(pages)}")
        source_route = merged["routes"].get(route_id)
        if not source_route:
            fail(f"{route_id}: merged source route is missing")
        for key, record in pages.items():
            path = DATA / record["file"]
            if sha256(path) != record.get("sha256"):
                fail(f"{route_id}/{key}: split file hash mismatch")
            if record.get("revisionId") != source_route.get("default", {}).get("revisionId"):
                fail(f"{route_id}/{key}: split record does not retain the pinned revision")
            if record.get("sourcePageSha256") != source_route.get("default", {}).get("sha256"):
                fail(f"{route_id}/{key}: split record source hash does not match the pinned page")


def validate_kena(additions: dict) -> None:
    # Keep the existing English-derived outline intact. Its 8+5+12+9 = 34
    # labels disagree with the pinned Sanskrit witness, whose first Khaṇḍa
    # contains nine numbered mantras. The Sanskrit reader follows source
    # Khaṇḍas and does not synthesize or discard an individual mantra.
    kena_work = WORKS["kena-upanisad"]
    english_count = sum(
        len(division.get("units", []))
        for division in kena_work.get("outline", {}).get("divisions", [])
    )
    if english_count != 34:
        fail(f"Kena English-derived catalog changed: expected 34 labels, got {english_count}")

    root_route = additions["routes"]["kena-upanisad/sanskrit-text"]
    root_counts = []
    for number in range(1, 5):
        text = file_text(root_route["pages"][str(number)]["file"])
        root_counts.append(len(re.findall(r"॥\s*[०-९0-9]+\s*॥", text)))
    if root_counts != [9, 5, 12, 9]:
        fail(f"Kena mūla: expected source counts [9, 5, 12, 9], got {root_counts}")

    commentary_route = additions["routes"]["kena-upanisad/sanskrit-with-shankara-bhashya"]
    heading_lines = ("प्रथम खण्ड", "द्वितीय खण्ड", "तृतीय खण्ड", "चतुर्थ खणड")
    for number, heading in enumerate(heading_lines, 1):
        lines = file_text(commentary_route["pages"][str(number)]["file"]).splitlines()
        if sum(line.strip() == heading for line in lines) != 1:
            fail(f"Kena Śaṅkara: chapter {number} does not preserve one source heading")


def validate_kausitaki(additions: dict) -> None:
    route = additions["routes"]["kausitaki-upanisad/sanskrit-text"]
    markers = ("॥ प्रथमोऽध्यायः ॥", "॥ द्वितीयोऽध्यायः ॥ १॥", "॥ तृतीयोऽध्यायः ॥", "॥ चतुर्थोऽध्यायः ॥")
    texts = [file_text(route["pages"][str(number)]["file"]) for number in range(1, 5)]
    for number, (text, marker) in enumerate(zip(texts, markers), 1):
        if marker not in text:
            fail(f"Kauṣītaki: chapter {number} is missing its printed heading")
        if "तन्त्रोक्ता कला" in text or "पूषा यशा" in text:
            fail(f"Kauṣītaki: chapter {number} contains unrelated pre-title material")
    if not texts[0].startswith("॥ प्रथमोऽध्यायः ॥"):
        fail("Kauṣītaki: the first split does not begin at its printed chapter boundary")
    if "॥ इति कौषीतकिब्राह्मणोपनिषत्समाप्ता ॥" not in texts[-1]:
        fail("Kauṣītaki: the last chapter lost the source colophon")


def validate_maitrayaniya(additions: dict) -> None:
    route = additions["routes"]["maitrayaniya-upanisad/sanskrit-text"]
    markers = (
        "इति प्रथमः प्रपाठकः ॥", "इति द्वितीयः प्रपाठकः ॥", "तृतीयः प्रपाठकः ॥",
        "चतुर्थः प्रपाठकः ॥", "इति पञ्चमः प्रपाठकः ॥", "इति षष्ठः प्रपाठकः ॥",
        "इति सप्तमः प्रपाठकः ॥",
    )
    texts = [file_text(route["pages"][str(number)]["file"]) for number in range(1, 8)]
    for number, (text, marker) in enumerate(zip(texts, markers), 1):
        if text.count(marker) != 1:
            fail(f"Maitrāyaṇīya: Prapāṭhaka {number} does not end at its unique source colophon")
    if not texts[0].startswith("सामवेदीय सामान्य उपनिषत् ॥"):
        fail("Maitrāyaṇīya: the first split begins before the complete source text")
    if any("इति मैत्रायण्युपनिषत्समाप्ता ॥" in text for text in texts[:-1]):
        fail("Maitrāyaṇīya: a full-text colophon leaked into an earlier Prapāṭhaka")


def validate_generated_readers() -> None:
    counts = {}
    for route_id, expected_count in EXPECTED_ROUTES.items():
        work_id, edition_id = route_id.split("/", 1)
        work = WORKS[work_id]
        kind = "sanskrit" if edition_id == "sanskrit-text" else "sanskrit-bhashya"
        edition = {"id": edition_id, "kind": kind}
        if kind == "sanskrit-bhashya":
            edition["commentary"] = next(item for item in work["commentaries"] if item["id"] == "shankara")
        outline = library_templates._outline_for_edition(work, edition)
        if len(outline.get("divisions", [])) != expected_count:
            fail(f"{route_id}: generated contents page has the wrong number of native divisions")
        expected_files = [
            library_templates._wikisource_manifest()["routes"][route_id]["pages"][str(number)]["file"]
            for number in range(1, expected_count + 1)
        ]
        actual_files = []
        for number, division in enumerate(outline["divisions"], 1):
            html = library_templates._text_page(work, edition, (number, division))
            hosts = re.findall(r'data-source-file="([^"]+)"', html)
            if hosts != [expected_files[number - 1]]:
                fail(f"{route_id} chapter {number}: generated source hosts are {hosts}")
            if re.search(r'data-source-section-key="[1-9][0-9]*(?:\.[1-9][0-9]*)?"', html):
                fail(f"{route_id} chapter {number}: split chapter unexpectedly applies an additional section key")
            actual_files.extend(hosts)
        if actual_files != expected_files:
            fail(f"{route_id}: generated reader file order differs from contents order")
        counts[route_id] = len(actual_files)
    print("Generated distinct reader files for " + ", ".join(f"{route}: {count}" for route, count in counts.items()))


def main() -> None:
    additions = json.loads(ADDITIONS.read_text(encoding="utf-8"))
    validate_records(additions)
    validate_kena(additions)
    validate_kausitaki(additions)
    validate_maitrayaniya(additions)
    validate_generated_readers()
    print("Validated Kena, Kauṣītaki, and Maitrāyaṇīya source-bounded Sanskrit routes.")


if __name__ == "__main__":
    main()
