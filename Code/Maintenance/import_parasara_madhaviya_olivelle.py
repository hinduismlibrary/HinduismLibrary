"""Import the pinned searchable Parāśara-Mādhavīya edition.

The upstream Markdown snapshots remain byte-for-byte under
Scriptures/Data/ParasharaMadhaviya/source. Reader files only remove presentation
markup and add non-display [[ROOT]] markers around source-bolded, numbered mūla
verse blocks. The markers let the Sanskrit reader keep mūla verses gray while
leaving commentary and its quotations in normal text.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
COMMIT = "01f4f6bdd87be132e529299c0a6b4bd3be61205f"
REPOSITORY = "https://github.com/vishvAsa/kalpAntaram"
RAW_ROOT = f"https://raw.githubusercontent.com/vishvAsa/kalpAntaram/{COMMIT}/"
INDEX_PATH = "dharmaH/smRtiH/parAsharaH/mAdhavIyam/_index.md"
LICENSE = "Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)"
LICENSE_URL = "https://creativecommons.org/licenses/by-sa/4.0/"
ATTRIBUTION = (
    "Pārāśara-mādhavīya, edited by V. S. Islampurkar, Bombay Sanskrit Series XLVII (1893); "
    "searchable electronic text transcribed by Patrick Olivelle and preserved in the "
    "vishvAsa/kalpAntaram repository at the pinned commit. The repository index calls "
    "the work CC BY 4.0 while linking to CC BY-SA 4.0; this import follows the stricter "
    "linked CC BY-SA 4.0 terms. Reader markers are non-display structure added by this site."
)

CHAPTER_PATHS = {
    1: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/01_AchAra-kANDam/01.md",
    2: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/01_AchAra-kANDam/02.md",
    3: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/01_AchAra-kANDam/03.md",
    4: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/04.md",
    5: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/05.md",
    6: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/06.md",
    7: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/07.md",
    8: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/08.md",
    9: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/09.md",
    10: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/10.md",
    11: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/11.md",
    12: "dharmaH/smRtiH/parAsharaH/mAdhavIyam/02_prAyashchittakANDam/12.md",
}

SOURCE_SHA256 = {
    1: "e335c58c1af948d7f56c7e50d048cbadd62f6c0b07a800a28d775c3c7b97ea15",
    2: "2a153996d0af9f5e498ee32000e81c8e2ea2d7e103c4fff433bb0bc4eafc5fd7",
    3: "9b7e64f1a97b12a9ff310189209b1665c7a4d7307efd29ee3d36d1692be4ba73",
    4: "8ff3117826985f91ff69af16c4766241a2e8d41907703f8c536f5751ca8c548a",
    5: "d08d83e3721a145d3532f471d446830ddedc6ed5253ab5a434fbeba7d289096a",
    6: "3e724ef6181efc5601945ad418f11046d84afadfa86f72cfb9819e856c4ab021",
    7: "3977a2f8cd7ab8f51146f37372456f29ca12d862cd0122515309931186323671",
    8: "03e70a3eefbde89d3e5feade5d9c70dfced38545eaf97ea5a86ec05b26886b90",
    9: "c85bfa921ff7469f4f9dd537deeb1b6e7b01b3e1fcf3969053432cf243cfd308",
    10: "108d0b1f6c95004e4df6a46e55748103d032cdf700b72d479cadff95cd8a7218",
    11: "f3f6e55102643dd6e9ef823f771b339df433440f58a2aa2153cc1b7f84769abf",
    12: "049796507dd882026fc663122331ce4724b85efaa14b21ab71855db64f72b641",
}

DATA_DIR = ROOT / "Scriptures/Data/ParasharaMadhaviya"
SOURCE_DIR = DATA_DIR / "source"
READER_DIR = DATA_DIR / "reader"
MANIFEST_PATH = ROOT / "Scriptures/Data/parasara-sayanamadhava-source-additions.json"

FULL_BOLD_QUOTE = re.compile(r"^\s*>\s*\*\*(.*?)\*\*\s*\\?\s*$")
NUMBERED_VERSE_END = re.compile(
    r"(?:॥|।)\s*[०-९0-9]+(?:[।.,][०-९0-9]+)*(?:[–—-][०-९0-9]+)?\s*(?:॥|।)\s*$"
)
PAGE_NUMBER = re.compile(r"\[\d+\]")
ROOT_OPEN = "[[ROOT]]"
ROOT_CLOSE = "[[/ROOT]]"
DEVANAGARI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def _fetch(path: str) -> bytes:
    request = Request(RAW_ROOT + path, headers={"User-Agent": "Vivekadrishti-library-source-import"})
    with urlopen(request, timeout=45) as response:
        return response.read()


def _source_bytes(chapter: int) -> bytes:
    source_path = SOURCE_DIR / f"chapter-{chapter:02d}.md"
    if source_path.exists():
        return source_path.read_bytes()
    return _fetch(CHAPTER_PATHS[chapter])


def _render_markdown(lines: list[str]) -> str:
    """Remove Markdown presentation while preserving all displayed source words."""
    output: list[str] = []
    root_candidates: list[str] = []
    quote_bold = False

    def flush_root() -> None:
        nonlocal root_candidates
        if not root_candidates:
            return
        # A root stanza must carry the edition's own numbered verse locator. This
        # excludes source quotation blocks that only have a bold editorial word.
        if any(NUMBERED_VERSE_END.search(line) for line in root_candidates):
            output.extend((ROOT_OPEN, *root_candidates, ROOT_CLOSE, ""))
        else:
            output.extend(root_candidates)
            output.append("")
        root_candidates = []

    def clean_inline(line: str) -> str:
        line = re.sub(r"</?(?:u|details|summary)>", "", line)
        line = re.sub(r"\*\*(.*?)\*\*", r"\1", line)
        line = re.sub(r"__(.*?)__", r"\1", line)
        line = re.sub(r"(?<!\w)\*(.*?)\*(?!\w)", r"\1", line)
        line = re.sub(r"(?<!\w)_(.*?)_(?!\w)", r"\1", line)
        # Spans in this edition sometimes carry bold formatting across source
        # line breaks, so line-local emphasis pairing can leave a delimiter.
        line = line.replace("**", "").replace("__", "")
        return line.rstrip().removesuffix("\\").rstrip()

    def clean_source_line(raw_line: str) -> str:
        return clean_inline(re.sub(r"^\s*>\s?", "", raw_line))

    for raw_line in lines:
        source_line = raw_line.rstrip()
        quote_match = re.match(r"^\s*>\s?(.*)$", source_line)
        if quote_match:
            raw_content = quote_match.group(1)
            pieces = raw_content.split("**")
            states: list[tuple[str, bool]] = []
            for index, piece in enumerate(pieces):
                states.append((piece, quote_bold))
                if index < len(pieces) - 1:
                    quote_bold = not quote_bold
            visible_for_bold_test = "".join(
                re.sub(r"\[\d+\]", "", piece)
                for piece, _is_bold in states
            )
            meaningful = re.sub(r"\s+", "", visible_for_bold_test)
            all_content_bold = bool(meaningful) and all(
                is_bold
                for piece, is_bold in states
                if re.sub(r"\[\d+\]", "", piece).strip()
            )
            content = clean_source_line(source_line)
            bold_text = clean_inline("".join(piece for piece, is_bold in states if is_bold))
            has_bold_numbered_verse = bool(NUMBERED_VERSE_END.search(bold_text))
            if all_content_bold:
                root_candidates.append(content)
            elif has_bold_numbered_verse:
                first_bold = next(index for index, (_piece, is_bold) in enumerate(states) if is_bold)
                last_bold = max(index for index, (_piece, is_bold) in enumerate(states) if is_bold)
                leading_plain = clean_inline("".join(piece for piece, _bold in states[:first_bold]))
                trailing_plain = clean_inline("".join(piece for piece, _bold in states[last_bold + 1:]))
                if leading_plain:
                    flush_root()
                    output.append(leading_plain)
                root_candidates.append(bold_text)
                if trailing_plain:
                    flush_root()
                    output.append(trailing_plain)
            else:
                flush_root()
                output.append(content)
            continue

        # A few source pages set a numbered mūla stanza as a bold paragraph
        # instead of a Markdown blockquote. Preserve the same explicit-root
        # treatment for those complete bold lines.
        full_bold = re.fullmatch(r"\s*\*\*(.*?)\*\*\s*", source_line)
        if full_bold:
            bold_paragraph = clean_inline(full_bold.group(1))
            if NUMBERED_VERSE_END.search(bold_paragraph):
                root_candidates.append(bold_paragraph)
                quote_bold = False
                continue

        flush_root()
        output.append(clean_source_line(source_line))
        quote_bold = False
    flush_root()

    # Keep the original paragraph boundaries; collapse only excess Markdown blank
    # lines that otherwise create unhelpful runs of empty screen space.
    rendered = "\n".join(output).strip()
    return re.sub(r"\n{3,}", "\n\n", rendered) + "\n"


def _keep_mula_root_markers(text: str) -> str:
    """Leave the source's closing Mādhavīya colophon in ordinary prose.

    Each chapter's explicit Parāśara mūla markers increase from the beginning
    through the last source verse. The source then prints a separate Mādhava
    closing stanza/colophon whose local number restarts at 1. That restart
    marks the commentary colophon, not another root verse.
    """
    latest_verse = 0
    after_colophon = False
    pieces: list[str] = []
    cursor = 0
    marker_re = re.compile(r"\[\[ROOT\]\]([\s\S]*?)\[\[/ROOT\]\]")
    verse_re = re.compile(
        r"(?:॥|।)\s*([०-९0-9]+(?:[।.,][०-९0-9]+)*(?:[–—-][०-९0-9]+)?)\s*(?:॥|।)"
    )
    for match in marker_re.finditer(text):
        pieces.append(text[cursor:match.start()])
        body = match.group(1)
        if after_colophon:
            pieces.append(body)
            cursor = match.end()
            continue
        verse_numbers: list[tuple[int, int]] = []
        for found in verse_re.finditer(body):
            label = found.group(1)
            number_part = re.split(r"[।.,]", label)[-1]
            range_parts = re.split(r"[–—-]", number_part)
            start = int(range_parts[0].translate(str.maketrans("०१२३४५६७८९", "0123456789")))
            end = int(range_parts[-1].translate(str.maketrans("०१२३४५६७८९", "0123456789")))
            verse_numbers.append((start, end))
        if not verse_numbers:
            raise ValueError("An explicit root block has no source verse locator")
        if any(start < latest_verse for start, _end in verse_numbers):
            after_colophon = True
            pieces.append(body)
        else:
            pieces.append(match.group(0))
            latest_verse = max(latest_verse, *(end for _start, end in verse_numbers))
        cursor = match.end()
    pieces.append(text[cursor:])
    return "".join(pieces)


def _root_verse_labels(text: str) -> list[str]:
    root_bodies = re.findall(r"\[\[ROOT\]\]([\s\S]*?)\[\[/ROOT\]\]", text)
    verse_re = re.compile(
        r"(?:॥|।)\s*([०-९0-9]+(?:[।.,][०-९0-9]+)*(?:[–—-][०-९0-9]+)?)\s*(?:॥|।)"
    )
    return [match.group(1) for body in root_bodies for match in verse_re.finditer(body)]


def build() -> dict:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    READER_DIR.mkdir(parents=True, exist_ok=True)
    source_hashes: dict[str, str] = {}
    chapter_records: dict[str, dict] = {}
    route_pages: dict[str, dict] = {}

    for chapter, source_rel in CHAPTER_PATHS.items():
        raw = _source_bytes(chapter)
        digest = hashlib.sha256(raw).hexdigest()
        if digest != SOURCE_SHA256[chapter]:
            raise ValueError(f"Pinned source hash mismatch in chapter {chapter}: {digest}")
        source_path = SOURCE_DIR / f"chapter-{chapter:02d}.md"
        source_path.write_bytes(raw)
        text = raw.decode("utf-8-sig")
        frontmatter = re.match(r"\A\+\+\+\s*\n.*?\n\+\+\+\s*\n", text, flags=re.DOTALL)
        if not frontmatter:
            raise ValueError(f"Missing TOML chapter heading in {source_rel}")
        title_match = re.search(r'^title\s*=\s*"([०-९0-9]+)"', frontmatter.group(0), re.MULTILINE)
        if not title_match:
            raise ValueError(f"No source chapter number in {source_rel}")
        source_number = int(title_match.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789")))
        if source_number != chapter:
            raise ValueError(f"Source chapter mismatch: expected {chapter}, found {source_number}")

        body = _keep_mula_root_markers(_render_markdown(text[frontmatter.end():].splitlines()))
        root_count = body.count(ROOT_OPEN)
        root_labels = _root_verse_labels(body)
        if not root_count or root_count != body.count(ROOT_CLOSE):
            raise ValueError(f"Chapter {chapter}: explicit mūla block markers are missing or unbalanced")
        if not root_labels:
            raise ValueError(f"Chapter {chapter}: no explicit source verse labels were retained")
        if re.search(r"(?:\*\*|</?u>|</?details>|</?summary>)", body):
            raise ValueError(f"Chapter {chapter}: Markdown presentation markup survived normalization")

        reader_path = READER_DIR / f"chapter-{chapter:02d}.txt"
        reader_path.write_text(body, encoding="utf-8")
        reader_hash = hashlib.sha256(reader_path.read_bytes()).hexdigest()
        source_url = RAW_ROOT + source_rel
        revision_url = f"{REPOSITORY}/blob/{COMMIT}/{source_rel}"
        source_hashes[str(chapter)] = digest
        route_pages[str(chapter)] = {
            "file": reader_path.relative_to(ROOT / "Scriptures/Data").as_posix(),
            "sha256": reader_hash,
            "title": f"पराशरस्मृतिः — माधवीयटीका — अध्यायः {str(chapter).translate(DEVANAGARI_DIGITS)}",
            "revisionUrl": revision_url,
            "sourceUrl": source_url,
            "sourceChapter": chapter,
        }
        chapter_records[str(chapter)] = {
            "sourcePath": source_rel,
            "sourceSha256": digest,
            "sourceBytes": len(raw),
            "readerFile": reader_path.relative_to(ROOT).as_posix(),
            "readerSha256": reader_hash,
            "readerBytes": len(reader_path.read_bytes()),
            "mulaBlockCount": root_count,
            "mulaVerseLabels": root_labels,
            "editionDivision": "acara-kanda" if chapter <= 3 else "prayascitta-kanda",
        }

    return {
        "schemaVersion": 1,
        "work": "Parāśara-smṛti with Sāyaṇa-Mādhava's Mādhavīya commentary",
        "sourceEdition": "V. S. Islampurkar, Bombay Sanskrit Series XLVII (1893), searchable electronic edition transcribed by Patrick Olivelle.",
        "sourceRepository": REPOSITORY,
        "sourceCommit": COMMIT,
        "sourceIndex": f"{REPOSITORY}/blob/{COMMIT}/{INDEX_PATH}",
        "attribution": ATTRIBUTION,
        "license": LICENSE,
        "licenseUrl": LICENSE_URL,
        "licenseNote": "The upstream index says CC BY 4.0 in prose but its license hyperlink resolves to CC BY-SA 4.0. This route records and follows the stricter linked BY-SA terms.",
        "transcriptionMethod": "The pinned source is already Devanāgarī. Only Markdown presentation syntax is removed; [[ROOT]] delimiters are non-display reader structure around the edition's bolded, numbered mūla blocks. No translation, reconstruction, or verse text is added.",
        "readerPolicy": {
            "rootMarkers": "[[ROOT]] and [[/ROOT]] delimit explicit mūla verse blocks. They are removed by the reader renderer and not displayed.",
            "commentary": "All unmarked content, including numbered quotations in the commentary, is rendered as normal commentary prose.",
            "normalization": "The byte-for-byte Markdown source snapshots are retained alongside reader files. Markdown emphasis, blockquote prefixes, underline/details tags, and hard-break backslashes are presentation syntax and are omitted from reader text.",
        },
        "coverage": {
            "chapterCount": 12,
            "chapterOrder": [str(n) for n in range(1, 13)],
            "chapters": chapter_records,
        },
        "sourceHashes": source_hashes,
        "routes": {
            "parasara/sanskrit-with-sayanamadhava-bhashya": {
                "source": "Pinned Parāśara-Mādhavīya searchable electronic edition",
                "license": LICENSE,
                "licenseUrl": LICENSE_URL,
                "attribution": ATTRIBUTION,
                "keyDepth": 1,
                "chapterLabel": "अध्यायः",
                "chapterNumbering": "Arabic numerals; rendered in Devanāgarī by the site",
                "pages": route_pages,
            }
        },
    }


def main() -> None:
    manifest = build()
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Imported 12 Parāśara–Mādhavīya chapters; manifest: {MANIFEST_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
