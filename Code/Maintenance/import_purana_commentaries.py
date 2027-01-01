"""Import Sanskrit Purāṇa commentaries from the checked-out VishvAsa corpus.

The importer extracts only explicitly identified Sanskrit commentary blocks
from the source Markdown (Devanāgarī text), preserving the source labels and
recording chapter coverage.  It writes self-contained JSON under
``Scriptures/Data/PuranaCommentaries`` so site builds do not depend on an
external checkout.
"""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import argparse
import gzip
import json
import re

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "Scriptures/Data/PuranaCommentaries"
CHAPTER_INDEX = ROOT / "Scriptures/Data/purana-chapter-index.json"


BHAGAVATA_COMMENTARIES = [
    {
        "id": "sridhara", "title": "भावार्थदीपिका", "author": "श्रीधरस्वामी",
        "work": "भावार्थदीपिका", "labels": ["श्रीधर-स्वामी (भावार्थ-दीपिका)"],
    },
    {
        "id": "viraraghava", "title": "भागवतचन्द्रचन्द्रिका", "author": "वीरराघवाचार्य",
        "work": "भागवतचन्द्रचन्द्रिका",
        "labels": ["वीरराघवः", "वीरराघवः [यान्त्रिकम्]"],
    },
    {
        "id": "vijayadhvaja", "title": "पादरत्नावली", "author": "विजयध्वजतीर्थ",
        "work": "पादरत्नावली", "labels": ["विजयध्वजः (पद-रत्नावली)"],
    },
    {
        "id": "visvanatha-cakravartin", "title": "सारार्थदर्शिनी", "author": "विश्वनाथचक्रवर्ती",
        "work": "सारार्थदर्शिनी", "labels": ["विश्वनाथ-चक्रवर्ती (सारार्थ-दर्शिनी)"],
    },
    {
        "id": "madhva", "title": "भागवततात्पर्यनिर्णय", "author": "मध्वाचार्य",
        "work": "भागवततात्पर्यनिर्णय", "labels": ["मध्वाचार्यः (भागवत-तात्पर्यम्)"],
    },
    {
        "id": "vallabha", "title": "सुबोधिनी", "author": "वल्लभाचार्य",
        "work": "सुबोधिनी", "labels": ["वल्लभाचार्यः (सुबोधिनी)"],
    },
    {
        "id": "jiva-krama", "title": "क्रमसन्दर्भ", "author": "जीवगोस्वामी",
        "work": "क्रमसन्दर्भ",
        "labels": ["जीव-गोस्वामी (क्रम-सन्दर्भः)"],
    },
    {
        "id": "jiva-brhat-krama", "title": "बृहत्क्रमसन्दर्भ", "author": "जीवगोस्वामी",
        "work": "बृहत्क्रमसन्दर्भ", "labels": ["जीव-गोस्वामी (बृहत्-क्रम-सन्दर्भः)"],
    },
    {
        "id": "jiva-laghu-vaisnava-tosani", "title": "लघुवैष्णवतोषणी", "author": "जीवगोस्वामी",
        "work": "लघुवैष्णवतोषणी", "labels": ["जीव-गोस्वामी (लघु-वैष्णव-तोषणी)"],
    },
    {
        "id": "sanatana-brhad-vaisnava-tosani", "title": "बृहद्वैष्णवतोषणी",
        "author": "सनातनगोस्वामी", "work": "बृहद्वैष्णवतोषणी",
        "labels": ["सनातन-गोस्वामी (बृहद्-वैष्णव-तोषणी)"],
    },
    {
        "id": "ganga-sahaya", "title": "अन्वितार्थप्रकाशिका", "author": "गङ्गासहायशर्मा",
        "work": "अन्वितार्थप्रकाशिका", "labels": ["गङ्गासहायः (अन्वितार्थ-प्रकाशिका)"],
    },
    {
        "id": "satyadharma-tirtha", "title": "भागवतटिप्पनी", "author": "सत्यधर्मतीर्थ",
        "work": "भागवतटिप्पनी", "labels": ["सत्यधर्मतीर्थः (भागवत-टिप्पनी)"],
    },
    {
        "id": "vamsidhara", "title": "भावार्थदीपिकाप्रकाश", "author": "वंशीधर",
        "work": "भावार्थदीपिकाप्रकाश",
        "labels": ["वंशीधरः (भावार्थ-दीपिका-प्रकाशः)"],
    },
    {
        "id": "yadavarya", "title": "भागवतप्रकाशिका", "author": "यादवार्य",
        "work": "भागवतप्रकाशिका", "labels": ["यादवार्यः (भागवत-प्रकाशिका)"],
    },
    {
        "id": "sukadeva", "title": "सिद्धान्तप्रदीप", "author": "शुकदेव",
        "work": "सिद्धान्तप्रदीप", "labels": ["शुकदेवः (सिद्धान्त-प्रदीपः)"],
    },
    {
        "id": "giridhara", "title": "बालप्रबोधिनी", "author": "गिरिधरगोस्वामी",
        "work": "बालप्रबोधिनी", "labels": ["गिरिधरः (बाल-प्रबोधिनी)"],
    },
    {
        "id": "tamraparni-anandatirtha", "title": "प्रमेयचन्द्रिका",
        "author": "ताम्रपर्णी-आनन्दतीर्थाचार्य", "work": "प्रमेयचन्द्रिका",
        "labels": ["ताम्रपर्णी-आनन्दतीर्थाचार्यः (प्रमेय-चन्द्रिका)"],
    },
    {
        "id": "sumanoranjini", "title": "सुमनोरञ्जिनी", "author": "गूढकर्ता",
        "work": "सुमनोरञ्जिनी", "labels": ["सुमनोरञ्जिनी (गूढकर्तृका)"],
    },
    {
        "id": "vamsapalli-srinivasa", "title": "भागवतटिप्पनी",
        "author": "वंशपल्ली-श्रीनिवासतीर्थ", "work": "भागवतटिप्पनी",
        "labels": ["वंशपल्ली-श्रीनिवासतीर्थः (भागवत-टिप्पनी)"],
    },
    {
        "id": "baladeva-vidyabhusana", "title": "वैष्णवानन्दिनी",
        "author": "बलदेवविद्याभूषण", "work": "वैष्णवानन्दिनी",
        "labels": ["बलदेव-विद्याभूषणः (वैष्णवानन्दिनी)"],
    },
    {
        "id": "satyabhinava-tirtha", "title": "दुर्घटभावदीपिका",
        "author": "सत्याभिनवतीर्थ", "work": "दुर्घटभावदीपिका",
        "labels": ["सत्याभिनवतीर्थः (दुर्घट-भाव-दीपिका)"],
    },
    {
        "id": "chalari-sesa", "title": "भागवतटिप्पनी", "author": "छलारीशेषाचार्य",
        "work": "भागवतटिप्पनी", "labels": ["छलारी-शेषाचार्यः (भागवत-टिप्पनी)"],
    },
    {
        "id": "srinatha-cakravartin", "title": "चैतन्यमतमञ्जुषा",
        "author": "श्रीनाथचक्रवर्ती", "work": "चैतन्यमतमञ्जुषा",
        "labels": ["श्रीनाथ-चक्रवर्ती (चैतन्य-मत-मञ्जुषा)"],
    },
    {
        "id": "narayana-bhatta", "title": "श्रीरसिकाह्लादिनी", "author": "नारायणभट्ट",
        "work": "श्रीरसिकाह्लादिनी", "labels": ["नारायण-भट्टः (श्री-रसिकाह्लादिनी)"],
    },
    {
        "id": "lingeri-srinivasa", "title": "भागवतटिप्पनी",
        "author": "लिङ्गेरीश्रीनिवासाचार्य", "work": "भागवतटिप्पनी",
        "labels": ["लिङ्गेरी-श्रीनिवासाचार्यः (भागवत-टिप्पनी)"],
    },
    {
        "id": "sudarsana-suri", "title": "भागवतव्याख्या", "author": "श्रीसुदर्शनसूरि",
        "work": "भागवतव्याख्या",
        "labels": ["श्रीसुदर्शनसूरिः", "श्रीसुदर्शनसूरिः [यान्त्रिकम्]"],
    },
    {
        "id": "vyasatattvajna", "title": "मन्दनन्दिनी", "author": "व्यासतत्त्वज्ञ",
        "work": "मन्दनन्दिनी", "labels": ["व्यासतत्त्वज्ञः (मन्दनन्दिनी)"],
    },
    {
        "id": "chatti-vyakhya", "title": "चट्टीव्याख्या", "author": "चट्टीजनार्दन",
        "work": "चट्टीव्याख्या", "labels": ["चट्टी-व्याख्या (भागवत-टिप्पनी)"],
    },
    {
        "id": "hemadri", "title": "कैवल्यदीपिका", "author": "हेमाद्रि",
        "work": "कैवल्यदीपिका", "labels": ["हेमाद्रिः (कैवल्य-दीपिका)"],
    },
    {
        "id": "sanatana-digdarsini", "title": "दिग्दर्शिनी", "author": "सनातनगोस्वामी",
        "work": "दिग्दर्शिनी", "labels": ["सनातन-गोस्वामी (दिग्-दर्शिनी)"],
    },
    {
        "id": "nilakantha", "title": "नीलकण्ठी", "author": "नीलकण्ठ",
        "work": "नीलकण्ठी", "labels": ["नीलकण्ठी"],
    },
    {
        "id": "panghri-srinivasa", "title": "विरोधोद्धार",
        "author": "पाङ्घरीश्रीनिवासाचार्य", "work": "विरोधोद्धार",
        "labels": ["पाङ्घरी-श्रीनिवासाचार्यः (विरोधोद्धारः)"],
    },
    {
        "id": "prabodhananda-sarasvati", "title": "श्रुतिस्तुतिव्याख्या",
        "author": "प्रबोधानन्दसरस्वती", "work": "श्रुतिस्तुतिव्याख्या",
        "labels": ["प्रबोधानन्द-सरस्वती (श्रुति-स्तुति-व्याख्या)"],
    },
    {
        "id": "sridharanuyayini", "title": "श्रीधरानुयायिनी", "author": "श्रीधरानुयायी",
        "work": "श्रीधरानुयायिनी", "labels": ["श्रीधरानुयायिनी"],
    },
    {
        "id": "madhusudana-sarasvati", "title": "परमहंसप्रिया",
        "author": "मधुसूदनसरस्वती", "work": "परमहंसप्रिया",
        "labels": ["मधुसूदन-सरस्वती (परमहंस-प्रिया)"],
    },
    {
        "id": "srinivasa-catuhsloki", "title": "चतुःश्लोकीभाष्य",
        "author": "श्रीनिवासाचार्य", "work": "चतुःश्लोकीभाष्य",
        "labels": ["श्रीनिवासाचार्य-कृत-चतुः-श्लोकी-भाष्यम्"],
    },
]


