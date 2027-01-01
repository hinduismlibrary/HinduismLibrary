#!/usr/bin/env python3
"""Import Baladeva Vidyābhūṣaṇa's Govindabhāṣya from the vishvAsa text repository.

The 16 Pāda Markdown files are converted into the shared aligned source
format: an explicit root-locator line followed by the commentary prose. The
source files include a few extra or shifted locators; they are retained and
the browser reader aligns them to the canonical 555-sūtra root witness by root
text similarity.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADDITIONS_PATH = ROOT / "Scriptures/Data/baladeva-bhashya-source-additions.json"
SOURCE_DIR = ROOT / "Scriptures/Data/BaladevaBhashya"
COMMIT = "3316a740b52a7b9a67c22f119782e678bb7409b1"
REPO_URL = "https://github.com/vishvAsa/AgamaH_vaiShNavaH"
BASE_RAW = f"https://raw.githubusercontent.com/vishvAsa/AgamaH_vaiShNavaH/{COMMIT}/" + "rAgAnuga-bhakti-parAH/tattvam/bala-deva-vidyA-bhUShaNaH/govinda-bhAShyam/"
TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")
TO_ASCII = str.maketrans("०१२३४५६७८९", "0123456789")


def fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=90) as response:
        return response.read().decode("utf-8")


def normalize_root(value: str) -> str:
    value = re.sub(r"[\s।॥ऽ“”\"'’‘()\[\]|,;:.\-–—0-9०-९]", "", value)
    return value


def similarity(a: str, b: str) -> float:
    a = normalize_root(a)
    b = normalize_root(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return 1.0 - previous[-1] / max(len(a), len(b))


def load_canonical_roots() -> dict[str, str]:
    roots: dict[str, str] = {}
    for chapter in range(1, 5):
        for pada in range(1, 5):
            path = ROOT / f"Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-{chapter}-pada-{pada}.txt"
            for line in path.read_text(encoding="utf-8").splitlines():
                match = re.search(r"ब्रसू-([1-4])\.([1-4])\.([0-9]+)", line)
                if not match:
                    continue
                locator = ".".join(match.groups())
                root = line[:match.start()].strip()
                roots[locator] = root
    return roots


def clean_line(line: str) -> str:
    line = line.replace("\u00ad", "").strip()
    line = re.sub(r"^\s*(?:>\s*)+", "", line)
    line = re.sub(r"^\s*#+\s*", "", line)
    line = line.replace("**", "").replace("__", "")
    line = re.sub(r"^\s*[-*]\s+", "", line)
    return line.strip()


def parse_markdown(text: str, chapter: int, pada: int, canonical_roots: dict[str, str]) -> list[dict]:
    # Strip TOML front matter and the chapter/pada title line.
    lines = text.splitlines()
    if lines and lines[0].strip() == "+++":
        for index in range(1, len(lines)):
            if lines[index].strip() == "+++":
                lines = lines[index + 1:]
                break
    cleaned_lines = [re.sub(r"\*+", "", line).strip() for line in lines]
    marker_rows = []
    for index, plain in enumerate(cleaned_lines):
        match = re.match(
            r"^(?:#+\s*|>\s*)?॥\s*([0-9०-९]+)\.([0-9०-९]+)\.([0-9०-९]+)\s*॥\s*(.*)$",
            plain,
        )
        if not match:
            continue
        locator = ".".join(str(int(part.translate(TO_ASCII))) for part in match.groups()[:3])
        marker_rows.append((index, locator, match.group(4).strip()))
    blocks: list[dict] = []
    preamble_rows = lines[: marker_rows[0][0]] if marker_rows else []
    for position, (line_index, locator, trailing_root) in enumerate(marker_rows):
        next_index = marker_rows[position + 1][0] if position + 1 < len(marker_rows) else len(lines)
        block_lines = list(lines[line_index + 1 : next_index])
        if trailing_root:
            block_lines.insert(0, trailing_root)
        blocks.append({"locator": locator, "lines": block_lines})
    if blocks and preamble_rows:
        blocks[0]["lines"] = preamble_rows + [""] + blocks[0]["lines"]
    return blocks


def render_block(block: dict, canonical_roots: dict[str, str]) -> tuple[str, str]:
    locator = block["locator"]
    canonical_root = canonical_roots.get(locator, "")
    raw_lines = block["lines"]
    # Find the line that carries the sūtra root, using the canonical root text
    # as a guide. Formatting-only lines and citation lines are ignored.
    candidates: list[tuple[float, int, str]] = []
    for index, raw in enumerate(raw_lines):
        cleaned = clean_line(raw)
        if not cleaned or len(cleaned) > 280:
            continue
        if cleaned.startswith(("**", "[", "|")) and "*" in raw:
            cleaned = clean_line(raw)
        if canonical_root:
            score = similarity(cleaned, canonical_root)
            if score >= 0.58:
                candidates.append((score, index, cleaned))
    root_line_index = -1
    source_root = ""
    if candidates:
        score, root_line_index, source_root = max(candidates, key=lambda item: item[0])
    # Bold/blockquote marker inline in a commentary paragraph.
    prose_lines = [line for idx, line in enumerate(raw_lines) if idx != root_line_index]
    # Remove standalone markdown footnote definitions.
    prose = []
    for raw in prose_lines:
        cleaned = clean_line(raw)
        if not cleaned:
            continue
        if re.match(r"^\[\^[^\]]+\]:", cleaned):
            continue
        if cleaned in {"—ओ)०(ओ—", "--ओ)०(ओ--", "-ओ)०(ओ-"}:
            continue
        prose.append(cleaned)
    root = source_root or canonical_root
    return locator, root, "\n".join(prose)


def main() -> None:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    canonical_roots = load_canonical_roots()
    pages: dict[str, dict] = {}
    total_roots = 0
    total_commentary = 0
    for chapter in range(1, 5):
        for pada in range(1, 5):
            url = BASE_RAW + f"{chapter}/{pada}.md"
            raw = fetch(url)
            blocks = parse_markdown(raw, chapter, pada, canonical_roots)
            if not blocks:
                raise RuntimeError(f"No Govindabhāṣya blocks for {chapter}.{pada}")
            out: list[str] = []
            locators: list[str] = []
            for block in blocks:
                locator, root, prose = render_block(block, canonical_roots)
                if not re.fullmatch(r"[1-4]\.[1-4]\.[0-9]+", locator):
                    continue
                if chapter * 100 + pada != int(locator.split(".")[0]) * 100 + int(locator.split(".")[1]):
                    continue
                locators.append(locator)
                head = f"{locator.translate(TO_DEVA)} {root}".strip()
                if root and not root.endswith(("।", "॥")):
                    head += " ।"
                out.append(head)
                if prose:
                    out.append(prose)
                    total_commentary += 1
                total_roots += 1
            text = "\n\n".join(out).strip() + "\n"
            filename = f"adhyaya-{chapter:02d}-pada-{pada:02d}.txt"
            target = SOURCE_DIR / filename
            target.write_text(text, encoding="utf-8")
            key = f"{chapter}.{pada}"
            pages[key] = {
                "file": f"BaladevaBhashya/{filename}",
                "title": f"ब्रह्मसूत्राणि — गोविन्दभाष्यम् — अध्यायः {chapter}, पादः {pada}",
                "url": f"{REPO_URL}/blob/{COMMIT}/rAgAnuga-bhakti-parAH/tattvam/bala-deva-vidyA-bhUShaNaH/govinda-bhAShyam/{chapter}/{pada}.md",
                "revisionUrl": f"{REPO_URL}/blob/{COMMIT}/rAgAnuga-bhakti-parAH/tattvam/bala-deva-vidyA-bhUShaNaH/govinda-bhAShyam/{chapter}/{pada}.md",
                "sourcePath": f"rAgAnuga-bhakti-parAH/tattvam/bala-deva-vidyA-bhUShaNaH/govinda-bhAShyam/{chapter}/{pada}.md",
                "sourceContentSha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                "padaKey": key,
                "rootSutraLocatorOccurrences": sum(1 for loc in locators if loc in canonical_roots),
                "sourceSutraLocators": locators,
            }
    route = {
        "schemaVersion": 1,
        "routes": {
            "brahma-sutras/sanskrit-with-baladeva-bhashya": {
                "source": "vishvAsa/AgamaH_vaiShNavaH Govindabhāṣya per-pāda Markdown transcription",
                "sourceEdition": "Govindabhāṣya of Baladeva Vidyābhūṣaṇa",
                "license": "Public-domain Sanskrit text; typed transcription used with attribution",
                "attribution": "Baladeva Vidyābhūṣaṇa's Govindabhāṣya transcribed in the vishvAsa/AgamaH_vaiShNavaH repository (GitHub).",
                "sourceUrl": REPO_URL,
                "sourceRevisionId": f"vishvAsa/AgamaH_vaiShNavaH commit {COMMIT}",
                "sourceQualityNote": "Text converted from the repository's per-pāda Govindabhāṣya Markdown; the source uses its own extra/shifted sūtra locators in a few Pādas, retained for alignment to the canonical root witness.",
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
    print(f"Baladeva: {len(pages)} padas, {total_roots} source root locators, {total_commentary} with commentary")


if __name__ == "__main__":
    main()
