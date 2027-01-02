#!/usr/bin/env python3
"""Import the five pinned Raṅgarāmānuja Upaniṣad commentary witnesses.

The source is the Sanskrit Wikisource Page-namespace transcription of the
1951 Tirupati Prasna edition, the 1949 Katha edition, the Kena edition, and
the Svetasvatara/Upanishad/Purusha-sukta volume.  Each chapter is split only
at the commentary's own chapter boundary or at the root-text opening that
starts the next chapter in the source scan.  Wikisource page chrome is
removed; the transcribed Devanagari itself is not corrected or rewritten.

Prasna's printed page 1 is absent from the Wikisource scan but is present in
the CC0 Internet Archive scan of the same 1951 edition.  That single page is
transcribed separately and prepended to Prasna chapter 1; the rest of the
chapter text is from Wikisource.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
OUTPUT = DATA / "rangaramanuja-upanishad-source-additions.json"
SOURCE_PAGES = Path(__file__).with_name("rangaramanuja-upanishad-source-pages.json")
DEVANAGARI_DIGITS = "०१२३४५६७८९"


PRASNA_PAGE_ONE = """श्रीः
श्रीनिवासपरब्रह्मणे नमः
श्रीरङ्गरामानुजमुनिविरचितभाष्ययुक्ता
प्रश्नोपनिषत्
हरिः ओम् । सुकेशा च भारद्वाजः शैव्यश्च सत्यकामः सौर्यायणी च
गार्ग्यः कौसल्यश्चाश्वलायनो भार्गवो वैदर्भिः कबन्धी कात्यायनस्ते
हैते ब्रह्मपरा ब्रह्मनिष्ठाः परं ब्रह्मान्वेषमाणा एष ह वै तत्सर्वं
वक्ष्यतीति ते ह समित्पाणयो भगवन्तं पिप्पलादमुपसन्नाः ॥ १ ॥
श्रीमते रामानुजाय नमः ॥
अतसीगुच्छसच्छायमञ्चितोरःस्थलं श्रिया ।
अञ्जनाचलशृङ्गारमञ्जलिर्मम गाहताम् ॥
व्यासं लक्ष्मणयोगीन्द्रं प्रणम्यान्यान् गुरूनपि ।
क्रमात् प्रश्नोपनिषदं व्याकरिष्ये यथामति ॥ ३ ॥
सुकेशा च भारद्वाज इति ॥ भरद्वाजस्यापत्यं पुमान् भारद्वाजः । नामतः सुकेशा । शिबेरपत्यं पुमान् शैव्यः, नामतः सत्यकामः । सूर्यायणस्यापत्यं पुमान् सौर्यायणी, ईकारछान्दसः । गोत्रतो गार्ग्यः । कौसल्यो नामतः, अश्वलायनस्यापत्यं आश्वलायनः । भार्गवो गोत्रतः, विदर्भस्यापत्यं वैदर्भिः । कबन्धी नामतः, कात्यायनो गोत्रतः । ते हैते ब्रह्मपरा इति । ते ह प्रसिद्धाः, पूर्वे उक्ताः सुकेशसत्यकामसौर्यायणीकौसल्यभार्गवकबन्धिनः षडृषयः, ब्रह्मपराः वेदैकशरणा इत्यर्थः, ब्रह्मनिष्ठाः वेदार्थतात्पर्यवन्तः, यद्वा ब्रह्मपराः ब्रह्मज्ञानतत्पराः, ब्रह्मनिष्ठाः तपोनिष्ठाः, “वेदस्तत्त्वं तपो ब्रह्म” युक्तेः ; परं ब्रह्म परं उत्कृष्टं निरुपचरितं ब्रह्म स्वरूपतो गुणतश्च बृहद्भूतं वस्तु"""


ROUTE_SPECS = {
    "kena-upanisad": {
        "sourceKey": "kena",
        "markers": (
            "हरिः ओम् । यदि मन्यसे सुवेदेति",
            "हरिः ओम् । ब्रह्म है देवेभ्यो",
            "हरिः ओम् । सा ब्रह्मेति होवाच",
        ),
        "chapterLabel": "खण्डः",
        "chapterNames": ("प्रथमः खण्डः", "द्वितीयः खण्डः", "तृतीयः खण्डः", "चतुर्थः खण्डः"),
        "chapterKeys": ("1", "2", "3", "4"),
        "fileStem": "rangaramanuja-kena-khanda",
        "chapterLabels": {
            "1": "अध्यायः १ — प्रथमः खण्डः",
            "2": "अध्यायः २ — द्वितीयः खण्डः",
            "3": "अध्यायः ३ — तृतीयः खण्डः",
            "4": "अध्यायः ४ — चतुर्थः खण्डः",
        },
        "quality": "The Kena witness is the Sanskrit Wikisource transcription of page-quality-level-1 (unproofread OCR) pages; the source readings, including OCR errors, are preserved without correction.",
    },
    "katha-upanisad": {
        "sourceKey": "katha",
        "markers": (
            "अथ द्वितीयवल्ली",
            "अथ तृतीया वली",
            "अथ द्वितीयोध्यायः चतुर्थेवली",
            "अथ पञ्चमवल्ली",
            "अथ षष्ठवल्ली",
        ),
        "chapterNames": (
            "प्रथमाध्यायः — प्रथमा वल्ली",
            "प्रथमाध्यायः — द्वितीया वल्ली",
            "प्रथमाध्यायः — तृतीया वल्ली",
            "द्वितीयाध्यायः — चतुर्थी वल्ली",
            "द्वितीयाध्यायः — पञ्चमी वल्ली",
            "द्वितीयाध्यायः — षष्ठी वल्ली",
        ),
        "chapterKeys": ("1.1", "1.2", "1.3", "2.1", "2.2", "2.3"),
        "fileStem": "rangaramanuja-katha-valli",
        "chapterLabels": {
            "1.1": "प्रथमाध्यायः — प्रथमा वल्ली",
            "1.2": "प्रथमाध्यायः — द्वितीया वल्ली",
            "1.3": "प्रथमाध्यायः — तृतीया वल्ली",
            "2.1": "द्वितीयाध्यायः — चतुर्थी वल्ली",
            "2.2": "द्वितीयाध्यायः — पञ्चमी वल्ली",
            "2.3": "द्वितीयाध्यायः — षष्ठी वल्ली",
        },
        "quality": "The Katha witness is the Sanskrit Wikisource transcription of page-quality-level-1 (unproofread OCR) pages; the source readings, including OCR errors, are preserved without correction.",
    },
    "prasna-upanisad": {
        "sourceKey": "prasna",
        "markers": (
            "अथ द्वितीयः प्रश्नः",
            "अथ तृतीयः प्रश्नः",
            "अथ चतुर्थः प्रश्नः",
            "अथ पञ्चमः प्रश्नः",
            "अथ षष्ठः प्रश्नः",
        ),
        "chapterNames": (
            "प्रथमः प्रश्नः",
            "द्वितीयः प्रश्नः",
            "तृतीयः प्रश्नः",
            "चतुर्थः प्रश्नः",
            "पञ्चमः प्रश्नः",
            "षष्ठः प्रश्नः",
        ),
        "chapterKeys": ("1", "2", "3", "4", "5", "6"),
        "fileStem": "rangaramanuja-prasna",
        "chapterLabels": {
            "1": "प्रथमः प्रश्नः",
            "2": "द्वितीयः प्रश्नः",
            "3": "तृतीयः प्रश्नः",
            "4": "चतुर्थः प्रश्नः",
            "5": "पञ्चमः प्रश्नः",
            "6": "षष्ठः प्रश्नः",
        },
        "prependPageOne": True,
        "quality": "The Prasna witness is the Sanskrit Wikisource transcription of printed pages 2–67 of the 1951 edition; pages 37, 38, 39 and 43 are page-quality-level-1 (unproofread OCR), while the rest are level 3. The printed edition also carries a Prasna-bhashya Tippani whose author is not named on the transcribed pages. Printed page 1 is absent from the Wikisource scan and was transcribed from page 5 of the CC0 Internet Archive scan of the same 1951 edition. OCR readings are preserved without correction.",
    },
    "svetasvatara-upanisad": {
        "sourceKey": "svestara",
        "markers": (
            "॥अथ द्वितीयोऽध्यायः ।।",
            "॥अथ तृतीयोऽध्यायः॥",
            "॥ अथ चतुर्थोऽध्यायः॥",
            "अथ पञ्चमोऽध्यायः॥",
            "अथ षष्ठोऽध्यायः ।।",
        ),
        "chapterNames": (
            "प्रथमोऽध्यायः",
            "द्वितीयोऽध्यायः",
            "तृतीयोऽध्यायः",
            "चतुर्थोऽध्यायः",
            "पञ्चमोऽध्यायः",
            "षष्ठोऽध्यायः",
        ),
        "chapterKeys": ("1", "2", "3", "4", "5", "6"),
        "fileStem": "rangaramanuja-svetasvatara-adhyaya",
        "chapterLabels": {
            "1": "प्रथमोऽध्यायः",
            "2": "द्वितीयोऽध्यायः",
            "3": "तृतीयोऽध्यायः",
            "4": "चतुर्थोऽध्यायः",
            "5": "पञ्चमोऽध्यायः",
            "6": "षष्ठोऽध्यायः",
        },
        "sourceRange": (96, 170),
        "sourcePageByOutlineId": {f"chapter-{number}-entry": str(number) for number in range(1, 7)},
        "quality": "The Svetasvatara witness is the Sanskrit Wikisource transcription of the printed volume's pages 96–170 (page-quality level 3). The edition presents Raṅgarāmānuja's Prakāśikā together with Vīrarāghava's Pariṣkāra; the running transcription does not consistently separate the two layers. Source readings are preserved without correction or independent proofreading.",
    },
    "kausitaki-upanisad": {
        "sourceKey": "svestara",
        "markers": (
            "अथ द्वितीयोऽध्यायः",
            "अथ तृतीयोऽध्यायः",
            "अथ चतुर्थोऽध्यायः ॥",
        ),
        "chapterNames": (
            "प्रथमोऽध्यायः",
            "द्वितीयोऽध्यायः",
            "तृतीयोऽध्यायः",
            "चतुर्थोऽध्यायः",
        ),
        "chapterKeys": ("1", "2", "3", "4"),
        "fileStem": "rangaramanuja-kausitaki-adhyaya",
        "chapterLabels": {
            "1": "अध्यायः १",
            "2": "अध्यायः २",
            "3": "अध्यायः ३",
            "4": "अध्यायः ४",
        },
        "sourceRange": (194, 270),
        "quality": "The Kausitaki witness is the Sanskrit Wikisource transcription of the printed volume's pages 194–270 (page-quality level 3). The edition presents Raṅgarāmānuja's Prakāśikā together with Vīrarāghava's Pariṣkāra; chapter headings identify both layers. Source readings are preserved without correction or independent proofreading.",
    },
}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _expand_templates(text: str) -> str:
    for _ in range(100):
        match = re.search(r"\{\{([^{}]*)\}\}", text, flags=re.S)
        if not match:
            break
        body = match.group(1)
        parts = body.split("|")
        name = parts[0].strip().lower()
        if name in {"rh", "runningheader", "rule"}:
            replacement = ""
        elif name == "gap":
            replacement = " "
        elif name in {
            "c", "center", "block center", "blockcenter", "bold",
            "smaller", "small", "big", "larger", "xx-larger",
        }:
            values = [
                part for part in parts[1:]
                if not re.match(r"^\s*[A-Za-z_]+\s*=", part)
            ]
            replacement = "\n".join(value.strip() for value in values if value.strip())
        else:
            raise RuntimeError(f"Unexpected Wikisource template in source page: {name!r}")
        text = text[:match.start()] + replacement + text[match.end():]
    return text.replace("{{", "").replace("}}", "").replace("{", "").replace("}", "")


def _is_page_furniture(line: str, source_key: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if re.fullmatch(r"[।॥:;,.!?'\"()\[\]{}\-–—+*_/\\|]+", stripped):
        return True
    if re.fullmatch(r"[०-९0-9]{1,4}", stripped):
        return True
    if re.fullmatch(r"\[?[०-९0-9]+\s*[.·]\s*[०-९0-9]+(?:\s*[-–]\s*[०-९0-9]+)?\s*\.?\]?", stripped):
        return True
    if re.fullmatch(r"\[?(?:अ|म|को|कौ)\.?\s*[०-९0-9]?(?:\s*[.·]\s*[०-९0-9]+)?\s*\.?\]?", stripped):
        return True
    if re.fullmatch(r"\*?\[?(?:अ|म|को|कौ)\.?\s*[०-९0-9]+\.?\]?", stripped):
        return True
    if re.fullmatch(r"\[?[०-९0-9]+\s*[-–]\s*[०-९0-9]+\]?", stripped):
        return True
    # Running headers sometimes absorb a preceding page number or printer's
    # mark and a trailing chapter/folio bracket: "१०८ श्रीरङ्ग… [को. १.".
    normalized = re.sub(r"^[\s_\-–—0-9०-९]+", "", stripped)
    if re.match(r"^श्रीरङ्गरामानुज", normalized) and re.search(
        r"(?:भाष्ययुक्ता|भाष्ययुक्त|भाष्ययुक्ती|भाप्ययुक्ता|भाष्यसहिता)", normalized
    ):
        return True
    if re.fullmatch(
        r"श्वेताश्वतरोपनिष(?:त्|द्)", normalized
    ):
        return True
    if normalized.startswith((
        "कौषीतक्युपनिष", "कौपीतक्युपनिष", "कौषोतक्युपनिष", "कोषीतक्युपनिष",
        "कौषीतकिब्राह्मणोपनिष",
    )) and normalized.endswith(("प्रकाशिका", "रकाशिका")):
        return True
    if re.fullmatch(
        r"\[?(?:अ|म|को|कौ)\.?\s*[०-९0-9]?(?:\s*[.·]\s*[०-९0-9]+)?\s*\.?[\)\]]?",
        normalized,
    ):
        return True
    return False


def _clean_wikitext(
    raw: str,
    *,
    source_key: str,
    page_number: int | None = None,
    first_selected_page: bool = False,
) -> str:
    text = raw
    text = re.sub(r"<noinclude\b[^>]*>.*?</noinclude\s*>", "", text, flags=re.S | re.I)
    text = re.sub(r"<noinclude\b[^>]*/>", "", text, flags=re.I)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<ref\b[^>]*>.*?</ref>", "", text, flags=re.S | re.I)
    text = re.sub(r"<ref\b[^>]*/>", "", text, flags=re.I)
    text = re.sub(r"<references\s*/>", "", text, flags=re.I)
    text = _expand_templates(text)
    text = re.sub(r"<br\s*/?\s*>", "\n", text, flags=re.I)
    text = re.sub(r"</?poem\b[^>]*>", "\n", text, flags=re.I)
    text = re.sub(r"<sup\b[^>]*>(.*?)</sup>", r"\1", text, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("'" * 3, "").replace("'" * 2, "")
    text = text.replace("&nbsp;", " ").replace("&#160;", " ")
    import html
    text = html.unescape(text)
    lines: list[str] = []
    for raw_line in text.replace("\r", "").split("\n"):
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        line = re.sub(r"^:{1,4}\s*", "", line)
        line = re.sub(r"^[*•]\s+", "", line)
        if not line or not re.search(r"[\u0900-\u097f]", line):
            continue
        if re.fullmatch(r"[।॥:;,.!?'\"()\[\]{}\-–—+*_/\\|]+", line):
            continue
        lines.append(line)
    # Running headers and folios can land inside the transcluded page body
    # when Wikisource places a header after a footnote block.  Remove the
    # distinctive furniture lines everywhere on continuation pages; preserve
    # title-page lines on the first selected page.
    if not first_selected_page:
        lines = [line for line in lines if not _is_page_furniture(line, source_key)]
    else:
        while lines and re.fullmatch(r"[०-९0-9]{1,4}", lines[0]):
            lines.pop(0)
        while lines and re.fullmatch(r"[०-९0-9]{1,4}", lines[-1]):
            lines.pop()
        lines = [
            line for line in lines
            if not re.fullmatch(r"[०-९0-9]{1,4}", line)
        ]
    if not lines:
        raise RuntimeError(f"Page {page_number} of {source_key} cleaned to empty text")
    return "\n".join(lines)

def _load_provenance() -> dict:
    return json.loads(SOURCE_PAGES.read_text(encoding="utf-8"))


def _fetch_revisions(revids: list[int]) -> dict[int, dict]:
    api = "https://sa.wikisource.org/w/api.php"
    found: dict[int, dict] = {}
    for start in range(0, len(revids), 40):
        chunk = revids[start:start + 40]
        params = {
            "action": "query",
            "prop": "revisions",
            "revids": "|".join(str(revid) for revid in chunk),
            "rvprop": "ids|timestamp|content",
            "rvslots": "main",
            "format": "json",
            "formatversion": "2",
        }
        request = urllib.request.Request(
            api + "?" + urllib.parse.urlencode(params),
            headers={"User-Agent": "HinduismLibrary source importer (contact project maintainers)"},
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.load(response)
        for page in data.get("query", {}).get("pages", []):
            for revision in page.get("revisions", []):
                found[int(revision["revid"])] = {
                    "title": page["title"],
                    "revisionId": int(revision["revid"]),
                    "timestamp": revision["timestamp"],
                    "content": revision["slots"]["main"]["content"],
                }
    return found


def _page_contents(provenance: dict, cache_dir: Path | None) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {}
    if cache_dir is not None:
        for source_key, meta in provenance.items():
            cache_path = cache_dir / f"ws-{source_key}.json"
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            result[source_key] = {}
            for page in meta["pages"]:
                rec = cache.get(page["title"])
                if not rec or int(rec.get("revid", -1)) != int(page["revisionId"]):
                    raise RuntimeError(f"Cache does not contain pinned revision for {page['title']}")
                content = rec["content"]
                if _sha256_bytes(content.encode("utf-8")) != page["sha256"]:
                    raise RuntimeError(f"Pinned raw-page hash mismatch: {page['title']}")
                result[source_key][page["title"]] = content
        return result

    wanted = [
        (source_key, page)
        for source_key, meta in provenance.items()
        for page in meta["pages"]
    ]
    fetched = _fetch_revisions([int(page["revisionId"]) for _, page in wanted])
    for source_key, page in wanted:
        revision = fetched.get(int(page["revisionId"]))
        if not revision:
            raise RuntimeError(f"Wikisource API did not return revision {page['revisionId']}")
        if revision["title"] != page["title"] or revision["timestamp"] != page["timestamp"]:
            raise RuntimeError(f"Pinned page metadata mismatch for {page['title']}")
        if _sha256_bytes(revision["content"].encode("utf-8")) != page["sha256"]:
            raise RuntimeError(f"Pinned raw-page hash mismatch: {page['title']}")
        result.setdefault(source_key, {})[page["title"]] = revision["content"]
    return result


def _main_oldid(url: str, revid: int) -> str:
    return f"{url}?oldid={revid}"


def _select_pages(meta: dict, source_range: tuple[int, int] | None) -> list[dict]:
    pages = list(meta["pages"])
    if source_range:
        lo, hi = source_range
        pages = [page for page in pages if lo <= int(page["number"]) <= hi]
    return pages


def _build_chapter_parts(
    work_id: str,
    spec: dict,
    meta: dict,
    contents: dict[str, str],
) -> tuple[list[str], list[tuple[int, int, dict]]]:
    pages = _select_pages(meta, spec.get("sourceRange"))
    parts: list[str] = []
    ranges: list[tuple[int, int, dict]] = []
    cursor = 0
    if spec.get("prependPageOne"):
        page_one = PRASNA_PAGE_ONE.strip()
        parts.append(page_one)
        ranges.append((0, len(page_one), {
            "title": "Internet Archive scan of the 1951 Prasna edition, PDF page 5 (printed p. 1)",
            "url": "https://archive.org/details/rangaramanujaprasnopanishadbhasyadrkcvaradacharidttatacharya1951ocr",
            "license": "CC0 1.0",
            "transcription": "Manual transcription; Wikisource scan lacks printed p. 1.",
            "sha256": _sha256_bytes(page_one.encode("utf-8")),
        }))
        cursor = len(page_one) + 2
    for index, page in enumerate(pages):
        raw = contents[page["title"]]
        cleaned = _clean_wikitext(
            raw,
            source_key=spec["sourceKey"],
            page_number=int(page["number"]),
            first_selected_page=(index == 0 and not spec.get("prependPageOne")),
        )
        if parts:
            cursor += 2
        start = cursor
        end = start + len(cleaned)
        ranges.append((start, end, page))
        parts.append(cleaned)
        cursor = end
    return parts, ranges

def _split_by_markers(text: str, markers: tuple[str, ...], *, allow_duplicate: bool = False) -> list[tuple[int, int]]:
    starts = [0]
    search_from = 0
    for marker in markers:
        position = text.find(marker, search_from)
        if position < 0:
            raise RuntimeError(f"Chapter boundary marker not found: {marker!r}")
        if not allow_duplicate and text.count(marker) != 1:
            raise RuntimeError(f"Chapter boundary marker is not unique: {marker!r}")
        if position <= starts[-1]:
            raise RuntimeError(f"Chapter boundary markers are out of order: {marker!r}")
        starts.append(position)
        search_from = position + len(marker)
    ends = starts[1:] + [len(text)]
    return list(zip(starts, ends))


def _build_additions(provenance: dict, page_contents: dict[str, dict[str, str]]) -> dict:
    routes: dict[str, dict] = {}
    for work_id, spec in ROUTE_SPECS.items():
        meta = provenance[spec["sourceKey"]]
        parts, ranges = _build_chapter_parts(work_id, spec, meta, page_contents[spec["sourceKey"]])
        text = "\n\n".join(parts)
        spans = _split_by_markers(
            text,
            spec["markers"],
            allow_duplicate=(work_id == "prasna-upanisad"),
        )
        if len(spans) != len(spec["chapterKeys"]):
            raise RuntimeError(f"{work_id}: expected {len(spec['chapterKeys'])} chapters, got {len(spans)}")
        pages_out: dict[str, dict] = {}
        for key, name, (start, end) in zip(spec["chapterKeys"], spec["chapterNames"], spans):
            chapter_text = text[start:end].strip() + "\n"
            filename = f"WikisourceSanskrit/{spec['fileStem']}-{key}.txt"
            target = DATA / filename
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(chapter_text, encoding="utf-8")
            contributors = []
            for page_start, page_end, page_meta in ranges:
                if page_start < end and page_end > start:
                    entry = {
                        "title": page_meta["title"],
                        "url": page_meta.get("url"),
                    }
                    if page_meta.get("revisionId") is not None:
                        entry.update({
                            "revisionId": int(page_meta["revisionId"]),
                            "timestamp": page_meta.get("timestamp"),
                            "sha256": page_meta.get("sha256"),
                        })
                    if page_meta.get("qualityLevel") is not None:
                        entry["qualityLevel"] = int(page_meta["qualityLevel"])
                    if page_meta.get("license"):
                        entry["license"] = page_meta["license"]
                    if page_meta.get("transcription"):
                        entry["transcription"] = page_meta["transcription"]
                    contributors.append(entry)
            record = {
                "file": filename,
                "title": f"{work_id} — {name} (Raṅgarāmānuja)",
                "url": meta["mainUrl"],
                "revisionUrl": _main_oldid(meta["mainUrl"], meta["mainRevisionId"]),
                "revisionId": meta["mainRevisionId"],
                "sourceTimestamp": meta["mainTimestamp"],
                "sourcePageSha256": meta["mainSha256"],
                "sha256": _sha256_bytes(target.read_bytes()),
                "coverage": name,
                "sourcePages": contributors,
            }
            pages_out[key] = record
        route = {
            "source": "Sanskrit Wikisource",
            "license": "CC BY-SA 4.0 / GFDL as displayed by Wikisource",
            "licenseUrl": "https://creativecommons.org/licenses/by-sa/4.0/deed.en",
            "attribution": "Raṅgarāmānuja commentary transcribed on Sanskrit Wikisource from the printed editions; chapter files split from the pinned Page-namespace revisions.",
            "sourceQualityNote": spec["quality"],
            "routeStatus": "source-not-proofread",
            "pages": pages_out,
        }
        if spec.get("chapterLabels"):
            route["chapterLabels"] = spec["chapterLabels"]
        if spec.get("sourcePageByOutlineId"):
            route["sourcePageByOutlineId"] = spec["sourcePageByOutlineId"]
        if spec.get("prependPageOne"):
            route["source"] = "Sanskrit Wikisource; printed page 1 from Internet Archive scan of the same 1951 edition"
            route["supplementalSources"] = [{
                "description": "Printed page 1 of the 1951 Prasna commentary, absent from the Wikisource scan.",
                "url": "https://archive.org/details/rangaramanujaprasnopanishadbhasyadrkcvaradacharidttatacharya1951ocr",
                "item": "rangaramanujaprasnopanishadbhasyadrkcvaradacharidttatacharya1951ocr",
                "fileName": "RangaRamanuja-Prasnopanishad-Bhasya-DR-KC-Varadachari-DT-Tatacharya-1951-OCR.pdf",
                "page": 5,
                "printedPage": 1,
                "license": "CC0 1.0",
                "transcription": "Transcribed from the digital scan; footnotes omitted.",
            }]
        routes[f"{work_id}/sanskrit-with-rangaramanuja-bhashya"] = route
    return {
        "schemaVersion": 1,
        "source": "Sanskrit Wikisource; Prasna printed page 1 from an Internet Archive CC0 scan",
        "note": "Pinned page-level revision records and per-chapter files for Raṅgarāmānuja's Upaniṣad commentaries. The source OCR/transcription is not independently proofread; OCR readings are preserved.",
        "routes": routes,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", type=Path, help="Use previously fetched Wikisource JSON caches.")
    args = parser.parse_args()
    provenance = _load_provenance()
    contents = _page_contents(provenance, args.cache_dir)
    additions = _build_additions(provenance, contents)
    OUTPUT.write_text(json.dumps(additions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for route_id, route in additions["routes"].items():
        print(route_id, len(route["pages"]), "chapters")


if __name__ == "__main__":
    main()
