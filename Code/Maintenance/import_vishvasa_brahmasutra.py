#!/usr/bin/env python3
"""Import Vijnanabhikshu and Vallabha Brahma Sutra bhashyas from vishvAsa Markdown.

The source files are the ``sarva-prastutiH`` Markdown editions maintained in
the vishvAsa GitHub repositories.  Each Pāda file is converted to the shared
aligned source format: one numeric-locator root line followed by the original
commentary prose blocks from the source's nested ``मूलम्`` details.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library_work_templates as templates  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")
TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")

WORKS = {
    "vijnanabhikshu": {
        "repo": "vishvAsa/AgamaH",
        "commit": "413e0490c0457c63f1393fe3d09290c21c956ca1",
        "base": "AryaH/hinduism/branches/sAnkhyam/vijnAna-bhixuH_brahma-sUtra-bhAShyam/sarva-prastutiH",
        "manifest": "vijnanabhikshu-bhashya-source-additions.json",
        "directory": "VijnanabhikshuBhashya",
        "editionId": "sanskrit-with-vijnanabhikshu-bhashya",
        "titleDeva": "ब्रह्मसूत्राणि — विज्ञानामृतभाष्यम्",
        "sourceTitle": "Vijñānāmṛtabhāṣya of Vijñānabhikṣu",
        "attribution": "Vijñānabhikṣu's Vijñānāmṛtabhāṣya transcribed in the vishvAsa/AgamaH repository (GitHub).",
        "pramanaPath": "in.darsana.vedanta.brahmasutra-works.brahmasutra!vijnanabhiksu",
        "mapOwn": False,
    },
    "vallabha": {
        "repo": "vishvAsa/AgamaH_vaiShNavaH",
        "commit": "3316a740b52a7b9a67c22f119782e678bb7409b1",
        "base": "puShTi-mArgaH/vallabhaH/aNu-bhAShyam/sarva-prastutiH",
        "manifest": "vallabha-bhashya-source-additions.json",
        "directory": "VallabhaBhashya",
        "editionId": "sanskrit-with-vallabha-bhashya",
        "titleDeva": "ब्रह्मसूत्राणि — अणुभाष्यम्",
        "sourceTitle": "Aṇubhāṣya of Vallabha",
        "attribution": "Vallabha's Aṇubhāṣya transcribed in the vishvAsa/AgamaH_vaiShNavaH repository (GitHub).",
        "pramanaPath": "in.darsana.vedanta.brahmasutra-works.brahmasutra!vallabha",
        "mapOwn": True,
    },
}


def fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=90) as response:
        return response.read().decode("utf-8")


def normalize(value: str) -> str:
    return re.sub(r"[\s।॥ऽ“”\"'’‘()\[\]|,;:.\-–—0-9०-९]", "", value)



def pramana_segments(path: str) -> list[dict]:
    segments: list[dict] = []
    offset = 0
    while True:
        url = f"https://indike.org/pramana/api/segments/{path}?limit=200&offset={offset}"
        with urllib.request.urlopen(url, timeout=90) as response:
            payload = json.load(response)
        page = payload.get("segments") or []
        if not page:
            break
        segments.extend(page)
        offset += len(page)
        if offset >= int(payload.get("total", 0)):
            break
    return segments


def pramana_deva(text: str) -> str:
    text = re.sub(r"\s+", " ", str(text or "").replace("\r", "")).strip()
    parts = re.split(r"(\|\||\|)", text)
    rendered = []
    for part in parts:
        if part == "||":
            rendered.append("॥")
        elif part == "|":
            rendered.append("।")
        elif part:
            rendered.append(templates._iast_to_devanagari(part))
    return "".join(rendered).translate(TO_DEVA).strip()


def canonical_locators() -> set[tuple[int, int, int]]:
    locators: set[tuple[int, int, int]] = set()
    for chapter in range(1, 5):
        for pada in range(1, 5):
            path = ROOT / f"Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-{chapter}-pada-{pada}.txt"
            for match in re.finditer(r"ब्रसू-([1-4])\.([1-4])\.([0-9]+)", path.read_text(encoding="utf-8")):
                locators.add(tuple(map(int, match.groups())))
    return locators


def pramana_fallbacks(config: dict) -> dict[str, str]:
    segments = pramana_segments(config["pramanaPath"])
    mapped: dict[tuple[int, int, int], list[str]] = {}
    for segment in sorted(segments, key=lambda item: int(item.get("id") or 0)):
        text = pramana_deva(str(segment.get("text") or ""))
        if not text:
            continue
        match = re.match(r"([1-4])\.([1-4])\.([0-9]+)", str(segment.get("loc") or ""))
        if not match:
            continue
        chapter, pada, number = map(int, match.groups())
        targets: list[tuple[int, int, int]] = []
        if config.get("mapOwn") and chapter == 1 and pada == 1:
            if number == 1:
                targets = [(1, 1, 1)]
            elif number == 2:
                targets = [(1, 1, 2), (1, 1, 3)]
            else:
                targets = [(1, 1, number + 1)]
        else:
            targets = [(chapter, pada, number)]
        for target in targets:
            mapped.setdefault(target, []).append(text)
    return {".".join(map(str, key)): "\n".join(values) for key, values in mapped.items()}


def extract_sections(raw: str):
    soup_text = raw
    for match in re.finditer(r"(?m)^## ([0-9०-९]+)\.([0-9०-९]+)\.([0-9०-९]+).*?(?=^## |\Z)", soup_text, re.S):
        locator = ".".join(str(int(part.translate(TO_ASCII))) for part in match.groups())
        body = soup_text[match.end() - 0:] if False else match.group(0)
        # Remove the heading line itself.
        body = body.split("\n", 1)[1] if "\n" in body else ""
        soup = BeautifulSoup(body, "html.parser")
        root_details = soup.find("details")
        root = ""
        if root_details is not None:
            summary = root_details.find("summary", recursive=False)
            if summary is not None:
                summary.extract()
            root = " ".join(root_details.get_text(" ", strip=True).split())
        root = re.sub(r"॥\s*[0-9०-९]+\s*\.\s*[0-9०-९]+\s*\.\s*[0-9०-९]+\s*॥\s*$", "", root).strip()
        comments = []
        root_norm = normalize(root)
        for detail in soup.find_all("details"):
            summary = detail.find("summary", recursive=False)
            if summary is None or summary.get_text(" ", strip=True) != "मूलम्":
                continue
            summary.extract()
            text = " ".join(detail.get_text(" ", strip=True).split())
            if text and normalize(text) != root_norm:
                comments.append(text)
        yield locator, root, comments


def main() -> None:
    for key, config in WORKS.items():
        source_dir = ROOT / "Scriptures/Data" / config["directory"]
        source_dir.mkdir(parents=True, exist_ok=True)
        pages: dict[str, dict] = {}
        total_roots = 0
        total_commentary = 0
        canonical = canonical_locators()
        fallbacks = pramana_fallbacks(config)
        for chapter in range(1, 5):
            for pada in range(1, 5):
                path = f"{config['base']}/{chapter:02d}/{pada:02d}.md"
                url = f"https://raw.githubusercontent.com/{config['repo']}/{config['commit']}/{path}"
                raw = fetch(url)
                sections = list(extract_sections(raw))
                if not sections:
                    raise RuntimeError(f"No sections for {key} {chapter}.{pada}")
                records: dict[str, dict] = {}
                for locator, root, comments in sections:
                    records[locator] = {"root": root, "comments": list(comments)}
                for target in sorted(canonical):
                    if target[0] != chapter or target[1] != pada:
                        continue
                    key_loc = ".".join(map(str, target))
                    record = records.setdefault(key_loc, {"root": "", "comments": []})
                    if not record["comments"] and key_loc in fallbacks:
                        record["comments"].append(fallbacks[key_loc])
                ordered_keys = sorted(records, key=lambda value: tuple(int(x) for x in value.split(".")))
                out: list[str] = []
                locators: list[str] = []
                for locator in ordered_keys:
                    record = records[locator]
                    root = record["root"]
                    comments = record["comments"]
                    locators.append(locator)
                    if root:
                        if not root.endswith(("।", "॥")):
                            root += " ।"
                        out.append(f"{locator.translate(TO_DEVA)} {root}")
                    else:
                        out.append(locator.translate(TO_DEVA))
                    for comment in comments:
                        out.append(comment)
                    if root:
                        total_roots += 1
                    if comments:
                        total_commentary += 1
                text = "\n\n".join(out).strip() + "\n"
                filename = f"adhyaya-{chapter:02d}-pada-{pada:02d}.txt"
                target = source_dir / filename
                target.write_text(text, encoding="utf-8")
                key_pada = f"{chapter}.{pada}"
                pages[key_pada] = {
                    "file": f"{config['directory']}/{filename}",
                    "title": f"{config['titleDeva']} — अध्यायः {chapter}, पादः {pada}",
                    "url": f"https://github.com/{config['repo']}/blob/{config['commit']}/{path}",
                    "revisionUrl": f"https://github.com/{config['repo']}/blob/{config['commit']}/{path}",
                    "sourcePath": path,
                    "sourceContentSha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                    "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                    "padaKey": key_pada,
                    "rootSutraLocatorOccurrences": len(locators),
                    "sourceSutraLocators": locators,
                }
        route = {
            "schemaVersion": 1,
            "routes": {
                f"brahma-sutras/{config['editionId']}": {
                    "source": f"{config['repo']} sarva-prastutiH Markdown transcription",
                    "sourceEdition": config["sourceTitle"],
                    "license": "Public-domain Sanskrit text; repository transcription used with attribution",
                    "attribution": config["attribution"],
                    "sourceUrl": f"https://github.com/{config['repo']}",
                    "sourceRevisionId": f"{config['repo']} commit {config['commit']}",
                    "sourceQualityNote": "Text converted from the repository's sarva-prastutiH Markdown; the source is not proofread and its locator coverage is partial. Available commentary blocks are preserved and absent sections remain visible as source gaps.",
                    "completenessNote": "Partial typed witness: unlisted sections are preserved as source gaps rather than filled by invention.",
                    "routeStatus": "partial-source",
                    "keyDepth": 2,
                    "chapterLabel": "अध्यायः",
                    "chapterNumbering": "Devanāgarī",
                    "padaLabel": "पादः",
                    "padaNumbering": "Devanāgarī",
                    "pages": pages,
                }
            },
        }
        manifest = ROOT / "Scriptures/Data" / config["manifest"]
        manifest.write_text(json.dumps(route, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{key}: {len(pages)} padas, {total_roots} root locators, {total_commentary} with commentary")


if __name__ == "__main__":
    main()
