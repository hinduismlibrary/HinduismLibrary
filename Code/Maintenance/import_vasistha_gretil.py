"""Import Vāsiṣṭha Dharmasūtra chapters 22–30 from the pinned GRETIL TEI.

Chapters 1–21 remain the existing Sanskrit Wikisource witness. This importer
adds only the nine missing chapters and renders GRETIL's declared input
conventions (period-delimited compounds, caret-delimited external sandhi, and
parenthesized verbal roots) as clean Devanāgarī reading text.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree as ET

import library_work_templates as templates


ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = "https://gretil.sub.uni-goettingen.de/gretil/corpustei/sa_vAsiSThadharmasUtra.xml"
SOURCE_SHA256 = "6b1d87ac44e385831fb0a36a92142173168c141570667b2f658c1eb268c7ee34"
SOURCE_DATE = "2020-07-31"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
LICENSE = "CC BY-NC-SA 4.0"
NS = {"tei": "http://www.tei-c.org/ns/1.0"}
OUTPUT = ROOT / "Scriptures/Data/GRETILSanskrit"
ADDITIONS = ROOT / "Scriptures/Data/vasistha-gretil-source-additions.json"
BASE_ADDITIONS = ROOT / "Scriptures/Data/smriti-source-additions.json"
SOURCE_SNAPSHOT = "GRETILSanskrit/sa_vAsiSThadharmasUtra.xml"
BASE_ROUTE = "vasistha/sanskrit-text"


def local_name(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def corrected_text(element: ET.Element) -> str:
    """Return TEI text, choosing a normalized <reg> within <choice>."""
    if local_name(element) == "choice":
        children = list(element)
        chosen = next((child for child in children if local_name(child) in {"reg", "corr", "expan"}), None)
        if chosen is None:
            chosen = next((child for child in children if local_name(child) in {"orig", "sic", "abbr"}), None)
        if chosen is not None:
            return corrected_text(chosen)
    pieces = [element.text or ""]
    for child in list(element):
        pieces.append(corrected_text(child))
        pieces.append(child.tail or "")
    return "".join(pieces)


def devanagari_number(value: int) -> str:
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def render_source_paragraph(source: str) -> str:
    """Render GRETIL's documented transcription conventions, without roots."""
    source = re.sub(r"\{[^}]*\}", " ", source)  # apparatus/variant note
    source = re.sub(r"\[[^\]]*\]", " ", source)  # editorial supplement
    source = re.sub(r"\([^)]*\)", " ", source)  # verbal-root/chandas notes
    source = re.sub(r"\s+", " ", source).strip()
    marker_match = re.search(r"([|/]+)\s*$", source)
    marker = "॥" if marker_match and len(marker_match.group(1)) > 1 else "।" if marker_match else ""
    if marker_match:
        source = source[:marker_match.start()].rstrip()

    # GRETIL's header defines periods as compound separators and ^ as a
    # decomposed external-sandhi boundary. Keep those boundaries legible by
    # spacing ^ and joining compound members at periods; do not reconstruct
    # unprovided sandhi forms.
    source = source.replace("^", " ").replace(".", "")
    source = re.sub(r"\s+", " ", source).strip()
    # In this source, word-final -s is the decomposed visarga form.
    source = re.sub(r"s(?=\s|$)", "ḥ", source)
    rendered = templates._iast_to_devanagari(source)
    if re.search(r"[A-Za-z]", rendered):
        raise ValueError(f"Unconverted Latin text in Vāsiṣṭha output: {source!r} → {rendered!r}")
    return (rendered + (" " + marker if marker else "")).strip()


