"""Import the GRETIL Bṛhaspatismṛti Vyavahāra-kāṇḍa as Devanāgarī chapters."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.request import urlopen
from xml.etree import ElementTree as ET

import library_work_templates as templates


ROOT = Path(__file__).resolve().parents[2]
SOURCE_URL = "https://gretil.sub.uni-goettingen.de/gretil/corpustei/sa_bRhaspatismRti-vyavahArakANDa.xml"
SOURCE_SHA256 = "3ae580e16b5c5cfb2283282378a65ed37a1e186f5b2c7ba11d342bf4e4533e51"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NS = {"tei": "http://www.tei-c.org/ns/1.0"}
OUTPUT = ROOT / "Scriptures/Data/GRETILSanskrit"
ADDITIONS = ROOT / "Scriptures/Data/brhaspati-source-additions.json"


def dev_number(value: int) -> str:
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def deva_line(source: str, *, last: bool, locator: str = "") -> str:
    source = re.sub(r"\s+", " ", source.strip())
    mark = "॥" if source.endswith("//") else "।" if source.endswith("/") else ""
    source = source.rstrip("/").rstrip()
    rendered = templates._iast_to_devanagari(source)
    if re.search(r"[A-Za-z]", rendered):
        raise ValueError(f"Unconverted Latin text in source line: {source!r}")
    if last and locator:
        return rendered + " ॥" + locator + "॥"
    if mark and not last:
        return rendered + " ।"
    return rendered


def main() -> None:
    source_bytes = urlopen(SOURCE_URL, timeout=30).read()
    source_digest = hashlib.sha256(source_bytes).hexdigest()
    if source_digest != SOURCE_SHA256:
        raise RuntimeError(f"GRETIL source changed: {source_digest}")

    root = ET.fromstring(source_bytes)
    licence = root.find(".//tei:licence", NS)
    if licence is None or licence.attrib.get("target") != LICENSE_URL:
        raise RuntimeError("The GRETIL source no longer declares CC BY-NC-SA 4.0.")

    kandas = root.findall(".//tei:body//tei:div[@type='kāṇḍa']", NS)
    if len(kandas) != 1:
        raise RuntimeError(f"Expected one Vyavahāra-kāṇḍa, found {len(kandas)}.")

    by_chapter: dict[int, list[tuple[int, list[str]]]] = {}
    terminal: list[str] = []
    unrecognized: list[str] = []
    for group in kandas[0].findall("tei:lg", NS):
        group_id = group.attrib.get(f"{{{XML_NS}}}id", "")
        match = re.fullmatch(r"BrhS_1\.(\d+)\.(\d+)", group_id)
        lines = ["".join(line.itertext()).strip() for line in group.findall("tei:l", NS)]
        if not lines:
            unrecognized.append(group_id or "(no id)")
            continue
        if match:
            chapter, verse = (int(value) for value in match.groups())
            by_chapter.setdefault(chapter, []).append((verse, lines))
        elif group_id == "BrhS_1.end":
            terminal = lines
        elif re.fullmatch(r"Brh_1\.\d+\.\d+", group_id):
            # GRETIL also embeds separately identified parallel Bṛhaspati
            # fragments. Keep this route to the reconstructed BrhS sequence.
            continue
        else:
            unrecognized.append(group_id or "(no id)")

    if unrecognized:
        raise RuntimeError(f"Unrecognized GRETIL text groups: {unrecognized}")
    if sorted(by_chapter) != list(range(1, 30)):
        raise RuntimeError(f"Unexpected chapter sequence: {sorted(by_chapter)}")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    page_records: dict[str, dict[str, object]] = {}
    total_verses = 0
    for chapter in range(1, 30):
        verses = sorted(by_chapter[chapter], key=lambda item: item[0])
        if len({verse for verse, _ in verses}) != len(verses):
            raise RuntimeError(f"Duplicate verse IDs in chapter {chapter}.")
        rendered_verses = []
        for verse, lines in verses:
            locator = f"{dev_number(chapter)}.{dev_number(verse)}"
            rendered_lines = [
                deva_line(line, last=index == len(lines) - 1, locator=locator if index == len(lines) - 1 else "")
                for index, line in enumerate(lines)
            ]
            rendered_verses.append("\n".join(rendered_lines))
        if chapter == 29 and terminal:
            rendered_verses.append("\n".join(deva_line(line, last=index == len(terminal) - 1) for index, line in enumerate(terminal)))
        file_name = f"brhaspati-vyavahara-chapter-{chapter:02d}.txt"
        output_path = OUTPUT / file_name
        output_path.write_text("\n\n".join(rendered_verses).strip() + "\n", encoding="utf-8")
        content = output_path.read_bytes()
        page_records[str(chapter)] = {
            "file": f"GRETILSanskrit/{file_name}",
            "title": f"Bṛhaspatismṛti, Vyavahāra-kāṇḍa, chapter {chapter}",
            "url": f"{SOURCE_URL}#BrhS_1.{chapter}.1",
            "sha256": hashlib.sha256(content).hexdigest(),
        }
        total_verses += len(verses)

    additions = {
        "source": "GRETIL",
        "license": "CC BY-NC-SA 4.0",
        "routes": {
            "brhaspati/sanskrit-text": {
                "source": "GRETIL",
                "sourceHtmlUrl": SOURCE_URL,
                "sourceSha256": SOURCE_SHA256,
                "sourceTimestamp": "2020-07-31",
                "attribution": "K. V. Rangaswami Aiyangar (ed.), Bṛhaspatismṛti (Reconstructed), Gaekwad's Oriental Series 85 (1941); TEI transcription by Yasuke Ikari and Akihiko Akamatsu, GRETIL.",
                "license": "CC BY-NC-SA 4.0",
                "licenseUrl": LICENSE_URL,
                "pages": page_records,
            }
        },
        "coverage": {
            "work": "Bṛhaspatismṛti, reconstructed Vyavahāra-kāṇḍa",
            "chapters": 29,
            "numberedVerseGroups": total_verses,
            "terminalUnnumberedGroup": bool(terminal),
            "displayScript": "Devanāgarī",
        },
    }
    ADDITIONS.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(page_records)} chapters and {total_verses} numbered verse groups.")


if __name__ == "__main__":
    main()
