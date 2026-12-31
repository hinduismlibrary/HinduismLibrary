#!/usr/bin/env python3
"""Pin the three Aitareya Adhyāya source units for both Sanskrit routes."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
MANIFEST_PATH = DATA / "wikisource-sanskrit-sources.json"
OUTPUT_PATH = DATA / "aitareya-source-additions.json"
DEVANAGARI_NUMBERS = "०१२३४५६७८९"


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def split_at_exact_markers(source: str, markers: tuple[str, str], *, route: str) -> list[str]:
    lines = source.splitlines()
    marker_positions: list[int] = []
    for marker in markers:
        found = [index for index, line in enumerate(lines) if line.strip() == marker]
        if len(found) != 1:
            raise RuntimeError(f"{route}: expected exactly one {marker!r}, found {len(found)}")
        marker_positions.append(found[0])
    if marker_positions[0] >= marker_positions[1]:
        raise RuntimeError(f"{route}: Aitareya chapter markers are out of order")
    starts = [0, *marker_positions]
    ends = [*marker_positions, len(lines)]
    chapters = ["\n".join(lines[start:end]).strip() + "\n" for start, end in zip(starts, ends)]
    if len(chapters) != 3 or any(not re.search(r"[\u0900-\u097f]", chapter) for chapter in chapters):
        raise RuntimeError(f"{route}: did not produce three nonempty Devanāgarī chapters")
    return chapters


def make_records(route_id: str, source_record: dict, chapter_texts: list[str]) -> dict[str, dict]:
    label = "ऐतरेयोपनिषद्भाष्यम्" if "bhashya" in route_id else "ऐतरेयोपनिषद्"
    records: dict[str, dict] = {}
    for chapter_number, chapter_text in enumerate(chapter_texts, 1):
        file_name = f"aitareya-{('shankara-' if 'bhashya' in route_id else '')}chapter-{chapter_number}.txt"
        target = DATA / "WikisourceSanskrit" / file_name
        target.write_text(chapter_text, encoding="utf-8")
        content = target.read_bytes()
        digit = DEVANAGARI_NUMBERS[chapter_number]
        records[str(chapter_number)] = {
            "file": f"WikisourceSanskrit/{file_name}",
            "title": f"{label}/अध्यायः {digit}",
            "url": source_record["url"],
            "revisionUrl": source_record["revisionUrl"],
            "revisionId": source_record["revisionId"],
            "sourceTimestamp": source_record["sourceTimestamp"],
            "sourcePageSha256": source_record["sha256"],
            "sha256": hashlib.sha256(content).hexdigest(),
            "coverage": f"अध्यायः {digit}",
        }
    return records


def main() -> None:
    manifest = read_json(MANIFEST_PATH)
    routes = manifest["routes"]
    plain_route = routes["aitareya-upanisad/sanskrit-text"]
    bhashya_route = routes["aitareya-upanisad/sanskrit-with-shankara-bhashya"]
    plain_source = plain_route.get("default")
    bhashya_source = bhashya_route.get("default")
    if not plain_source or not bhashya_source:
        raise RuntimeError("Pinned Aitareya mūla and Śaṅkara source records are required")

    plain_path = DATA / plain_source["file"]
    bhashya_path = DATA / bhashya_source["file"]
    plain = plain_path.read_text(encoding="utf-8")
    bhashya = bhashya_path.read_text(encoding="utf-8")
    plain_chapters = split_at_exact_markers(
        plain,
        ("॥ अथ ऐतरोपनिषदि द्वितीयोध्यायः ॥", "॥ अथ ऐतरोपनिषदि तृतीयोध्यायः ॥"),
        route="aitareya-upanisad/sanskrit-text",
    )
    bhashya_chapters = split_at_exact_markers(
        bhashya,
        ("==द्वितीयः ध्यायः==", "==तृतीयः अध्यायः=="),
        route="aitareya-upanisad/sanskrit-with-shankara-bhashya",
    )

    additions = {
        "schemaVersion": 1,
        "source": "Sanskrit Wikisource",
        "license": plain_route["license"],
        "sourcePageRevisionIds": {
            "aitareya-upanisad/sanskrit-text": plain_source["revisionId"],
            "aitareya-upanisad/sanskrit-with-shankara-bhashya": bhashya_source["revisionId"],
        },
        "routes": {
            "aitareya-upanisad/sanskrit-text": {
                "source": "Sanskrit Wikisource",
                "pages": make_records(
                    "aitareya-upanisad/sanskrit-text", plain_source, plain_chapters
                ),
            },
            "aitareya-upanisad/sanskrit-with-shankara-bhashya": {
                "source": "Sanskrit Wikisource",
                "pages": make_records(
                    "aitareya-upanisad/sanskrit-with-shankara-bhashya",
                    bhashya_source,
                    bhashya_chapters,
                ),
            },
        },
    }
    OUTPUT_PATH.write_text(
        json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("Pinned three Aitareya Sanskrit and three Śaṅkara-bhāṣya chapter files.")


if __name__ == "__main__":
    main()
