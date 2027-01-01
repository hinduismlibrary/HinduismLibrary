#!/usr/bin/env python3
"""Import Advaita Śāradā (Sringeri) Kalpataru and Parimala Brahmasūtra texts.

Each Sringeri chapter page supplies one unit per adhikaraṇa (occasionally
two units for one adhikaraṇa, or a missing unit). Units are mapped to the
canonical adhikaraṇa ranges; marker lines use the exact sūtra locator when
the source unit begins with its sūtra, otherwise the adhikaraṇa's first
sūtra. Commentary text is preserved as continuous prose.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
ADDITIONS_PATH = ROOT / "Scriptures/Data/sringeri-brahma-sutra-source-additions.json"
RANGES_PATH = ROOT / "Scriptures/Data/brahma-sutra-adhikarana-ranges.json"
BASE_URL = "https://www.advaitasharada.sringeri.net"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
}
TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")
TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")

WORKS = {
    "kalpataru": {
        "prefix": "BMK",
        "editionId": "sanskrit-with-amalananda-bhashya",
        "directory": "Sringeri/Kalpataru",
        "titleDeva": "ब्रह्मसूत्राणि — कल्पतरुः",
        "workTitle": "वेदान्तकल्पतरुः (Amalānanda)",
    },
    "parimala": {
        "prefix": "PML",
        "editionId": "sanskrit-with-appayya-diksita-bhashya",
        "directory": "Sringeri/Parimala",
        "titleDeva": "ब्रह्मसूत्राणि — परिमलः",
        "workTitle": "कल्पतरुपरिमलः (Appayya Dīkṣita)",
    },
}


def fetch_page(url: str) -> tuple[str, str]:
    request = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read()
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


def clean_text(value: str) -> str:
    value = str(value or "").replace("\u00ad", "").replace("\xa0", " ")
    # The Sringeri HTML leaves stray Latin footnote/variant markers inline
    # (for example ``i``, ``b``, ``aa``). They are editorial apparatus, not
    # Sanskrit text, and the site reader would reject lines containing them.
    value = re.sub(r"[A-Za-z]+", "", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def load_ranges() -> dict[int, list[dict]]:
    payload = json.loads(RANGES_PATH.read_text(encoding="utf-8"))["ranges"]
    by_chapter: dict[int, list[dict]] = defaultdict(list)
    for key, item in payload.items():
        chapter = int(str(item["start"]).split(".")[0])
        by_chapter[chapter].append({**item, "key": key})
    for chapter in by_chapter:
        by_chapter[chapter].sort(key=lambda item: tuple(map(int, item["start"].split("."))))
    return by_chapter


def extract_units(html: str, prefix: str, chapter: int) -> tuple[list[dict], list[str]]:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main")
    if not main:
        raise RuntimeError("Sringeri page is missing main content")
    units: list[dict] = []
    preambles: list[str] = []
    for element in main.find_all(["p", "div"]):
        uid = element.get("id") or ""
        classes = element.get("class") or []
        if uid.startswith(prefix + f"_C{chapter:02d}_P"):
            text = clean_text(element.get_text(" ", strip=True))
            if text:
                preambles.append(text)
            continue
        match = re.fullmatch(prefix + rf"_C{chapter:02d}_S(\d+)_A(\d+)", uid)
        if not match or "unit" not in classes:
            continue
        text = clean_text(element.get_text(" ", strip=True))
        if text:
            units.append({
                "id": uid,
                "pada": int(match.group(1)),
                "sequence": int(match.group(2)),
                "text": text,
            })
    units.sort(key=lambda item: (item["pada"], item["sequence"]))
    return units, preambles


def leading_sutra_number(text: str) -> int | None:
    # Prefer a number immediately after the first sentence/verse marker.
    # This is only used when a Pada has a different unit count from its
    # canonical adhikaraṇa count.
    for match in re.finditer(r"([।॥])\s*([०-९0-9]+)\s*(?:[।॥]|$)", text[:260]):
        value = match.group(2).translate(TO_ASCII)
        if value.isdigit():
            return int(value)
    return None


def map_units_to_ranges(
    units: list[dict],
    ranges_by_chapter: dict[int, list[dict]],
    chapter: int,
) -> list[dict]:
    ranges = ranges_by_chapter[chapter]
    by_pada: dict[int, list[dict]] = defaultdict(list)
    for item in ranges:
        by_pada[int(str(item["start"]).split(".")[1])].append(item)
    mapped: list[dict] = []
    units_by_pada: dict[int, list[dict]] = defaultdict(list)
    for unit in units:
        units_by_pada[unit["pada"]].append(unit)
    for pada, pada_units in sorted(units_by_pada.items()):
        pada_ranges = by_pada.get(pada, [])
        if not pada_ranges:
            raise RuntimeError(f"No adhikaraṇa range for {chapter}.{pada}")
        if len(pada_units) == len(pada_ranges):
            # The source already supplies one unit per adhikaraṇa in order.
            # Printed sūtra numerals in this witness contain occasional typos;
            # when the counts agree, source order is the reliable mapping.
            for unit, item in zip(pada_units, pada_ranges):
                mapped.append({**unit, "range": item, "locator": str(item["start"])})
            continue
        next_range_index = 0
        for unit in pada_units:
            leading = leading_sutra_number(unit["text"])
            target_range = None
            target_locator = ""
            if leading is not None:
                for item in pada_ranges:
                    start = str(item["start"]).split(".")
                    end = str(item["end"]).split(".")
                    if (
                        int(start[0]) == chapter
                        and int(start[1]) == pada
                        and int(end[1]) == pada
                        and int(start[2]) <= leading <= int(end[2])
                    ):
                        target_range = item
                        start_sutra = int(str(item["start"]).split(".")[2])
                        target_locator = f"{chapter}.{pada}.{max(leading, start_sutra)}"
                        break
            if target_range is None:
                target_range = pada_ranges[min(next_range_index, len(pada_ranges) - 1)]
                target_locator = str(target_range["start"])
            while (
                next_range_index < len(pada_ranges) - 1
                and pada_ranges[next_range_index]["key"] != target_range["key"]
                and tuple(map(int, str(pada_ranges[next_range_index]["start"]).split(".")))
                < tuple(map(int, str(target_range["start"]).split(".")))
            ):
                next_range_index += 1
            if target_range["key"] == pada_ranges[next_range_index]["key"]:
                next_range_index = min(next_range_index + 1, len(pada_ranges) - 1)
            mapped.append({**unit, "range": target_range, "locator": target_locator})
    mapped.sort(key=lambda item: (item["pada"], item["sequence"]))
    return mapped


def main() -> None:
    ranges_by_chapter = load_ranges()
    routes: dict[str, dict] = {}
    for key, config in WORKS.items():
        prefix = config["prefix"]
        pages: dict[str, dict] = {}
        route_pages: dict[str, dict] = {}
        total_units = 0
        total_mapped = 0
        gaps: list[str] = []
        page_digests: dict[str, str] = {}
        for chapter in range(1, 5):
            url = f"{BASE_URL}/read/{key}/{chapter}/"
            html, digest = fetch_page(url)
            page_digests[str(chapter)] = digest
            units, preambles = extract_units(html, prefix, chapter)
            if chapter == 1 and preambles and units:
                units[0]["text"] = " ".join([*preambles, units[0]["text"]])
            mapped = map_units_to_ranges(units, ranges_by_chapter, chapter)
            total_units += len(units)
            total_mapped += len({m["locator"] for m in mapped})
            # Group mapped commentary by marker locator.
            by_loca: dict[str, list[str]] = defaultdict(list)
            used_ranges: set[str] = set()
            for item in mapped:
                locator = item["locator"]
                if re.fullmatch(r"[1-4]\.[1-4]\.\d+", locator):
                    by_loca[locator].append(item["text"])
                    used_ranges.add(item["range"]["key"])
            # Record ranges that have no source unit in this chapter.
            for item in ranges_by_chapter[chapter]:
                if item["key"] not in used_ranges:
                    gaps.append(f"{item['start']}-{item['end']}")
            for pada in range(1, 5):
                locators = sorted(
                    (loc for loc in by_loca if loc.startswith(f"{chapter}.{pada}.")),
                    key=lambda loc: int(loc.split(".")[2]),
                )
                if not locators:
                    continue
                blocks: list[str] = []
                for locator in locators:
                    blocks.append(
                        f"ब्रसू-{locator}\n" + "\n".join(by_loca[locator])
                    )
                text = "\n\n".join(blocks).strip() + "\n"
                filename = f"adhyaya-{chapter:02d}-pada-{pada:02d}.txt"
                path = ROOT / "Scriptures/Data" / config["directory"] / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                pada_key = f"{chapter}.{pada}"
                route_pages[pada_key] = {
                    "file": f"{config['directory']}/{filename}",
                    "title": f"{config['titleDeva']} — अध्यायः {chapter}, पादः {pada}",
                    "url": f"{BASE_URL}/read/{key}/{chapter}/",
                    "revisionUrl": f"{BASE_URL}/read/{key}/{chapter}/",
                    "sourcePageUrl": f"{BASE_URL}/read/{key}/{chapter}/",
                    "sourcePageSha256": digest,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "padaKey": pada_key,
                    "commentaryMarkerCount": len(locators),
                    "markerLocators": locators,
                }
        if not route_pages:
            raise RuntimeError(f"No Sringeri pages imported for {key}")
        digest_value = hashlib.sha256(json.dumps(page_digests, sort_keys=True).encode()).hexdigest()
        routes[f"brahma-sutras/{config['editionId']}"] = {
            "source": "Advaita Śāradā (Sringeri) online edition",
            "sourceEdition": config["workTitle"],
            "license": "Advaita Śāradā online reader; no separate reuse licence stated on the page",
            "attribution": f"Text from Advaita Śāradā (Śṛṅgeri), entry “{config['workTitle']}”.",
            "sourceUrl": f"{BASE_URL}/read/{key}/1/",
            "sourceRevisionId": f"Advaita Śāradā pages 1–4; aggregate SHA-256 {digest_value}",
            "sourceQualityNote": "Source text is preserved in continuous prose after removal of invisible soft-hyphen line breaks and stray Latin footnote/variant markers; units are mapped to adhikaraṇa/sūtra locators mechanically.",
            "completenessNote": (
                f"{len(route_pages)} Pāda files; {total_units} source units; "
                + (f"source gaps at {', '.join(gaps)}." if gaps else "all adhikaraṇas mapped.")
            ),
            "routeStatus": "source-not-proofread",
            "keyDepth": 2,
            "chapterLabel": "अध्यायः",
            "chapterNumbering": "Devanāgarī",
            "padaLabel": "पादः",
            "padaNumbering": "Devanāgarī",
            "pages": route_pages,
        }
        print(f"{key}: {len(route_pages)} Pāda files, {total_units} units, {total_mapped} distinct markers; gaps: {len(gaps)}")
    ADDITIONS_PATH.write_text(
        json.dumps({"schemaVersion": 1, "routes": routes}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {ADDITIONS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