def clean_commentary(text: str) -> str:
    text = str(text or "")
    text = text.replace("\r", "").replace("\u00a0", " ")
    text = re.sub(r"^\s*\[\^[^\]]+\]:.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\[\^[^\]]+\]", "", text)
    text = re.sub(r"\+{3}\([^)]*\)\+{3}", "", text)
    text = re.sub(r"\+{3}.*?\+{3}", "", text)
    text = text.replace("**", "").replace("__", "")
    text = text.replace("*", "")
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if not re.search(r"[\u0900-\u097f]", line):
            continue
        lines.append(line)
    cleaned = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", cleaned)


_DEV = str.maketrans("०१२३४५६७८९", "0123456789")


def _ascii_number(value: str) -> str:
    return str(value or "").translate(_DEV)


def _marker_at_end(line: str) -> str:
    stripped = line.strip()
    patterns = (
        r"([०-९0-9]+(?:\s*\.\s*[०-९0-9]+)?(?:\s*[-–]\s*[०-९0-9]+)?)\s*(?:॥|।)+\s*$",
        r"[ \t]+([०-९0-9]+(?:\s*[-–]\s*[०-९0-9]+)?)\s*$",
    )
    for index, pattern in enumerate(patterns):
        match = re.search(pattern, stripped)
        if not match:
            continue
        if index == 1 and not re.search(r"[ \t]+[०-९0-9]", stripped):
            continue
        return match.group(1).strip()
    return ""


