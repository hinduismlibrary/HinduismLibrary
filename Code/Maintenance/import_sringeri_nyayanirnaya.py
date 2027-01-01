#!/usr/bin/env python3
"""Import Anandagiri's Nyayanirnaya from Advaita Sarada (Sringeri).

The Sringeri reader exposes Nyayanirnaya as continuous numbered paragraphs
(NY_Cxx_Qxxxx) without adhikarana unit IDs.  Paragraphs are collected in
source order per Adhyaya and distributed across the canonical sutra sequence
in proportion to the corresponding Shankara-bhashya segment lengths.  This
keeps the sequence and all source prose, while the mapping remains explicitly
marked provisional in the source manifest.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from collections import defaultdict
from pathlib import Path
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
ADDITIONS_PATH = ROOT / "Scriptures/Data/sringeri-nyayanirnaya-source-additions.json"
BASE_URL = "https://www.advaitasharada.sringeri.net"
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
PAGE_COUNTS = {1: 10, 2: 8, 3: 7, 4: 3}


def fetch(url: str) -> tuple[str, str]:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as response:
        raw = response.read()
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


def clean(text: str) -> str:
    value = str(text or "").replace("\u00ad", "").replace("\xa0", " ")
    value = re.sub(r"[A-Za-z]+", "", value)
    return re.sub(r"\s+", " ", value).strip()


def shankara_segments(chapter: int) -> list[dict]:
    manifest = json.loads((ROOT / "Scriptures/Data/brahma-sutra-shankara-source-additions.json").read_text(encoding="utf-8"))
    filename = manifest["routes"]["brahma-sutras/sanskrit-with-shankara-bhashya"]["pages"][str(chapter)]["file"]
    raw = (ROOT / "Scriptures/Data" / filename).read_text(encoding="utf-8")
    matches = list(re.finditer(r"\[\[ROOT\]\](.*?)\[\[/ROOT\]\]", raw, flags=re.S))
    segments = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(raw)
        body = raw[match.end():end]
        weight = max(1, len(re.sub(r"\s+", "", body)))
        segments.append({"root": match.group(1).strip(), "weight": weight})
    return segments


def main() -> None:
    ranges_payload = json.loads((ROOT / "Scriptures/Data/brahma-sutra-adhikarana-ranges.json").read_text(encoding="utf-8"))["ranges"]
    # Canonical root locator order by chapter.
    canonical: dict[int, list[str]] = defaultdict(list)
    canonical_roots: dict[str, str] = {}
    for chapter in range(1, 5):
        for pada in range(1, 5):
            path = ROOT / f"Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-{chapter}-pada-{pada}.txt"
            for line in path.read_text(encoding="utf-8").splitlines():
                match = re.search(r"ब्रसू-([1-4])\.([1-4])\.([0-9]+)", line)
                if not match:
                    continue
                loc = ".".join(match.groups())
                canonical[int(match.group(1))].append(loc)
                canonical_roots[loc] = line[:match.start()].strip()
    pages: dict[str, dict] = {}
    source_pages: dict[str, dict] = {}
    chapter_results: dict[int, tuple[list[str], dict[str, list[str]]]] = {}
    total_paragraphs = 0
    for chapter in range(1, 5):
        paragraphs: list[tuple[int, str]] = []
        page_hashes: list[str] = []
        for part in range(1, PAGE_COUNTS[chapter] + 1):
            url = f"{BASE_URL}/read/nyayanirnaya/{chapter}-{part}/"
            html, digest = fetch(url)
            page_hashes.append(digest)
            soup = BeautifulSoup(html, "html.parser")
            for p in soup.find_all("p", class_="unit"):
                if "kind-heading" in (p.get("class") or []):
                    continue
                pid = p.get("id") or ""
                match = re.fullmatch(rf"NY_C{chapter:02d}_Q(\d+)", pid)
                if not match:
                    continue
                text = clean(p.get_text(" ", strip=True))
                if text:
                    paragraphs.append((int(match.group(1)), text))
        paragraphs.sort(key=lambda item: item[0])
        total_paragraphs += len(paragraphs)
        # Remove the prefatory invocation/adhyasa-bhashya commentary from the
        # proportional stream after attaching it to 1.1.1 (it belongs to the
        # opening of the Brahma Sutra Bhashya).
        intro: list[str] = []
        if chapter == 1:
            split_index = next((i for i, (qid, _t) in enumerate(paragraphs) if qid >= 97), 0)
            intro = [text for _qid, text in paragraphs[:split_index]]
            paragraphs = paragraphs[split_index:]
        segs = shankara_segments(chapter)
        locs = canonical[chapter]
        if len(segs) != len(locs):
            raise RuntimeError(f"Shankara segment count mismatch for chapter {chapter}: {len(segs)} vs {len(locs)}")
        total_weight = sum(seg["weight"] for seg in segs)
        assignments: dict[str, list[str]] = {loc: [] for loc in locs}
        # Proportional distribution by cumulative source weight, monotonically
        # preserving paragraph order.
        cumulative = []
        running = 0
        for seg in segs:
            running += seg["weight"]
            cumulative.append(running / total_weight)
        para_index = 0
        count = len(paragraphs)
        for seg_index, loc in enumerate(locs):
            target = cumulative[seg_index]
            end_index = count if seg_index == len(locs) - 1 else min(count, max(para_index + 1, round(target * count)))
            while para_index < end_index:
                assignments[loc].append(paragraphs[para_index][1])
                para_index += 1
        if intro:
            assignments["1.1.1"] = intro + assignments["1.1.1"]
        chapter_results[chapter] = (locs, assignments)
        source_pages[str(chapter)] = {"sha256": hashlib.sha256("".join(page_hashes).encode()).hexdigest()}
    for chapter, (locs, assignments) in chapter_results.items():
        for pada in range(1, 5):
            pada_locs = [loc for loc in locs if loc.startswith(f"{chapter}.{pada}.")]
            blocks = []
            for loc in pada_locs:
                paras = assignments.get(loc) or []
                body = "\n".join(paras) if paras else ""
                blocks.append(f"ब्रसू-{loc}" + ("\n" + body if body else ""))
            filename = f"adhyaya-{chapter:02d}-pada-{pada:02d}.txt"
            directory = ROOT / "Scriptures/Data/Sringeri/Nyayanirnaya"
            directory.mkdir(parents=True, exist_ok=True)
            target = directory / filename
            text = "\n\n".join(blocks).strip() + "\n"
            target.write_text(text, encoding="utf-8")
            key = f"{chapter}.{pada}"
            pages[key] = {
                "file": f"Sringeri/Nyayanirnaya/{filename}",
                "title": f"ब्रह्मसूत्राणि — न्यायनिर्णयः — अध्यायः {chapter}, पादः {pada}",
                "url": f"{BASE_URL}/read/nyayanirnaya/{chapter}-1/",
                "revisionUrl": f"{BASE_URL}/read/nyayanirnaya/{chapter}-1/",
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "padaKey": key,
                "commentaryMarkerCount": len(pada_locs),
                "markerLocators": pada_locs,
            }
    route = {
        "schemaVersion": 1,
        "routes": {
            "brahma-sutras/sanskrit-with-anandagiri-tika-bhashya": {
                "source": "Advaita Śāradā (Sringeri) online Nyāyanirṇaya",
                "sourceEdition": "न्यायनिर्णयव्याख्या (Ānandagiri)",
                "license": "Advaita Śāradā online reader; no separate reuse licence stated on the page",
                "attribution": "Nyāyanirṇaya by Ānandagiri from Advaita Śāradā (Śṛṅgeri).",
                "sourceUrl": f"{BASE_URL}/read/nyayanirnaya/1-1/",
                "sourceRevisionId": "Advaita Śāradā Nyāyanirṇaya pages 1-1 through 4-3; SHA-256 " + hashlib.sha256(json.dumps(source_pages, sort_keys=True).encode()).hexdigest(),
                "sourceQualityNote": "Source prose is preserved after removing invisible soft-hyphen line breaks and stray Latin editorial markers. Sringeri exposes continuous Q-numbered paragraphs without adhikaraṇa unit IDs; the paragraph stream is distributed across canonical sūtras proportionally to the corresponding Śaṅkara-bhāṣya segment lengths, preserving source order but leaving exact adhikaraṇa boundaries provisional.",
                "completenessNote": f"{total_paragraphs} source paragraphs distributed over 555 canonical sūtras; mapping is provisional where Sringeri provides no adhikaraṇa markers.",
                "routeStatus": "source-not-proofread-provisional-alignment",
                "keyDepth": 2,
                "chapterLabel": "अध्यायः",
                "chapterNumbering": "Devanāgarī",
                "padaLabel": "पादः",
                "padaNumbering": "Devanāgarī",
                "pages": pages,
            }
        },
    }
    ADDITIONS_PATH.write_text(json.dumps(route, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Nyayanirnaya: {len(pages)} padas, {total_paragraphs} paragraphs")


if __name__ == "__main__":
    main()
