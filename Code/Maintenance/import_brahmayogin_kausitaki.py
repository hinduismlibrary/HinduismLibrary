#!/usr/bin/env python3
"""Import Upanishad Brahmayogin's four-chapter Kauṣītaki commentary.

Source: the Internet Archive OCR of *The Samanya Vedanta Upanishads with the
Commentary of Shri Upanishad Brahma Yogin*, edited by A. Mahadeva Shastri
(Adyar, 1921), item ``qDRG_the-samanya-vedanta-upanishads-with-the-commentary-of-shri-upanishad-brahma-yogi``.
The OCR is unproofread; visible OCR readings are preserved.  The complete
Kauṣītaki section consists of four adhyāyas and is split at its printed
chapter openings.  The incomplete Maitrāyaṇīya commentary in the same volume
is deliberately not imported.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
OUTPUT = DATA / "brahmayogin-kausitaki-source-additions.json"
SOURCE_ITEM = "qDRG_the-samanya-vedanta-upanishads-with-the-commentary-of-shri-upanishad-brahma-yogi"
SOURCE_URL = "https://archive.org/details/" + SOURCE_ITEM
SOURCE_FILE_URL = (
    "https://archive.org/download/"
    + SOURCE_ITEM
    + "/The%20Samanya%20Vedanta%20Upanishads%20With%20The%20Commentary%20Of%20Shri%20Upanishad%20Brahma%20Yogin%20Edited%20By%20A.%20Mahadeva%20Shastri%20Published%20By%20Theosophical%20Society%201921%20Madras_djvu.txt"
)
SOURCE_SHA256 = "f4669e919c1ca809349995b406dbf1ad63eea7f7dd387b9d4f0052df34d40be3"


def _has_deva_letter(line: str) -> bool:
    return bool(re.search(r"[\u0904-\u0939\u0958-\u0961\u0972-\u097f]", line))


def _is_furniture(line: str) -> bool:
    if not line or not _has_deva_letter(line):
        return True
    if re.fullmatch(r"[।॥:;,.!?'\"()\[\]{}\-–—+*_/\\|0-9०-९\s]+", line):
        return True
    if len(line) == 1 and line not in {"ॐ", "३"}:
        return True
    # Page numbers/running headers, including the book's repeated short
    # variants of the Kauṣītaki title at page tops and bottoms.
    if re.match(r"^[0-9०-९]", line) and any(word in line for word in (
        "उपनिष", "कोषीत", "कौपीत", "कौषीत", "कोपीत",
    )):
        return True
    if re.match(
        r"^(?:कौषीतकि|कौपीतकि|कोषीतकि|कोपीतकि|कोषीतक्य|कौषीतक्य|कौषीतक|कोपीतकि)[^\n]{0,35}उपनिष[^\n]{0,12}$",
        line,
    ):
        return True
    if any(word in line for word in (
        "Collection", "Digitized", "eGangotri", "Vasishtha", "Tripathi",
        "CCO.", "000.", "००0",
    )):
        return True
    # Running chapter labels that carry a folio/page number.  Exact chapter
    # headings are kept below.
    if any(word in line for word in ("ाध्याय", "ाध्यायः")) and re.search(r"[0-9०-९]", line):
        if line not in {"प्रथमोऽध्यायः", "द्वितीयोऽध्यायः", "तृतीयोऽध्यायः", "चतुर्थोऽध्यायः"}:
            return True
    if re.match(r"^(?:प्रथम|द्वितीय|तृतीय|चतुर्थ)(?:ाध्याय|ोऽध्याय)", line):
        return False
    return False


def _clean(text: str) -> str:
    lines: list[str] = []
    for raw in text.replace("\r", "").splitlines():
        line = raw.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
        line = re.sub(r"[ \t]+", " ", line).strip()
        if _is_furniture(line):
            continue
        lines.append(line)
    return "\n".join(lines).strip() + "\n"


def _chapter_slices(source: str) -> list[str]:
    start = source.index("कोषीतकिब्राह्मणोपनिषत्", 150000)
    second = source.index("द्वितीयोऽध्यायः", start)
    third = source.index("तृतीयोऽध्यायः", second)
    fourth = source.index("चतुर्थोऽध्यायः -", third)
    end = source.index("\nगर्भोपनिषत्", fourth)
    return [
        source[start:second],
        source[second:third],
        source[third:fourth],
        source[fourth:end],
    ]


def build(source_text: str) -> dict:
    chapters = _chapter_slices(source_text)
    expected_colophons = (
        "इति प्रथमोऽध्यायः",
        "इति द्वितीयोऽध्यायः",
        "इति तृतीयोऽध्यायः",
        "इति चतुर्थोऽध्यायः",
    )
    labels = {str(number): f"अध्यायः {_deva(number)}" for number in range(1, 5)}
    pages: dict[str, dict] = {}
    for number, (chapter, colophon) in enumerate(zip(chapters, expected_colophons), 1):
        cleaned = _clean(chapter)
        if colophon not in cleaned:
            raise RuntimeError(f"Missing colophon in chapter {number}: {colophon}")
        filename = f"WikisourceSanskrit/kausitaki-brahmayogin-adhyaya-{number}.txt"
        target = DATA / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(cleaned, encoding="utf-8")
        pages[str(number)] = {
            "file": filename,
            "title": f"अध्यायः {_deva(number)} — Upanishad Brahmayogin's Vivaraṇa (OCR)",
            "url": SOURCE_URL,
            "sourceFileUrl": SOURCE_FILE_URL,
            "sourceSha256": SOURCE_SHA256,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "coverage": f"अध्यायः {_deva(number)}; complete Kauṣītaki commentary section of the OCR",
        }
    route = {
        "source": "Internet Archive OCR of The Samanya Vedanta Upanishads with the Commentary of Shri Upanishad Brahma Yogin (Adyar, 1921)",
        "sourceUrl": SOURCE_URL,
        "sourceFileUrl": SOURCE_FILE_URL,
        "sourceSha256": SOURCE_SHA256,
        "license": "CC0 1.0 / public domain (1921 printed edition)",
        "attribution": "Upanishad Brahmayogin's Kauṣītaki commentary, edited by A. Mahadeva Shastri (Theosophical Society, Adyar, 1921); Internet Archive OCR via eGangotri.",
        "sourceQualityNote": "Unproofread Devanagari OCR of the 1921 Adyar edition. The complete four-adhyāya Kauṣītaki commentary was split mechanically at its printed chapter openings; OCR recognition errors and source footnotes are preserved without correction. The incomplete Maitrāyaṇīya commentary in the same volume is not included.",
        "routeStatus": "source-not-proofread",
        "chapterLabels": labels,
        "pages": pages,
    }
    return {
        "schemaVersion": 1,
        "source": "Internet Archive DjVu OCR of the 1921 Adyar edition",
        "sourceUrl": SOURCE_URL,
        "sourceFileUrl": SOURCE_FILE_URL,
        "sourceSha256": SOURCE_SHA256,
        "note": "Complete four-chapter Kauṣītaki commentary by Upanishad Brahmayogin from the pinned OCR witness; not independently proofread. The partial Maitrāyaṇīya commentary in the same volume is excluded.",
        "routes": {"kausitaki-upanisad/sanskrit-with-brahmayogin-bhashya": route},
    }


def _deva(number: int) -> str:
    return str(number).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-file", type=Path, required=True)
    args = parser.parse_args()
    raw = args.source_file.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != SOURCE_SHA256:
        raise SystemExit(f"Unexpected source OCR SHA-256: {digest} (expected {SOURCE_SHA256})")
    additions = build(raw.decode("utf-8"))
    OUTPUT.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for route_id, route in additions["routes"].items():
        print(route_id, len(route["pages"]), "chapters")


if __name__ == "__main__":
    main()