def _parse_marker(raw: str, chapter: int) -> str:
    raw = re.sub(r"\s+", " ", str(raw or "").strip())
    if not raw:
        return ""
    dotted = re.fullmatch(
        r"([०-९0-9]+)\s*\.\s*([०-९0-9]+)(?:\s*[-–]\s*([०-९0-9]+))?", raw
    )
    if dotted:
        chapter_number = int(_ascii_number(dotted.group(1)))
        if chapter_number != chapter:
            return ""
        first = int(_ascii_number(dotted.group(2)))
        last = int(_ascii_number(dotted.group(3))) if dotted.group(3) else first
        if last < first:
            return ""
        return str(first) if first == last else f"{first}-{last}"
    simple = re.fullmatch(r"([०-९0-9]+)(?:\s*[-–]\s*([०-९0-9]+))?", raw)
    if not simple:
        return ""
    first = int(_ascii_number(simple.group(1)))
    last = int(_ascii_number(simple.group(2))) if simple.group(2) else first
    if last < first:
        last = first
    return str(first) if first == last else f"{first}-{last}"


def _marker_from_line(line: str, chapter: int) -> str:
    return _parse_marker(_marker_at_end(line), chapter)


def _split_root_units(text: str, chapter: int) -> list[dict]:
    units: list[dict] = []
    current: list[str] = []
    for line in str(text or "").splitlines():
        line = line.rstrip()
        if not line.strip():
            continue
        current.append(line.strip())
        marker = _marker_from_line(line, chapter)
        if marker:
            units.append({"verse": marker, "text": "\n".join(current)})
            current = []
    if current:
        if units:
            units[-1]["text"] += "\n" + "\n".join(current)
        else:
            units.append({"verse": "", "text": "\n".join(current)})
    return units