def validate_source(source_bytes: bytes) -> tuple[ET.Element, dict[int, list[tuple[int, str]]]]:
    digest = hashlib.sha256(source_bytes).hexdigest()
    if digest != SOURCE_SHA256:
        raise RuntimeError(f"GRETIL source changed: {digest}")
    root = ET.fromstring(source_bytes)
    title = root.find(".//tei:titleStmt/tei:title", NS)
    if title is None or "Vāsiṣṭhadharmasūtra" not in " ".join("".join(title.itertext()).split()):
        raise RuntimeError("Pinned source title is not Vāsiṣṭhadharmasūtra.")
    licence = root.find(".//tei:publicationStmt/tei:availability/tei:licence", NS)
    if licence is None or licence.attrib.get("target") != LICENSE_URL:
        raise RuntimeError("GRETIL no longer declares CC BY-NC-SA 4.0.")
    date = root.find(".//tei:publicationStmt/tei:date", NS)
    if date is None or date.attrib.get("when-iso") != SOURCE_DATE:
        raise RuntimeError("GRETIL publication date does not match the pinned 2020-07-31 source.")
    source_desc = root.find(".//tei:sourceDesc/tei:bibl", NS)
    if source_desc is None or "Bombay Sanskrit and Prakrit Series 23" not in " ".join("".join(source_desc.itertext()).split()):
        raise RuntimeError("GRETIL bibliographic description no longer identifies BSS 23.")

    base = json.loads(BASE_ADDITIONS.read_text(encoding="utf-8"))
    existing_route = base.get("routes", {}).get(BASE_ROUTE, {})
    existing_pages = existing_route.get("pages", {})
    if set(existing_pages) != {str(number) for number in range(1, 22)}:
        raise RuntimeError("The existing Wikisource Vāsiṣṭha route no longer contains exactly chapters 1–21.")

    paragraphs: dict[int, list[tuple[int, str]]] = defaultdict(list)
    for element in root.findall(".//tei:text/tei:body/tei:p", NS):
        source = re.sub(r"\s+", " ", corrected_text(element)).strip()
        match = re.match(r"Va\.(\d+)\.(\d+)\s+(.+)$", source)
        if not match:
            continue
        chapter, unit = int(match.group(1)), int(match.group(2))
        if 22 <= chapter <= 30:
            paragraphs[chapter].append((unit, match.group(3)))

    if sorted(paragraphs) != list(range(22, 31)):
        raise RuntimeError(f"Expected source chapters 22–30, found {sorted(paragraphs)}.")
    for chapter in range(22, 31):
        unit_numbers = sorted({unit for unit, _ in paragraphs[chapter]})
        if not unit_numbers or unit_numbers[0] != 1:
            raise RuntimeError(f"Unexpected source locators in chapter {chapter}: {unit_numbers}.")
    return root, paragraphs


