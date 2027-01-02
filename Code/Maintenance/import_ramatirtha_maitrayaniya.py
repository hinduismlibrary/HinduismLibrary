#!/usr/bin/env python3
"""Import the seven Prapāṭhakas of Rāmatīrtha's Maitrāyaṇīya Dīpikā.

The witness is the Internet Archive DjVu OCR of E. B. Cowell's printed edition
of the Maitrāyaṇīya Upaniṣad with Rāmatīrtha's Dīpikā (Internet Archive item
``maitryupaniatmai00cowe``).  The OCR is unproofread and preserves visible OCR
readings without correction.  Chapter boundaries follow the printed
Prapāṭhaka openings and the commentary's own closing colophons; the appended
``Anubhūtiprakāśa`` is a separate work and is excluded.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
OUTPUT = DATA / "ramatirtha-maitrayaniya-source-additions.json"
SOURCE_ITEM = "maitryupaniatmai00cowe"
SOURCE_URL = "https://archive.org/details/maitryupaniatmai00cowe"
SOURCE_FILE_URL = "https://archive.org/download/maitryupaniatmai00cowe/maitryupaniatmai00cowe_djvu.txt"
SOURCE_SHA256 = "1f89261d4fd319e334d2a397679c67a33d226d9a5d0bfd5ebb5aaf895696ae89"

# One-based inclusive line ranges in the pinned Archive.org OCR text.  Each
# range begins with the chapter's root-text opening and ends after its
# commentary colophon.  The ranges were fixed against the source SHA-256 below.
CHAPTER_RANGES = (
    ("1", "प्रपाठकः १", 24, 403, "प्रथमः प्रपाठकः"),
    ("2", "प्रपाठकः २", 409, 1208, "दितौयः प्रपाठकः"),
    ("3", "प्रपाठकः ३", 1214, 1555, "ठतोयः प्रपाठकः"),
    ("4", "प्रपाठकः ४", 1561, 2047, "चतुयेः प्रपाठकः"),
    ("5", "प्रपाठकः ५", 2053, 2293, "पञ्चमः प्रपारकः"),
    ("6", "प्रपाठकः ६", 2299, 6637, "षष्ठः प्रपाठकः"),
    ("7", "प्रपाठकः ७", 6643, 7506, "सप्तमः प्रपाठकः"),
)


def _deva_letter(line: str) -> bool:
    return bool(re.search(r"[\u0904-\u0939\u0958-\u0961\u0972-\u097f]", line))


def _is_page_furniture(line: str) -> bool:
    if not line:
        return True
    if not _deva_letter(line):
        return True
    if re.fullmatch(r"[।॥:;,.!?'\"()\[\]{}\-–—+*_/\\|0-9०-९\s]+", line):
        return True
    if len(line) == 1 and line != "ॐ":
        return True
    # Colophons and chapter headings are body text; running headers are not.
    if line.startswith(("अथ ", "इति ", "दति ", "दृति ", "द्ति ", "दूति ")):
        return False
    if "रचित" in line or "रामतो" in line:
        return False
    if any(word in line for word in (
        "ौपिका", "ोपिका", "दौपिका", "दौपिकास", "दौ पिका", "दीपिकास",
    )):
        return True
    prapathaka = any(word in line for word in (
        "प्रपाठक", "पपाठक", "पपाठट", "पाठकः", "प्रपाटक", "प्रपारक",
        "प्रपाढक", "पपाटक", "पाठक",
    ))
    if prapathaka:
        if re.fullmatch(
            r"(?:प्रथम|प्रयम|द्वितीय|दितौय|दितोय|तृतीय|तृतौय|ठतोय|चतुर्थ|चतुथ|"
            r"चतुये|पञ्चम|पच्चम|षष्ठ|सप्तम)[^\n]{0,8}"
            r"(?:प्रपाठकः?|प्रपाटकः?|प्रपारकः?|प्रपाढकः?|पपाठकः?|पाठकः?)[^\n]{0,10}",
            line,
        ):
            return False
        # Running headers carry page numbers/brackets, the commentary title,
        # or the work title.  Remove them.
        if any(mark in line for mark in ("[", "]", "|")):
            return True
        if any(word in line for word in (
            "मेव्य", "मैव्य", "मेच", "मेत्य", "मेय", "मेच्य",
        )):
            return True
        if re.match(r"^[0-9०-९]", line):
            return True
        return False
    return False


def _clean_lines(raw_lines: list[str]) -> str:
    cleaned: list[str] = []
    for raw in raw_lines:
        line = raw.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line or _is_page_furniture(line):
            continue
        cleaned.append(line)
    return "\n".join(cleaned).strip() + "\n"


def build(source_text: str) -> dict:
    raw_lines = source_text.replace("\r", "").splitlines()
    routes: dict[str, dict] = {}
    pages: dict[str, dict] = {}
    labels: dict[str, str] = {}
    for key, title, start, end, _colophon in CHAPTER_RANGES:
        if end > len(raw_lines):
            raise RuntimeError(f"Source OCR has fewer lines than expected for {title}")
        chapter = _clean_lines(raw_lines[start - 1:end])
        if not chapter.strip():
            raise RuntimeError(f"Empty chapter after cleaning: {title}")
        if _colophon not in chapter:
            raise RuntimeError(f"Expected closing colophon not found in {title}: {_colophon}")
        filename = f"WikisourceSanskrit/maitrayaniya-ramatirtha-dipika-prapathaka-{key}.txt"
        target = DATA / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(chapter, encoding="utf-8")
        labels[key] = title
        pages[key] = {
            "file": filename,
            "title": f"{title} — Rāmatīrtha's Dīpikā (OCR)",
            "url": SOURCE_URL,
            "sourceFileUrl": SOURCE_FILE_URL,
            "sourceSha256": SOURCE_SHA256,
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "coverage": f"{title}; OCR lines {start}–{end} of {SOURCE_ITEM}",
        }
    route = {
        "source": "Internet Archive OCR of E. B. Cowell's printed edition of Rāmatīrtha's Dīpikā on the Maitrāyaṇīya Upaniṣad",
        "sourceUrl": SOURCE_URL,
        "sourceFileUrl": SOURCE_FILE_URL,
        "sourceSha256": SOURCE_SHA256,
        "license": "Public domain (printed edition)",
        "attribution": "Maitrāyaṇīya Upaniṣad with Rāmatīrtha's Dīpikā, edited by E. B. Cowell (Internet Archive item maitryupaniatmai00cowe).",
        "sourceQualityNote": "Unproofread Devanagari OCR of the printed Cowell edition of Rāmatīrtha's Dīpikā. The OCR was mechanically split at the seven printed Prapāṭhaka openings and closing colophons; recognition errors are preserved without correction. The appended Anubhūtiprakāśa is a separate text and is excluded. This is a source witness, not a critical edition.",
        "routeStatus": "source-not-proofread",
        "chapterLabels": labels,
        "pages": pages,
    }
    routes["maitrayaniya-upanisad/sanskrit-with-ramatirtha-bhashya"] = route
    return {
        "schemaVersion": 1,
        "source": "Internet Archive DjVu OCR of E. B. Cowell's edition of Rāmatīrtha's Dīpikā",
        "sourceUrl": SOURCE_URL,
        "sourceFileUrl": SOURCE_FILE_URL,
        "sourceSha256": SOURCE_SHA256,
        "note": "Seven Prapāṭhaka files mechanically extracted from the pinned OCR witness; OCR errors are preserved and the text is not independently proofread. Anubhūtiprakāśa is excluded.",
        "routes": routes,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-file", type=Path, required=True)
    args = parser.parse_args()
    source_bytes = args.source_file.read_bytes()
    digest = hashlib.sha256(source_bytes).hexdigest()
    if digest != SOURCE_SHA256:
        raise SystemExit(f"Unexpected source OCR SHA-256: {digest} (expected {SOURCE_SHA256})")
    additions = build(source_bytes.decode("utf-8"))
    OUTPUT.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for route_id, route in additions["routes"].items():
        print(route_id, len(route["pages"]), "chapters")


if __name__ == "__main__":
    main()