def _split_commentary_parts(text: str, chapter: int) -> list[dict]:
    text = str(text or "").strip()
    if not text:
        return []
    marker_re = re.compile(
        r"(?:॥|।)\s*([०-९0-9]+(?:\s*\.\s*[०-९0-9]+)?(?:\s*[-–]\s*[०-९0-9]+)?)\s*(?:॥|।)"
    )
    parts: list[dict] = []
    position = 0
    for match in marker_re.finditer(text):
        marker = _parse_marker(match.group(1), chapter)
        if not marker:
            continue
        chunk = text[position:match.end()].strip()
        if chunk:
            parts.append({"marker": marker, "text": chunk})
        position = match.end()
    leftover = text[position:].strip()
    if leftover:
        if parts:
            if not re.match(r"^(?:इति\s+श्री|इति\s+श्रीम)", leftover):
                parts[-1]["text"] += "\n\n" + leftover
        elif not re.match(r"^(?:इति\s+श्री|इति\s+श्रीम)", leftover):
            parts.append({"marker": "", "text": leftover})
    return parts


def _root_text_has_marker(text: str, chapter: int) -> bool:
    return bool(text) and any(
        _marker_from_line(line, chapter) for line in text.splitlines()
    )


def parse_source_blocks(path: Path, chapter: int) -> list[dict]:
    if not path.is_file():
        return []
    soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    top = soup.find_all("details", recursive=False)
    blocks: list[dict] = []
    pending_speaker = ""
    last_num = 0
    index = 0
    while index < len(top):
        details = top[index]
        summary = details.find("summary", recursive=False)
        if not summary:
            index += 1
            continue
        label = summary.get_text(" ", strip=True)
        if label.startswith("मूलम् (वचनम्)"):
            for nested in details.find_all("summary"):
                nested.decompose()
            speaker = clean_commentary(details.get_text("\n", strip=True))
            if speaker:
                pending_speaker = speaker
            index += 1
            continue
        if not label.startswith("विश्वास-प्रस्तुतिः"):
            index += 1
            continue

        for nested in details.find_all("summary"):
            nested.decompose()
        verse_raw = details.get_text("\n", strip=True)
        tikas = None
        next_index = index + 1
        while next_index < len(top):
            sibling = top[next_index]
            sibling_summary = sibling.find("summary", recursive=False)
            if sibling_summary:
                sibling_label = sibling_summary.get_text(" ", strip=True)
                if sibling_label.startswith("सर्वाष् टीकाः"):
                    tikas = sibling
                    break
                if sibling_label.startswith("विश्वास-प्रस्तुतिः"):
                    break
            next_index += 1

        mula = ""
        label_texts: dict[str, list[str]] = {}
        if tikas is not None:
            for det in tikas.find_all("details"):
                if det.find("details"):
                    continue
                summary_inner = det.find("summary", recursive=False)
                if not summary_inner:
                    continue
                inner_label = summary_inner.get_text(" ", strip=True)
                if inner_label == "मूलम्" or (
                    inner_label.startswith("मूलम् (")
                    and "(वचनम्)" not in inner_label
                    and "(समाप्तिः)" not in inner_label
                ):
                    for nested in det.find_all("summary"):
                        nested.decompose()
                    mula_raw = det.get_text("\n", strip=True)
                    mula_raw = re.split(r"\n_{3,}\s*\n", mula_raw, maxsplit=1)[0]
                    candidate = clean_commentary(mula_raw)
                    if candidate and not mula:
                        mula = candidate
                    continue
            for det in tikas.find_all("details"):
                if det.find("details"):
                    continue
                summary_inner = det.find("summary", recursive=False)
                if not summary_inner:
                    continue
                inner_label = summary_inner.get_text(" ", strip=True)
                for nested in det.find_all("summary"):
                    nested.decompose()
                text = clean_commentary(det.get_text("\n", strip=True))
                if text:
                    label_texts.setdefault(inner_label, []).append(text)

        verse_clean = clean_commentary(verse_raw)
        if _root_text_has_marker(verse_clean, chapter) and not (
            "+++" in verse_raw or "**" in verse_raw
        ):
            root_text = verse_raw and verse_clean
        elif _root_text_has_marker(mula, chapter):
            root_text = mula
        elif _root_text_has_marker(verse_clean, chapter):
            root_text = verse_clean
        elif mula:
            root_text = mula
        else:
            root_text = verse_clean
        if pending_speaker:
            root_text = pending_speaker + "\n" + root_text
            pending_speaker = ""

        roots = _split_root_units(root_text, chapter)
        if roots:
            previous = last_num
            for unit in roots:
                if not unit["verse"]:
                    previous += 1
                    unit["verse"] = str(previous)
                else:
                    tail = unit["verse"].split("-")[-1]
                    previous = int(tail) if tail.isdigit() else previous + 1
            last_num = previous
            blocks.append({
                "roots": roots,
                "labels": label_texts,
                "summary": label,
            })
        index = next_index + 1 if tikas is not None else index + 1
    return blocks