def main() -> None:
    source_bytes = urlopen(SOURCE_URL, timeout=30).read()
    _root, paragraphs = validate_source(source_bytes)
    base = json.loads(BASE_ADDITIONS.read_text(encoding="utf-8"))
    existing_route = base["routes"][BASE_ROUTE]
    existing_pages = existing_route["pages"]
    existing_source_url = (
        existing_pages.get("1", {}).get("revisionUrl")
        or existing_pages.get("1", {}).get("url")
        or "https://sa.wikisource.org/wiki/वसिष्ठस्मृतिः"
    )

    OUTPUT.mkdir(parents=True, exist_ok=True)
    (ROOT / "Scriptures/Data" / SOURCE_SNAPSHOT).write_bytes(source_bytes)
    page_records: dict[str, dict[str, object]] = {}
    for chapter in range(22, 31):
        rendered = [render_source_paragraph(source) for _unit, source in paragraphs[chapter]]
        if not rendered or any(not text for text in rendered):
            raise RuntimeError(f"Empty source paragraph in chapter {chapter}.")
        filename = f"vasistha-dharmasutra-chapter-{chapter:02d}.txt"
        path = OUTPUT / filename
        path.write_text("\n\n".join(rendered).strip() + "\n", encoding="utf-8")
        content = path.read_bytes()
        if not re.search(r"[\u0900-\u097f]", content.decode("utf-8")):
            raise RuntimeError(f"Chapter {chapter} output has no Devanāgarī content.")
        page_records[str(chapter)] = {
            "file": f"GRETILSanskrit/{filename}",
            "title": f"वसिष्ठधर्मसूत्रम्, अध्यायः {devanagari_number(chapter)}",
            "url": f"{SOURCE_URL}#Va.{chapter}.1",
            "sha256": hashlib.sha256(content).hexdigest(),
            "sourceSha256": SOURCE_SHA256,
            "sourceTimestamp": SOURCE_DATE,
            "sourceSnapshotFile": SOURCE_SNAPSHOT,
            "attribution": (
                "Vāsiṣṭhadharmasūtra, Bombay Sanskrit and Prakrit Series 23; input by M. Fushimi, "
                "checked by F. Enomoto; normalization and TEI conversion by GRETIL, SUB Göttingen."
            ),
            "license": LICENSE,
            "licenseUrl": LICENSE_URL,
        }

    if set(existing_pages) & set(page_records):
        raise RuntimeError("Refusing to overwrite an existing Wikisource chapter.")
    additions = {
        "source": "GRETIL Vāsiṣṭhadharmasūtra TEI; chapters 22–30 only",
        "sourceHtmlUrl": SOURCE_URL,
        "sourceSha256": SOURCE_SHA256,
        "sourceTimestamp": SOURCE_DATE,
        "sourceSnapshot": {
            "file": SOURCE_SNAPSHOT,
            "url": SOURCE_URL,
            "sha256": SOURCE_SHA256,
            "date": SOURCE_DATE,
        },
        "attribution": (
            "Vāsiṣṭhadharmasūtra, Bombay Sanskrit and Prakrit Series 23; input by M. Fushimi, "
            "checked by F. Enomoto; normalization and TEI conversion by GRETIL, SUB Göttingen."
        ),
        "license": LICENSE,
        "licenseUrl": LICENSE_URL,
        "routes": {
            BASE_ROUTE: {
                "source": "GRETIL (chapters 22–30; chapters 1–21 remain Sanskrit Wikisource)",
                "sourceHtmlUrl": SOURCE_URL,
                "sourceSha256": SOURCE_SHA256,
                "sourceTimestamp": SOURCE_DATE,
                "attribution": (
                    "Vāsiṣṭhadharmasūtra, Bombay Sanskrit and Prakrit Series 23; input by M. Fushimi, "
                    "checked by F. Enomoto; normalization and TEI conversion by GRETIL, SUB Göttingen."
                ),
                "sourceCredits": [
                    {
                        "source": "Sanskrit Wikisource (chapters 1–21)",
                        "sourceHtmlUrl": existing_source_url,
                        "attribution": "Existing Devanāgarī witness for chapters 1–21.",
                        "license": existing_route.get(
                            "license", "CC BY-SA 4.0 / GFDL as displayed by the source page"
                        ),
                        "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/deed.en",
                    },
                    {
                        "source": "GRETIL (chapters 22–30)",
                        "sourceHtmlUrl": SOURCE_URL,
                        "attribution": (
                            "Vāsiṣṭhadharmasūtra, Bombay Sanskrit and Prakrit Series 23; input by M. Fushimi, "
                            "checked by F. Enomoto; normalization and TEI conversion by GRETIL, SUB Göttingen."
                        ),
                        "license": LICENSE,
                        "licenseUrl": LICENSE_URL,
                    },
                ],
                "license": LICENSE,
                "licenseUrl": LICENSE_URL,
                "pages": page_records,
            }
        },
        "coverage": {
            "work": "Vāsiṣṭhadharmasūtra",
            "addedChapters": list(range(22, 31)),
            "preservedWikisourceChapters": list(range(1, 22)),
            "displayScript": "Devanāgarī",
        },
    }
    ADDITIONS.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("Wrote Vāsiṣṭha Dharmasūtra chapters 22–30; existing chapters 1–21 were not changed.")


if __name__ == "__main__":
    main()
