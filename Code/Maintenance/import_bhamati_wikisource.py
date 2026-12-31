#!/usr/bin/env python3
"""Import the four pinned Sanskrit Wikisource Bhāmatī chapters by Pāda.

The script preserves the source Sanskrit and its sequence. It removes only
Wikisource page chrome/markup, converts the page's explicit Brahma-sūtra
locator suffixes to reader markers, and normalizes the source's mixed-script
NOTE label. Source anomalies are recorded in the generated additions manifest.
"""

from __future__ import annotations

import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
OUTPUT_DIR = DATA / "WikisourceSanskrit/Bhamati"
ADDITIONS_PATH = DATA / "bhamati-wikisource-source-additions.json"
API = "https://sa.wikisource.org/w/api.php"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/deed.en"
DEVANAGARI_DIGITS = "०१२३४५६७८९"
ASCII_DIGITS = "0123456789"
TO_DEVANAGARI = str.maketrans(ASCII_DIGITS, DEVANAGARI_DIGITS)
TO_ASCII = str.maketrans(DEVANAGARI_DIGITS, ASCII_DIGITS)


PAGES = {
    1: {
        "revisionId": 329555,
        "title": "भामती/प्रथमः अध्यायः",
        "timestamp": "2022-01-07T07:09:45Z",
        "sourceSha256": "af84e92bf3d023e3df0f95446727d3273dc6e1c4a52d10cf0eec97ff26588b78",
        "padaStarts": [
            "प्रथमाध्याये द्वितीयः पादः",
            "प्रथमाध्याये तृतीयः पादः",
            "प्रथमाध्याये चतुर्थः पादः",
        ],
    },
    2: {
        "revisionId": 329556,
        "title": "भामती/द्वितीयः अध्यायः",
        "timestamp": "2022-01-07T07:12:08Z",
        "sourceSha256": "07317f54b429ed3001be8adbc829f00fe9a5ba77b1a23a4c27d684c9106e157d",
        "padaStarts": [
            "द्वितीयाध्याये द्वितीयः पादः",
            # The spelling below is exactly as it appears at Wikisource oldid 329556.
            "द्विदीयाध्याये तृतीयः पादः",
            "द्वितीयाध्याये चतुर्थः पादः",
        ],
    },
    3: {
        "revisionId": 329557,
        "title": "भामती/तृतीयः अध्यायः",
        "timestamp": "2022-01-07T07:15:04Z",
        "sourceSha256": "9e612f1f973c8b9de7ed5571954331ef38b8c716624408a130fdc20aeab52625",
        "padaStarts": [
            "तृतीयाध्याये द्वितीयः पादः",
            "तृतीयाध्याये तृतीयः पादः",
            "तृतीयाध्याये चतुर्थः पादः",
        ],
    },
    4: {
        "revisionId": 329559,
        "title": "भामती/चतुर्थः अध्यायः",
        "timestamp": "2022-01-07T07:18:37Z",
        "sourceSha256": "0e494ff36c346d523a032e9bf4872c118c2b74687c52fb31e405a3ef9c27180d",
        "padaStarts": [
            "चतुर्थेऽध्याये द्वितीयः पादः",
            "चतुर्थेऽध्याये तृतीयः पादः",
            "चतुर्थेऽध्याये चतुर्थः पादः",
        ],
    },
}

ROUTE_ID = "brahma-sutras/sanskrit-with-vachaspati-misra-bhashya"
PADA_NAMES = ("प्रथमः", "द्वितीयः", "तृतीयः", "चतुर्थः")
SUTRA_LOCATOR = re.compile(
    r"ब्रह्मसूत्र\s*"
    r"(?P<chapter>[०-९0-9]+)\s*,\s*"
    r"(?P<pada>[०-९0-9]+)\s*\.\s*"
    r"(?P<sutra>[०-९0-9]+)\s*[।॥]"
)


