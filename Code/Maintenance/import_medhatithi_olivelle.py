"""Import the pinned Patrick Olivelle Medhātithi edition into Devanāgarī.

The source files are retained byte-for-byte under Scriptures/Data/MedhatithiOlivelle/source.
The reader files are a mechanical IAST-to-Devanāgarī transliteration of the Sanskrit
body. Bibliographic citation locators remain verbatim; numbered editorial apparatus
markers and the chapter-3 English editorial insertion are recorded in the manifest
and omitted from reader text.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import library_work_templates as templates  # noqa: E402

COMMIT = "1ea2afd55e0e7a502140c413dfa376479d2808b0"
REPOSITORY = "https://github.com/con-jo-ry/ilx_skt_training"
RAW_BASE = f"https://raw.githubusercontent.com/con-jo-ry/ilx_skt_training/{COMMIT}/austin/"
LICENSE = "Creative Commons Attribution 4.0 International (CC BY 4.0)"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
ATTRIBUTION = (
    "Patrick Olivelle, transcribed and edited, Searchable Electronic Edition of the "
    "Manubhāṣya commentary of Medhātithi on the Mānava-dharmaśāstra, South Asia Institute, "
    "University of Texas at Austin, last updated May 2021. Licensed CC BY 4.0. "
    "The Devanāgarī reader text is a mechanical transliteration of the pinned IAST source."
)

FILES: dict[int, list[str]] = {
    1: ["21_Medhātithi on Mānava-dharmaśāstra-Chapter One.txt"],
    2: ["22_Medhātithi on Mānava-dharmaśāstra-Chapter Two.txt"],
    3: ["23_Medhātithi on Mānava-dharmaśāstra-Chapter Three.txt"],
    4: ["24_Medhātithi on Mānava-dharmaśāstra-Chapter Four.txt"],
    5: ["25_Medhātithi on Mānava-dharmaśāstra-Chapter Five.txt"],
    6: ["26_Medhātithi on Mānava-dharmaśāstra-Chapter Six.txt"],
    7: ["27_Medhātithi on Mānava-dharmaśāstra-Chapter Seven.txt"],
    8: ["28_Part 1,.txt", "29_Part 2.txt", "30_Part 3.txt", "31_Part 4.txt"],
    9: ["32_Medhātithi on Mānava-dharmaśāstra-Chapter Nine.txt"],
    10: ["33_Medhātithi on Mānava-dharmaśāstra-Chapter Ten.txt"],
    11: ["34_Medhātithi on Mānava-dharmaśāstra-Chapter Eleven.txt"],
    12: ["35_Medhātithi on Mānava-dharmaśāstra-Chapter Twelve.txt"],
}

PART_COVERAGE = {
    "28_Part 1,.txt": (1, 100),
    "29_Part 2.txt": (101, 200),
    "30_Part 3.txt": (201, 310),
    "31_Part 4.txt": (311, 420),
}

SOURCE_SHA256 = {
    "21_Medhātithi on Mānava-dharmaśāstra-Chapter One.txt": "2b6db1dbd06525b4dae4eefbb449cc58f35eb47693e1d6739c16770970ea395b",
    "22_Medhātithi on Mānava-dharmaśāstra-Chapter Two.txt": "38793f274eee95a376fd68c4e8b103ecbb297da6a87131f8b8b17db35fb0bd01",
    "23_Medhātithi on Mānava-dharmaśāstra-Chapter Three.txt": "daeaaffa375934b728322ba3c6ce8278cf5612f5e3bc591c3087c4d841cb6a61",
    "24_Medhātithi on Mānava-dharmaśāstra-Chapter Four.txt": "5f10c75d3309c0ce1f49d3fbb03b9407f9430c758a42138854e7efb09d834301",
    "25_Medhātithi on Mānava-dharmaśāstra-Chapter Five.txt": "2c738f2d8629ce39fbe06dce187c510b4f56189620ad8ba9ef7680d3c0153b9f",
    "26_Medhātithi on Mānava-dharmaśāstra-Chapter Six.txt": "30c0b58860698346ecdcff038a061728b1c4d02aa233387834ad760df8416e88",
    "27_Medhātithi on Mānava-dharmaśāstra-Chapter Seven.txt": "2b97618df84e5b32b1fd68b6cb3b692223eef3f78c667d4847f3153c68ac5ea2",
    "28_Part 1,.txt": "138c76b69a1461c32a6695aff510ed32b0dada9b690de18d9368ae5c36450789",
    "29_Part 2.txt": "788cb62b505afaaf6342e4d0a37a5927b1b58c2e6dbf3a3268baaa06995bb4e4",
    "30_Part 3.txt": "3180ced791659edc65aa756a52ba0bee0a1f9399c6aa9bd44cd7ba5a7c3e9d7e",
    "31_Part 4.txt": "b0cee506bde13636c4551b02eba8adba0c7bd9930a95103228ab01f4088fb311",
    "32_Medhātithi on Mānava-dharmaśāstra-Chapter Nine.txt": "fe7de71d697118aed9cc3f246b45fa26b3293d0621241b4a906dad24bc227bc0",
    "33_Medhātithi on Mānava-dharmaśāstra-Chapter Ten.txt": "55d6ac630d80de417002da44527b7ea34bbcdb8f8ae1639eca41603e549758ad",
    "34_Medhātithi on Mānava-dharmaśāstra-Chapter Eleven.txt": "d16e89badaca3e01057ae3443cbcde62f1c761d360c4c7f39e732fc252f64adf",
    "35_Medhātithi on Mānava-dharmaśāstra-Chapter Twelve.txt": "e1f82d0cf0c53cfbb19dcd06fc09f18e2d1e84aae5cefc5913951f5e590ad3eb",
}

DATA_DIR = ROOT / "Scriptures/Data/MedhatithiOlivelle"
SOURCE_DIR = DATA_DIR / "source"
READER_DIR = DATA_DIR / "deva"
MANIFEST = ROOT / "Scriptures/Data/manu-medhatithi-source-additions.json"

# Full parenthetical citations are locators, not Sanskrit prose. Keep their exact
# source spelling so edition names and ranges are not silently recast as Sanskrit.
CITATION_RE = re.compile(
    r"\((?=[^()\n]*(?:\b[A-ZĀŚ][A-Za-zĀ-žŚśṣṭḍṇṛṝḹāīūṃḥḷḻñṅ]*\b|\bcf\.|\bsee\b))"
    r"[^()\n]*?(?:\d|\b[IVX]{1,5}\b)[^()\n]*\)"
    r"|\(see\s+[A-Z][A-Za-zāīūṛṝḷḹṃḥñṅṭḍśṣ]*\)"
)
FOOTNOTE_MARKER_RE = re.compile(r"\[\d+\]")
EDITORIAL_NOTE_LINE_RE = re.compile(r"^\[[A-Za-z][^\]]*\]$")
VERSE_MARKER_RE = re.compile(r"\|\|\s*((?:V)?\d+\.\d+(?:[–-][A-Za-z0-9]+)?)\s*\|\|")
FOOTNOTE_LINE_RE = re.compile(r"^\[\d+\]\s")
SEPARATOR_RE = re.compile(r"^(?:---|_{8,})$")


def fetch_source(name: str) -> bytes:
    local = SOURCE_DIR / name.replace("/", "_")
    if local.exists():
        return local.read_bytes()
    url = RAW_BASE + quote(name, safe="")
    request = Request(url, headers={"User-Agent": "Vivekadrishti-library-source-import"})
    with urlopen(request, timeout=45) as response:
        return response.read()


def validate_source_header(name: str, raw: bytes) -> tuple[str, str, str]:
    text = raw.decode("utf-8-sig")
    if "licensed under a Creative Commons Attribution 4.0 International License" not in text:
        raise ValueError(f"Source header does not show CC BY 4.0: {name}")
    if "Patrick Olivelle" not in text or "University of Texas at Austin" not in text:
        raise ValueError(f"Source header does not identify its editor/institution: {name}")
    date_match = re.search(r"^Last updated:\s*(.+?)\s*$", text, re.MULTILINE)
    if not date_match:
        raise ValueError(f"Source timestamp is absent: {name}")
    digest = hashlib.sha256(raw).hexdigest()
    expected = SOURCE_SHA256.get(name)
    if expected and digest != expected:
        raise ValueError(f"Pinned source hash mismatch for {name}: {digest}")
    return text, digest, date_match.group(1)


def chapter_body(source_text: str, chapter: int) -> tuple[str, list[str], str, int]:
    lines = source_text.splitlines()
    verse_pattern = re.compile(rf"\|\|\s*{chapter}\.\d+(?:[–-]\d+)?\s*\|\|")
    first_verse = next((index for index, line in enumerate(lines) if verse_pattern.search(line)), None)
    if first_verse is None:
        raise ValueError(f"No chapter {chapter} verse marker found in source.")
    source_separators = [
        index for index, line in enumerate(lines[:first_verse]) if SEPARATOR_RE.fullmatch(line.strip())
    ]
    if not source_separators:
        raise ValueError(f"Cannot locate source body boundary for chapter {chapter}.")
    start = source_separators[-1] + 1

    # The editor's numbered variants follow the chapter after a separator. Inline
    # [n] apparatus keys are removed from reader text below, but the source snapshot
    # retains the notes and keys for exact auditability.
    footnote_lines = [i for i in range(first_verse + 1, len(lines)) if FOOTNOTE_LINE_RE.match(lines[i])]
    end = footnote_lines[0] if footnote_lines else len(lines)

    body_lines = lines[start:end]
    editorial_notes: list[str] = []
    kept_lines: list[str] = []
    for line in body_lines:
        if EDITORIAL_NOTE_LINE_RE.fullmatch(line.strip()):
            editorial_notes.append(line.strip())
            continue
        if SEPARATOR_RE.fullmatch(line.strip()):
            continue
        kept_lines.append(line)

    source_excerpt = "\n".join(body_lines).strip()
    clean_body = "\n".join(kept_lines)
    clean_body = FOOTNOTE_MARKER_RE.sub("", clean_body)
    clean_body = re.sub(r"[ \t]+$", "", clean_body, flags=re.MULTILINE)
    clean_body = re.sub(r"\n{3,}", "\n\n", clean_body).strip()
    if not clean_body:
        raise ValueError(f"Chapter {chapter} body is empty after source-boundary cleanup.")
    return source_excerpt, editorial_notes, clean_body, start + 1


def iast_to_devanagari_preserving_citations(source: str) -> tuple[str, list[str]]:
    citations: list[str] = []
    # Source uses an IAST space before avagraha (e.g. "o 'pi"); Sanskrit
    # orthography joins the avagraha to the preceding vowel.
    chunks: list[str] = []
    cursor = 0
    protected_re = re.compile(f"(?:{CITATION_RE.pattern})|(?:{VERSE_MARKER_RE.pattern})")
    for match in protected_re.finditer(source):
        if match.start() > cursor:
            piece = templates._iast_to_devanagari(source[cursor:match.start()])
            piece = piece.replace("||", "॥").replace("|", "।")
            piece = piece.translate(str.maketrans("0123456789", "०१२३४५६७८९"))
            chunks.append(piece)
        value = match.group(0)
        if value.startswith("||"):
            locator = VERSE_MARKER_RE.fullmatch(value.strip())
            if not locator:
                raise ValueError(f"Unrecognized verse locator: {value!r}")
            deva_locator = locator.group(1).translate(str.maketrans("0123456789", "०१२३४५६७८९"))
            chunks.append(f"॥ {deva_locator} ॥")
        else:
            citations.append(value)
            chunks.append(value)
        cursor = match.end()
    if cursor < len(source):
        piece = templates._iast_to_devanagari(source[cursor:])
        piece = piece.replace("||", "॥").replace("|", "।")
        piece = piece.translate(str.maketrans("0123456789", "०१२३४५६७८९"))
        chunks.append(piece)
    rendered = "".join(chunks)
    rendered = re.sub(r"\s+ऽ", "ऽ", rendered)
    # Any remaining ASCII prose is unsafe to present as Sanskrit. Bibliographic
    # citations and source locator suffixes are intentionally preserved verbatim.
    stripped = CITATION_RE.sub("", rendered)
    stripped = re.sub(r"॥\s*V?\d+\.\d+(?:[–-][A-Za-z0-9]+)?\s*॥", "", stripped)
    if re.search(r"[A-Za-z]", stripped):
        examples = sorted(set(re.findall(r"[A-Za-z][A-Za-z.'-]*", stripped)))[:20]
        raise ValueError(f"Unconverted non-citation Latin text: {examples}")
    return rendered, citations


def source_range(name: str, source_text: str, chapter: int) -> dict[str, object]:
    if name in PART_COVERAGE:
        lower, upper = PART_COVERAGE[name]
        return {"chapter": chapter, "part": PART_COVERAGE[name], "range": f"{chapter}.{lower}–{chapter}.{upper}"}
    if chapter == 3:
        # Source note distinguishes the ten verses absent from Medhātithi but
        # included as Vulgate text. Report both numbering series separately.
        standard = [int(m) for m in re.findall(rf"\|\|\s*3\.(\d+)\s*\|\|", source_text)]
        vulgate = [int(m) for m in re.findall(r"\|\|\s*V3\.(\d+)\s*\|\|", source_text)]
        return {
            "chapter": chapter,
            "medhatithiAnchors": f"3.{min(standard)}–3.{max(standard)}",
            "additionalVulgateOnlyAnchors": f"V3.{min(vulgate)}–V3.{max(vulgate)}" if vulgate else None,
            "note": "The source note says commentary is absent for verses 3.57–3.66. It prints V3.57–V3.65, then an unprefixed 3.66, and resumes at 3.57 / V3.67; these source markers are retained without reindexing.",
        }
    numbers = [int(m) for m in re.findall(rf"\|\|\s*{chapter}\.(\d+)\s*\|\|", source_text)]
    if not numbers:
        raise ValueError(f"No chapter {chapter} locator anchors found.")
    return {"chapter": chapter, "sourceAnchorRange": f"{chapter}.{min(numbers)}–{chapter}.{max(numbers)}"}


def main() -> None:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    READER_DIR.mkdir(parents=True, exist_ok=True)
    chapter_records: dict[str, object] = {}
    route_pages: dict[str, object] = {}
    source_hashes: dict[str, str] = {}
    for chapter, names in FILES.items():
        iast_parts: list[str] = []
        deva_parts: list[str] = []
        source_files: list[dict[str, object]] = []
        editorial_notes: list[str] = []
        all_citations: list[str] = []
        for name in names:
            raw = fetch_source(name)
            source_text, digest, source_date = validate_source_header(name, raw)
            local = SOURCE_DIR / name.replace("/", "_")
            if not local.exists():
                local.write_bytes(raw)
            source_hashes[name] = digest
            source_excerpt, notes, body, _body_start = chapter_body(source_text, chapter)
            devanagari, citations = iast_to_devanagari_preserving_citations(body)
            iast_parts.append(body)
            deva_parts.append(devanagari)
            editorial_notes.extend(notes)
            all_citations.extend(citations)
            source_url = RAW_BASE + quote(name, safe="")
            source_files.append({
                "filename": local.relative_to(ROOT).as_posix(),
                "originalFilename": name,
                "rawUrl": source_url,
                "revisionUrl": f"{REPOSITORY}/blob/{COMMIT}/austin/{quote(name, safe='')}",
                "sha256": digest,
                "sourceTimestamp": source_date,
                "bytes": len(raw),
                **source_range(name, source_excerpt, chapter),
            })

        # Chapter 8's four source parts are kept in order in one reader file; their
        # pinned per-part files and verse ranges remain explicit in the manifest.
        joined_iast = "\n\n".join(iast_parts)
        joined_deva = "\n\n".join(deva_parts)
        out_name = f"chapter-{chapter:02d}.txt"
        out_path = READER_DIR / out_name
        out_path.write_text(joined_deva.rstrip() + "\n", encoding="utf-8")
        route_pages[str(chapter)] = {
            "file": out_path.relative_to(ROOT / "Scriptures/Data").as_posix(),
            "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
            "title": f"अध्यायः {str(chapter).translate(str.maketrans('0123456789', '०१२३४५६७८९'))}",
            "revisionUrl": str(source_files[0]["revisionUrl"]),
            "sourceChapter": chapter,
        }
        chapter_records[str(chapter)] = {
            "readerFile": out_path.relative_to(ROOT).as_posix(),
            "readerSha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
            "sourceTextIastSha256": hashlib.sha256(joined_iast.encode("utf-8")).hexdigest(),
            "charactersDevanagari": sum("\u0900" <= ch <= "\u097f" for ch in joined_deva),
            "citationLocatorCount": len(all_citations),
            "sourceFiles": source_files,
            "editorialNotesOmittedFromReader": editorial_notes,
            "editorialNotePolicy": (
                "English editorial insertions are recorded here, not rendered as Sanskrit. "
                "Chapter 3's V-prefixed and unprefixed verse labels are retained as printed."
                if editorial_notes else None
            ),
        }

    manifest = {
        "schemaVersion": 1,
        "work": "Mānava-dharmaśāstra with Medhātithi's Manubhāṣya",
        "sourceEdition": "Patrick Olivelle's searchable electronic edition; each source-file header's update date is recorded below.",
        "sourceRepository": REPOSITORY,
        "sourceCommit": COMMIT,
        "attribution": ATTRIBUTION,
        "license": LICENSE,
        "licenseUrl": LICENSE_URL,
        "transcriptionMethod": "Mechanical IAST-to-Devanāgarī transliteration through library_work_templates._iast_to_devanagari; no translation or reconstruction.",
        "readerPolicy": {
            "citations": "Parenthetical bibliographic citation locators are preserved verbatim in Latin as identifiers, not Sanskrit prose.",
            "footnoteMarkers": "Inline numeric editorial variant-note markers are omitted from reader text; source snapshots retain all apparatus.",
            "chapter3": "The English editorial insertion about absent Medhātithi commentary is kept in source metadata; the Sanskrit Vulgate-only verses and their V-prefixed source markers are retained.",
        },
        "knownSourceLimitations": [
            "Olivelle's source preface reports that the available Medhātithi manuscripts are corrupt, especially in chapters VIII and IX and at the end of chapter XII; this import preserves the electronic edition and does not fill or emend those places.",
            "Chapter 3's English source note says commentary is absent for verses 3.57–3.66. The source prints V3.57–V3.65, then unprefixed 3.66, and resumes at 3.57 / V3.67; those labels are preserved as printed.",
        ],
        "coverage": {"chapterCount": 12, "chapterOrder": [str(n) for n in range(1, 13)], "chapters": chapter_records},
        "sourceHashes": source_hashes,
        "routes": {
            "manu/sanskrit-with-medhatithi-bhashya": {
                "source": "Patrick Olivelle's searchable electronic edition",
                "license": LICENSE,
                "licenseUrl": LICENSE_URL,
                "attribution": ATTRIBUTION,
                "keyDepth": 1,
                "chapterLabel": "अध्यायः",
                "chapterNumbering": "Arabic numerals",
                "pages": route_pages,
            }
        },
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Imported {len(chapter_records)} chapters; manifest: {MANIFEST.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
