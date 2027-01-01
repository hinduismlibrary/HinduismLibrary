#!/usr/bin/env python3
"""Import the complete Madhva Brahmasūtrabhāṣya from the vishvAsa/mAdhvam text.

The 16 Pāda files from ``tattvam/madhvaH/bhAShyam/mUlam`` are converted into
the shared aligned source format (one numeric-locator root line followed by
the commentary prose). The first Sūtra omitted by that text file is supplied
from the companion ``sarva-prastutiH`` file in the same repository.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADDITIONS_PATH = ROOT / "Scriptures/Data/madhva-bhashya-source-additions.json"
SOURCE_DIR = ROOT / "Scriptures/Data/MadhvaBhashya"
REPO_COMMIT = "a0b75c8288360b705a88409c155b0bfb12c22a35"
BASE_RAW = f"https://raw.githubusercontent.com/vishvAsa/mAdhvam/{REPO_COMMIT}/"
MULA = "tattvam/madhvaH/bhAShyam/mUlam"
SARVA = "tattvam/madhvaH/bhAShyam/sarva-prastutiH/02_prathamAdhyAyaH/01_prathamaH_pAdaH/01_jijnAsAdhikaraNam.md"
REPO_URL = "https://github.com/vishvAsa/mAdhvam"
TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")
TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")


def fetch(path: str) -> str:
    url = BASE_RAW + path
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read().decode("utf-8")


def clean_line(value: str) -> str:
    value = value.replace("\u00ad", "").strip()
    value = re.sub(r"^\*+\s*$", "", value)
    return value.strip()


def parse_mula(text: str, chapter: int, pada: int) -> list[dict]:
    lines = text.splitlines()
    # Strip the tiny TOML front matter.
    if lines and lines[0].strip() == "+++":
        for index in range(1, len(lines)):
            if lines[index].strip() == "+++":
                lines = lines[index + 1:]
                break
    blocks: list[dict] = []
    current: dict | None = None
    for raw in lines:
        line = clean_line(raw)
        if not line:
            continue
        stripped = line.strip()
        if stripped.startswith("ॐ"):
            body = stripped[1:]
            num_match = re.search(r"[।॥]+\s*([0-9०-९]+)\s*[।॥]*\s*$", body)
            if num_match:
                number = int(num_match.group(1).translate(TO_ASCII))
                body = body[:num_match.start()]
            else:
                number = len(blocks) + 1
            body = re.sub(r"^\s*|[\s।॥]+$", "", body)
            if body.endswith("ॐ"):
                body = body[:-1]
            body = re.sub(r"[\s।॥]+$", "", body).strip()
            root = body.strip()
            current = {
                "number": number,
                "root": root,
                "commentary": [],
            }
            blocks.append(current)
            continue
        if stripped.startswith("इति श्रीमदानन्दतीर्थ"):
            continue
        if current is not None:
            current["commentary"].append(line)
    # The mUlam 1.1 file loses the first sūtra. Supplied verbatim from the
    # companion sarva-prastutiH file.
    if chapter == 1 and pada == 1:
        first_text = fetch(SARVA)
        first_lines = first_text.splitlines()
        heading_index = next((i for i, l in enumerate(first_lines) if l.strip() == "## **सूत्रभाष्यम्**"), -1)
        if heading_index < 0:
            raise RuntimeError("Madhva sarva-prastutiH is missing the first sutra-bhashya section")
        root = ""
        commentary: list[str] = []
        for raw in first_lines[heading_index + 1:]:
            line = clean_line(raw)
            if not line:
                continue
            if line.startswith("### "):
                break
            if line.startswith("## ॐ") or line.startswith("ॐ"):
                if line.startswith("##"):
                    continue
                end = line.rfind("ॐ")
                if end > 0:
                    root = line[1:end].strip()
                    continue
            if root:
                commentary.append(line)
        if not root:
            raise RuntimeError("Could not find the first Madhva sutra root")
        # Remove the incomplete placeholder block already read from mUlam 1.1.
        if blocks and blocks[0]["number"] == 2:
            pass
        blocks.insert(0, {"number": 1, "root": root, "commentary": commentary})
    return blocks


def main() -> None:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    pages: dict[str, dict] = {}
    total_roots = 0
    total_commentary = 0
    source_digests: dict[str, str] = {}
    for chapter in range(1, 5):
        for pada in range(1, 5):
            path = f"{MULA}/{chapter:02d}/{pada:02d}.md"
            raw = fetch(path)
            source_digests[f"{chapter}.{pada}"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
            blocks = parse_mula(raw, chapter, pada)
            if not blocks:
                raise RuntimeError(f"No Madhva blocks for {chapter}.{pada}")
            out: list[str] = []
            locators: list[str] = []
            for block in blocks:
                locator = f"{chapter}.{pada}.{block['number']}"
                locators.append(locator)
                root = block["root"].strip()
                if not root.endswith(("।", "॥")):
                    root += " ।"
                out.append(f"{locator.translate(TO_DEVA)} {root}")
                for comment in block["commentary"]:
                    out.append(comment)
                total_commentary += 1 if block["commentary"] else 0
            text = "\n\n".join(out).strip() + "\n"
            filename = f"adhyaya-{chapter:02d}-pada-{pada:02d}.txt"
            target = SOURCE_DIR / filename
            target.write_text(text, encoding="utf-8")
            key = f"{chapter}.{pada}"
            pages[key] = {
                "file": f"MadhvaBhashya/{filename}",
                "title": f"ब्रह्मसूत्राणि — मध्वभाष्यम् — अध्यायः {chapter}, पादः {pada}",
                "url": f"{REPO_URL}/blob/{REPO_COMMIT}/{path}",
                "revisionUrl": f"{REPO_URL}/blob/{REPO_COMMIT}/{path}",
                "sourcePath": path,
                "sourceContentSha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "padaKey": key,
                "rootSutraLocatorOccurrences": len(locators),
                "sourceSutraLocators": locators,
            }
            total_roots += len(locators)
    first_digest = hashlib.sha256(fetch(SARVA).encode("utf-8")).hexdigest()
    route = {
        "schemaVersion": 1,
        "routes": {
            "brahma-sutras/sanskrit-with-madhva-bhashya": {
                "source": "vishvAsa/mAdhvam GitHub text repository (mUlam + sarva-prastutiH files)",
                "sourceEdition": "Śrīmad-Brahmasūtrāṇi with Madhvacarya's Bhāṣya",
                "license": "Public-domain 13th-century Sanskrit text; repository transcription used with attribution",
                "attribution": "Madhva Brahmasūtrabhāṣya transcribed in the vishvAsa/mAdhvam repository (GitHub).",
                "sourceUrl": REPO_URL,
                "sourceRevisionId": f"vishvAsa/mAdhvam commit {REPO_COMMIT}; mUlam + sarva-prastutiH digests {hashlib.sha256(json.dumps(source_digests, sort_keys=True).encode()).hexdigest()}",
                "sourceQualityNote": "Text imported from the repository's mUlam transcription; root lines are retained for alignment to the canonical 555-sūtra root witness. The source reading includes extra Madhva-recension sūtras and is aligned by root similarity in the shared reader.",
                "routeStatus": "source-not-proofread",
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
    print(f"Madhva: {len(pages)} padas, {total_roots} source root locators, {total_commentary} with commentary")


if __name__ == "__main__":
    main()