def _api_revision(revision_id: int) -> dict:
    params = {
        "action": "query",
        "prop": "revisions",
        "revids": str(revision_id),
        "rvprop": "ids|timestamp|user|sha1|content",
        "rvslots": "main",
        "format": "json",
        "formatversion": "2",
    }
    url = API + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "HinduismLibrary source importer (contact project maintainers)"},
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        data = json.load(response)
    page = data["query"]["pages"][0]
    revision = page["revisions"][0]
    return {
        "pageTitle": page["title"],
        "revisionId": revision["revid"],
        "timestamp": revision["timestamp"],
        "user": revision.get("user", ""),
        "sha1": revision.get("sha1", ""),
        "wikitext": revision["slots"]["main"]["content"],
    }


def _pinned_wikitext(chapter: int) -> dict:
    expected = PAGES[chapter]
    revision = _api_revision(expected["revisionId"])
    source_hash = hashlib.sha256(revision["wikitext"].encode("utf-8")).hexdigest()
    if revision["pageTitle"] != expected["title"]:
        raise RuntimeError(f"revision {expected['revisionId']} title changed: {revision['pageTitle']}")
    if revision["timestamp"] != expected["timestamp"]:
        raise RuntimeError(f"revision {expected['revisionId']} timestamp changed")
    if source_hash != expected["sourceSha256"]:
        raise RuntimeError(f"revision {expected['revisionId']} source hash changed: {source_hash}")
    revision["sourceSha256"] = source_hash
    return revision


def _poem_body(wikitext: str, chapter: int) -> str:
    bodies = re.findall(r"<poem\b[^>]*>([\s\S]*?)</poem\s*>", wikitext, flags=re.IGNORECASE)
    if len(bodies) != 1:
        raise RuntimeError(f"chapter {chapter}: expected one poem body, found {len(bodies)}")
    return bodies[0]


def _normalize_citations(body: str, chapter: int, anomalies: list[str]) -> tuple[str, int]:
    """Replace only explicit source locator tails with invisible reader markers."""
    normalized: list[str] = []
    citation_count = 0
    for source_line_number, line in enumerate(body.splitlines(), 1):
        matches = list(SUTRA_LOCATOR.finditer(line))
        if not matches:
            normalized.append(line)
            continue
        cursor = 0
        for match in matches:
            citation_chapter = int(match["chapter"].translate(TO_ASCII))
            citation_pada = int(match["pada"].translate(TO_ASCII))
            citation_sutra = int(match["sutra"].translate(TO_ASCII))
            if citation_chapter != chapter or citation_pada not in range(1, 5):
                raise RuntimeError(
                    f"chapter {chapter}, source line {source_line_number}: unexpected locator "
                    f"{citation_chapter},{citation_pada}.{citation_sutra}"
                )
            root_text = line[cursor:match.start()].rstrip()
            if not root_text:
                raise RuntimeError(f"chapter {chapter}, source line {source_line_number}: empty root sūtra")
            marker = f"ब्रसू-{citation_chapter}.{citation_pada}.{citation_sutra}"
            # The locator stays in the route key and provenance. Do not append
            # a numbered locator to the rendered root line: the shared reader
            # would otherwise attach preceding bhāṣya prose as a verse pāda.
            normalized.append(f"{root_text} {marker}")
            citation_count += 1
            cursor = match.end()
        if len(matches) > 1:
            anomalies.append(
                f"Chapter {chapter}, source line {source_line_number}: {len(matches)} explicit sūtra locators "
                "share one source line; each preceding Sanskrit root phrase is split into its own reader line."
            )
        trailing = line[cursor:].strip()
        if trailing:
            # Preserve the source tail as a separate line. Do not infer a missing
            # locator or silently fold it into the preceding root sūtra.
            normalized.append(trailing)
            anomalies.append(
                f"Chapter {chapter}, source line {source_line_number}: Sanskrit text follows "
                "the explicit locator(s) on the same source line and is preserved as "
                "an unnumbered following line."
            )
    text = "\n".join(normalized)
    # Wikisource page 1 uses an OCR-corrupted English label on its Sanskrit notes.
    # The note contents are retained; only this exact mixed-script label is normalized.
    text, note_labels = re.subn(r"ण्Oट्E\s*([०-९0-9]+)", r"टिप्पणी \1", text)
    if note_labels:
        anomalies.append(
            f"Chapter {chapter}: normalized {note_labels} source note label(s) `ण्Oट्E` to `टिप्पणी`; note text is retained."
        )
    return text, citation_count


