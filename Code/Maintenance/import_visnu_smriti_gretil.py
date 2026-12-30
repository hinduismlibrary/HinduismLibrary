"""Import the GRETIL Viṣṇusmṛti base text as 100 Devanāgarī chapter files.

The GRETIL witness is from an edition that includes Nandapaṇḍita's
Keśavavaijayantī, but this TEI file contains the mūla and sandhi-analysis
notes only. The importer deliberately excludes those notes and does not claim
to import the commentary.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree as ET

import library_work_templates as templates


ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = "https://gretil.sub.uni-goettingen.de/gretil/corpustei/sa_viSNusmRti.xml"
SOURCE_SHA256 = "3358f65cc7421572dc8f16eb52aa3885121ddc14d6ff6f26a617885d2694fd28"
SOURCE_DATE = "2020-01-23"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
LICENSE = "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International (CC BY-NC-SA 4.0)"
NS = {"tei": "http://www.tei-c.org/ns/1.0"}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
OUTPUT = ROOT / "Scriptures/Data/GRETILSanskrit"
ADDITIONS = ROOT / "Scriptures/Data/visnu-smriti-gretil-source-additions.json"


def deva_number(value: int) -> str:
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def local_name(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def corrected_text(element: ET.Element) -> str:
    """Return TEI text, choosing corr over orig inside <choice> elements."""
    if local_name(element) == "choice":
        children = list(element)
        chosen = next((child for child in children if local_name(child) in {"corr", "reg", "expan"}), None)
        if chosen is None:
            chosen = next((child for child in children if local_name(child) in {"orig", "sic", "abbr"}), None)
        if chosen is not None:
            return corrected_text(chosen)
    pieces = [element.text or ""]
    for child in list(element):
        pieces.append(corrected_text(child))
        pieces.append(child.tail or "")
    return "".join(pieces)


def source_lines(element: ET.Element) -> list[str]:
    if local_name(element) == "lg":
        lines = [corrected_text(line) for line in element.findall("tei:l", NS)]
        if not lines:
            raise ValueError(f"GRETIL verse group {element.attrib.get(XML_ID, '(no xml:id)')} has no <l> lines.")
    else:
        lines = [corrected_text(element)]
    result = [re.sub(r"\s+", " ", line).strip() for line in lines]
    if not result or any(not line for line in result):
        raise ValueError(f"GRETIL text unit {element.attrib.get(XML_ID, '(no xml:id)')} is empty.")
    return result


def deva_line(source: str, *, last: bool, locator: str) -> str:
    source = re.sub(r"\s+", " ", source.strip())
    marker_match = re.search(r"([|/]+)\s*$", source)
    marker = "॥" if marker_match and len(marker_match.group(1)) > 1 else "।" if marker_match else ""
    if marker_match:
        source = source[:marker_match.start()].rstrip()
    # GRETIL uses vertical bars as daṇḍa markers; convert any internal ones as
    # well, so no Latin punctuation leaks into the Devanāgarī edition.
    source = source.replace("||", "॥").replace("|", "।").replace("//", "॥").replace("/", "।")
    rendered = templates._iast_to_devanagari(source)
    if re.search(r"[A-Za-z]", rendered):
        raise ValueError(f"Unconverted Latin text in Viṣṇusmṛti output: {source!r} → {rendered!r}")
    if last:
        return rendered.rstrip(" ।॥") + " ॥" + locator + "॥"
    return rendered.rstrip(" ।॥") + (" " + marker if marker else "")


def validate_source(source_bytes: bytes) -> tuple[ET.Element, list[ET.Element]]:
    digest = hashlib.sha256(source_bytes).hexdigest()
    if digest != SOURCE_SHA256:
        raise RuntimeError(f"GRETIL source changed: {digest}")
    root = ET.fromstring(source_bytes)
    licence = root.find(".//tei:publicationStmt/tei:availability/tei:licence", NS)
    if licence is None or licence.attrib.get("target") != LICENSE_URL:
        raise RuntimeError("GRETIL no longer declares CC BY-NC-SA 4.0 for this source.")
    date = root.find(".//tei:publicationStmt/tei:date", NS)
    if date is None or date.attrib.get("when-iso") != SOURCE_DATE:
        raise RuntimeError("GRETIL publication date does not match the pinned 2020-01-23 source.")
    edition = root.find(".//tei:sourceDesc//tei:title", NS)
    edition_title = " ".join("".join(edition.itertext()).split()) if edition is not None else ""
    if "Keśavavaijayantī of Nandapaṇḍita" not in edition_title:
        raise RuntimeError("GRETIL bibliographic description no longer identifies Nandapaṇḍita's edition.")

    chapters = root.findall(".//tei:text/tei:body/tei:div[@type='adhyāya']", NS)
    if [chapter.get("n") for chapter in chapters] != [str(number) for number in range(1, 101)]:
        raise RuntimeError("Expected exactly Viṣṇusmṛti adhyāyas 1–100 in source order.")

    # GRETIL's notes are explicitly analysis/sandhi notes; they are not the
    # commentary. Import only direct mūla p/lg elements and reject other
    # structured commentary containers rather than guessing.
    commentary_like = []
    for element in root.findall(".//tei:text/tei:body//*[@type]", NS):
        kind = (element.get("type") or "").casefold()
        if kind in {"commentary", "bhashya", "bhāṣya", "ṭīkā", "tika"}:
            commentary_like.append((local_name(element), kind))
    if commentary_like:
        raise RuntimeError(f"Unexpected commentary structures need explicit review: {commentary_like[:10]}")
    notes = root.findall(".//tei:text/tei:body//tei:note", NS)
    if any(note.get("type") != "analysis" for note in notes):
        raise RuntimeError("Unexpected non-analysis notes could be commentary; refusing to import.")
    return root, chapters


def chapter_content(chapter: ET.Element, chapter_number: int) -> tuple[str, list[str]]:
    units: list[tuple[str, list[str]]] = []
    for element in list(chapter):
        if local_name(element) not in {"p", "lg"}:
            continue
        source_id = element.attrib.get(XML_ID, "")
        match = re.fullmatch(r"ViS_(\d+)\.(\d+)", source_id)
        if not match or int(match.group(1)) != chapter_number:
            raise ValueError(f"Unexpected Viṣṇusmṛti source ID in chapter {chapter_number}: {source_id!r}")
        units.append((source_id, source_lines(element)))
    if not units:
        raise ValueError(f"GRETIL chapter {chapter_number} has no mūla text units.")

    # Preserve source order and every XML mūla node. GRETIL repeats ViS_48.6
    # for a following prose close; group that adjacent pair under one marker.
    grouped: list[tuple[str, list[str]]] = []
    for source_id, lines in units:
        if grouped and grouped[-1][0] == source_id:
            grouped[-1][1].extend(lines)
        else:
            grouped.append((source_id, list(lines)))
    ids = [source_id for source_id, _ in grouped]
    duplicates = [source_id for source_id, count in Counter(ids).items() if count > 1]
    if duplicates:
        raise ValueError(f"Non-adjacent duplicate source IDs in chapter {chapter_number}: {duplicates}")

    blocks = []
    for source_id, lines in grouped:
        _, verse = (int(value) for value in re.fullmatch(r"ViS_(\d+)\.(\d+)", source_id).groups())
        locator = f"{deva_number(chapter_number)}.{deva_number(verse)}"
        rendered = [
            deva_line(line, last=index == len(lines) - 1, locator=locator)
            for index, line in enumerate(lines)
        ]
        blocks.append("\n".join(rendered))
    content = "\n\n".join(blocks).strip() + "\n"
    if re.search(r"[A-Za-z]", content):
        raise ValueError(f"Latin text remains in Viṣṇusmṛti chapter {chapter_number} output.")
    if not re.search(r"[\u0900-\u097f]", content):
        raise ValueError(f"No Devanāgarī text found in Viṣṇusmṛti chapter {chapter_number} output.")
    return content, ids


def main() -> None:
    source_bytes = urlopen(SOURCE_URL, timeout=30).read()
    _, chapters = validate_source(source_bytes)

    # Validate all content in memory before touching outputs. A bad chapter or
    # Latin residue leaves no partial import on disk.
    rendered_chapters: dict[int, tuple[str, list[str]]] = {}
    for chapter_number, chapter in enumerate(chapters, 1):
        rendered_chapters[chapter_number] = chapter_content(chapter, chapter_number)

    OUTPUT.mkdir(parents=True, exist_ok=True)
    page_records: dict[str, dict[str, object]] = {}
    contents_units = []
    for chapter_number, (content, source_ids) in rendered_chapters.items():
        file_name = f"visnu-smriti-chapter-{chapter_number:03d}.txt"
        output_path = OUTPUT / file_name
        output_path.write_text(content, encoding="utf-8")
        page_key = f"gretText.{chapter_number}"
        source_coverage = (
            f"GRETIL Viṣṇusmṛti adhyāya {chapter_number}; direct mūla p/lg elements with IDs "
            f"{source_ids[0]}–{source_ids[-1]} in source order."
        )
        if chapter_number == 48:
            source_coverage += " The adjacent repeated ViS_48.6 source ID is grouped once under its source locator."
        page_records[page_key] = {
            "file": f"GRETILSanskrit/{file_name}",
            "title": f"विष्णुस्मृतिः/अध्यायः {deva_number(chapter_number)}",
            "url": f"{SOURCE_URL}#ViS_{chapter_number}.1",
            "revisionUrl": SOURCE_URL,
            "revisionId": f"GRETIL-{SOURCE_DATE}-sha256-{SOURCE_SHA256}",
            "sourceTimestamp": SOURCE_DATE,
            "sourceSha256": SOURCE_SHA256,
            "sha256": hashlib.sha256(output_path.read_bytes()).hexdigest(),
            "license": LICENSE,
            "licenseUrl": LICENSE_URL,
            "attribution": "V. Krishnamacharya (ed.), Viṣṇusmṛti with Nandapaṇḍita's Keśavavaijayantī, Adyar Library Series 93, vols. 1–2 (1964); TEI data entry I. Shima, collation T. Hayashi, normalization Reinhold Grünendahl and Maximilian Mehner; GRETIL / SUB Göttingen. This import renders the mūla text only.",
            "sourceCoverage": source_coverage,
            "sourceExtraction": "TEI body mūla elements only; <note type=analysis> sandhi-analysis/padaccheda notes excluded. Source text rendered from IAST to Devanāgarī; no commentary or translation is included.",
        }
        contents_units.append({
            "id": str(chapter_number),
            "label": f"अध्यायः {deva_number(chapter_number)}",
            "page": page_key,
            "sourceTitle": f"विष्णुस्मृतिः/अध्यायः {deva_number(chapter_number)}",
        })

    additions = {
        "schemaVersion": 1,
        "source": "GRETIL Viṣṇusmṛti TEI (mūla text only)",
        "license": LICENSE,
        "licenseUrl": LICENSE_URL,
        "attribution": "V. Krishnamacharya (ed.), Viṣṇusmṛti with Nandapaṇḍita's Keśavavaijayantī, Adyar Library Series 93, vols. 1–2 (1964); TEI data entry I. Shima, collation T. Hayashi, normalization Reinhold Grünendahl and Maximilian Mehner; GRETIL / SUB Göttingen.",
        "sourceSnapshot": {
            "url": SOURCE_URL,
            "sha256": SOURCE_SHA256,
            "date": SOURCE_DATE,
            "revisionId": f"GRETIL-{SOURCE_DATE}-sha256-{SOURCE_SHA256}",
        },
        "commentaryStatus": "The TEI bibliographic source names Nandapaṇḍita's Keśavavaijayantī edition, but the body contains no bhāṣya divisions. Its note type=analysis entries are sandhi-analysis/padaccheda notes. No commentary is imported or represented as present.",
        "coverage": {
            "work": "Viṣṇusmṛti mūla",
            "chapterCount": 100,
            "chapters": "1–100",
            "displayScript": "Devanāgarī",
            "sourceGaps": [
                "The source skips verse ID ViS_37.35, ViS_66.15, and ViS_71.92.",
                "The source repeats ViS_48.6 for an adjacent prose close; both XML mūla nodes are preserved under one locator.",
            ],
        },
        "routes": {
            "visnu/sanskrit-text": {
                "source": "GRETIL Viṣṇusmṛti TEI (mūla text only)",
                "sourceHtmlUrl": SOURCE_URL,
                "sourceSha256": SOURCE_SHA256,
                "sourceTimestamp": SOURCE_DATE,
                "attribution": "V. Krishnamacharya (ed.), Viṣṇusmṛti with Nandapaṇḍita's Keśavavaijayantī, Adyar Library Series 93, vols. 1–2 (1964); TEI data entry I. Shima, collation T. Hayashi, normalization Reinhold Grünendahl and Maximilian Mehner; GRETIL / SUB Göttingen. Mūla text only; no commentary imported.",
                "license": LICENSE,
                "licenseUrl": LICENSE_URL,
                "sourceDivisionByOutlineId": {"adhyayas": "gretText"},
                "contents": [{"id": "gretText", "label": "अध्यायाः", "units": contents_units}],
                "pages": page_records,
            }
        },
    }
    ADDITIONS.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(page_records)} Viṣṇusmṛti mūla chapters from the pinned GRETIL TEI; no Nandapaṇḍita commentary was imported.")


if __name__ == "__main__":
    main()
