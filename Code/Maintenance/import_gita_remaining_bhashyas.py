#!/usr/bin/env python3
"""Import remaining Gītā Sanskrit commentaries from vishvAsa Markdown.

Extracts:
- Vedānta Deśika's Tātparya-candrikā blocks (vishvAsa वेङ्कटनाथः / वेदान्तदेशिकः)
- Hanumat's Paiśāca-bhāṣya blocks
- Vedānta Deśika's Gītārthasaṅgraha-rakṣā on Yāmuna's 32 stanzas

The input tree is expected to be a sparse checkout of vishvAsa/mahAbhAratam at
the pinned commit.  The generated JSON files are committed so builds do not
need network access.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
COMMIT = "a9c297444dae0f25cbe528f18cce6e0f6ce82c9d"
REPO_URL = "https://github.com/vishvAsa/mahAbhAratam"
BASE_PATH = "vyAsaH/shlokashaH/bhagavad-gItA-parva"
SOURCE_URL = f"{REPO_URL}/tree/{COMMIT}/{BASE_PATH}/sarva-prastutiH"
RAKSHA_PATH = f"{BASE_PATH}/meta/yAmuna-gItArtha-sangrahaH/sarva-prastutiH.md"
RAKSHA_URL = f"{REPO_URL}/blob/{COMMIT}/{RAKSHA_PATH}"


def clean_markdown(text: str) -> str:
    text = str(text or "").replace("\r", "").replace("\u200b", "").replace("\ufeff", "")
    text = re.sub(r"\+\+\+.*?\+\+\+", "", text, flags=re.S)
    text = text.replace("**", "")
    text = text.replace("\\[", "[").replace("\\]", "]")
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    lines = []
    for line in text.splitlines():
        line = re.sub(r"^\s*>\s?", "", line)
        line = re.sub(r"^\s*#{1,6}\s*", "", line)
        line = re.sub(r"[ \t]+", " ", line).strip()
        lines.append(line)
    text = "\n".join(lines)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return html.unescape(text).strip()


def direct_text(detail) -> str:
    fragment = copy.copy(detail)
    for nested in list(fragment.find_all(["details", "summary"])):
        nested.decompose()
    return fragment.get_text("\n", strip=True)


def detail_label(detail) -> str:
    summary = detail.find("summary", recursive=False)
    return summary.get_text(" ", strip=True) if summary else ""


def extract_sarva_prastuti(source_root: Path):
    root = source_root / BASE_PATH / "sarva-prastutiH"
    desika: dict[str, dict[str, str]] = {}
    hanumat: dict[str, dict[str, str]] = {}
    for path in sorted(root.rglob("*.md")):
        if path.name.startswith("_"):
            continue
        chapter_match = re.match(r"(\d+)_", path.parent.name)
        verse_match = re.match(r"(\d+)_", path.name)
        if not chapter_match or not verse_match:
            continue
        chapter, verse = str(int(chapter_match.group(1))), str(int(verse_match.group(1)))
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        desika_blocks: list[str] = []
        hanumat_blocks: list[str] = []
        for detail in soup.find_all("details"):
            label = detail_label(detail)
            if label in {"वेङ्कटनाथः", "वेदान्तदेशिकः"} or label.startswith(("वेङ्कटनाथः - ", "वेदान्तदेशिकः - ")):
                text = clean_markdown(direct_text(detail))
                if text and text not in desika_blocks:
                    desika_blocks.append(text)
            elif label == "हनुमत् (पैशाचभाष्यम्)":
                text = clean_markdown(direct_text(detail))
                if text and text not in hanumat_blocks:
                    hanumat_blocks.append(text)
        label = f"{chapter}.{verse}"
        if desika_blocks:
            desika.setdefault(chapter, {})[label] = "\n\n".join(desika_blocks)
        if hanumat_blocks:
            hanumat.setdefault(chapter, {})[label] = "\n\n".join(hanumat_blocks)
    return desika, hanumat


def extract_raksha(source_root: Path):
    path = source_root / BASE_PATH / "meta/yAmuna-gItArtha-sangrahaH/sarva-prastutiH.md"
    soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
    top = [detail for detail in soup.find_all("details") if not detail.find_parent("details")]
    preface_parts: list[str] = []
    comments: list[str] = []
    seen_root = False
    for detail in top:
        label = detail_label(detail)
        text = clean_markdown(direct_text(detail))
        if label == "विश्वास-प्रस्तुतिः":
            seen_root = True
        elif label == "वेङ्कटनाथार्यः" and text:
            if not seen_root:
                preface_parts.append(text)
            else:
                comments.append(text)
    if len(comments) != 33:
        raise RuntimeError(f"Expected 32 stanza commentaries plus conclusion; found {len(comments)}")
    stanzas = {str(number): {"commentary": comments[number - 1]} for number in range(1, 33)}
    return {
        "preface": "\n\n".join(preface_parts),
        "stanzas": stanzas,
        "conclusion": comments[32],
    }


def write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True, help="Local vishvAsa/mahAbhAratam checkout")
    args = parser.parse_args()
    source_root = args.source_root
    if not (source_root / BASE_PATH / "sarva-prastutiH").is_dir():
        raise SystemExit("Missing vishvAsa sarva-prastutiH tree")
    desika, hanumat = extract_sarva_prastuti(source_root)
    raksha = extract_raksha(source_root)
    common = {
        "schemaVersion": 1,
        "source": "vishvAsa/mahAbhAratam sarva-prastutiH Markdown transcription",
        "sourceCommit": COMMIT,
        "license": "Public-domain Sanskrit text; repository transcription used with attribution",
        "attribution": "Sanskrit commentary text transcribed in the vishvAsa/mahAbhAratam repository (GitHub).",
    }
    write_json(
        ROOT / "Scriptures/Data/GitaBhashyas/desika-tatparya-candrika.json",
        {
            **common,
            "commentaryId": "desika",
            "sourceEdition": "Tātparya-candrikā of Vedānta Deśika",
            "sourceUrl": SOURCE_URL,
            "sourceRevisionId": f"vishvAsa/mahAbhAratam commit {COMMIT}",
            "sourceQualityNote": "Blocks collected from vishvAsa's वेङ्कटनाथः and वेदान्तदेशिकः sections; unlisted verse units remain visible source gaps.",
            "chapters": desika,
        },
    )
    write_json(
        ROOT / "Scriptures/Data/GitaBhashyas/hanumat-paisacha-bhashya.json",
        {
            **common,
            "commentaryId": "hanumat",
            "sourceEdition": "Paiśāca-bhāṣya of Hanumat",
            "sourceUrl": SOURCE_URL,
            "sourceRevisionId": f"vishvAsa/mahAbhAratam commit {COMMIT}",
            "sourceQualityNote": "Typed witness contains 217 verse units in vishvAsa's sarva-prastutiH; unlisted verse units remain visible source gaps.",
            "completenessNote": "Partial typed witness: available blocks are preserved and absent verses remain visible source gaps rather than filled by invention.",
            "chapters": hanumat,
        },
    )
    write_json(
        ROOT / "Scriptures/Data/GitaBhashyas/desika-raksha.json",
        {
            **common,
            "commentaryId": "desika-raksha",
            "sourceEdition": "Gītārthasaṅgraha-rakṣā of Vedānta Deśika",
            "sourceUrl": RAKSHA_URL,
            "sourceRevisionId": f"vishvAsa/mahAbhAratam commit {COMMIT}",
            **raksha,
        },
    )
    print(json.dumps({
        "desikaVerses": sum(len(v) for v in desika.values()),
        "desikaCharacters": sum(len(t) for v in desika.values() for t in v.values()),
        "hanumatVerses": sum(len(v) for v in hanumat.values()),
        "hanumatCharacters": sum(len(t) for v in hanumat.values() for t in v.values()),
        "rakshaStanzas": len(raksha["stanzas"]),
        "rakshaPreface": len(raksha["preface"]),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