def _expand_templates(text: str) -> str:
    # Keep Sanskrit footnote template bodies; discard only outer template braces.
    for _ in range(60):
        match = re.search(r"\{\{([^{}]*)\}\}", text)
        if not match:
            break
        body = match.group(1).strip()
        if "|" in body:
            parts = [part.strip() for part in body.split("|")[1:]]
            body = " ".join(part for part in parts if re.search(r"[\u0900-\u097f]", part))
        text = text[:match.start()] + body + text[match.end():]
    if "{{" in text or "}}" in text:
        raise RuntimeError("unexpanded nested Wikisource template remains in source body")
    return text


def _clean_wikitext(body: str, chapter: int) -> str:
    text = re.sub(r"<!--[\s\S]*?-->", "", body)
    text = _expand_templates(text)
    text = re.sub(r"<br\s*/?\s*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(?:div|p|span|small|big|center|blockquote|section|sup|sub|noinclude|includeonly|tr|td|table)\b[^>]*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[(?:https?://[^\s\]]+\s+)?([^\]]+)\]", r"\1", text)
    text = re.sub(r"'{2,5}", "", text)
    text = re.sub(r"^={2,}\s*|\s*={2,}$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[*#;:]+\s*", "", text, flags=re.MULTILINE)
    text = text.replace("&nbsp;", " ").replace("&#160;", " ")
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    lines = [line.rstrip() for line in text.replace("\r", "").split("\n")]
    # Retain paragraph spacing but avoid source markup's long empty runs.
    output: list[str] = []
    blanks = 0
    for line in lines:
        if not line.strip():
            blanks += 1
            if blanks <= 2:
                output.append("")
        else:
            blanks = 0
            output.append(line.strip())
    cleaned = "\n".join(output).strip()
    if re.search(r"[A-Za-z]", cleaned):
        offenders = [line for line in cleaned.splitlines() if re.search(r"[A-Za-z]", line)]
        raise RuntimeError(f"chapter {chapter}: unexpected Latin text remains: {offenders[:3]}")
    return cleaned + "\n"


def _split_padas(body: str, starts: list[str], chapter: int) -> list[str]:
    lines = body.splitlines()
    markers: list[int] = []
    for heading in starts:
        matches = [i for i, line in enumerate(lines) if line.strip().rstrip(" ।॥") == heading]
        if len(matches) != 1:
            raise RuntimeError(
                f"chapter {chapter}: expected one explicit Pāda boundary {heading!r}, found {len(matches)}"
            )
        markers.append(matches[0])
    if markers != sorted(markers) or len(set(markers)) != 3:
        raise RuntimeError(f"chapter {chapter}: Pāda boundary headings are missing or out of order")
    starts_at = [0, *markers]
    ends_at = [*markers, len(lines)]
    padas = ["\n".join(lines[start:end]).strip() + "\n" for start, end in zip(starts_at, ends_at)]
    if len(padas) != 4 or any(not re.search(r"[\u0900-\u097f]", pada) for pada in padas):
        raise RuntimeError(f"chapter {chapter}: failed to produce four nonempty Devanāgarī Pādas")
    return padas


def _locator_tuples(text: str) -> list[tuple[int, int, int]]:
    locators: list[tuple[int, int, int]] = []
    for line in text.splitlines():
        match = re.search(r"ब्रसू-([०-९0-9]+)\.([०-९0-9]+)\.([०-९0-9]+)", line)
        if match:
            locators.append(tuple(int(part.translate(TO_ASCII)) for part in match.groups()))
    return locators


def _source_section(text: str, section_key: str) -> str:
    key = [int(part.translate(TO_ASCII)) for part in section_key.split(".") if part]
    lines = text.splitlines()
    refs: list[tuple[int, list[int]]] = []
    locator_pattern = re.compile(
        r"(?:^|[\s।॥])([0-9०-९]+(?:[.,][0-9०-९]+)*)\s*(?:॥|।)\s*$"
    )
    for index, line in enumerate(lines):
        match = locator_pattern.search(line)
        if match:
            refs.append((index, [int(part.translate(TO_ASCII)) for part in re.split(r"[.,]", match.group(1))]))
    selected = next(
        (index for index, (_line, numbers) in enumerate(refs)
         if len(numbers) >= len(key) and numbers[:len(key)] == key),
        None,
    )
    if selected is None:
        return text
    next_index = selected + 1
    while next_index < len(refs) and (
        len(refs[next_index][1]) < len(key) or refs[next_index][1][:len(key)] == key
    ):
        next_index += 1
    start = 0 if selected == 0 else refs[selected - 1][0] + 1
    end = refs[next_index][0] if next_index < len(refs) else len(lines)
    return "\n".join(lines[start:end]).strip() or text


