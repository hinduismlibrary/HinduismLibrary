#!/usr/bin/env python3
"""Split pinned Upaniṣad witnesses only at their printed native divisions."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
MANIFEST = DATA / "wikisource-sanskrit-sources.json"
ADDITIONS = DATA / "upanishad-native-source-additions.json"
DEVANAGARI_DIGITS = "०१२३४५६७८९"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def split_at_unique_lines(text: str, markers: tuple[str, ...], route_id: str) -> list[str]:
    lines = text.splitlines(keepends=True)
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    positions = []
    for marker in markers:
        found = [index for index, line in enumerate(lines) if line.strip() == marker]
        if len(found) != 1:
            raise RuntimeError(f"{route_id}: expected one line {marker!r}; found {len(found)}")
        positions.append(offsets[found[0]])
    if positions != sorted(positions) or len(set(positions)) != len(positions):
        raise RuntimeError(f"{route_id}: native division markers are not in source order")
    return [text[positions[index]:(positions[index + 1] if index + 1 < len(positions) else len(text))] for index in range(len(positions))]


def split_at_unique_substrings(text: str, markers: tuple[str, ...], route_id: str) -> list[str]:
    positions = []
    cursor = 0
    for marker in markers:
        found = text.find(marker, cursor)
        if found < 0 or text.find(marker, found + len(marker)) >= 0:
            raise RuntimeError(f"{route_id}: expected one ordered {marker!r}")
        positions.append(found + len(marker))
        cursor = found + len(marker)
    if positions != sorted(positions):
        raise RuntimeError(f"{route_id}: native division markers are not in source order")
    starts = [0, *positions[:-1]]
    return [text[start:end] for start, end in zip(starts, positions)]


def source_record(route: dict) -> dict:
    record = route.get("default")
    if not record:
        raise RuntimeError("Pinned whole-work source record is missing")
    source_path = DATA / record["file"]
    content = source_path.read_bytes()
    if sha256(content) != record.get("sha256"):
        raise RuntimeError(f"Pinned source hash mismatch: {source_path}")
    return record


def chapter_records(
    route_id: str,
    source: dict,
    chapters: list[str],
    labels: tuple[str, ...],
    file_stem: str,
) -> dict:
    if len(chapters) != len(labels):
        raise RuntimeError(f"{route_id}: source chapter count does not match the labels")
    pages = {}
    for number, (chapter, label) in enumerate(zip(chapters, labels), 1):
        if not chapter.strip() or not re.search(r"[\u0900-\u097f]", chapter):
            raise RuntimeError(f"{route_id}: chapter {number} has no Sanskrit text")
        filename = f"WikisourceSanskrit/{file_stem}-{number}.txt"
        target = DATA / filename
        target.write_text(chapter.rstrip() + "\n", encoding="utf-8")
        payload = target.read_bytes()
        pages[str(number)] = {
            "file": filename,
            "title": label,
            "url": source["url"],
            "revisionUrl": source["revisionUrl"],
            "revisionId": source["revisionId"],
            "sourceTimestamp": source["sourceTimestamp"],
            "sourcePageSha256": source["sha256"],
            "sha256": sha256(payload),
            "coverage": label,
        }
    return pages


def deva_number(number: int) -> str:
    return str(number).translate(str.maketrans("0123456789", DEVANAGARI_DIGITS))


def build_additions(manifest: dict) -> dict:
    original_routes = manifest["routes"]
    routes = {}
    source_revision_ids = {}

    # The published Kena mūla source has 9, 5, 12, and 9 numbered mantras.
    # Preserve each native Khaṇḍa as one page; the English outline's 34-item
    # scaffold remains unchanged and is documented separately.
    kena_labels = (
        "अध्यायः १ — प्रथमः खण्डः",
        "अध्यायः २ — द्वितीयः खण्डः",
        "अध्यायः ३ — तृतीयः खण्डः",
        "अध्यायः ४ — चतुर्थः खण्डः",
    )
    kena_markers = (
        "==प्रथमः खण्डः==",
        "==द्वितीयः खण्डः==",
        "==तृतीयः खण्डः==",
        "==चतुर्थः खण्डः==",
    )
    for route_id, filename_stem in (
        ("kena-upanisad/sanskrit-text", "kena-mula-khanda"),
        ("kena-upanisad/sanskrit-with-shankara-bhashya", "kena-shankara-khanda"),
    ):
        route = original_routes[route_id]
        source = source_record(route)
        text = (DATA / source["file"]).read_text(encoding="utf-8")
        # Keep the Sanskrit mūla's opening invocation with the first Khaṇḍa;
        # remove only the Wikisource bibliography after the printed colophon.
        if route_id.endswith("sanskrit-text"):
            chapters = split_at_unique_lines(text, kena_markers, route_id)
            marker = "== अधिकाध्ययनाय =="
            if text.count(marker) != 1:
                raise RuntimeError(f"{route_id}: expected one post-text source-note marker")
            end = text.index(marker)
            chapters[-1] = chapters[-1][:chapters[-1].find(marker)] if marker in chapters[-1] else chapters[-1]
            if end < text.index(kena_markers[-1]):
                raise RuntimeError(f"{route_id}: source-note marker precedes the fourth Khaṇḍa")
            chapters[-1] = text[text.index(kena_markers[-1]):end]
            chapters[0] = text[:text.index(kena_markers[1])]
            expected = (9, 5, 12, 9)
            actual = [len(re.findall(r"॥\s*[०-९0-9]+\s*॥", chapter)) for chapter in chapters]
            if tuple(actual) != expected:
                raise RuntimeError(f"{route_id}: expected Khaṇḍa mantra counts {expected}, got {tuple(actual)}")
        else:
            # The commentary witness also labels all four source divisions.
            # Its heading line is the verified boundary; retain the exact
            # source text, including each mūla quotation and bhāṣya.
            chapter_headings = ("प्रथम खण्ड", "द्वितीय खण्ड", "तृतीय खण्ड", "चतुर्थ खणड")
            if tuple(line.strip() for line in text.splitlines() if line.strip() in chapter_headings) != chapter_headings:
                raise RuntimeError(f"{route_id}: source headings do not match the expected four Khaṇḍas")
            chapters = split_at_unique_lines(text, chapter_headings, route_id)
        pages = chapter_records(route_id, source, chapters, kena_labels, filename_stem)
        routes[route_id] = {
            "source": "Sanskrit Wikisource",
            "chapterLabels": {str(number): label for number, label in enumerate(kena_labels, 1)},
            "pages": pages,
        }
        source_revision_ids[route_id] = source["revisionId"]

    kausitaki_id = "kausitaki-upanisad/sanskrit-text"
    kausitaki_route = original_routes[kausitaki_id]
    kausitaki_source = source_record(kausitaki_route)
    kausitaki_text = (DATA / kausitaki_source["file"]).read_text(encoding="utf-8")
    title_marker = "॥ कौषीतकिब्राह्मणोपनिषत् ॥"
    end_marker = "॥ इति कौषीतकिब्राह्मणोपनिषत्समाप्ता ॥"
    if kausitaki_text.count(title_marker) != 1 or kausitaki_text.count(end_marker) != 1:
        raise RuntimeError("Kauṣītaki: source title or colophon boundary is not unique")
    start = kausitaki_text.index(title_marker)
    end = kausitaki_text.index(end_marker) + len(end_marker)
    kausitaki_text = kausitaki_text[start:end]
    kausitaki_markers = (
        "॥ प्रथमोऽध्यायः ॥",
        "॥ द्वितीयोऽध्यायः ॥ १॥",
        "॥ तृतीयोऽध्यायः ॥",
        "॥ चतुर्थोऽध्यायः ॥",
    )
    kausitaki_chapters = split_at_unique_lines(kausitaki_text, kausitaki_markers, kausitaki_id)
    kausitaki_labels = tuple(f"अध्यायः {deva_number(number)}" for number in range(1, 5))
    routes[kausitaki_id] = {
        "source": "Sanskrit Wikisource",
        "chapterLabels": {str(number): label for number, label in enumerate(kausitaki_labels, 1)},
        "pages": chapter_records(kausitaki_id, kausitaki_source, kausitaki_chapters, kausitaki_labels, "kausitaki-adhyaya"),
    }
    source_revision_ids[kausitaki_id] = kausitaki_source["revisionId"]

    maitri_id = "maitrayaniya-upanisad/sanskrit-text"
    maitri_route = original_routes[maitri_id]
    maitri_source = source_record(maitri_route)
    maitri_text = (DATA / maitri_source["file"]).read_text(encoding="utf-8")
    full_text_marker = "सामवेदीय सामान्य उपनिषत् ॥"
    full_text_markers = [match.start() for match in re.finditer(re.escape(full_text_marker), maitri_text)]
    if len(full_text_markers) != 3:
        raise RuntimeError("Maitrāyaṇīya: expected one header, one partial summary, and one complete text heading")
    maitri_text = maitri_text[full_text_markers[2]:]
    end_marker = "इति मैत्रायण्युपनिषत्समाप्ता ॥"
    if maitri_text.count(end_marker) != 1:
        raise RuntimeError("Maitrāyaṇīya: complete-text colophon boundary is not unique")
    maitri_text = maitri_text[:maitri_text.index(end_marker) + len(end_marker)]
    ordinals = ("प्रथमः", "द्वितीयः", "तृतीयः", "चतुर्थः", "पञ्चमः", "षष्ठः", "सप्तमः")
    maitri_markers = (
        "इति प्रथमः प्रपाठकः ॥",
        "इति द्वितीयः प्रपाठकः ॥",
        "तृतीयः प्रपाठकः ॥",
        "चतुर्थः प्रपाठकः ॥",
        "इति पञ्चमः प्रपाठकः ॥",
        "इति षष्ठः प्रपाठकः ॥",
        "इति सप्तमः प्रपाठकः ॥",
    )
    maitri_chapters = split_at_unique_substrings(maitri_text, maitri_markers, maitri_id)
    maitri_labels = tuple(f"प्रपाठकः {deva_number(number)}" for number in range(1, 8))
    routes[maitri_id] = {
        "source": "Sanskrit Wikisource",
        "chapterLabels": {str(number): label for number, label in enumerate(maitri_labels, 1)},
        "pages": chapter_records(maitri_id, maitri_source, maitri_chapters, maitri_labels, "maitrayaniya-prapathaka"),
    }
    source_revision_ids[maitri_id] = maitri_source["revisionId"]

    return {
        "schemaVersion": 1,
        "source": "Sanskrit Wikisource",
        "license": "CC BY-SA 4.0 / GFDL as displayed by Wikisource",
        "sourcePageRevisionIds": source_revision_ids,
        "routes": routes,
    }


def main() -> None:
    manifest = read_json(MANIFEST)
    additions = build_additions(manifest)
    ADDITIONS.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Split Kena, Kauṣītaki, and Maitrāyaṇīya at their pinned native divisions.")


if __name__ == "__main__":
    main()