def _expand_root_unit(unit: dict) -> list[int]:
    verse = str(unit.get("verse", ""))
    if "-" in verse:
        first, last = verse.split("-", 1)
        if first.isdigit() and last.isdigit():
            return list(range(int(first), int(last) + 1))
    return [int(verse)] if verse.isdigit() else []


def _range_for_key(key: str) -> tuple[int, int] | None:
    if "-" in key:
        first, last = key.split("-", 1)
        if first.isdigit() and last.isdigit():
            return int(first), int(last)
        return None
    if key.isdigit():
        return int(key), int(key)
    return None


def align_occurrences(
    occurrences: list[dict],
    chapter_roots: list[dict],
    chapter: int,
) -> list[dict]:
    root_by_number: dict[int, dict] = {}
    ordered_roots: list[dict] = []
    for unit in chapter_roots:
        numbers = _expand_root_unit(unit)
        if not numbers:
            continue
        ordered_roots.append(unit)
        for number in numbers:
            root_by_number[number] = unit
    if not root_by_number:
        return []
    all_numbers = sorted(root_by_number)
    all_number_set = set(all_numbers)

    parts: list[dict] = []
    for occurrence in occurrences:
        for chunk in _split_commentary_parts(occurrence["text"], chapter):
            chunk["block_roots"] = occurrence["block_roots"]
            parts.append(chunk)
    if not parts:
        return []

    marker_parts = [part for part in parts if part.get("marker")]
    best: tuple[tuple, int] | None = None
    if marker_parts:
        deltas = [0] + [value for distance in range(1, 41) for value in (-distance, distance)]
        for delta in deltas:
            valid = 0
            inversions = 0
            last_end = 0
            for part in marker_parts:
                parsed = _range_for_key(part["marker"])
                if not parsed:
                    continue
                first, last = parsed[0] + delta, parsed[1] + delta
                if (
                    first < 1
                    or last < first
                    or first not in all_number_set
                    or last not in all_number_set
                    or any(number not in all_number_set for number in range(first, last + 1))
                ):
                    continue
                valid += 1
                if last_end and first < last_end:
                    inversions += 1
                last_end = max(last_end, last)
            score = (valid, -inversions, -abs(delta))
            if valid and (best is None or score > best[0]):
                best = (score, delta)
    delta = best[1] if best else 0

    def root_text_for_numbers(first: int, last: int) -> tuple[str, str]:
        texts: list[str] = []
        seen: set[int] = set()
        for number in range(first, last + 1):
            unit = root_by_number.get(number)
            if not unit or id(unit) in seen:
                continue
            seen.add(id(unit))
            texts.append(str(unit.get("text", "")))
        key = str(first) if first == last else f"{first}-{last}"
        return key, "\n\n".join(texts)

    def root_text_for_block(block_roots: list[dict]) -> tuple[str, str]:
        numbers: list[int] = []
        for unit in block_roots:
            numbers.extend(_expand_root_unit(unit))
        if not numbers:
            return "", ""
        first, last = min(numbers), max(numbers)
        return root_text_for_numbers(first, last)

    accumulator: dict[str, dict] = {}
    for part in parts:
        key = ""
        root_text = ""
        marker = part.get("marker", "")
        if marker:
            parsed = _range_for_key(marker)
            if parsed:
                first, last = parsed[0] + delta, parsed[1] + delta
                if (
                    first in all_number_set
                    and last in all_number_set
                    and last >= first
                    and all(number in all_number_set for number in range(first, last + 1))
                ):
                    key, root_text = root_text_for_numbers(first, last)
        if not key:
            key, root_text = root_text_for_block(part.get("block_roots") or [])
        if not key:
            continue
        text = str(part.get("text", "")).strip()
        if not text:
            continue
        if key in accumulator:
            if text not in accumulator[key]["text"]:
                accumulator[key]["text"] += "\n\n" + text
        else:
            accumulator[key] = {"verse": key, "root": root_text, "text": text}

    def sort_key(entry: dict) -> tuple[int, int]:
        parsed = _range_for_key(entry["verse"])
        return parsed if parsed else (10**9, 10**9)

    return sorted(accumulator.values(), key=sort_key)


def _chapter_files(base: Path, key_func) -> dict[str, list[Path]]:
    files: dict[str, list[Path]] = {}
    for path in sorted(base.rglob("*.md")):
        if path.name == "_index.md":
            continue
        if re.match(r"^\d+[A-Za-z]", path.stem):
            continue
        key = key_func(path)
        if key:
            files.setdefault(key, []).append(path)
    return files


