#!/usr/bin/env python3
"""Import the GRETIL Ratnaprabhā witness as sixteen isolated Sanskrit Pādas.

This imports only the TEI's own root-sūtra and Ratnaprabhā text.  It does not
reconstruct absent passages or claim the GRETIL transcription was proof-read.
The source is pinned by its published file URL and SHA-256 digest.
"""

from __future__ import annotations

import hashlib
import html
import json
import argparse
import re
import sys
import urllib.request
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = "https://gretil.sub.uni-goettingen.de/gretil/corpustei/sa_bAdarAyaNa-brahmasUtra-subcomm.xml"
SOURCE_SHA256 = "0b7c313cd5c89c040c237f3f1060fdedc645c373173d28ace7b2776c5f2dd5ba"
SOURCE_DATE = "2020-07-31"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
ROUTE_ID = "brahma-sutras/sanskrit-with-govindananda-bhashya"
OUTPUT_DIR = ROOT / "Scriptures/Data/GRETILSanskrit/Ratnaprabha"
ADDITIONS_PATH = ROOT / "Scriptures/Data/ratnaprabha-gretil-source-additions.json"
NS = {"tei": "http://www.tei-c.org/ns/1.0"}
TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library_work_templates as templates  # noqa: E402

START_RE = re.compile(
    r"START\s+BsRp_(?P<chapter>\d+),(?P<pada>\d+)\.(?P<adhikarana>\d+)\.(?P<start>\d+)"
    r"(?:-(?P<end>\d+))?ḥ?"
)
ROOT_RE = re.compile(r"\|?\s*BBs_(\d+),(\d+)\.(\d+)\s*\|?")
PADA_HEADING_RE = re.compile(
    r"(?P<chapter>prathamādhyāye|dvitīyādhyāye|tṛtīyādhyāye|caturthe\s*['’]?dhyāye|caturthādhyāye)"
    r"[\s\S]*?\b(?P<pada>dvitīyaḥ|tṛtīyaḥ|caturthaḥ)\s+pādaḥ\b",
    re.IGNORECASE,
)
CHAPTER_WORDS = {
    "prathamādhyāye": 1,
    "dvitīyādhyāye": 2,
    "tṛtīyādhyāye": 3,
    "caturthe'dhyāye": 4,
    "caturthādhyāye": 4,
}
PADA_WORDS = {"dvitīyaḥ": 2, "tṛtīyaḥ": 3, "caturthaḥ": 4}


def deva(value: str) -> str:
    """Mechanically render existing IAST as Devanāgarī, without translation."""
    return templates._iast_to_devanagari(value).translate(TO_DEVA)


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def compact(element: ET.Element) -> str:
    return re.sub(r"\s+", " ", "".join(element.itertext())).strip()


def heading_pair(text: str) -> tuple[int, int] | None:
    match = PADA_HEADING_RE.search(text.replace("#", ""))
    if not match:
        return None
    chapter_text = re.sub(r"\s+", "", match.group("chapter").lower()).replace("’", "'")
    pada_text = match.group("pada").lower()
    return CHAPTER_WORDS[chapter_text], PADA_WORDS[pada_text]


def _root_marker(match: re.Match[str]) -> str:
    chapter, pada, sutra = (int(part) for part in match.groups())
    return (
        f"ब्रसू-{str(chapter).translate(TO_DEVA)}."
        f"{str(pada).translate(TO_DEVA)}.{str(sutra).translate(TO_DEVA)}"
    )


