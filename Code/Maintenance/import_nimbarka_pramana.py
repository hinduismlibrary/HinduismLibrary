#!/usr/bin/env python3
"""Import the Pramāṇa Nimbārka Brahmasūtra witness by Pāda.

The API supplies the Vedāntapārijātasaurabha in IAST and, separately, the
Vedāntakaustubha for a small set of matching sūtras.  This importer performs
only IAST-to-Devanāgarī transliteration; it does not translate, complete, or
silently relabel either commentary layer.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE_DIR = ROOT / "Scriptures/Data/Pramana/Nimbarka"
ADDITIONS_PATH = ROOT / "Scriptures/Data/nimbarka-pramana-source-additions.json"
API = "https://indike.org/pramana/api/segments/{}?limit=200&offset={}"
SAURABHA_PATH = "in.darsana.vedanta.brahmasutra-works.brahmasutra!nimbarka"
KAUSTUBHA_PATH = SAURABHA_PATH + "!kaustubha"
GGM_URL = "https://grantha.jiva.org/index.php?e_no=837&show=entry"
TERMS = (
    "Non-commercial reuse with credit and a link to the Gaudiya Grantha Mandira entry; "
    "the underlying work is in the public domain (Pramāṇa source terms)."
)
TO_DEVA = str.maketrans("0123456789", "०१२३४५६७८९")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import library_work_templates as templates  # noqa: E402


def fetch_segments(path: str) -> tuple[dict, list[dict], str]:
    segments: list[dict] = []
    offset = 0
    first: dict | None = None
    while True:
        url = API.format(path, offset)
        with urllib.request.urlopen(url, timeout=45) as response:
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
    """Mechanically transliterate IAST, preserving danda boundaries and numbers."""
    # The typed Pramāṇa witness repeatedly writes jṣ where the Sanskrit
    # grapheme is jñ (for example jijṣāsā, jṣāna, and pratijṣā). This is a
    # systematic transcription error, not a variant reading; normalize it
    # before IAST conversion so the published Devanāgarī is readable Sanskrit.
    value = re.sub(r"jṣ", "jñ", value, flags=re.IGNORECASE)
    parts = re.split(r"(\|\||\|)", value.replace("\r", ""))
    rendered = []
    for part in parts:
        if part == "||":
            rendered.append("॥")
        elif part == "|":
            rendered.append("।")
        elif part:
            rendered.append(templates._iast_to_devanagari(part))
    result = "".join(rendered)
    return result.translate(TO_DEVA).strip()


def collect_root_records(segments: list[dict], *, layer: str) -> dict[str, dict]:
    records: dict[str, dict] = {}
    for segment in segments:
        kind = segment.get("kind")
        loc = str(segment.get("loc") or "")
        if kind == "verse" and loc.count(".") == 2:
            if not segment.get("text"):
                raise RuntimeError(f"{layer}: root sūtra {loc} has no text")
            records[loc] = {"root": str(segment["text"]), "commentary": [], "colophon": []}
        elif kind in {"prose", "colophon"}:
            parent = str(segment.get("parent") or loc.rsplit(".p", 1)[0])
            if layer == "Kaustubha" and kind == "prose" and loc.count(".") == 2:
                parent = loc
            if layer == "Kaustubha" and parent.count(".") == 2:
                records.setdefault(parent, {"root": "", "commentary": [], "colophon": []})
            if parent not in records:
                # Non-root prose is not guessed into a nearby sūtra. It stays
                # out until a source marker provides an unambiguous parent.
                continue
            target = "colophon" if kind == "colophon" else "commentary"
            if segment.get("text"):
                records[parent][target].append(str(segment["text"]))
    return records


def render_pada(
    chapter: int,
    pada: int,
    saurabha: dict[str, dict],
    kaustubha: dict[str, dict],
) -> tuple[str, list[str], list[str]]:
    locators = [
        loc for loc in saurabha
        if tuple(map(int, loc.split(".")[:2])) == (chapter, pada)
    ]
    locators.sort(key=lambda loc: int(loc.split(".")[2]))
    if not locators:
        raise RuntimeError(f"No Saurabha source roots for Pāda {chapter}.{pada}")
    lines: list[str] = []
    kaustubha_roots: list[str] = []
    for locator in locators:
        root, prose = saurabha[locator]["root"], saurabha[locator]["commentary"]
        root_deva = deva_text(root).rstrip()
        if not root_deva.endswith(("।", "॥")):
            root_deva += " ।"
        lines.append(f"{locator.translate(TO_DEVA)} {root_deva}")
        lines.extend(deva_text(paragraph) for paragraph in prose if deva_text(paragraph))
        lines.extend(deva_text(paragraph) for paragraph in saurabha[locator]["colophon"] if deva_text(paragraph))
        extra = kaustubha.get(locator)
        if extra:
            kaustubha_roots.append(locator)
            lines.append("⟦वेदान्तकौस्तुभम्⟧")
            lines.extend(deva_text(paragraph) for paragraph in extra["commentary"] if deva_text(paragraph))
            lines.extend(deva_text(paragraph) for paragraph in extra["colophon"] if deva_text(paragraph))
    return "\n\n".join(lines).strip() + "\n", locators, kaustubha_roots


def main() -> None:
    saurabha_doc, saurabha_segments, saurabha_digest = fetch_segments(SAURABHA_PATH)
    kaustubha_doc, kaustubha_segments, kaustubha_digest = fetch_segments(KAUSTUBHA_PATH)
    if saurabha_doc.get("content_doc", {}).get("title") != "Vedāntapārijātasaurabha":
        raise RuntimeError("Unexpected Pramāṇa Saurabha record title")
    if kaustubha_doc.get("content_doc", {}).get("title") != "Vedāntakaustubha":
        raise RuntimeError("Unexpected Pramāṇa Kaustubha record title")
    if int(saurabha_doc.get("content_doc", {}).get("nseg", -1)) != 1139:
        raise RuntimeError("Unexpected Saurabha segment count")
    if int(kaustubha_doc.get("content_doc", {}).get("nseg", -1)) != 27:
        raise RuntimeError("Unexpected Kaustubha segment count")
    if saurabha_doc.get("content_doc", {}).get("credit", {}).get("url") != GGM_URL:
        raise RuntimeError("Saurabha source credit URL changed")
    if kaustubha_doc.get("content_doc", {}).get("credit", {}).get("url") != GGM_URL:
        raise RuntimeError("Kaustubha source credit URL changed")

    saurabha = collect_root_records(saurabha_segments, layer="Saurabha")
    kaustubha = collect_root_records(kaustubha_segments, layer="Kaustubha")
    if len(saurabha) != 549:
        raise RuntimeError(f"Expected 549 Saurabha root locators, found {len(saurabha)}")
    if set(kaustubha) != {f"1.1.{number}" for number in range(1, 11)}:
        raise RuntimeError(f"Kaustubha markers differ from the ten source locations: {sorted(kaustubha)}")

    pages: dict[str, dict] = {}
    totals = Counter()
    for chapter in range(1, 5):
        for pada in range(1, 5):
            key = f"{chapter}.{pada}"
            text, locators, kaustubha_roots = render_pada(chapter, pada, saurabha, kaustubha)
            filename = f"adhyaya-{chapter:02d}-pada-{pada:02d}.txt"
            path = SOURCE_DIR / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
            totals["saurabha_roots"] += len(locators)
            totals["kaustubha_roots"] += len(kaustubha_roots)
            pages[key] = {
                "file": f"Pramana/Nimbarka/{filename}",
                "title": f"ब्रह्मसूत्राणि — वेदान्तपारिजातसौरभम् — अध्यायः {str(chapter).translate(TO_DEVA)}, पादः {str(pada).translate(TO_DEVA)}",
                "url": GGM_URL,
                "revisionUrl": GGM_URL,
                "sourcePath": SAURABHA_PATH,
                "sourceContentSha256": saurabha_digest,
                "sha256": file_hash,
                "padaKey": key,
                "rootSutraLocatorOccurrences": len(locators),
                "sourceSutraLocators": locators,
                "kaustubhaRootLocators": kaustubha_roots,
                "sourceLayers": ["Vedāntapārijātasaurabha"] + (["Vedāntakaustubha"] if kaustubha_roots else []),
            }

    additions = {
        "schemaVersion": 1,
        "source": "Pramāṇa API typed Sanskrit e-text; Gaudiya Grantha Mandira source entry",
        "sourceEdition": "Vedāntapārijātasaurabha with separately marked Vedāntakaustubha segments where the source exposes them",
        "license": TERMS,
        "attribution": "Typed Sanskrit e-text from Gaudiya Grantha Mandira (Jiva Grantha Mandira), represented in the Pramāṇa API.",
        "sourceUrl": GGM_URL,
        "sourceRevisionId": f"Pramāṇa docs 9739/9740; Saurabha {saurabha_digest}; Kaustubha {kaustubha_digest}",
        "sourceExtraction": "IAST segments are mechanically transliterated into Devanāgarī. One local file is isolated per Adhyāya/Pāda. Sūtra roots retain source locators for alignment to the canonical root text; Kaustubha prose is tagged only at its ten explicit source locators.",
        "sourceQualityNote": "The typed Pramāṇa IAST witness repeatedly substitutes jṣ for jñ (for example jijṣāsā, jṣāna, and pratijṣā). The importer normalizes that systematic transcription error to jñ before transliteration; the resulting text still requires a full scholarly proofread.",
        "coverage": {
            "route": "brahma-sutras/sanskrit-with-nimbarka-bhashya",
            "saurabhaSourcePath": SAURABHA_PATH,
            "saurabhaSegments": len(saurabha_segments),
            "saurabhaRootLocators": len(saurabha),
            "kaustubhaSourcePath": KAUSTUBHA_PATH,
            "kaustubhaSegments": len(kaustubha_segments),
            "kaustubhaRootLocators": len(kaustubha),
            "padaPages": len(pages),
            "sourceContentSha256": {"saurabha": saurabha_digest, "kaustubha": kaustubha_digest},
            "completenessClaim": "All 549 root locators exposed by the Saurabha API source are included across 16 Pādas. The separate Kaustubha source provides prose at 1.1.1–1.1.10 only; no Kaustubha text is inferred for other sūtras. Source locators differ from the 555-locator canonical root witness and are aligned by root-text similarity in the shared reader.",
        },
        "routes": {
            "brahma-sutras/sanskrit-with-nimbarka-bhashya": {
                "source": "Pramāṇa API typed e-text from Gaudiya Grantha Mandira",
                "sourceEdition": "Vedāntapārijātasaurabha; separately tagged Vedāntakaustubha only where its source markers exist",
                "license": TERMS,
                "attribution": "Typed Sanskrit e-text from Gaudiya Grantha Mandira (Jiva Grantha Mandira), represented in the Pramāṇa API.",
                "sourceUrl": GGM_URL,
                "sourceRevisionId": f"Pramāṇa docs 9739/9740; Saurabha {saurabha_digest}; Kaustubha {kaustubha_digest}",
                "sourceQualityNote": "The typed Pramāṇa IAST witness repeatedly substitutes jṣ for jñ (for example jijṣāsā, jṣāna, and pratijṣā). The importer normalizes that systematic transcription error to jñ before transliteration; the resulting text still requires a full scholarly proofread.",
                "routeStatus": "source-locator-complete-not-proofread",
                "keyDepth": 2,
                "chapterLabel": "अध्यायः",
                "chapterNumbering": "Devanāgarī",
                "padaLabel": "पादः",
                "padaNumbering": "Devanāgarī",
                "pages": pages,
            }
        },
    }
    ADDITIONS_PATH.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote 16 Nimbārka Pāda files; {totals['saurabha_roots']} Saurabha and {totals['kaustubha_roots']} explicitly marked Kaustubha root locations.")
    print(f"Source hashes: Saurabha {saurabha_digest}; Kaustubha {kaustubha_digest}")
    print(f"Manifest: {ADDITIONS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