def bhagavata_chapter_key(path: Path, base: Path) -> str:
    relative = path.relative_to(base)
    folder = relative.parts[0]
    if folder == "0":
        return ""
    canto_match = re.match(r"^(\d+)", folder)
    if not canto_match:
        return ""
    canto = int(canto_match.group(1))
    chapter_match = re.match(r"^(\d+)", path.stem)
    if not chapter_match:
        return ""
    return f"{canto}.{int(chapter_match.group(1))}"


def import_bhagavata(vaishnava: Path) -> tuple[dict[str, dict], dict[str, list[dict]]]:
    base = vaishnava / "bhAgavatam/sarva-prastutiH"
    chapter_keys = {
        chapter["source_key"]
        for chapter in json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"]["bhagavata-purana"]["chapters"]
    }
    files_by_key = {
        key: paths
        for key, paths in _chapter_files(
            base, lambda path: bhagavata_chapter_key(path, base)
        ).items()
        if key in chapter_keys
    }
    label_to_meta = {label: meta for meta in BHAGAVATA_COMMENTARIES for label in meta["labels"]}
    roots_by_chapter: dict[str, list[dict]] = {}
    occurrences: dict[str, dict[str, list[dict]]] = {}
    for chapter_key, paths in sorted(files_by_key.items()):
        chapter_number = int(chapter_key.split(".")[1])
        chapter_roots: list[dict] = []
        seen_root_verses: set[str] = set()
        for path in paths:
            blocks = parse_source_blocks(path, chapter_number)
            for block in blocks:
                for unit in block["roots"]:
                    if unit["verse"] not in seen_root_verses:
                        seen_root_verses.add(unit["verse"])
                        chapter_roots.append(unit)
                for label, meta in label_to_meta.items():
                    texts = block["labels"].get(label, [])
                    if not texts:
                        continue
                    combined = "\n\n".join(dict.fromkeys(texts)).strip()
                    if not combined:
                        continue
                    occurrences.setdefault(meta["id"], {}).setdefault(chapter_key, []).append({
                        "block_roots": block["roots"],
                        "text": combined,
                    })
        if chapter_roots:
            roots_by_chapter[chapter_key] = chapter_roots

    results: dict[str, dict] = {}
    for meta in BHAGAVATA_COMMENTARIES:
        result = {
            "schemaVersion": 1,
            "work": "bhagavata-purana",
            "id": meta["id"],
            "title": meta["work"],
            "sanskritTitleDeva": meta["title"],
            "author": meta["author"],
            "source": "vishvAsa/purANam_vaiShNavam — brought to you by the Sri Vaishnava community",
            "sourcePath": "bhAgavatam/sarva-prastutiH",
            "sourceLabels": meta["labels"],
            "coverageNote": "Sanskrit commentary blocks present in the local VishvAsa Bhāgavata compilation; coverage varies by chapter.",
            "chapters": {},
        }
        for chapter_key, chapter_occurrences in sorted(
            occurrences.get(meta["id"], {}).items(), key=lambda item: tuple(int(part) for part in item[0].split("."))
        ):
            chapter_roots = roots_by_chapter.get(chapter_key, [])
            if not chapter_roots:
                continue
            units = align_occurrences(
                chapter_occurrences, chapter_roots, int(chapter_key.split(".")[1])
            )
            if not units:
                continue
            result["chapters"][chapter_key] = {
                "text": "\n\n".join(unit["text"] for unit in units),
                "units": [{"verse": unit["verse"], "text": unit["text"]} for unit in units],
                "sourceLabels": list(meta["labels"]),
            }
        results[meta["id"]] = result
    return results, roots_by_chapter


