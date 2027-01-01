#!/usr/bin/env python3
"""Import Pramāṇa (indike.org) Brahmasūtra commentary witnesses by Pāda.

The importer preserves the Pramāṇa segment texts as mechanically
transliterated Devanāgarī and marks each commentary group with an explicit
``ब्रसू-<locator>`` anchor. Root text shown by the reader comes from the
canonical root witness; source root text is retained in the file when the
Pramāṇa segment supplies it.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADDITIONS_PATH = ROOT / "Scriptures/Data/indike-brahma-sutra-source-additions.json"
API = "https://indike.org/pramana/api/segments/{}?limit=200&offset={}"
BASE_URL = "https://indike.org/pramana/"
TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library_work_templates as templates  # noqa: E402

WORKS = {
    "bhaskara": {
        "sourcePath": "in.darsana.vedanta.brahmasutra-works.brahmasutra!bhaskara",
        "editionId": "sanskrit-with-bhaskara-bhashya",
        "directory": "Pramana/Bhaskara",
        "titleDeva": "ब्रह्मसूत्राणि — भास्करभाष्यम्",
        "workTitle": "Brahmasūtrabhāṣya of Bhāskara",
        "rootTextInSource": False,
    },
    "madhva": {
        "sourcePath": "in.darsana.vedanta.brahmasutra-works.brahmasutra!madhva",
        "editionId": "sanskrit-with-madhva-bhashya",
        "directory": "Pramana/Madhva",
        "titleDeva": "ब्रह्मसूत्राणि — मध्वभाष्यम्",
        "workTitle": "Brahmasūtrabhāṣya of Madhva",
        "rootTextInSource": True,
    },
    "srikantha": {
        "sourcePath": "in.darsana.vedanta.brahmasutra-works.brahmasutra!srikantha",
        "editionId": "sanskrit-with-srikantha-bhashya",
        "directory": "Pramana/Srikantha",
        "titleDeva": "ब्रह्मसूत्राणि — शैवभाष्यम्",
        "workTitle": "Brahmasūtrabhāṣya of Śrīkaṇṭha (Śaivabhāṣya)",
        "rootTextInSource": False,
    },
    "sripati": {
        "sourcePath": "in.darsana.vedanta.brahmasutra-works.brahmasutra!sripati",
        "editionId": "sanskrit-with-sripati-bhashya",
        "directory": "Pramana/Sripati",
        "titleDeva": "ब्रह्मसूत्राणि — श्रीकरभाष्यम्",
        "workTitle": "Śrīkarabhāṣya",
        "rootTextInSource": True,
    },
}


def fetch_segments(path: str) -> tuple[dict, list[dict], str]:
    segments: list[dict] = []
    offset = 0
    first: dict | None = None
    while True:
        url = API.format(path, offset)
        with urllib.request.urlopen(url, timeout=60) as response:
            payload = json.load(response)
        if first is None:
            first = payload
        page = payload.get("segments") or []
        if not page:
            break
        segments.extend(page)
        offset += len(page)
        if offset >= int(payload.get("total", 0)):
            break
    if first is None:
        raise RuntimeError(f"Pramāṇa returned no response for {path}")
    if len(segments) != int(first.get("total", -1)):
        raise RuntimeError(f"Incomplete Pramāṇa pagination for {path}: {len(segments)} / {first.get('total')}")
    digest = hashlib.sha256(
        json.dumps(segments, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return first, segments, digest


def deva_text(value: str) -> str:
    value = re.sub(r"\s+", " ", str(value or "").replace("\r", "")).strip()
    parts = re.split(r"(\|\||\|)", value)
    rendered = []
    for part in parts:
        if part == "||":
            rendered.append("॥")
        elif part == "|":
            rendered.append("।")
        elif part:
            rendered.append(templates._iast_to_devanagari(part))
    return "".join(rendered).translate(TO_DEVA).strip()


def collect_entries(segments: list[dict], root_in_source: bool) -> dict[str, dict]:
    entries: dict[str, dict] = defaultdict(lambda: {"root": "", "commentary": []})
    seen_locs: set[str] = set()
    for segment in segments:
        loc = str(segment.get("loc") or "")
        parent = str(segment.get("parent") or "")
        text = str(segment.get("text") or "").strip()
        root_match = re.fullmatch(r"([1-4])\.([1-4])\.(\d+)", loc)
        if root_match:
            seen_locs.add(loc)
            kind = str(segment.get("kind") or "")
            if kind in {"sutra", "verse"} and text:
                entries[loc]["root"] = text
            elif text and kind in {"prose", "para", "colophon", "section", "chapter"}:
                entries[loc]["commentary"].append(text)
            continue
        if parent and re.fullmatch(r"[1-4]\.[1-4]\.\d+", parent):
            seen_locs.add(parent)
            if text:
                entries[parent]["commentary"].append(text)
            continue
        # Some Pramāṇa sources use dotted prose children (x.y.z.1 etc.).
        match = re.match(r"^([1-4]\.[1-4]\.\d+)(?:\.|$)", loc)
        if match:
            seen_locs.add(match.group(1))
            if text:
                entries[match.group(1)]["commentary"].append(text)
    # Keep only structurally valid locators that actually occur in the source.
    return {loc: entries[loc] for loc in seen_locs if loc in entries}


def render_file(entries: dict[str, dict], chapter: int, pada: int) -> tuple[str, list[str], int]:
    locators = sorted(
        (loc for loc in entries if tuple(map(int, loc.split(".")[:2])) == (chapter, pada)),
        key=lambda loc: int(loc.split(".")[2]),
    )
    if not locators:
        return "", [], 0
    blocks: list[str] = []
    for locator in locators:
        record = entries[locator]
        root = deva_text(record["root"]) if record["root"] else ""
        if record["root"] and not re.search(r"[।॥]$", root):
            root += " ।"
        marker = f"ब्रसू-{locator}"
        head = f"{root} {marker}".strip() if root else marker
        prose = "\n".join(deva_text(part) for part in record["commentary"] if deva_text(part))
        blocks.append(head + (("\n" + prose) if prose else ""))
    text = "\n\n".join(blocks).strip() + "\n"
    return text, locators, sum(1 for loc in locators if entries[loc]["commentary"])


def main() -> None:
    routes: dict[str, dict] = {}
    for key, config in WORKS.items():
        doc, segments, digest = fetch_segments(config["sourcePath"])
        content_doc = doc.get("content_doc") or {}
        if content_doc.get("title") != config["workTitle"]:
            raise RuntimeError(f"Unexpected Pramāṇa title for {key}: {content_doc.get('title')!r}")
        entries = collect_entries(segments, config["rootTextInSource"])
        pages: dict[str, dict] = {}
        total_roots = 0
        total_commentary = 0
        available_padas: list[str] = []
        for chapter in range(1, 5):
            for pada in range(1, 5):
                key_pada = f"{chapter}.{pada}"
                text, locators, commentary_count = render_file(entries, chapter, pada)
                if not text:
                    continue
                filename = f"adhyaya-{chapter:02d}-pada-{pada:02d}.txt"
                path = ROOT / "Scriptures/Data" / config["directory"] / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text, encoding="utf-8")
                pages[key_pada] = {
                    "file": f"{config['directory']}/{filename}",
                    "title": f"{config['titleDeva']} — अध्यायः {chapter}, पादः {pada}",
                    "url": BASE_URL + config["sourcePath"],
                    "revisionUrl": BASE_URL + config["sourcePath"],
                    "sourcePath": config["sourcePath"],
                    "sourceContentSha256": digest,
                    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                    "padaKey": key_pada,
                    "rootSutraLocatorOccurrences": len(locators),
                    "sourceSutraLocators": locators,
                    "commentaryLocatorOccurrences": commentary_count,
                }
                available_padas.append(key_pada)
                total_roots += len(locators)
                total_commentary += commentary_count
        if not pages:
            raise RuntimeError(f"No Pramāṇa pages imported for {key}")
        source_url = BASE_URL + config["sourcePath"]
        completeness = (
            "The Pramāṇa entry exposes a partial typed witness; every available marker is preserved "
            "and absent sūtras/locators remain visible as gaps rather than being invented."
            if content_doc.get("status") == "partial"
            else "All Pramāṇa root-locator groups present in this entry are preserved."
        )
        routes[f"brahma-sutras/{config['editionId']}"] = {
            "source": f"Pramāṇa API typed Sanskrit e-text ({config['workTitle']})",
            "sourceEdition": config["workTitle"],
            "license": "Pramāṇa open-data source terms (see source page); underlying printed edition public domain unless the source page says otherwise",
            "attribution": f"Typed Sanskrit e-text from Pramāṇa (indike.org), entry “{config['workTitle']}”.",
            "sourceUrl": source_url,
            "sourceRevisionId": f"Pramāṇa API content SHA-256 {digest}",
            "sourceQualityNote": "Mechanical IAST-to-Devanāgarī transliteration of Pramāṇa segments; not proofread.",
            "completenessNote": completeness,
            "routeStatus": "partial-source" if content_doc.get("status") == "partial" else "source-not-proofread",
            "keyDepth": 2,
            "chapterLabel": "अध्यायः",
            "chapterNumbering": "Devanāgarī",
            "padaLabel": "पादः",
            "padaNumbering": "Devanāgarī",
            "pages": pages,
        }
        print(
            f"{key}: {len(pages)} Pāda files; {total_roots} root locators, "
            f"{total_commentary} with commentary; Pādas {', '.join(available_padas)}"
        )
    ADDITIONS_PATH.write_text(
        json.dumps({"schemaVersion": 1, "routes": routes}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {ADDITIONS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