def clean_division(element: ET.Element, *, omit_first_heading: bool = False, omit_opening_titles: int = 0) -> str:
    """Strip TEI tags while retaining stanza and paragraph boundaries."""
    raw = ET.tostring(element, encoding="unicode", method="xml")
    raw = re.sub(r"<p\b[^>]*>\s*START\s+BsRp_[^<]*?</p\s*>", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\bSTART\s+BsRp_[^<\s]+", "", raw)
    raw = re.sub(r"\bEND\s+BsRp_[^<\s]+", "", raw)

    def mark_root(match: re.Match[str]) -> str:
        # In this GRETIL witness the bar immediately before BBs is the root
        # sūtra's danda; the closing bar delimits the locator itself.
        return " । " + _root_marker(match) + " "

    raw = ROOT_RE.sub(mark_root, raw)
    raw = re.sub(r"//\s*([0-9]+)\s*//", r"॥\1॥", raw)
    raw = raw.replace("//", "॥").replace("/", "।")
    raw = re.sub(r"<l\b[^>]*>", "\n", raw, flags=re.IGNORECASE)
    raw = re.sub(r"</l\s*>", "\n", raw, flags=re.IGNORECASE)
    raw = re.sub(r"</(?:p|lg|div)\s*>", "\n\n", raw, flags=re.IGNORECASE)
    raw = re.sub(r"<[^>]+>", "", raw)
    raw = html.unescape(raw).replace("\r", "").replace("#", "")
    text = deva(raw)
    lines = [line.strip() for line in text.split("\n")]
    compact_lines = [line for line in lines if line]
    if omit_first_heading and compact_lines:
        first = compact_lines[0]
        lines = [line for line in lines if line.strip() != first]
    if omit_opening_titles:
        remaining = omit_opening_titles
        kept: list[str] = []
        for line in lines:
            if line.strip() and remaining:
                remaining -= 1
                continue
            kept.append(line)
        lines = kept

    normalized: list[str] = []
    blanks = 0
    for line in lines:
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            blanks += 1
            if normalized and blanks <= 1:
                normalized.append("")
            continue
        blanks = 0
        # Root sūtras are standalone gray-bar blocks in the shared reader.
        if re.search(r"ब्रसू-\s*[०-९0-9]", line):
            if normalized and normalized[-1] != "":
                normalized.append("")
            normalized.append(line)
            normalized.append("")
        else:
            normalized.append(line)
    return "\n".join(normalized).strip()


def parse_source(data: bytes) -> tuple[dict[str, str], dict[str, dict[str, object]], list[dict[str, object]]]:
    root = ET.fromstring(data)
    licence = root.find(".//tei:publicationStmt/tei:availability/tei:licence", NS)
    if licence is None or licence.attrib.get("target") != LICENSE_URL:
        raise RuntimeError("GRETIL TEI does not declare the pinned CC BY-NC-SA 4.0 license")
    title = root.findtext(".//tei:titleStmt/tei:title", default="", namespaces=NS)
    expected_title = "Brahmasūtra with Govindānanda's Ratnaprabhāvyākhyā, a subcommentary on Śaṃkara's Śārīrakamīmāṃsābhāṣya"
    if title != expected_title:
        raise RuntimeError(f"Unexpected GRETIL title: {title!r}")

    body = root.find(".//tei:body", NS)
    if body is None or not len(body):
        raise RuntimeError("GRETIL TEI has no body")
    wrapper = body[0]
    contents = {f"{chapter}.{pada}": [] for chapter in range(1, 5) for pada in range(1, 5)}
    active: tuple[int, int] | None = None
    start_records: list[dict[str, object]] = []
    locator_to_section: dict[tuple[int, int, int], str] = {}
    pada_intro_divisions: list[dict[str, object]] = []
    expected_pairs = [(chapter, pada) for chapter in range(1, 5) for pada in range(1, 5)]
    for index, div in enumerate(wrapper):
        text = compact(div)
        if not text:
            continue
        if div.get("type") == "adhyāya":
            chapter = int(div.get("n", "0"))
            if chapter not in range(1, 5):
                raise RuntimeError(f"Unexpected GRETIL Adhyāya marker: {chapter}")
            active = (chapter, 1)
            source_text = clean_division(div, omit_opening_titles=2 if chapter == 1 else 1)
            if source_text:
                contents[f"{chapter}.1"].append(source_text)
            continue

        start_match = START_RE.search(text)
        if start_match:
            chapter = int(start_match["chapter"])
            pada = int(start_match["pada"])
            if chapter not in range(1, 5) or pada not in range(1, 5):
                raise RuntimeError(f"Unexpected source division locator: {start_match.group(0)}")
            pair = (chapter, pada)
            if active != pair:
                raise RuntimeError(
                    f"Source division {start_match.group(0)} escaped explicit Pāda range {active}"
                )
            source_start = int(start_match["start"])
            source_end = int(start_match["end"] or source_start)
            bb_refs = [tuple(int(part) for part in locator) for locator in ROOT_RE.findall(text)]
            if not bb_refs:
                # The source has one split START marker immediately before its
                # root and commentary in a following sibling. Keep that state
                # and verify its root appears in the resulting Pāda output.
                bb_refs = []
            for ref_chapter, ref_pada, ref_sutra in bb_refs:
                if (ref_chapter, ref_pada) != pair:
                    raise RuntimeError(f"Root locator {ref_chapter}.{ref_pada}.{ref_sutra} crossed {pair}")
                locator_to_section[(ref_chapter, ref_pada, ref_sutra)] = f"{chapter}.{pada}"
            start_records.append({
                "sourceChildIndex": index,
                "locator": start_match.group(0),
                "padaKey": f"{chapter}.{pada}",
                "rootSutraLocators": [f"{a}.{b}.{c}" for a, b, c in bb_refs],
            })
        else:
            pair = heading_pair(text)
            if pair:
                if pair not in expected_pairs or pair[1] == 1:
                    raise RuntimeError(f"Unexpected explicit Pāda heading: {text[:150]}")
                active = pair
                source_text = clean_division(div, omit_first_heading=True)
                if source_text:
                    contents[f"{pair[0]}.{pair[1]}"].append(source_text)
                pada_intro_divisions.append({"sourceChildIndex": index, "padaKey": f"{pair[0]}.{pair[1]}"})
                continue
            if active is None:
                raise RuntimeError(f"Unassigned GRETIL body block at child {index}")

        # This also retains a split root line immediately following its START.
        rendered = clean_division(div)
        if rendered:
            contents[f"{active[0]}.{active[1]}"].append(rendered)

    if len(start_records) != 539:
        raise RuntimeError(f"Expected 539 explicit Ratnaprabhā divisions; found {len(start_records)}")
    if len(pada_intro_divisions) != 12:
        raise RuntimeError(f"Expected 12 explicit non-first Pāda heading blocks; found {len(pada_intro_divisions)}")
    section_texts = {key: "\n\n".join(part for part in parts if part).strip() + "\n" for key, parts in contents.items()}
    if any(not text.strip() for text in section_texts.values()):
        raise RuntimeError("At least one chapter/Pāda source range is empty")

    all_locators: list[tuple[int, int, int]] = []
    for key, text in section_texts.items():
        locators = [tuple(int(part.translate(str.maketrans("०१२३४५६७८९", "0123456789"))) for part in match.groups())
                    for match in re.finditer(r"ब्रसू-([०-९0-9]+)\.([०-९0-9]+)\.([०-९0-9]+)", text)]
        chapter, pada = (int(part) for part in key.split("."))
        if any(locator[:2] != (chapter, pada) for locator in locators):
            raise RuntimeError(f"Pāda {key} contains a root locator from another Pāda")
        if not locators:
            raise RuntimeError(f"Pāda {key} has no source root-sūtra marker")
        if any(len(line) > 180 for line in text.splitlines() if "ब्रसू-" in line):
            raise RuntimeError(f"Pāda {key} has a root sūtra line too long for shared reader styling")
        all_locators.extend(locators)

    if len(all_locators) != 555 or len(set(all_locators)) != 555:
        raise RuntimeError(f"Expected 555 unique source root locators; found {len(all_locators)} / {len(set(all_locators))}")
    page_coverage: dict[str, dict[str, object]] = {}
    for key, text in section_texts.items():
        chapter, pada = (int(part) for part in key.split("."))
        root_numbers = sorted(locator[2] for locator in all_locators if locator[:2] == (chapter, pada))
        divisions = [record for record in start_records if record["padaKey"] == key]
        expected_count = len([locator for locator in all_locators if locator[:2] == (chapter, pada)])
        if expected_count != len(root_numbers):
            raise RuntimeError(f"Pāda {key}: locator coverage is not unique")
        page_coverage[key] = {
            "sourceDivisions": len(divisions),
            "rootSutraLocatorOccurrences": expected_count,
            "rootSutraLocatorNumbers": root_numbers,
            "rootSutraLocatorRange": [min(root_numbers), max(root_numbers)],
            "rootSutraLocatorGapsWithinRange": sorted(set(range(min(root_numbers), max(root_numbers) + 1)) - set(root_numbers)),
            "sourceDivisionLocators": [str(record["locator"]) for record in divisions],
        }
    return section_texts, page_coverage, start_records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-file", type=Path, help="Use a previously downloaded pinned TEI file")
    args = parser.parse_args()
    if args.source_file:
        data = args.source_file.read_bytes()
    else:
        with urllib.request.urlopen(SOURCE_URL, timeout=60) as response:
            data = response.read()
    digest = hashlib.sha256(data).hexdigest()
    if digest != SOURCE_SHA256:
        raise RuntimeError(f"Pinned GRETIL source changed: expected {SOURCE_SHA256}, found {digest}")
    section_texts, coverage, start_records = parse_source(data)

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    pages: dict[str, dict[str, object]] = {}
    total_roots = 0
    total_divisions = 0
    all_multi_root_divisions = []
    for key, text in section_texts.items():
        chapter, pada = (int(part) for part in key.split("."))
        filename = f"chapter-{chapter:02d}-pada-{pada:02d}.txt"
        path = OUTPUT_DIR / filename
        path.write_text(text, encoding="utf-8")
        digest_out = hashlib.sha256(path.read_bytes()).hexdigest()
        record = coverage[key]
        divisions = [entry for entry in start_records if entry["padaKey"] == key]
        locator_list = []
        for match in re.finditer(r"ब्रसू-([०-९0-9]+)\.([०-९0-9]+)\.([०-९0-9]+)", text):
            locator_list.append(".".join(
                str(int(part.translate(str.maketrans("०१२३४५६७८९", "0123456789"))))
                for part in match.groups()
            ))
        total_roots += len(locator_list)
        total_divisions += len(divisions)
        all_multi_root_divisions.extend(
            {"padaKey": key, "locator": entry["locator"], "rootSutraLocators": entry["rootSutraLocators"]}
            for entry in divisions if len(entry["rootSutraLocators"]) > 1
        )
        pages[key] = {
            "file": f"GRETILSanskrit/Ratnaprabha/{filename}",
            "title": f"ब्रह्मसूत्राणि — रत्नप्रभा — अध्यायः {str(chapter).translate(TO_DEVA)}, पादः {str(pada).translate(TO_DEVA)}",
            "url": SOURCE_URL,
            "revisionUrl": SOURCE_URL,
            "sourceRevisionId": "GRETIL-TEI-2020-07-31",
            "sourceTimestamp": SOURCE_DATE,
            "sourceSha256": SOURCE_SHA256,
            "sha256": digest_out,
            "padaKey": key,
            "sourceDivisionCount": len(divisions),
            "rootSutraLocatorOccurrences": int(record["rootSutraLocatorOccurrences"]),
            "sourceSutraLocators": locator_list,
            "sourceDivisionLocators": record["sourceDivisionLocators"],
            "coverage": (
                f"GRETIL source Pāda {key}: {len(divisions)} explicitly identified Ratnaprabhā divisions; "
                f"{len(locator_list)} unique root-sūtra locators. This 2020 TEI witness is marked not proof-read."
            ),
            "sourceExtraction": (
                "One isolated file per Pāda, assigned by the TEI's explicit Adhyāya/Pāda boundary and "
                "START BsRp locator. Root lines bearing a BBs locator retain their exact source Sanskrit "
                "and use the reader-only marker ब्रसू-chapter.pāda.sūtra for the shared gray root-sūtra style. "
                "The marker is stripped from display. IAST-to-Devanāgarī is mechanical; commentary text is not translated."
            ),
        }

    additions = {
        "schemaVersion": 1,
        "source": "GRETIL TEI: Brahmasūtra with Govindānanda's Ratnaprabhāvyākhyā",
        "sourceEdition": "GRETIL electronic TEI derived from brsgor1u.htm; the header does not identify the underlying printed edition.",
        "license": "CC BY-NC-SA 4.0",
        "licenseUrl": LICENSE_URL,
        "licenseNote": "The TEI publicationStmt explicitly declares CC BY-NC-SA 4.0 distribution. Preserve attribution, noncommercial terms, and share-alike when redistributing.",
        "attribution": "Bādarāyaṇa's Brahmasūtra with Govindānanda's Ratnaprabhāvyākhyā, described by the source as a subcommentary on Śaṅkara's Śārīrakamīmāṃsābhāṣya. GRETIL TEI data entry and contribution: members of the Sansknet Project; initial normalization: Reinhold Grünendahl; TEI normalization: Maximilian Mehner; GRETIL/SUB Göttingen.",
        "sourceUrl": SOURCE_URL,
        "sourceRevisionId": "GRETIL-TEI-2020-07-31",
        "sourceTimestamp": SOURCE_DATE,
        "sourceSha256": SOURCE_SHA256,
        "sourceQualityNote": "The GRETIL legacy header says: 'THE TEXT IS NOT PROOF-READ!' The electronic header does not identify the underlying printed edition. This is a pinned source witness, not a critical-edition claim.",
        "sourceExtraction": "The importer pins the original TEI by SHA-256; it separates all sixteen chapter/Pāda ranges using explicit source Pāda headings and the chapter/Pāda prefix of START BsRp locators. A BBs root locator is converted mechanically to the existing reader-only ब्रसू marker. No missing root or commentary passage is supplied.",
        "coverage": {
            "route": ROUTE_ID,
            "padaPages": len(pages),
            "sourceDivisionCount": total_divisions,
            "rootSutraLocatorOccurrences": total_roots,
            "distinctRootSutraLocators": total_roots,
            "padaCoverage": coverage,
            "multipleRootSutraSourceDivisions": all_multi_root_divisions,
            "completenessClaim": "The TEI contains 555 unique BBs root-sūtra locators distributed across 16 Pādas and 539 Ratnaprabhā source divisions. This locates all source root-sūtra markers but does not establish a proof-read or critical text; source transcription errors and edition-specific differences may remain.",
        },
        "routes": {
            ROUTE_ID: {
                "source": "GRETIL TEI, normalized version dated 2020-07-31",
                "sourceEdition": "GRETIL electronic TEI derived from brsgor1u.htm; underlying printed edition not identified.",
                "license": "CC BY-NC-SA 4.0",
                "licenseUrl": LICENSE_URL,
                "licenseNote": "Explicit license statement in the TEI publicationStmt: https://creativecommons.org/licenses/by-nc-sa/4.0/.",
                "attribution": "Govindānanda's Ratnaprabhā; e-text data entry and contribution by members of the Sansknet Project; normalization by Reinhold Grünendahl and Maximilian Mehner; GRETIL, SUB Göttingen.",
                "sourceUrl": SOURCE_URL,
                "sourceRevisionId": "GRETIL-TEI-2020-07-31",
                "sourceTimestamp": SOURCE_DATE,
                "sourceSha256": SOURCE_SHA256,
                "routeStatus": "pinned-source-witness-not-proofread",
                "keyDepth": 2,
                "chapterLabel": "अध्यायः",
                "chapterNumbering": "Devanāgarī",
                "padaLabel": "पादः",
                "padaNumbering": "Devanāgarī",
                "pages": pages,
            }
        },
    }
    ADDITIONS_PATH.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(pages)} isolated Ratnaprabhā Pāda files; {total_roots} unique BBs root locators in {total_divisions} source divisions.")
    print(f"Manifest: {ADDITIONS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