def import_vishnu(vaishnava: Path) -> tuple[dict[str, dict], dict[str, list[dict]]]:
    base = vaishnava / "viShNu-purANam/sarva-prastutiH"
    definitions = [
        {
            "id": "sridhara", "title": "आत्मप्रकाश", "author": "श्रीधरस्वामी",
            "label": "श्रीधरः", "sourcePath": "viShNu-purANam/sarva-prastutiH",
        },
        {
            "id": "vishnucitta", "title": "विष्णुचित्तीयव्याख्या", "author": "विष्णुचित्त",
            "label": "विष्णुचित्तः", "sourcePath": "viShNu-purANam/sarva-prastutiH",
        },
    ]
    chapter_keys = {
        chapter["source_key"]
        for chapter in json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"]["visnu-purana"]["chapters"]
    }
    label_to_definition = {item["label"]: item for item in definitions}

    def key_for(path: Path) -> str:
        relative = path.relative_to(base)
        if len(relative.parts) < 2 or not re.fullmatch(r"\d+", relative.parts[0]):
            return ""
        division = re.match(r"^(\d+)", relative.parts[0])
        chapter_match = re.match(r"^(\d+)", path.stem)
        if not division or not chapter_match:
            return ""
        return f"{int(division.group(1))}.{int(chapter_match.group(1))}"

    files_by_key = {
        key: paths
        for key, paths in _chapter_files(base, key_for).items()
        if key in chapter_keys
    }
    roots_by_chapter: dict[str, list[dict]] = {}
    occurrences: dict[str, dict[str, list[dict]]] = {}
    for chapter_key, paths in sorted(
        files_by_key.items(), key=lambda item: tuple(int(part) for part in item[0].split("."))
    ):
        chapter_number = int(chapter_key.split(".")[1])
        chapter_roots: list[dict] = []
        seen_root_verses: set[str] = set()
        for path in paths:
            blocks = parse_source_blocks(path, chapter_number)
            for block in blocks:
                for unit in block["roots"]:
                    if unit["verse"] not in seen_root_verses:
                        seen_root_verses.add(unit["verse"])
                        chapter_roots.append(unit)
                for label, definition in label_to_definition.items():
                    texts = block["labels"].get(label, [])
                    if not texts:
                        continue
                    combined = "\n\n".join(dict.fromkeys(texts)).strip()
                    if not combined:
                        continue
                    occurrences.setdefault(definition["id"], {}).setdefault(chapter_key, []).append({
                        "block_roots": block["roots"],
                        "text": combined,
                    })
        if chapter_roots:
            roots_by_chapter[chapter_key] = chapter_roots

    results: dict[str, dict] = {}
    for definition in definitions:
        result = {
            "schemaVersion": 1,
            "work": "visnu-purana",
            "id": definition["id"],
            "title": definition["title"],
            "sanskritTitleDeva": definition["title"],
            "author": definition["author"],
            "source": "vishvAsa/purANam_vaiShNavam — brought to you by the Sri Vaishnava community",
            "sourcePath": definition["sourcePath"],
            "sourceLabels": [definition["label"]],
            "coverageNote": "Sanskrit commentary blocks present in the local VishvAsa Viṣṇu Purāṇa compilation.",
            "chapters": {},
        }
        for chapter_key, chapter_occurrences in sorted(
            occurrences.get(definition["id"], {}).items(),
            key=lambda item: tuple(int(part) for part in item[0].split(".")),
        ):
            chapter_roots = roots_by_chapter.get(chapter_key, [])
            if not chapter_roots:
                continue
            units = align_occurrences(
                chapter_occurrences, chapter_roots, int(chapter_key.split(".")[1])
            )
            if not units:
                continue
            result["chapters"][chapter_key] = {
                "text": "\n\n".join(unit["text"] for unit in units),
                "units": [{"verse": unit["verse"], "text": unit["text"]} for unit in units],
                "sourceLabels": [definition["label"]],
            }
        results[definition["id"]] = result
    return results, roots_by_chapter


def import_linga(vishvasa: Path) -> tuple[dict[str, dict], dict[str, list[dict]]]:
    base = vishvasa / "shaivam/linga-purANam"
    label = "गणेशबल्लालनाटुः (शिवतोषिणी)"
    chapter_keys = {
        chapter["source_key"]
        for chapter in json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"]["linga-purana"]["chapters"]
    }

    def key_for(path: Path) -> str:
        relative = path.relative_to(base)
        if len(relative.parts) < 2 or not re.fullmatch(r"\d+", relative.parts[0]):
            return ""
        chapter_match = re.match(r"^(\d+)", path.stem)
        if not chapter_match:
            return ""
        return f"{int(relative.parts[0])}.{int(chapter_match.group(1))}"

    files_by_key = {
        key: paths
        for key, paths in _chapter_files(base, key_for).items()
        if key in chapter_keys
    }
    roots_by_chapter: dict[str, list[dict]] = {}
    occurrences: dict[str, list[dict]] = {}
    for chapter_key, paths in sorted(
        files_by_key.items(), key=lambda item: tuple(int(part) for part in item[0].split("."))
    ):
        chapter_number = int(chapter_key.split(".")[1])
        chapter_roots: list[dict] = []
        seen_root_verses: set[str] = set()
        for path in paths:
            blocks = parse_source_blocks(path, chapter_number)
            for block in blocks:
                for unit in block["roots"]:
                    if unit["verse"] not in seen_root_verses:
                        seen_root_verses.add(unit["verse"])
                        chapter_roots.append(unit)
                texts = block["labels"].get(label, [])
                if not texts:
                    continue
                combined = "\n\n".join(dict.fromkeys(texts)).strip()
                if not combined:
                    continue
                occurrences.setdefault(chapter_key, []).append({
                    "block_roots": block["roots"],
                    "text": combined,
                })
        if chapter_roots:
            roots_by_chapter[chapter_key] = chapter_roots

    result = {
        "schemaVersion": 1,
        "work": "linga-purana",
        "id": "shivatosini",
        "title": "शिवतोषिणी",
        "sanskritTitleDeva": "शिवतोषिणी",
        "author": "गणेशबल्लालनाटु",
        "source": "vishvAsa/purANam — shaivam/linga-purANam",
        "sourcePath": "shaivam/linga-purANam",
        "sourceLabels": [label],
        "coverageNote": "Sanskrit commentary blocks present in the local VishvAsa Liṅga Purāṇa compilation.",
        "chapters": {},
    }
    for chapter_key, chapter_occurrences in sorted(
        occurrences.items(), key=lambda item: tuple(int(part) for part in item[0].split("."))
    ):
        chapter_roots = roots_by_chapter.get(chapter_key, [])
        if not chapter_roots:
            continue
        units = align_occurrences(
            chapter_occurrences, chapter_roots, int(chapter_key.split(".")[1])
        )
        if not units:
            continue
        result["chapters"][chapter_key] = {
            "text": "\n\n".join(unit["text"] for unit in units),
            "units": [{"verse": unit["verse"], "text": unit["text"]} for unit in units],
            "sourceLabels": [label],
        }
    return {"shivatosini": result}, roots_by_chapter


