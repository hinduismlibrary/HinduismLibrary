"""Read and clean pinned Purāṇa chapter sources.

The Wikisource snapshots are MediaWiki/Wikitext files.  These helpers mirror
the cleaning rules used by the existing browser reader so static chapter pages
and the continuous edition reader show the same source text.
"""
from __future__ import annotations

from functools import lru_cache
from html import unescape
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
INDEX_PATH = DATA / "purana-chapter-index.json"
DEVA_DIGITS = "०१२३४५६७८९"


def to_ascii_digits(value: str) -> str:
    return str(value).translate(str.maketrans("०१२३४५६७८९", "0123456789"))


def normalize_danda_pairs(value: str) -> str:
    value = re.sub(r"[ \t]*(?:।){2,}[ \t]*", "॥ ", value)
    value = re.sub(r"[ \t]*(?:॥){2,}[ \t]*", "॥ ", value)
    return value


def _wiki_templates(text: str) -> str:
    for _ in range(60):
        if "{{" not in text:
            break
        new = re.sub(
            r"\{\{([^{}]*)\}\}",
            lambda match: " ".join(
                part.strip()
                for part in match.group(1).split("|")[1:]
                if re.search(r"[\u0900-\u097f]", part.strip())
                and not re.match(r"^[-\w ]+\s*=", part.strip())
            ),
            text,
        )
        if new == text:
            break
        text = new
    return text