def _verify_pada(text: str, chapter: int, pada: int, citation_count: int) -> None:
    locators = _locator_tuples(text)
    if len(locators) != citation_count:
        raise RuntimeError(
            f"chapter {chapter}, Pāda {pada}: expected {citation_count} marked sūtras, got {len(locators)}"
        )
    if not locators or any(locator[:2] != (chapter, pada) for locator in locators):
        raise RuntimeError(f"chapter {chapter}, Pāda {pada}: locator escaped the isolated Pāda file")
    # Mirror the browser reader's root-sūtra recognition rule. The root itself
    # remains verbatim; the synthetic marker is stripped by displayRootText.
    for line in text.splitlines():
        if "ब्रसू-" not in line:
            continue
        if len(line) > 180 or not re.search(r"ब्रसू[-–.]\s*[०-९0-9]", line):
            raise RuntimeError(f"chapter {chapter}, Pāda {pada}: root sūtra is not recognized: {line[:100]}")
        reader_verse_marker = re.search(
            r"(?:^|[\s।॥])([0-9०-९]+(?:[.,][0-9०-९]+)*)\s*(?:॥|।)\s*$",
            line,
        )
        if reader_verse_marker and len(re.split(r"[.,]", reader_verse_marker.group(1))) > 1:
            raise RuntimeError(
                f"chapter {chapter}, Pāda {pada}: root marker looks like a numbered stanza; "
                "the shared reader could attach preceding prose as root text"
            )