def select_substantial(work_id: str, results: dict[str, dict], minimum_fraction: float = 0.40) -> dict[str, dict]:
    index = json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"][work_id]
    available = {
        chapter["source_key"]
        for chapter in index["chapters"]
        if chapter.get("status") == "available"
    }
    divisions: dict[str, set[str]] = {}
    for chapter in index["chapters"]:
        if chapter.get("status") == "available":
            divisions.setdefault(str(chapter.get("division_id")), set()).add(
                chapter["source_key"]
            )
    selected: dict[str, dict] = {}
    for commentary_id, data in results.items():
        keys = set((data.get("chapters") or {}).keys())
        if not keys:
            continue
        fraction = len(keys) / max(1, len(available))
        full_division = any(division_keys <= keys for division_keys in divisions.values())
        if fraction >= minimum_fraction or full_division:
            selected[commentary_id] = data
    return selected


def write_results(
    work: str,
    commentaries: dict[str, dict],
    roots_by_chapter: dict[str, list[dict]] | None = None,
) -> None:
    directory = OUTPUT / work
    directory.mkdir(parents=True, exist_ok=True)
    keep = set(commentaries)
    for old in directory.glob("*.json.gz"):
        if old.name[:-8] not in keep:
            old.unlink()
    for commentary_id, data in commentaries.items():
        path = directory / f"{commentary_id}.json.gz"
        payload = (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        path.write_bytes(gzip.compress(payload, compresslevel=1, mtime=0))
        blocks = len(data.get("chapters", {}))
        chars = sum(len(entry.get("text", "")) for entry in data.get("chapters", {}).values())
        print(f"{work}/{commentary_id}: {blocks} chapters, {chars:,} chars")
    if roots_by_chapter is not None:
        roots_dir = ROOT / "Scriptures/Data/PuranaCommentaryVerses"
        roots_dir.mkdir(parents=True, exist_ok=True)
        roots_path = roots_dir / f"{work}.json.gz"
        roots_payload = (
            json.dumps(
                {"schemaVersion": 1, "work": work, "chapters": roots_by_chapter},
                ensure_ascii=False,
                separators=(",", ":"),
            )
            + "\n"
        ).encode("utf-8")
        roots_path.write_bytes(gzip.compress(roots_payload, compresslevel=1, mtime=0))
        print(f"{work}/verses: {len(roots_by_chapter)} chapters")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vishvasa", default="/tmp/opencode/purANam")
    parser.add_argument("--vishvasa-vaishnava", default="/tmp/opencode/purANam_vaiShNavam")
    args = parser.parse_args()
    vishvasa = Path(args.vishvasa)
    vaishnava = Path(args.vishvasa_vaishnava)

    bhagavata, bhagavata_roots = import_bhagavata(vaishnava)
    bhagavata = select_substantial("bhagavata-purana", bhagavata)
    write_results("bhagavata-purana", bhagavata, bhagavata_roots)

    vishnu, vishnu_roots = import_vishnu(vaishnava)
    write_results("visnu-purana", vishnu, vishnu_roots)

    linga, linga_roots = import_linga(vishvasa)
    write_results("linga-purana", linga, linga_roots)

    skanda_dir = OUTPUT / "skanda-purana"
    if skanda_dir.is_dir():
        for old in skanda_dir.glob("*.json.gz"):
            old.unlink()


if __name__ == "__main__":
    main()