def clean_wikitext(source: str) -> str:
    """Port of the browser's Wikisource cleaning pipeline."""
    text = str(source or "")
    text = text.replace("[[ROOT]]", "\ue000ROOTOPEN\ue001")
    text = text.replace("[[/ROOT]]", "\ue000ROOTCLOSE\ue001")
    text = re.sub(r"<!--[\s\S]*?-->", "", text)
    text = re.sub(r"\{\{header\b[\s\S]*?\}\}", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<ref\b[^>]*>[\s\S]*?</ref\s*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<ref\b[^>]*/>", "", text, flags=re.IGNORECASE)
    text = _wiki_templates(text)
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</?poem\b[^>]*>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(
        r"</?(?:div|p|span|small|big|center|blockquote|section|sup|sub|noinclude|includeonly|tr|td|table)\b[^>]*>",
        "\n",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[(?:https?://[^\s\]]+\s+)?([^\]]+)\]", r"\1", text)
    text = re.sub(r"'{2,5}", "", text)
    text = re.sub(r"^={2,}\s*|\s*={2,}$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*[*#;:]+\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"&nbsp;|&#160;", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"[ \t]+$", "", text, flags=re.MULTILINE)
    text = unescape(text)
    lines = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if re.match(r"^(?:वर्गः|Category|साँचा|Template|फ़ाइल|File)\s*:", line):
            line = ""
        elif line == "\ue000ROOTOPEN\ue001":
            line = "[[ROOT]]"
        elif line == "\ue000ROOTCLOSE\ue001":
            line = "[[/ROOT]]"
        elif re.fullmatch(r"[1-4]\.[1-4]\.\.[0-9]+", line):
            line = line.translate(str.maketrans("0123456789", DEVA_DIGITS))
        elif re.fullmatch(r"\d+(?:[.,]\d+){1,4}", line):
            line = line.translate(str.maketrans("0123456789", DEVA_DIGITS))
        elif line and (re.search(r"[\u0900-\u097f]", line) and not re.search(r"[A-Za-z]", line)):
            line = line.translate(str.maketrans("0123456789", DEVA_DIGITS))
        else:
            line = ""
        line = normalize_danda_pairs(line)
        lines.append(line)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _verse_marker_numbers(line: str) -> list[int] | None:
    text = re.sub(r"॥\s*बृह\.?\s*(?=[०-९0-9])", "॥ ", str(line or ""))
    source_locator = re.match(r"^\s*([0-9०-९]+(?:[.,][0-9०-९]+){1,4})\s*$", text)
    if source_locator:
        return [int(to_ascii_digits(part)) for part in source_locator.group(1).split(".")]
    expanded = re.search(r"(?:^|[\s।॥])([0-9०-९]+(?:[-\s]+[0-9०-९]+){1,3})\s*(?:॥|।)\s*$", text)
    if expanded:
        return [int(to_ascii_digits(part)) for part in re.split(r"[-\s]+", expanded.group(1))]
    marker = re.search(r"(?:^|[\s।॥])([0-9०-९]+(?:[.,][0-9०-९]+)*)\s*(?:॥|।)\s*$", text)
    if not marker:
        marker = re.search(r"(?:॥|।)\s*([0-9०-९]+(?:[.,][0-9०-९]+)*)\s*(?:॥|।)", text)
    return [int(to_ascii_digits(part)) for part in re.split(r"[.,]", marker.group(1))] if marker else None


def extract_source_section(text: str, section_key: str) -> str:
    key = [part for part in str(section_key or "").split(".") if part]
    if not key:
        return text
    lines = str(text or "").split("\n")
    chapter_markers = []
    for index, line in enumerate(lines):
        match = re.match(r"^\s*([0-9०-९]+)\s*\(\s*([0-9०-९]+)\s*\)\s*$", line)
        if match:
            chapter_markers.append({
                "index": index,
                "numbers": [to_ascii_digits(match.group(1))],
            })

    def matches(numbers: list[str]) -> bool:
        return all(
            index < len(numbers) and str(numbers[index]) == str(to_ascii_digits(part))
            for index, part in enumerate(key)
        )

    start = -1
    end = len(lines)
    if chapter_markers:
        selected = next((i for i, marker in enumerate(chapter_markers) if matches(marker["numbers"])), -1)
        if selected >= 0:
            start = 0 if selected == 0 else chapter_markers[selected - 1]["index"] + 1
            end = chapter_markers[selected + 1]["index"] if selected + 1 < len(chapter_markers) else len(lines)
    if start < 0:
        refs = []
        for index, line in enumerate(lines):
            numbers = _verse_marker_numbers(line)
            if numbers:
                refs.append({"index": index, "numbers": numbers})
        has_three_part = len(key) == 1 and any(len(ref["numbers"]) >= 3 and matches(ref["numbers"]) for ref in refs)
        section_refs = [ref for ref in refs if len(ref["numbers"]) >= 3] if has_three_part else refs
        selected = next(
            (
                i for i, ref in enumerate(section_refs)
                if len(ref["numbers"]) >= len(key)
                and all(str(ref["numbers"][index]) == str(to_ascii_digits(part)) for index, part in enumerate(key))
            ),
            -1,
        )
        if selected < 0:
            return text
        following = selected + 1
        while following < len(section_refs):
            numbers = section_refs[following]["numbers"]
            if len(numbers) >= len(key) and all(
                str(numbers[index]) == str(to_ascii_digits(part))
                for index, part in enumerate(key)
            ):
                following += 1
            else:
                break
        selected_line = lines[section_refs[selected]["index"]]
        starts_with_locator = bool(re.match(r"^\s*[0-9०-९]+(?:[.,][0-9०-९]+){1,4}\s*$", selected_line))
        start = 0 if selected == 0 else (section_refs[selected]["index"] if starts_with_locator else section_refs[selected - 1]["index"] + 1)
        end = section_refs[following]["index"] if following < len(section_refs) else len(lines)
    section = "\n".join(
        line for line in lines[start:end]
        if not re.match(r"^\s*[0-9०-९]+\s*\(\s*[0-9०-९]+\s*\)\s*$", line)
    ).strip()
    return section or text


def _colophon_split(text: str, start: int, end: int) -> list[str]:
    """Split a range page at its printed chapter colophons.

    The Ambikā-khaṇḍa range pages print ten chapters in one source page.
    Their OCR colophons occasionally split across lines or contain the
    observed variant घ्याय for ध्याय, so the splitter matches the actual
    printed colophon wording rather than relying on headings alone.
    """
    text = str(text or "")
    starts = [match.start() for match in re.finditer(r"इति\s+स्कन्दपुराणे", text)]
    expected = end - start + 1
    if len(starts) < expected - 1:
        return []
    chunks: list[str] = []
    previous_end = 0
    boundary_count = min(len(starts), expected - 1)
    for index, colophon_start in enumerate(starts[:boundary_count]):
        tail = text[colophon_start:colophon_start + 700]
        word = re.search(r"(?:अध्याय|ध्याय|घ्याय)", tail)
        if not word:
            return []
        after_word = colophon_start + word.end()
        line_end = text.find("\n", after_word)
        colophon_end = len(text) if line_end < 0 else line_end
        chunks.append(text[previous_end:colophon_end].strip())
        previous_end = colophon_end
    if len(starts) >= expected:
        # The final requested chapter includes the remaining tail.  In a
        # range page with a duplicated or extra OCR colophon this preserves
        # all printed text under the range's last chapter instead of dropping
        # it or inventing a separate chapter.
        chunks.append(text[previous_end:].strip())
    else:
        chunks.append(text[previous_end:].strip())
    if len(chunks) != expected:
        return []
    return chunks


@lru_cache(maxsize=64)
def _clean_file(relative: str) -> str:
    path = DATA / relative
    if not path.is_file():
        raise FileNotFoundError(f"Missing pinned Sanskrit source: {relative}")
    return clean_wikitext(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=16)
def _range_chunks(relative: str, start: int, end: int) -> tuple[str, ...]:
    return tuple(_colophon_split(_clean_file(relative), start, end))


def chapter_source_text(chapter: dict) -> str:
    if chapter.get("status") != "available":
        return ""
    relative = str(chapter.get("source_file", ""))
    text = _clean_file(relative)
    if chapter.get("split_mode") == "colophon-range":
        start = int(chapter.get("range_start") or 1)
        end = int(chapter.get("range_end") or 1)
        native = int(chapter.get("native_number") or 1)
        chunks = _range_chunks(relative, start, end)
        if len(chunks) == end - start + 1:
            return chunks[native - start]
        return ""
    if chapter.get("section_key"):
        return extract_source_section(text, str(chapter["section_key"]))
    return text


@lru_cache(maxsize=1)
def chapter_index() -> dict:
    return json.loads(INDEX_PATH.read_text(encoding="utf-8"))


def purana_works() -> dict[str, dict]:
    return chapter_index().get("works", {})


def find_chapter(work_id: str, chapter_number: int) -> dict | None:
    work = purana_works().get(work_id)
    if not work:
        return None
    return next((chapter for chapter in work["chapters"] if chapter["chapter"] == chapter_number), None)


def chapter_by_source_key(work_id: str, source_key: str) -> dict | None:
    work = purana_works().get(work_id)
    if not work:
        return None
    return next((chapter for chapter in work["chapters"] if chapter.get("source_key") == source_key), None)