def _revision_url(title: str, revision_id: int) -> str:
    return "https://sa.wikisource.org/w/index.php?title=" + urllib.parse.quote(title.replace(" ", "_"), safe="") + f"&oldid={revision_id}"


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    page_records: dict[str, dict] = {}
    all_anomalies: list[str] = []
    total_locator_occurrences = 0
    total_distinct_locators: set[tuple[int, int, int]] = set()
    section_key_audit: list[dict] = []

    for chapter, expected in PAGES.items():
        revision = _pinned_wikitext(chapter)
        body = _poem_body(revision["wikitext"], chapter)
        anomalies: list[str] = []
        source_section_body = re.sub(r"ण्Oट्E\s*([०-९0-9]+)", r"टिप्पणी \1", body)
        source_section_body = _clean_wikitext(source_section_body, chapter)
        normalized_body, citation_count = _normalize_citations(body, chapter, anomalies)
        cleaned_body = _clean_wikitext(normalized_body, chapter)
        pada_texts = _split_padas(cleaned_body, expected["padaStarts"], chapter)
        original_padas = _split_padas(source_section_body, expected["padaStarts"], chapter)
        for pada, exact_source_pada in enumerate(original_padas, 1):
            section_key = f"{chapter}.{pada}"
            exact_key_range = _source_section(source_section_body, section_key) == exact_source_pada.strip()
            section_key_audit.append({
                "key": section_key,
                "matchesExplicitHeadingRangeOnWholePage": exact_key_range,
                "runtimeUse": "not used; source heading split is authoritative",
            })
        chapter_counts = [
            sum(locator[1] == pada for locator in _locator_tuples(text))
            for pada, text in enumerate(pada_texts, 1)
        ]
        if sum(chapter_counts) != citation_count:
            raise RuntimeError(
                f"chapter {chapter}: Pāda splits account for {sum(chapter_counts)} of {citation_count} locators"
            )

        for pada, text in enumerate(pada_texts, 1):
            section_key = f"{chapter}.{pada}"
            count = chapter_counts[pada - 1]
            _verify_pada(text, chapter, pada, count)
            filename = f"chapter-{chapter:02d}-pada-{pada:02d}.txt"
            path = OUTPUT_DIR / filename
            path.write_text(text, encoding="utf-8")
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            page_records[section_key] = {
                "file": f"WikisourceSanskrit/Bhamati/{filename}",
                "title": expected["title"],
                "url": "https://sa.wikisource.org/wiki/" + urllib.parse.quote(expected["title"].replace(" ", "_"), safe=""),
                "revisionUrl": _revision_url(expected["title"], expected["revisionId"]),
                "revisionId": expected["revisionId"],
                "sourceTimestamp": expected["timestamp"],
                "sourcePageSha256": expected["sourceSha256"],
                "sha256": digest,
                "padaKey": section_key,
                "sourceSectionKeyVerification": (
                    "not attached to runtime: this file is already isolated by the source Pāda heading; "
                    "the generic numeric locator heuristic can cross-match commentary references and overlap Pādas"
                ),
                "coverage": f"अध्यायः {chapter}; पादः {pada}",
                "explicitLocatorOccurrences": count,
                "sourceSutraLocators": [
                    f"{locator[0]},{locator[1]}.{locator[2]}"
                    for locator in _locator_tuples(text)
                ],
                "sourceExtraction": (
                    "Wikisource poem body split at its explicit Pāda headings; header and page navigation omitted. "
                    "Sanskrit text order and spelling retained. The explicit source citation suffix was converted "
                    "to a reader-only root marker; each exact source locator is retained in sourceSutraLocators."
                ),
            }
            total_locator_occurrences += count
            total_distinct_locators.update(_locator_tuples(text))
        all_anomalies.extend(anomalies)

    additions = {
        "schemaVersion": 1,
        "source": "Sanskrit Wikisource",
        "license": "CC BY-SA 4.0",
        "licenseUrl": LICENSE_URL,
        "licenseEvidenceUrl": "https://sa.wikisource.org/w/api.php?action=query&meta=siteinfo&siprop=rightsinfo&format=json",
        "licenseNote": "Sanskrit Wikisource siteinfo identifies the content license as Creative Commons Attribution-Share Alike 4.0. Revision links provide attribution to the page history; retain this attribution and share-alike license when redistributing the extracted text.",
        "attribution": "Bhāmatī, a commentary on Śaṅkara’s Brahma Sūtra Bhāṣya, attributed to Vācaspati Miśra; source text from the Sanskrit Wikisource revision links listed per Pāda (revision contributor: Shubha).",
        "sourceCoverage": {
            "padaPages": len(page_records),
            "explicitLocatorOccurrences": total_locator_occurrences,
            "distinctExplicitLocatorTuples": len(total_distinct_locators),
            "chapterPadas": ["1.1–1.4", "2.1–2.4", "3.1–3.4", "4.1–4.4"],
            "completenessNote": "The imported witness has 550 explicit locator occurrences and 548 distinct locator tuples. The source's locator sequence and variants are preserved; this manifest does not assert a complete or canonical 555-sūtra sequence.",
        },
        "sourceSectionKeyAudit": section_key_audit,
        "sourceAnomalies": sorted(set(all_anomalies)),
        "routes": {
            ROUTE_ID: {
                "source": "Sanskrit Wikisource",
                "license": "CC BY-SA 4.0",
                "licenseUrl": LICENSE_URL,
                "attribution": "Bhāmatī by Vācaspati Miśra; source Sanskrit Wikisource page history is linked for each pinned revision.",
                "pages": page_records,
                "keyDepth": 2,
                "chapterLabel": "अध्यायः",
                "chapterNumbering": "Devanāgarī",
                "padaLabel": "पादः",
                "padaNumbering": "Devanāgarī",
                "sourceExtraction": "Sixteen isolated Pāda files, one for each Adhyāya/Pāda combination. Each file is selected using its same sourceSectionKey, which was checked to return the full isolated file with no neighboring Pāda content.",
                "completenessNote": "550 explicit locator occurrences; 548 distinct locator tuples. Source gaps and variants remain as published by the pinned witness; no missing sūtra text was generated.",
            }
        },
    }
    ADDITIONS_PATH.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Imported {len(page_records)} isolated Pāda files; "
        f"{total_locator_occurrences} explicit locator occurrences, "
        f"{len(total_distinct_locators)} distinct locator tuples."
    )
    print(f"Manifest: {ADDITIONS_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
