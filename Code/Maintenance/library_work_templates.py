"""Generate consistent work and edition navigation templates for the library."""

from html import escape, unescape
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "Scriptures/Data/library-work-template-catalog.json"
BRAHMA_SUTRA_ADHIKARANA_RANGES = ROOT / "Scriptures/Data/brahma-sutra-adhikarana-ranges.json"
BASE = "/advaita/pages/library-work"
HOME_LABEL_OVERRIDES = {
    "Mūlamadhyamakakārikā with Candrakīrti’s Commentary": "mulamadhyamakakarika",
}


def _slug(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9-]+", "-", value.lower()).strip("-")
    return re.sub(r"-+", "-", value) or "unit"


def _url(work_id: str, edition_id: str | None = None) -> str:
    path = f"{BASE}/{work_id}/"
    return path if edition_id is None else f"{path}{edition_id}/"


def _english_outline_from_sources(work: dict) -> dict:
    """Make a simple English chapter scaffold when the catalog has no TOC."""
    route = _wikisource_manifest().get("routes", {}).get(work["id"] + "/sanskrit-text", {})
    pages = route.get("pages") or {}
    ordered_records: list[dict] = []
    seen: set[str] = set()

    def add_record(record: dict) -> None:
        identity = str(
            record.get("file")
            or record.get("revisionUrl")
            or record.get("url")
            or record.get("title", "")
        )
        if identity and identity not in seen:
            seen.add(identity)
            ordered_records.append(record)

    for division in route.get("contents", []):
        for unit in division.get("units", []):
            page_key = str(unit.get("page", ""))
            if page_key in pages:
                add_record(pages[page_key])
    for page_key in sorted(pages, key=lambda value: (tuple(int(x) for x in re.findall(r"\d+", str(value))), str(value))):
        add_record(pages[page_key])

    if not ordered_records:
        if route.get("default"):
            return {
                "status": "source-indexed",
                "divisions": [{"id": "complete-text", "label": "Complete text"}],
            }
        return {}

    units = []
    for index, record in enumerate(ordered_records, 1):
        source_name = str(record.get("title", "")).rsplit("/", 1)[-1]
        match = re.search(
            r"(?:chapter|adhyāya|adhyaya|sarga|अध्याय(?:ः|ाः)?|सर्गः)\s*([०-९0-9]+)\s*(?:‌?[-–]\s*([०-९0-9]+))?",
            source_name,
            re.IGNORECASE,
        )
        if match:
            start = match.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
            end = match.group(2)
            label = f"Chapter {int(start)}"
            if end:
                label += "–" + str(int(end.translate(str.maketrans("०१२३४५६७८९", "0123456789"))))
        else:
            label = f"Chapter {index}"
        source_file = str(record.get("file", ""))
        source_id = Path(source_file).stem if source_file else _slug(str(record.get("url", index)))
        units.append({"id": "source-" + source_id, "label": label})
    return {
        "status": "source-indexed",
        "divisions": [{"id": "chapters", "label": "Chapters", "units": units}],
    }


def _outline_for_edition(work: dict, edition: dict) -> dict:
    if work["id"] == "brahma-sutras":
        # The root Sanskrit witness has 16 pāda source files. They are reader
        # sources, not a shorter contents outline; every edition uses the full
        # chapter/section/adhikaraṇa map in the catalog.
        return work.get("outline") or {}
    edition_outlines = work.get("editionOutlines") or {}
    if edition.get("kind") == "english":
        canonical_outline = edition_outlines.get("english-translation") or work.get("outline") or {}
        if canonical_outline.get("divisions"):
            return canonical_outline
        return _english_outline_from_sources(work) or {
            "status": "source-indexed",
            "divisions": [{"id": "complete-text", "label": "Complete text"}],
        }
    if edition.get("kind") in {"sanskrit", "sanskrit-bhashya"}:
        route = _wikisource_manifest().get("routes", {}).get(work["id"] + "/" + edition["id"], {})
        pages = route.get("pages") or {}
        if work["id"] in _SANSKRIT_CONTENTS_READER_WORKS:
            # Every Sanskrit edition of a work shares one contents structure.
            # Prefer the root-text index when it has a Sanskrit contents map;
            # use the English base outline only for works whose root text has
            # no chapter index of its own.
            route = _wikisource_manifest().get("routes", {}).get(
                work["id"] + "/sanskrit-text", {}
            )
            pages = route.get("pages") or {}
            if not pages and not route.get("contents"):
                return _outline_for_edition(
                    work, {"id": "english-translation", "kind": "english"}
                )
            canonical_outline = {}
        # Sanskrit readers normally follow their matching English contents
        # hierarchy. The source-native routes above are the exception: they
        # define one shared Devanāgarī contents page for every Sanskrit edition.
        elif edition["kind"] == "sanskrit":
            canonical_outline = _outline_for_edition(
                work, {"id": "english-translation", "kind": "english"}
            )
        else:
            english_id = edition["id"].removeprefix("sanskrit-")
            canonical_outline = edition_outlines.get(english_id) or _outline_for_edition(
                work, {"id": "english-translation", "kind": "english"}
            )
        if canonical_outline.get("divisions"):
            return canonical_outline
        if pages:
            if work["id"] == "markandeya-purana":
                unique_records: dict[str, dict] = {}
                for record in pages.values():
                    unique_records.setdefault(record.get("file") or record["title"], record)
                units = []
                for source_file, record in unique_records.items():
                    source_name = str(record.get("title", "")).rsplit("/", 1)[-1]
                    range_match = re.search(r"अध्याय(?:ः|ाः)\s*([०-९0-9]+)\s*(?:‌?[-–]\s*([०-९0-9]+))?", source_name)
                    if not range_match:
                        continue
                    start = int(range_match.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789")))
                    end = range_match.group(2)
                    range_label = f"Chapter {start}" + (
                        f"–{int(end.translate(str.maketrans('०१२३४५६७८९', '0123456789')))}" if end else ""
                    )
                    file_id = Path(str(record.get("file", source_file))).stem
                    units.append({"id": f"source-{file_id}", "label": range_label, "_sort": start, "_end": end})
                ranges = [
                    (unit["_sort"], int(unit["_end"].translate(str.maketrans("०१२३४५६७८९", "0123456789"))) if unit["_end"] else unit["_sort"])
                    for unit in units
                ]
                units = [
                    unit
                    for index, unit in enumerate(units)
                    if not any(
                        other_index != index
                        and other_start <= unit["_sort"]
                        and other_end >= (int(unit["_end"].translate(str.maketrans("०१२३४५६७८९", "0123456789"))) if unit["_end"] else unit["_sort"])
                        and (other_start < unit["_sort"] or other_end > (int(unit["_end"].translate(str.maketrans("०१२३४५६७८९", "0123456789"))) if unit["_end"] else unit["_sort"]))
                        for other_index, (other_start, other_end) in enumerate(ranges)
                    )
                ]
                units.sort(key=lambda unit: unit["_sort"])
                for unit in units:
                    del unit["_sort"]
                    del unit["_end"]
                if units:
                    return {
                        "status": "source-indexed",
                        "chapterCount": 134,
                        "divisions": [{"id": "contents", "label": "Contents", "units": units}],
                    }
            if route.get("contents"):
                return {
                    "status": "source-indexed",
                    "divisions": [
                        {
                            "id": str(division.get("id", f"division-{index + 1}")),
                            "label": str(division.get("label", "")),
                            "units": [
                                {
                                    "id": f"{division.get('id', f'division-{index + 1}')}-{unit.get('id', unit_index + 1)}",
                                    "label": str(unit.get("label", "")),
                                }
                                for unit_index, unit in enumerate(division.get("units", []))
                            ],
                        }
                        for index, division in enumerate(route["contents"])
                    ],
                }
            numeric_keys = sorted(
                pages,
                key=lambda key: tuple(int(part) for part in re.findall(r"\d+", key)),
            )
            if work["id"] in {"bhagavata-purana", "visnu-purana"}:
                division_label = "Skandha" if work["id"] == "bhagavata-purana" else "Aṃśa"
                groups: dict[str, list[dict]] = {}
                for key in numeric_keys:
                    parts = re.findall(r"\d+", key)
                    if len(parts) != 2:
                        continue
                    groups.setdefault(parts[0], []).append(
                        {
                            "id": f"chapter-{parts[1]}",
                            "label": route.get("chapterLabels", {}).get(key, f"Chapter {parts[1]}"),
                        }
                    )
                return {
                    "status": "source-indexed",
                    "divisions": [
                        {
                            "id": f"division-{number}",
                            "label": f"{division_label} {number}",
                            "units": units,
                        }
                        for number, units in groups.items()
                    ],
                }
            if work["id"] in {"brahma-sutras", "katha-upanisad"}:
                divisions: dict[str, dict] = {}
                child_label = "Pāda" if work["id"] == "brahma-sutras" else "Vallī"
                for key in numeric_keys:
                    parts = re.findall(r"\d+", key)
                    if not parts:
                        continue
                    number = parts[0]
                    division = divisions.setdefault(
                        number,
                        {
                            "id": f"adhyaya-{number}",
                            "label": f"Adhyāya {number}",
                            "units": [],
                            **({"template": False} if work["id"] == "katha-upanisad" else {}),
                        },
                    )
                    if len(parts) > 1:
                        division["units"].append(
                            {
                                "id": f"{child_label.casefold()}-{parts[1]}",
                                "label": route.get("chapterLabels", {}).get(
                                    key,
                                    str((pages.get(key) or {}).get("title", "")).rsplit("/", 1)[-1]
                                    or f"{child_label} {parts[1]}",
                                ),
                            }
                        )
                    elif work["id"] == "brahma-sutras":
                        division["units"] = []
                return {"status": "source-indexed", "divisions": list(divisions.values())}

            if route.get("keyDepth") == 2:
                groups: dict[str, list[dict]] = {}
                for key in numeric_keys:
                    parts = re.findall(r"\d+", key)
                    if len(parts) != 2:
                        continue
                    groups.setdefault(parts[0], []).append(
                        {
                            "id": f"chapter-{parts[1]}",
                            "label": route.get("chapterLabels", {}).get(
                                key, f"{route.get('chapterLabel', 'Chapter')} {parts[1]}"
                            ),
                        }
                    )
                if groups:
                    division_label = route.get("divisionLabel", "Part")
                    return {
                        "status": "source-indexed",
                        "divisions": [
                            {
                                "id": f"division-{number}",
                                "label": route.get("divisionLabels", {}).get(
                                    number, f"{division_label} {number}"
                                ),
                                "units": units,
                            }
                            for number, units in groups.items()
                        ],
                    }

            chapter_label = {
                "prasna-upanisad": "Praśna",
                "taittiriya-upanisad": "Vallī",
            }.get(work["id"], "Chapter")
            return {
                "status": "source-indexed",
                "divisions": [
                    {
                        "id": f"chapter-{key}",
                        "label": route.get("chapterLabels", {}).get(
                            key,
                            str((pages.get(key) or {}).get("title", "")).rsplit("/", 1)[-1]
                            or f"{chapter_label} {key}",
                        ),
                    }
                    for key in numeric_keys
                    if len(re.findall(r"\d+", key)) == 1
                ],
            }
        if route.get("default"):
            return {
                "status": "source-indexed",
                "divisions": [{"id": "complete-text", "label": "पूर्णपाठः"}],
            }
        # If a whole-work source is not indexed yet, search for the complete
        # edition once. Repeating an English contents hierarchy with one broad
        # source search per chapter produced empty, unreliable pseudo-fragments.
        return {
            "status": "source-indexed",
            "divisions": [{"id": "complete-text", "label": "पूर्णपाठः"}],
        }
    outline = edition_outlines.get(edition["id"])
    if outline:
        return outline
    if edition.get("kind") == "sanskrit-bhashya":
        english_commentary_id = edition["id"].removeprefix("sanskrit-")
        outline = edition_outlines.get(english_commentary_id)
        if outline:
            return outline
        outline = edition_outlines.get("sanskrit-text")
        if outline:
            return outline
    return work.get("outline") or {}


def _sanskrit_edition_title(work: dict, edition: dict) -> str:
    title = str(work["sanskritTitleDeva"]).strip()
    if edition["kind"] == "sanskrit":
        text_title = str(work.get("sanskritTextTitleDeva", "संस्कृतपाठः")).strip()
        return title + " — " + text_title
    if edition["kind"] == "sanskrit-bhashya":
        commentary_title = str(edition["commentary"].get("sanskritTitleDeva", "")).strip()
        if not commentary_title:
            raise RuntimeError(f"{work['id']} has a Sanskrit commentary route without a Devanāgarī title.")
        return title + " — " + commentary_title
    raise ValueError(f"{edition['kind']} is not a Sanskrit edition.")


def _division_is_template_unit(division: dict) -> bool:
    """Chapter-level parent headings also need their own linked text template."""
    if division.get("template") is False:
        return False
    label = str(division.get("label", ""))
    return bool(
        re.match(r"^(?:Chapter|Adhyāya|Adhyaya|Sarga)\b", label)
        or re.match(r"^(?:अध्यायः|सर्गः)\s*[०-९0-9]+", label)
    )


_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def _roman_number(value: str) -> int | None:
    value = value.upper()
    if not value or any(character not in _ROMAN_VALUES for character in value):
        return None
    total = 0
    previous = 0
    for character in reversed(value):
        current = _ROMAN_VALUES[character]
        total += -current if current < previous else current
        previous = max(previous, current)
    return total


@lru_cache(maxsize=1)
def _brahma_sutra_adhikarana_ranges() -> dict[str, dict[str, str]]:
    """Return the source-backed sūtra range for each Brahma Sūtra adhikaraṇa."""
    if not BRAHMA_SUTRA_ADHIKARANA_RANGES.is_file():
        return {}
    try:
        payload = json.loads(BRAHMA_SUTRA_ADHIKARANA_RANGES.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    ranges = payload.get("ranges") if isinstance(payload, dict) else None
    return ranges if isinstance(ranges, dict) else {}


def _brahma_sutra_pada_root_counts(chapter: int) -> list[int]:
    """Return the canonical root-sūtra count in each Pāda of one Adhyāya."""
    counts = [0, 0, 0, 0]
    for item in _brahma_sutra_adhikarana_ranges().values():
        start = str(item.get("start", "")).split(".")
        end = str(item.get("end", "")).split(".")
        if len(start) != 3 or len(end) != 3 or not all(part.isdigit() for part in start + end):
            continue
        if int(start[0]) != chapter or int(end[0]) != chapter or int(start[1]) != int(end[1]):
            continue
        counts[int(start[1]) - 1] = max(counts[int(start[1]) - 1], int(end[2]))
    return counts


def _arabic_number(value: str) -> str:
    if value.isdigit():
        return str(int(value))
    number = _roman_number(value)
    return str(number) if number is not None else value


def _english_outline_label(label: str, *, unit: bool = False) -> str:
    """Use Arabic numbers for English navigation while preserving source titles."""
    label = str(label)
    if label.strip().casefold() in {"contents", "cantos", "adhyāyas", "adhyayas", "sargas"}:
        return "Chapters"

    prefix_pattern = re.compile(
        r"\b(?P<prefix>Chapter|Canto|Section|Book|Part|Adhyāya|Adhyaya|Sarga|Pāda|Pada|Adhikaraṇa|Adhikarana)"
        r"(?P<space>\s+)(?P<number>[IVXLCDM]+)\b",
        re.IGNORECASE,
    )

    def number_replacement(match: re.Match) -> str:
        prefix = match.group("prefix")
        number = _arabic_number(match.group("number"))
        return prefix + match.group("space") + number

    label = prefix_pattern.sub(number_replacement, label)
    if unit:
        unit_prefix = re.match(r"^Canto(\s+)(\d+)(?=\s*[-–—:])", label, re.IGNORECASE)
        if unit_prefix:
            label = "Chapter" + unit_prefix.group(1) + unit_prefix.group(2) + label[unit_prefix.end():]
        label = re.sub(r"^(Adhyāya|Adhyaya|Sarga)(\s+)(\d+)\b", r"Chapter\2\3", label, flags=re.IGNORECASE)
    return label


_DEVA_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")

_GITA_CHAPTER_TITLES = {
    1: "अर्जुनविषादयोगः",
    2: "साङ्ख्ययोगः",
    3: "कर्मयोगः",
    4: "ज्ञानकर्मसंन्यासयोगः",
    5: "कर्मसंन्यासयोगः",
    6: "आत्मसंयमयोगः",
    7: "ज्ञानविज्ञानयोगः",
    8: "अक्षरब्रह्मयोगः",
    9: "राजविद्याराजगुह्ययोगः",
    10: "विभूतियोगः",
    11: "विश्वरूपदर्शनयोगः",
    12: "भक्तियोगः",
    13: "क्षेत्रक्षेत्रज्ञविभागयोगः",
    14: "गुणत्रयविभागयोगः",
    15: "पुरुषोत्तमयोगः",
    16: "दैवासुरसम्पद्विभागयोगः",
    17: "श्रद्धात्रयविभागयोगः",
    18: "मोक्षसंन्यासयोगः",
}


def _gita_sanskrit_chapter_title(chapter: int | None) -> str:
    """Return the Gītā chapter title from the pinned Sanskrit Wikisource index."""
    if chapter not in _GITA_CHAPTER_TITLES:
        return ""
    record = (
        _wikisource_manifest()
        .get("routes", {})
        .get("bhagavad-gita/sanskrit-text", {})
        .get("pages", {})
        .get(str(chapter), {})
    )
    title = str(record.get("title", "")).replace("_", " ").rsplit("/", 1)[-1].strip()
    if title and re.search(r"[\u0900-\u097f]", title) and not re.search(r"[A-Za-z]", title):
        return title
    return _GITA_CHAPTER_TITLES[chapter]

_GITA_SHANKARA_CHAPTER_HEADINGS = (
    "प्रथमोऽध्यायः", "द्वितीयोऽध्यायः", "तृतीयोऽध्यायः", "चतुर्थोऽध्यायः",
    "पञ्चमोऽध्यायः", "षष्ठोऽध्यायः", "सप्तमोऽध्यायः", "अष्टमोऽध्यायः",
    "नवमोऽध्यायः", "दशमोऽध्यायः", "एकादशोऽध्यायः", "द्वादशोऽध्यायः",
    "त्रयोदशोऽध्यायः", "चतुर्दशोऽध्यायः", "पञ्चदशोऽध्यायः", "षोडशोऽध्यायः",
    "सप्तदशोऽध्यायः",
)


def _deva_number(value: int | str) -> str:
    return str(value).translate(_DEVA_DIGITS)


def _chapter_numbers(label: str) -> tuple[int | None, int | None]:
    """Return (division, chapter) numbers from a flattened English outline label."""
    label = str(label).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    numbers = [int(value) for value in re.findall(r"\d+", label)]
    if not numbers:
        return None, None
    return (numbers[0], numbers[-1]) if len(numbers) > 1 else (None, numbers[0])


def _first_outline_number(label: str) -> int | None:
    label = str(label).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    match = re.search(r"\d+", label)
    return int(match.group(0)) if match else None


def _sanskrit_block(text: str, *, class_name: str = "library-sanskrit-text") -> str:
    text = str(text or "").strip()
    if not text:
        return ""
    return f'<p class="{class_name}" lang="sa-Deva">{escape(text)}</p>'


_DEVANAGARI_VOWELS = {
    "अ": "a", "आ": "ā", "इ": "i", "ई": "ī", "उ": "u", "ऊ": "ū",
    "ऋ": "ṛ", "ॠ": "ṝ", "ऌ": "ḷ", "ॡ": "ḹ", "ए": "e", "ऐ": "ai",
    "ओ": "o", "औ": "au",
}
_DEVANAGARI_MATRAS = {
    "ा": "ā", "ि": "i", "ी": "ī", "ु": "u", "ू": "ū", "ृ": "ṛ",
    "ॄ": "ṝ", "ॢ": "ḷ", "ॣ": "ḹ", "े": "e", "ै": "ai", "ो": "o",
    "ौ": "au",
}
_DEVANAGARI_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ṅ",
    "च": "c", "छ": "ch", "ज": "j", "झ": "jh", "ञ": "ñ",
    "ट": "ṭ", "ठ": "ṭh", "ड": "ḍ", "ढ": "ḍh", "ण": "ṇ",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "ś", "ष": "ṣ",
    "स": "s", "ह": "h", "ळ": "ḷ",
}
_DEVANAGARI_MARKS = {"ं": "ṃ", "ः": "ḥ", "ँ": "m̐", "ऽ": "’", "ॐ": "oṃ"}
_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _devanagari_to_iast(text: str) -> str:
    """Mechanically transliterate Devanāgarī without changing source spelling."""
    output: list[str] = []
    inherent_a = False
    for character in str(text or ""):
        if character in _DEVANAGARI_CONSONANTS:
            output.append(_DEVANAGARI_CONSONANTS[character])
            output.append("a")
            inherent_a = True
        elif character in _DEVANAGARI_VOWELS:
            if inherent_a and output:
                output[-1] = _DEVANAGARI_VOWELS[character]
            else:
                output.append(_DEVANAGARI_VOWELS[character])
            inherent_a = False
        elif character in _DEVANAGARI_MATRAS:
            if inherent_a and output:
                output[-1] = _DEVANAGARI_MATRAS[character]
            else:
                output.append(_DEVANAGARI_MATRAS[character])
            inherent_a = False
        elif character == "्":
            if inherent_a and output and output[-1] == "a":
                output.pop()
            inherent_a = False
        elif character in _DEVANAGARI_MARKS:
            output.append(_DEVANAGARI_MARKS[character])
            inherent_a = False
        else:
            output.append(character.translate(_DEVANAGARI_DIGITS))
            inherent_a = False
    return "".join(output)


@lru_cache(maxsize=1)
def _brahma_purana_chapter_one_source() -> dict:
    """Read the exact locally pinned Wikisource chapter and retain its boundaries."""
    route = _wikisource_manifest().get("routes", {}).get("brahma-purana/sanskrit-text", {})
    record = (route.get("pages") or {}).get("1") or {}
    source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
    if not source_path.is_file():
        raise RuntimeError("Brahma Purāṇa chapter 1 has no local pinned Sanskrit source.")
    source = source_path.read_text(encoding="utf-8")
    poem_match = re.search(r"<poem\b[^>]*>([\s\S]*?)</poem>", source, flags=re.IGNORECASE)
    if not poem_match:
        raise RuntimeError("Brahma Purāṇa chapter 1 source has no poem block.")

    marker = re.compile(
        r"(?P<open>(?:॥|।)+)\s*(?P<chapter>[०-९0-9]+)\s*\.\s*"
        r"(?P<verse>[०-९0-9]+)\s*(?P<close>(?:॥|।)+)"
    )
    opening: list[str] = []
    pending: list[str] = []
    verses: list[dict] = []
    after_verses: list[str] = []
    seen_first = False
    to_ascii = str.maketrans("०१२३४५६७८९", "0123456789")

    for raw_line in poem_match.group(1).splitlines():
        line = re.sub(r"<[^>]*>", "", raw_line)
        line = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", line)
        line = re.sub(r"\[\[([^]]+)\]\]", r"\1", line)
        is_bold = "'''" in line
        line = re.sub(r"'{2,5}", "", line)
        line = unescape(line).strip()
        if not line:
            continue
        match = marker.search(line)
        if match:
            body_part = line[:match.start()].strip()
            if body_part:
                pending.append(body_part)
            chapter = int(match.group("chapter").translate(to_ascii))
            number = int(match.group("verse").translate(to_ascii))
            if chapter == 1:
                lines = [item for item in pending if item and not item.startswith(("वर्गः:", "Category:"))]
                speaker = ""
                body_lines: list[str] = []
                for item in lines:
                    if not speaker and re.search(r"(?:उवाच|ऊचुः)\s*(?:॥|।)*$", item):
                        speaker = re.sub(r"(?:॥|।)+$", "", item).strip()
                    else:
                        body_lines.append(item)
                if not body_lines:
                    raise RuntimeError(f"Brahma Purāṇa 1.{number} has no Sanskrit verse text.")
                body_lines[-1] = body_lines[-1].rstrip() + match.group("open")
                verses.append({
                    "number": f"1.{number}",
                    "deva": "\n".join(body_lines),
                    "speaker": speaker,
                })
            pending = []
            seen_first = True
            continue
        if is_bold and not seen_first:
            opening.append(line.strip(" ।॥"))
        elif seen_first:
            pending.append(line)
        else:
            pending.append(line)

    after_verses = [item for item in pending if item and not item.startswith(("वर्गः:", "Category:"))]
    expected_numbers = [f"1.{number}" for number in range(1, 57)]
    actual_numbers = [verse["number"] for verse in verses]
    if actual_numbers != expected_numbers:
        raise RuntimeError(
            f"Brahma Purāṇa chapter 1 source units differ from 1.1–1.56: {actual_numbers[:3]}…{actual_numbers[-3:]}"
        )
    if len(opening) != 2 or not after_verses:
        raise RuntimeError("Brahma Purāṇa chapter 1 opening or colophon is incomplete.")
    return {"opening": opening, "verses": verses, "colophon": "\n".join(after_verses), "record": record}


def _brahma_word_gloss(words: list[dict], *, source_text: str, label: str) -> str:
    """Validate every surface token before emitting its corresponding literal gloss."""
    expected = [
        token.strip(".,;:।॥")
        for token in re.sub(r"[।॥]", " ", source_text).split()
        if token.strip(".,;:।॥")
    ]
    actual = [str(word.get("deva", "")).strip() for word in words]
    if actual != expected:
        raise RuntimeError(
            f"Brahma Purāṇa {label} word gloss does not cover source tokens in order; "
            f"expected {len(expected)}, received {len(actual)}."
        )
    rows = []
    for word in words:
        deva = str(word["deva"])
        gloss = str(word.get("gloss", "")).strip()
        if not gloss:
            raise RuntimeError(f"Brahma Purāṇa {label} has an empty gloss for {deva}.")
        rows.append(
            '<li><span class="library-brahma-gloss-word">'
            f'<span lang="sa-Deva">{escape(deva)}</span>'
            f'<span lang="sa-Latn">{escape(_devanagari_to_iast(deva))}</span>'
            f'</span><span class="library-brahma-gloss-meaning" lang="en">{escape(gloss)}</span></li>'
        )
    return '<ol class="library-brahma-gloss-list">' + "".join(rows) + "</ol>"


def _brahma_reading_unit(label: str, deva: str, translation: str, words: list[dict]) -> str:
    iast = _devanagari_to_iast(deva)
    gloss_html = _brahma_word_gloss(words, source_text=deva, label=label)
    heading = f'<h2 class="library-brahma-verse-number">{escape(label)}</h2>' if re.fullmatch(r"1\.\d+", label) else ""
    return f'''<article class="library-brahma-verse" data-verse-number="{escape(label, quote=True)}">
      {heading}
      <div class="library-brahma-script-pair" role="group" aria-label="Sanskrit and transliteration">
        <p class="library-brahma-deva" lang="sa-Deva">{escape(deva)}</p>
        <p class="library-brahma-iast" lang="sa-Latn">{escape(iast)}</p>
      </div>
      <p class="library-brahma-translation" lang="en" aria-label="English translation">{escape(translation)}</p>
      <details class="library-brahma-word-for-word"><summary>Word for word</summary>{gloss_html}</details>
    </article>'''


def _brahma_speaker_unit(deva: str, translation: str, words: list[dict]) -> str:
    iast = _devanagari_to_iast(deva)
    gloss_html = _brahma_word_gloss(words, source_text=deva, label="speaker")
    return f'''<aside class="library-brahma-speaker-unit" aria-label="Speaker">
      <div class="library-brahma-script-pair" role="group" aria-label="Sanskrit and transliteration">
        <p class="library-brahma-deva" lang="sa-Deva">{escape(deva)}</p>
        <p class="library-brahma-iast" lang="sa-Latn">{escape(iast)}</p>
      </div>
      <p class="library-brahma-translation" lang="en" aria-label="English translation">{escape(translation)}</p>
      <details class="library-brahma-word-for-word"><summary>Word for word</summary>{gloss_html}</details>
    </aside>'''


def _brahma_purana_chapter_one_page(work: dict) -> str:
    """Render the requested chapter as aligned Devanāgarī, IAST, and English units."""
    source = _brahma_purana_chapter_one_source()
    data_path = ROOT / "Scriptures/Data/brahma-purana-chapter-1-reading.json"
    data = _read_json(str(data_path))
    records = data.get("verses") or []
    by_number = {str(record.get("number", "")): record for record in records}
    if len(records) != 56 or len(by_number) != 56:
        raise RuntimeError("Brahma Purāṇa chapter 1 needs exactly 56 unique translation records.")

    speaker_translations = {"मुनय ऊचुः": "The sages said", "लोमहर्षण उवाच": "Lomaharṣaṇa said"}
    speaker_glosses = {
        "मुनय ऊचुः": [{"deva": "मुनय", "gloss": "the sages"}, {"deva": "ऊचुः", "gloss": "said"}],
        "लोमहर्षण उवाच": [{"deva": "लोमहर्षण", "gloss": "Lomaharṣaṇa"}, {"deva": "उवाच", "gloss": "said"}],
    }
    verse_html = []
    for source_verse in source["verses"]:
        number = source_verse["number"]
        record = by_number.get(number)
        if not record or not str(record.get("translation", "")).strip():
            raise RuntimeError(f"Brahma Purāṇa {number} has no English translation.")
        speaker = source_verse.get("speaker", "")
        speaker_html = ""
        if speaker:
            if speaker not in speaker_translations:
                raise RuntimeError(f"Brahma Purāṇa {number} has an unreviewed speaker label: {speaker}.")
            speaker_html = _brahma_speaker_unit(speaker, speaker_translations[speaker], speaker_glosses[speaker])
        verse_html.append(
            speaker_html + _brahma_reading_unit(
                number, source_verse["deva"], str(record["translation"]), list(record.get("words") or [])
            )
        )

    colophon_words = [
        {"deva": "इति", "gloss": "thus"},
        {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
        {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
        {"deva": "आदिसर्गवर्णनं", "gloss": "description of the first creation"},
        {"deva": "नाम", "gloss": "named"},
        {"deva": "प्रथमोऽध्यायः", "gloss": "the first chapter"},
        {"deva": "१", "gloss": "one"},
    ]
    colophon_html = _brahma_reading_unit(
        "Colophon",
        source["colophon"],
        "Thus, in the revered Great Brahma Purāṇa, the first chapter is named ‘Description of the First Creation.’",
        colophon_words,
    )
    canonical = "https://hinduismlibrary.github.io" + _url("brahma-purana", "chapter-1")
    deva_title = escape(work["sanskritTitleDeva"])
    return f'''<!doctype html>
<html lang="en" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>Brahma Purāṇa — Chapter 1 | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-chapter-one-10">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-brahma-chapter-page">
  <main class="site-main"><article class="hp-home library-brahma-reader">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(_url('brahma-purana', 'english-translation'), quote=True)}">Brahma Purāṇa contents</a></p>
      <h1 class="hp-home-title">{deva_title} — Chapter 1</h1>
      <p class="library-brahma-chapter-title" lang="sa-Deva">आदिसर्गवर्णनम्</p>
      <p class="library-brahma-chapter-subtitle" lang="en">Description of the First Creation</p>
    </header>
    <section class="library-brahma-content" aria-label="Chapter 1 text">
      {''.join(verse_html)}
      {colophon_html}
    </section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _commentary_sanskrit_blocks(text: str) -> str:
    """Display explicit numbered śloka blocks in muted Devanāgarī above prose."""
    text = str(text or "").strip()
    if not text:
        return ""
    paragraphs = [item.strip() for item in re.split(r"\n\s*\n+", text) if item.strip()]
    commentary_lead = re.compile(r"^(?:भाष्य(?:म्)?|टीका|ननु|तत्र|अत्र|अतः|कथम्|उच्यते|व्याख्या|ए[.।])(?:\s|$)")
    number_marker = re.compile(
        r"(?:॥|।)\s*(?:[^\s॥।]{0,16})?[०-९0-9]+(?:[.,][०-९0-9]+)*\s*(?:॥|।)?\s*$"
    )

    def is_root_verse(paragraph: str) -> bool:
        clean = re.sub(r"(?:[ \t]*।){2,}[ \t]*", "॥", paragraph.strip())
        lines = [line.strip() for line in clean.splitlines() if line.strip()]
        if not lines or len(clean) > 900 or len(lines) > 14 or not re.search(r"[\u0900-\u097f]", clean):
            return False
        if commentary_lead.match(lines[0]):
            return False
        last_line = lines[-1]
        numbered = bool(number_marker.search(last_line))
        unnumbered = len(lines) >= 2 and last_line.endswith("॥") and clean.count("॥") >= 2
        return numbered or unnumbered

    def is_verse_pada(paragraph: str) -> bool:
        clean = paragraph.strip()
        lines = [line.strip() for line in clean.splitlines() if line.strip()]
        return (
            len(clean) <= 180
            and len(lines) == 1
            and bool(re.search(r"[\u0900-\u097f]", clean))
            and bool(re.search(r"[।॥]\s*$", lines[0]))
            and not commentary_lead.match(lines[0])
        )

    root_indices: set[int] = set()
    for index, paragraph in enumerate(paragraphs):
        if not is_root_verse(paragraph):
            continue
        root_indices.add(index)
        for previous in range(index - 1, max(-1, index - 4), -1):
            if not is_verse_pada(paragraphs[previous]):
                break
            root_indices.add(previous)

    if not root_indices:
        return _sanskrit_block(text, class_name="library-sanskrit-text library-commentary-prose")

    output = ['<div class="library-sanskrit-commentary" lang="sa-Deva">']
    index = 0
    while index < len(paragraphs):
        if index in root_indices:
            output.append('<div class="library-commentary-verse">')
            while index < len(paragraphs) and index in root_indices:
                output.append(_sanskrit_block(
                    paragraphs[index],
                    class_name="library-sanskrit-text library-commentary-root-verse",
                ))
                index += 1
            output.append("</div>")
            continue
        output.append(_sanskrit_block(
            paragraphs[index],
            class_name="library-sanskrit-text library-commentary-prose",
        ))
        index += 1
    output.append("</div>")
    return "".join(output)


def _gita_normalize_verse(text: str) -> str:
    """Normalize a Gītā verse's printed marker and danda glyphs for display."""
    text = str(text or "").strip().replace("\r", "")
    text = re.sub(r"\|\|", "॥", text)
    text = text.replace("।।", "॥")
    text = re.sub(r"(?<!\|)\|(?!\|)", "।", text)
    marker = re.compile(r"॥\s*([०-९0-9]+)\s*[-.]\s*([०-९0-9]+)\s*॥")
    text = marker.sub(
        lambda match: f"॥{match.group(1).translate(_DEVA_DIGITS)}.{match.group(2).translate(_DEVA_DIGITS)}॥",
        text,
    )
    return text.translate(_DEVA_DIGITS)


def _gita_normalize_root_verse(text: str) -> str:
    """Keep each Sanskrit pāda on its own line without blank gaps inside a verse."""
    text = re.sub(r"\n[ \t]*\n+", "\n", str(text or "").replace("\r", ""))
    return _gita_normalize_verse(text)


def _gita_verse_number(text: str) -> str:
    marker = re.search(r"॥\s*([०-९0-9]+)\s*[.-]\s*([०-९0-9]+)\s*॥\s*$", str(text or ""))
    if not marker:
        return ""
    deva_to_ascii = str.maketrans("०१२३४५६७८९", "0123456789")
    return f"{marker.group(1).translate(deva_to_ascii)}.{marker.group(2).translate(deva_to_ascii)}"


def _gita_normalize_commentary(text: str) -> str:
    """Remove source metadata and normalize clear OCR/encoding artifacts."""
    text = str(text or "").replace("Sanskrit Commentary By Sri Sridhara Swami", "")
    text = text.replace("xएxअम्", "एवम्")
    text = text.replace("क्षेत्र-क्सेत्रज्ञ", "क्षेत्र-क्षेत्रज्ञ")
    text = text.replace("Bहीष्म", "भीष्म")
    return _gita_normalize_verse(text)


def _gita_commentary_pair(verse: str, commentary: str = "") -> str:
    """Render every root verse in a bhāṣya edition as a muted quote."""
    commentary_text = str(commentary or "").strip()
    root = _sanskrit_block(
        _gita_normalize_root_verse(verse),
        class_name="library-sanskrit-text library-gita-root-verse",
    )
    gloss = _sanskrit_block(
        _gita_normalize_commentary(commentary_text),
        class_name="library-sanskrit-text library-gita-bhashya",
    ) if commentary_text else ""
    return f'<div class="library-gita-commentary-pair">{root}{gloss}</div>'


def _gita_grouped_commentary_html(
    verses: tuple[str, ...], groups: list[tuple[tuple[str, ...], str]],
) -> str:
    """Keep every root verse in order and place each sourced prose group below it."""
    verse_by_label = {_gita_verse_number(verse): verse for verse in verses}
    group_by_first: dict[str, tuple[tuple[str, ...], str]] = {}
    claimed: set[str] = set()
    for labels, commentary in groups:
        clean_labels = tuple(
            label for label in labels
            if label in verse_by_label and label not in claimed
        )
        if not clean_labels:
            continue
        claimed.update(clean_labels)
        group_by_first[clean_labels[0]] = (clean_labels, commentary)

    output: list[str] = []
    consumed: set[str] = set()
    for verse in verses:
        label = _gita_verse_number(verse)
        if label in consumed:
            continue
        group = group_by_first.get(label)
        if group:
            labels, commentary = group
            roots = "\n\n".join(verse_by_label[item] for item in labels)
            output.append(_gita_commentary_pair(roots, commentary))
            consumed.update(labels)
        else:
            output.append(_gita_commentary_pair(verse))
            consumed.add(label)
    return "".join(output)


def _gita_ramanuja_groups(source: str, chapter: int) -> list[tuple[tuple[str, ...], str]]:
    """Extract Rāmānuja's source-grouped Sanskrit commentary without altering it."""
    source = re.sub(r"\{\{header\b[\s\S]*?\}\}", "", source, count=1, flags=re.IGNORECASE)
    source = re.sub(r"<!--.*?-->", "", source, flags=re.DOTALL)
    source = re.sub(r"<[^>]*>", "", source)
    source = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", source)
    source = re.sub(r"\[\[([^]]+)\]\]", r"\1", source)
    source = unescape(source)
    paragraphs = [
        re.sub(r"[ \t]+", " ", paragraph).strip()
        for paragraph in re.split(r"\n\s*\n", source)
        if paragraph.strip()
    ]
    root_marker = re.compile(r"॥\s*भगवद्गीता\s*([०-९0-9]+)\.([०-९0-9]+)\s*॥")
    deva_to_ascii = str.maketrans("०१२३४५६७८९", "0123456789")
    groups: list[tuple[tuple[str, ...], str]] = []
    current_labels: list[str] = []
    commentary: list[str] = []

    def flush() -> None:
        if current_labels:
            groups.append((tuple(dict.fromkeys(current_labels)), "\n\n".join(commentary)))

    for paragraph in paragraphs:
        markers = root_marker.findall(paragraph)
        if markers:
            flush()
            current_labels = [
                f"{chapter_number}.{verse_number}"
                for chapter_number, verse_number in (
                    (int(chapter_text.translate(deva_to_ascii)), int(verse_text.translate(deva_to_ascii)))
                    for chapter_text, verse_text in markers
                )
                if chapter_number == chapter
            ]
            commentary = []
        elif current_labels and not re.search(r"इति\s+भगवद्गीतारामानुजभाष्यम्", paragraph):
            commentary.append(paragraph)
    flush()
    return groups


def _gita_gretil_groups(source: str, chapter: int) -> list[tuple[tuple[str, ...], str]]:
    """Split the pinned GRETIL Devanāgarī commentary by its printed śloka headings."""
    heading = re.compile(
        r"(?m)^श्लोकः\s+([०-९0-9]+)\.([०-९0-9]+)(?:\s*[–-]\s*([०-९0-9]+))?\s*$"
    )
    headings = list(heading.finditer(source))
    deva_to_ascii = str.maketrans("०१२३४५६७८९", "0123456789")
    groups: list[tuple[tuple[str, ...], str]] = []
    for index, match in enumerate(headings):
        chapter_number = int(match.group(1).translate(deva_to_ascii))
        if chapter_number != chapter:
            continue
        start = int(match.group(2).translate(deva_to_ascii))
        end = int((match.group(3) or match.group(2)).translate(deva_to_ascii))
        body_end = headings[index + 1].start() if index + 1 < len(headings) else len(source)
        body = source[match.end():body_end].strip()
        paragraphs = [paragraph.strip() for paragraph in re.split(r"\n\s*\n", body) if paragraph.strip()]
        if not paragraphs:
            continue
        expected_verse_paragraphs = max(1, end - start + 1)
        verse_paragraphs = paragraphs[:expected_verse_paragraphs]
        labels = tuple(f"{chapter}.{number}" for number in range(start, end + 1))
        commentary = "\n\n".join(paragraphs[len(verse_paragraphs):])
        if commentary.strip():
            groups.append((labels, commentary))
    return groups


_GITA_WIKISOURCE_COMMENTARY_TITLES = {
    "ramanuja": ("रामानुजभाष्यम्",),
    "madhva": ("माध्वभाष्यम्", "श्री मध्वाचार्यव्याख्या"),
    "vallabha": ("वल्लभाचार्यव्याख्या",),
    "anandagiri": ("आनन्दगिरिव्याख्या",),
    "jayatirtha": ("जयतीर्थव्याख्या",),
    "venkatanatha": ("वेङ्कटनाथव्याख्या",),
    "purushottama": ("पुरुषोत्तमव्याख्या",),
    "nilakantha": ("नीलकण्ठव्याख्या",),
    "abhinavagupta": ("अभिनवगुप्तव्याख्या",),
    "dhanapati": ("धनपतिव्याख्या",),
    "madhusudana": ("मधुसूदनसरस्वतीव्याख्या",),
}


@lru_cache(maxsize=512)
def _gita_wikisource_commentary_groups(
    chapter: int,
    commentary_id: str,
) -> tuple[tuple[tuple[str, ...], str], ...]:
    """Extract a named Sanskrit Gītā commentary from the pinned chapter snapshot."""
    titles = _GITA_WIKISOURCE_COMMENTARY_TITLES.get(commentary_id, ())
    route = _wikisource_manifest().get("routes", {}).get("bhagavad-gita/sanskrit-text", {})
    record = (route.get("pages") or {}).get(str(chapter), {})
    source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
    if not titles or not source_path.is_file():
        return ()

    source = source_path.read_text(encoding="utf-8")
    title_pattern = re.compile(r"'''([^'\n]+)'''")
    title_matches = list(title_pattern.finditer(source))
    template_endings = [match.start() for match in re.finditer(r"\}\}", source)]
    marker_pattern = re.compile(
        r"।।\s*([०-९0-9]+)\s*\.\s*([०-९0-9]+)"
        r"(?:\s*(?:--|[-–]|\s+)\s*(?:([०-९0-9]+)\s*\.\s*)?([०-९0-9]+))?\s*।।"
    )
    to_ascii = str.maketrans("०१२३४५६७८९", "0123456789")
    groups: list[tuple[tuple[str, ...], str]] = []
    seen: set[str] = set()

    for title_index, title_match in enumerate(title_matches):
        if title_match.group(1).strip() not in titles:
            continue
        close_index = next((position for position in template_endings if position > title_match.end()), len(source))
        next_title = next(
            (item for item in title_matches[title_index + 1:] if item.start() < close_index),
            None,
        )
        body_end = next_title.start() if next_title else close_index
        body = source[title_match.end():body_end]
        markers = list(marker_pattern.finditer(body))
        for marker_index, marker in enumerate(markers):
            source_chapter = int(marker.group(1).translate(to_ascii))
            if source_chapter != chapter:
                continue
            first_verse = int(marker.group(2).translate(to_ascii))
            last_verse = int((marker.group(4) or marker.group(2)).translate(to_ascii))
            if marker.group(3) and int(marker.group(3).translate(to_ascii)) != chapter:
                continue
            labels = tuple(f"{chapter}.{number}" for number in range(first_verse, last_verse + 1))
            labels = tuple(label for label in labels if label not in seen)
            if not labels:
                continue
            prose_end = markers[marker_index + 1].start() if marker_index + 1 < len(markers) else len(body)
            commentary = body[marker.end():prose_end]
            commentary = re.sub(r"<ref\b[^>]*>[\s\S]*?</ref>", "", commentary, flags=re.IGNORECASE)
            commentary = re.sub(r"<br\s*/?>", "\n", commentary, flags=re.IGNORECASE)
            commentary = re.sub(r"<[^>]*>", "", commentary)
            commentary = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", commentary)
            commentary = re.sub(r"\[\[([^]]+)\]\]", r"\1", commentary)
            commentary = re.sub(r"'{2,5}", "", commentary)
            commentary = unescape(commentary).replace("\r", "")
            commentary = re.sub(r"\s+", " ", commentary).strip()
            if commentary:
                groups.append((labels, commentary))
                seen.update(labels)

    return tuple(groups)


def _clean_gita_shankara_source(text: str) -> str:
    """Remove Wikisource markup while preserving verse and prose line breaks."""
    text = re.sub(r"\{\{header\b[\s\S]*?\}\}", "", str(text or ""), count=1, flags=re.IGNORECASE)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
    text = re.sub(r"<ref\b[^>]*>[\s\S]*?</ref>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"</?poem\b[^>]*>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^]]+)\]\]", r"\1", text)
    text = re.sub(r"<[^>]*>", "", text)
    text = re.sub(r"'{2,5}", "", text)
    text = unescape(text).replace("\r", "")
    text = re.sub(r"\[\*[^\]\n]*[A-Za-z][^\]\n]*\]", "", text)
    for source_label, devanagari_label in (
        ("Cहाऊ", "छान्दोग्योपनिषद्"),
        ("Kअठू", "कठोपनिषद्"),
        ("Kएनऊ", "केनोपनिषद्"),
        ("Vइड़्", "विष्णुपुराणम्"),
        ("Vइড়्", "विष्णुपुराणम्"),
        ("टैत्त्.Bहा.", "तैत्तिरीयब्राह्मणम्"),
        ("टैत्त्Bर्", "तैत्तिरीयब्राह्मणम्"),
        ("टैत्त्B", "तैत्तिरीयब्राह्मणम्"),
        ("ंुण्डू", "मुण्डकोपनिषद्"),
    ):
        text = text.replace(source_label, devanagari_label)
    return text


@lru_cache(maxsize=17)
def _gita_shankara_chapter(chapter: int) -> tuple[str, tuple[str, ...], tuple[tuple[tuple[str, ...], str], ...]]:
    """Extract Śaṅkara's own root verses and sourced commentary for chapters 1–17."""
    if not 1 <= chapter <= len(_GITA_SHANKARA_CHAPTER_HEADINGS):
        return "", (), ()
    route = _wikisource_manifest().get("routes", {}).get("bhagavad-gita/sanskrit-with-shankara-bhashya", {})
    record = route.get("default") or {}
    source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
    if not source_path.is_file():
        return "", (), ()

    source = source_path.read_text(encoding="utf-8")
    sections = list(re.finditer(r"(?m)^==([^\n=]+)==\s*$", source))
    heading = _GITA_SHANKARA_CHAPTER_HEADINGS[chapter - 1]
    section_index = next((index for index, match in enumerate(sections) if match.group(1).strip() == heading), None)
    if section_index is None:
        return "", (), ()
    section_start = sections[section_index].end()
    section_end = sections[section_index + 1].start() if section_index + 1 < len(sections) else len(source)
    section = _clean_gita_shankara_source(source[section_start:section_end])

    intro = ""
    if chapter == 1:
        intro_start = section.find("उपोद्घातः")
        intro_end = section.find("भगवद्गीता १", intro_start + 1) if intro_start >= 0 else -1
        if intro_start >= 0 and intro_end > intro_start:
            intro = section[intro_start + len("उपोद्घातः"):intro_end].strip()

    marker_re = re.compile(r"॥\s*([०-९0-9]+)\s*[.-]\s*([०-९0-9]+)\s*॥")
    to_ascii = str.maketrans("०१२३४५६७८९", "0123456789")
    occurrences: list[tuple[re.Match[str], int, str]] = []
    roots: dict[str, str] = {}
    root_ends: dict[str, int] = {}
    source_root_numbers = [
        int(match.group(1).translate(to_ascii))
        for verse in _gita_wikisource_verses(chapter)
        if (match := re.search(r"॥\s*[०-९0-9]+\s*[.-]\s*([०-९0-9]+)\s*॥", verse))
    ]
    maximum_source_number = max(source_root_numbers, default=0) + (1 if chapter == 13 else 0)

    def verse_stanza(marker: re.Match[str]) -> str:
        line_start = section.rfind("\n", 0, marker.start()) + 1
        line_end = section.find("\n", marker.end())
        if line_end < 0:
            line_end = len(section)
        lines = [section[line_start:line_end].strip()]
        cursor = line_start
        metrical_lines = 1
        while metrical_lines < 4:
            previous_end = cursor - 1
            if previous_end < 0:
                break
            previous_start = section.rfind("\n", 0, previous_end) + 1
            previous = section[previous_start:previous_end].strip()
            if not previous:
                speaker_end = previous_start - 1
                speaker_start = section.rfind("\n", 0, speaker_end) + 1
                speaker = section[speaker_start:speaker_end].strip()
                if speaker.endswith("उवाच") and len(speaker) <= 60:
                    lines.insert(0, speaker)
                break
            if marker_re.search(previous):
                break
            if previous.endswith("उवाच") and len(previous) <= 60:
                lines.insert(0, previous)
                break
            if len(previous) > 120 or not previous.endswith(("।", "॥")):
                break
            lines.insert(0, previous)
            metrical_lines += 1
            cursor = previous_start
        return "\n".join(line for line in lines if line)

    for marker in marker_re.finditer(section):
        chapter_text = marker.group(1).translate(to_ascii)
        if chapter_text != str(chapter):
            continue
        verse_text = marker.group(2).translate(to_ascii)
        if int(verse_text) > maximum_source_number:
            occurrences.append((marker, int(verse_text), verse_text))
            continue
        label = f"{chapter}.{int(verse_text)}"
        occurrences.append((marker, int(verse_text), verse_text))
        if label not in roots:
            roots[label] = verse_stanza(marker)
            root_ends[label] = marker.end()

    opening_group: tuple[tuple[str, ...], str] | None = None
    if chapter == 2 and "2.10" in root_ends:
        next_chapter_marker = next(
            (
                marker for marker, verse_number, _ in occurrences
                if verse_number == 11 and marker.start() > root_ends["2.10"]
            ),
            None,
        )
        if next_chapter_marker:
            commentary = section[root_ends["2.10"]:next_chapter_marker.start()].strip()
            if commentary:
                opening_group = (
                    tuple(f"2.{number}" for number in range(1, 11)),
                    commentary,
                )

    valid_labels = set(roots)

    def split_compound(value: str) -> tuple[str, ...]:
        if not value:
            return ()
        choices: list[tuple[str, ...]] = []

        def walk(position: int, labels: tuple[str, ...]) -> None:
            if position == len(value):
                if len(labels) > 1:
                    choices.append(labels)
                return
            for label in sorted(valid_labels, key=len, reverse=True):
                suffix = label.split(".", 1)[1]
                if value.startswith(suffix, position):
                    walk(position + len(suffix), (*labels, label))

        walk(0, ())
        return min(choices, key=lambda labels: (len(labels), labels)) if choices else ()

    groups: list[tuple[tuple[str, ...], str]] = [opening_group] if opening_group else []
    seen_root_marker: set[str] = set()
    for marker, _verse, verse_text in occurrences:
        exact_label = f"{chapter}.{int(verse_text)}"
        if exact_label in roots and exact_label not in seen_root_marker:
            seen_root_marker.add(exact_label)
            continue
        labels = (exact_label,) if exact_label in roots else split_compound(verse_text)
        labels = tuple(label for label in labels if label in root_ends and root_ends[label] < marker.start())
        if not labels:
            continue
        start = max(root_ends[label] for label in labels)
        commentary = section[start:marker.start()].strip()
        if commentary:
            groups.append((labels, commentary))

    if chapter == 13:
        def canonical_chapter_13_number(label: str) -> str:
            number = int(label.split(".", 1)[1])
            return f"13.{number + 1 if number <= 32 else number}"

        canonical_roots: dict[str, str] = {}
        for label, root in roots.items():
            canonical_label = canonical_chapter_13_number(label)
            source_number = int(label.split(".", 1)[1])
            canonical_number = int(canonical_label.split(".", 1)[1])
            root = re.sub(
                rf"॥\s*१३\s*[.-]\s*(?:{source_number}|{_deva_number(source_number)})\s*॥\s*$",
                f"॥१३.{_deva_number(canonical_number)}॥",
                root,
            )
            canonical_roots[canonical_label] = root
        arjuna_question = next(
            verse for verse in _gita_chapter_verses(13)
            if _gita_verse_number(verse) == "13.1"
        )
        canonical_roots["13.1"] = arjuna_question
        groups = [
            (tuple(canonical_chapter_13_number(label) for label in labels), commentary)
            for labels, commentary in groups
        ]
        roots = canonical_roots

    verses = tuple(roots[label] for label in sorted(roots, key=lambda item: int(item.split(".", 1)[1])))
    return intro, verses, tuple(groups)


@lru_cache(maxsize=32)
def _gita_wikisource_verses(chapter: int) -> tuple[str, ...]:
    """Extract the ślokas from the pinned Wikisource chapter, without bhāṣya."""
    route = _wikisource_manifest().get("routes", {}).get("bhagavad-gita/sanskrit-text", {})
    record = (route.get("pages") or {}).get(str(chapter))
    if not record or not record.get("file"):
        return ()
    source_path = ROOT / "Scriptures/Data" / str(record["file"])
    if not source_path.is_file():
        return ()
    source = source_path.read_text(encoding="utf-8")
    marker = re.compile(r"॥\s*[०-९0-9]+\s*[-.]\s*[०-९0-9]+\s*॥")
    poems = re.findall(r"<poem\b[^>]*>(.*?)</poem>", source, flags=re.IGNORECASE | re.DOTALL)
    verses: list[str] = []
    for poem in poems:
        lines: list[str] = []
        for raw_line in poem.splitlines():
            line = re.sub(r"<[^>]*>", "", raw_line)
            line = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", line)
            line = re.sub(r"\[\[([^]]+)\]\]", r"\1", line)
            line = re.sub(r"'{2,5}", "", line)
            line = unescape(line).strip()
            if not line or not re.search(r"[\u0900-\u097f]", line):
                continue
            if "उवाच" in line or "।" in line or marker.search(line):
                lines.append(line.translate(str.maketrans("0123456789", "०१२३४५६७८९")))
        if lines and any(marker.search(line) for line in lines):
            verses.append(_gita_normalize_verse("\n".join(lines)))
    return tuple(verses)


@lru_cache(maxsize=32)
def _gita_chapter_verses(chapter: int) -> tuple[str, ...]:
    """Return the standard chapter numbering, including Arjuna's 13.1 question."""
    verses = list(_gita_wikisource_verses(chapter))
    if chapter != 13:
        return tuple(verses)

    reader_path = ROOT / "Scriptures/Data/bhagavad-gita-reader/chapter-13.json"
    reader = _read_json(str(reader_path)) if reader_path.is_file() else {}
    source_verses = reader.get("common", {}).get("chapters", [{}])[0].get("verses", [])
    question = next((
        str(verse.get("sanskrit_text", ""))
        for verse in source_verses
        if str(verse.get("verse_number", "")) == "1"
    ), "")
    if question:
        question = _gita_normalize_verse(question)
        shifted: list[str] = []
        marker = re.compile(r"॥१३\.([०-९0-9]+)॥")
        for verse in verses:
            shifted.append(marker.sub(
                lambda match: f"॥१३.{_deva_number(int(match.group(1).translate(str.maketrans('०१२३४५६७८९', '0123456789'))) + 1)}॥",
                verse,
            ))
        verses = [question, *shifted]
    return tuple(verses)


@lru_cache(maxsize=128)
def _read_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _wikisource_manifest() -> dict:
    path = ROOT / "Scriptures/Data/wikisource-sanskrit-sources.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"routes": {}}
    manifest.setdefault("routes", {})
    for additions_path in sorted((ROOT / "Scriptures/Data").glob("*-source-additions.json")):
        additions = json.loads(additions_path.read_text(encoding="utf-8"))
        for route_id, route in additions.get("routes", {}).items():
            if route_id not in manifest["routes"]:
                manifest["routes"][route_id] = route
                continue
            existing = manifest["routes"][route_id]
            for page_key, record in route.get("pages", {}).items():
                previous = existing.setdefault("pages", {}).get(page_key)
                if previous is not None and previous != record:
                    raise RuntimeError(f"Conflicting Sanskrit source record for {route_id}/{page_key}.")
                existing["pages"][page_key] = record
            if "default" in route:
                previous = existing.get("default")
                if previous is not None and previous != route["default"]:
                    raise RuntimeError(f"Conflicting complete Sanskrit source record for {route_id}.")
                existing["default"] = route["default"]
            for key, value in route.items():
                if key not in {"pages", "default"}:
                    if key in {
                        "duttChapterMap", "duttChapterRanges", "duttChapterPages",
                        "duttChapterRecords", "sourceDivisionByOutlineId", "naradiyaVerseRanges",
                        "sourcePageByOutlineId", "groupedSourceDivisionsByOutlineId",
                    } and isinstance(value, dict):
                        mapped = existing.setdefault(key, {})
                        for english_chapter, sanskrit_key in value.items():
                            previous = mapped.get(str(english_chapter))
                            if previous is not None and previous != sanskrit_key:
                                raise RuntimeError(
                                    f"Conflicting source crosswalk for {route_id}/{english_chapter}."
                                )
                            mapped[str(english_chapter)] = sanskrit_key
                    else:
                        existing.setdefault(key, value)
    return manifest


def _wikisource_record(work: dict, edition: dict, label: str, unit_id: str) -> dict | None:
    route_id = work["id"] + "/" + edition["id"]
    route = _wikisource_manifest().get("routes", {}).get(route_id)
    if not route:
        return None
    pages = route.get("pages", {})
    if (
        work["id"] == "brahma-sutras"
        and edition["id"] == "sanskrit-with-ramanuja-bhashya"
    ):
        _division, chapter = _chapter_numbers(label)
        if chapter is None:
            chapter = _first_outline_number(unit_id)
        if chapter == 1:
            return pages.get("1")
        if chapter in {2, 3, 4} and pages.get("2"):
            # The pinned Śrībhāṣya source is split into two volumes: volume 1
            # contains Adhyāya 1, while volume 2 contains Adhyāyas 2–4. Keep
            # the shared contents and select the exact Adhyāya inside volume
            # 2 using its root-sūtra locators instead of repeating the entire
            # second volume for chapter 2 or leaving chapters 3–4 empty.
            return {**pages["2"], "sourceSectionKey": str(chapter)}
    if (
        work["id"] == "brahma-sutras"
        and edition["id"] == "sanskrit-with-nimbarka-bhashya"
    ):
        chapter, pada = _chapter_numbers(label)
        if chapter is None:
            chapter = _first_outline_number(unit_id)
        if chapter is not None and pada is not None:
            return pages.get(f"{chapter}.{pada}")
    if (
        work["id"] == "brahma-sutras"
        and edition["id"] in {
            "sanskrit-with-vachaspati-misra-bhashya",
            "sanskrit-with-govindananda-bhashya",
        }
    ):
        chapter, pada = _chapter_numbers(label)
        if chapter is None:
            chapter = _first_outline_number(unit_id)
        if chapter is not None and pada is not None:
            # These witnesses are already isolated at their Pāda boundaries.
            # Do not pass a numeric section key to the browser extractor:
            # citations inside the commentary can make that heuristic overlap
            # the preceding Pāda.
            return pages.get(f"{chapter}.{pada}")
    if work["id"] == "katha-upanisad":
        vallī_match = re.search(r"adhyaya-(\d+)-vall(?:i)?-(\d+)", unit_id)
        if vallī_match:
            # The Sanskrit display label spells Vallī ordinals out in words,
            # so its visible text cannot provide the source's 1.1–2.3 key.
            # Resolve from the stable outline unit ID to keep each Vallī on
            # its own pinned source page instead of reusing Vallī 1.
            source_key = f"{int(vallī_match.group(1))}.{int(vallī_match.group(2))}"
            return pages.get(source_key)
    if work["id"] == "mundaka-upanisad":
        khaṇḍa_match = re.search(r"mundaka-(\d+)-khand-(\d+)", unit_id)
        default = route.get("default")
        if khaṇḍa_match and default:
            # Each of the three Muṇḍakas restarts its Khaṇḍa count at one.
            # Use both numbers so Khaṇḍa 1 does not repeat across all three.
            source_key = f"{int(khaṇḍa_match.group(1))}.{int(khaṇḍa_match.group(2))}"
            return {**default, "sourceSectionKey": source_key}
    if (
        work["id"] in {"brhadaranyaka-upanisad", "chandogya-upanisad"}
        and edition["id"] == "sanskrit-with-shankara-bhashya"
    ):
        default = route.get("default")
        chapter = _first_outline_number(unit_id) or _first_outline_number(label)
        if default and chapter is not None:
            # These pinned sources contain the entire commentary in one file.
            # Select the chapter prefix only; a chapter.chapter key would
            # incorrectly narrow the reader to just its first Brāhmaṇa.
            return {**default, "sourceSectionKey": str(chapter)}
    if work["id"] == "prasna-upanisad":
        prasna_match = re.search(r"prasna-(\d{3})$", unit_id)
        chapter_match = re.search(r"chapter-(\d+)", unit_id)
        question_number = int(prasna_match.group(1)) if prasna_match else int(chapter_match.group(1)) if chapter_match else None
        if question_number is not None:
            source_key = str(question_number)
            record = pages.get(source_key) or route.get("default")
            if record:
                # The mūla witness has one pinned file per question; Śaṅkara's
                # witness is a single page whose numbered mantras restart at
                # the question boundary.
                return {**record, "sourceSectionKey": source_key} if route.get("default") else record
    if work["id"] == "bhagavad-gita" and edition["id"] == "sanskrit-with-shankara-bhashya":
        _division, chapter = _chapter_numbers(label)
        chapter = chapter or _first_outline_number(unit_id)
        if chapter == 18 and pages.get("18"):
            return pages["18"]
        default = route.get("default")
        if default and chapter is not None and 1 <= chapter <= 17:
            return {**default, "sourceSectionKey": str(chapter)}
    for outline_id, source_key in (route.get("sourcePageByOutlineId") or {}).items():
        outline_slug = _slug(str(outline_id))
        if outline_slug and (unit_id == outline_slug or unit_id.endswith("-" + outline_slug)):
            record = pages.get(str(source_key))
            if record:
                return record
    # Bhaviṣya Purāṇa's English outline has two continuous chapter lists,
    # while the pinned Sanskrit witness numbers chapters independently inside
    # each parvan and khaṇḍa. Match the named parent division before any
    # chapter-number or repeated ``chapter-N`` fallback can select the wrong
    # source (notably Brahmaparvan for every Pratisargaparvan chapter).
    if work["id"] == "bhavisya-purana":
        _division, chapter = _chapter_numbers(label)
        if chapter is None:
            chapter_match = re.search(r"(?:brahmaparvan|pratisargaparvan)-chapter-(\d+)", unit_id)
            chapter = int(chapter_match.group(1)) if chapter_match else None
        if chapter is not None and "brahmaparvan" in unit_id:
            return pages.get(f"1.{chapter}")
        if chapter is not None and "pratisargaparvan" in unit_id:
            if 1 <= chapter <= 7:
                source_key = f"5.{chapter}"
            elif chapter <= 42:
                source_key = f"6.{chapter - 7}"
            elif chapter <= 74:
                source_key = f"7.{chapter - 42}"
            elif chapter <= 93:
                source_key = f"8.{chapter - 74}"
            else:
                return None
            return pages.get(source_key)
    # Dutt's English Garuḍa Purāṇa edition diverges from the Wikisource
    # numbering near its end. These crosswalks are supported by passage
    # openings and topic checks against the English and Sanskrit witnesses.
    if work["id"] == "garuda-purana":
        _division, chapter = _chapter_numbers(label)
        if chapter is None:
            chapter_match = re.search(r"doc(\d+)", unit_id)
            if chapter_match:
                target_unit = "doc" + chapter_match.group(1)
                chapter = next(
                    (
                        index
                        for division in (work.get("outline") or {}).get("divisions", [])
                        for index, unit in enumerate(division.get("units", []), 1)
                        if str(unit.get("id", "")) == target_unit
                    ),
                    None,
                )
        dutt_map = route.get("duttChapterMap") or {}
        mapped_source_key = dutt_map.get(str(chapter)) if chapter is not None else None
        if mapped_source_key:
            record = pages.get(str(mapped_source_key))
            if not record:
                return None
            verse_range = (route.get("duttChapterRanges") or {}).get(str(chapter))
            if isinstance(verse_range, dict):
                return {
                    **record,
                    "sourceSectionKey": str(mapped_source_key),
                    "sourceVerseStart": verse_range.get("start", ""),
                    "sourceVerseEnd": verse_range.get("end", ""),
                }
            if chapter == 239:
                return {**record, "sourceSectionKey": "1.230", "sourceVerseStart": 1, "sourceVerseEnd": 36}
            if chapter == 240:
                return {**record, "sourceSectionKey": "1.230", "sourceVerseStart": 37}
            return record
        if chapter is not None and chapter <= 229:
            # Do not let repeated `chapter-N` child ids pick a Preta-kāṇḍa
            # page for a Dutt translation chapter. Unverified chapters require
            # an explicit contents/opening crosswalk.
            return None
        if chapter is not None and 230 <= chapter <= 248:
            if chapter <= 238:
                source_chapter = chapter - 9
            elif chapter <= 240:
                source_chapter = 230
            else:
                source_chapter = chapter - 10
            record = pages.get(f"1.{source_chapter}")
            if not record:
                return None
            if chapter == 239:
                return {**record, "sourceSectionKey": "1.230", "sourceVerseStart": 1, "sourceVerseEnd": 36}
            if chapter == 240:
                return {**record, "sourceSectionKey": "1.230", "sourceVerseStart": 37}
            return record
    if work["id"] == "varaha-purana":
        # The Sanskrit witness uses one continuous chapter sequence across
        # its two parts. The visible Sanskrit outline contains both the part
        # number and chapter number, so key by the final chapter number.
        _division, chapter = _chapter_numbers(label)
        record = pages.get(str(chapter)) if chapter is not None else None
        if record:
            return record
        return None
    if work["id"] == "markandeya-purana":
        _division, chapter = _chapter_numbers(label)
        scan_record = (route.get("sourceLinkPages") or {}).get(str(chapter or ""))
        if scan_record:
            return scan_record
    if work["id"] == "yajnavalkya" and edition["id"] == "sanskrit-with-vijnanesvara-bhashya":
        unit_to_chapter = {"acara": "1", "vyavahara": "2", "prayascitta": "3"}
        chapter = next((number for unit, number in unit_to_chapter.items() if f"-{unit}" in unit_id), "")
        if chapter:
            return pages.get(chapter)
    # Resolve repeated chapter numbers against their parent division first.
    # Some source editions restart at chapter 1 in every khaṇḍa or saṃhitā.
    route_contents = route.get("contents") or []
    source_division_by_outline_id = route.get("sourceDivisionByOutlineId") or {}
    outline_divisions = (work.get("outline") or {}).get("divisions", [])
    mapped_source_division = None
    if source_division_by_outline_id:
        matched_outline_ids = [
            outline_id
            for outline_id in source_division_by_outline_id
            if _slug(str(outline_id)) in unit_id
        ]
        if matched_outline_ids:
            outline_id = max(matched_outline_ids, key=len)
            mapped_source_division = str(source_division_by_outline_id[outline_id])
        else:
            # Skanda's Sanskrit index has an Ambikākhaṇḍa range set which is
            # not present in the seven-book English outline. Preserve only
            # unique exact source-unit IDs for those extra records; repeated
            # numeric IDs across divisions must remain unresolved.
            exact_source_matches = []
            for source_division in route_contents:
                for source_unit in source_division.get("units", []):
                    source_unit_id = str(source_unit.get("id", ""))
                    if source_unit_id and (unit_id == source_unit_id or unit_id.endswith("-" + source_unit_id)):
                        source_key = str(source_unit.get("page", ""))
                        if source_key in pages:
                            exact_source_matches.append(pages[source_key])
            if len(exact_source_matches) == 1:
                return exact_source_matches[0]
            return None
    if mapped_source_division:
        source_division = next(
            (division for division in route_contents if str(division.get("id", "")) == mapped_source_division),
            None,
        )
        normalized_label = str(label).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
        if work["id"] == "naradiya-purana":
            naradiya_subchapter = re.search(
                r"(?:chapter|adhyāya|adhyaya|अध्यायः?)\s*56\s*[.·]\s*(\d+)",
                normalized_label,
                re.IGNORECASE,
            )
            if naradiya_subchapter:
                verse_range = (route.get("naradiyaVerseRanges") or {}).get(naradiya_subchapter.group(1))
                record = pages.get("1.56")
                if record and isinstance(verse_range, dict):
                    return {
                        **record,
                        "sourceSectionKey": "1.56",
                        "sourceVerseStart": verse_range.get("start", ""),
                        "sourceVerseEnd": verse_range.get("end", ""),
                    }
                return None
        if source_division:
            for source_unit in source_division.get("units", []):
                source_unit_id = _slug(str(source_unit.get("id", "")))
                if source_unit_id and (unit_id == source_unit_id or unit_id.endswith("-" + source_unit_id)):
                    source_key = str(source_unit.get("page", ""))
                    if source_key in pages:
                        return pages[source_key]
        chapter_markers = re.findall(
            r"(?:chapter|canto|section|sarga|adhyāya|adhyaya|अध्यायः?|सर्गः?)\s*([0-9]+)(?:\s*[.·]\s*([0-9]+))?",
            normalized_label,
            re.IGNORECASE,
        )
        chapter_number = int(chapter_markers[-1][0]) if chapter_markers else _chapter_numbers(normalized_label)[1]
        if source_division and chapter_number is not None:
            source_units = source_division.get("units", [])
            numeric_source_units = []
            for source_unit in source_units:
                _source_division_number, source_chapter_number = _chapter_numbers(source_unit.get("label", ""))
                if source_chapter_number is not None:
                    numeric_source_units.append((source_chapter_number, source_unit))
                if source_chapter_number != chapter_number:
                    continue
                source_key = str(source_unit.get("page", ""))
                if source_key in pages:
                    return pages[source_key]
            # Kūrma Purāṇa's pinned index names each chapter by its ordinal
            # word (प्रथमोऽध्यायः, द्वितीयोऽध्यायः, ...). Its verified
            # parent divisions have exact chapter counts, so the one-based
            # English chapter position is the source unit position.
            if source_units and not numeric_source_units and 1 <= chapter_number <= len(source_units):
                source_key = str(source_units[chapter_number - 1].get("page", ""))
                if source_key in pages:
                    return pages[source_key]
        return None
    if work["id"] == "skanda-purana" and route_contents:
        # Its English seven-book outline does not align by index with the
        # Sanskrit witness's 26 named subdivisions. Use only its explicit map.
        return None
    for record in pages.values():
        source_file = str(record.get("file", ""))
        if source_file:
            source_id = "source-" + Path(source_file).stem
            if source_id in unit_id:
                return record
    if work["id"] == "markandeya-purana":
        source_match = re.search(r"source-([a-f0-9]{16})", unit_id)
        if source_match:
            return next(
                (record for record in pages.values() if Path(str(record.get("file", ""))).stem == source_match.group(1)),
                None,
            )
    # Sanskrit edition labels are rendered in Devanāgarī before they reach
    # this lookup. Normalize those digits before matching the source manifest,
    # whose keys stay ASCII so they are easy to audit and regenerate.
    ascii_label = str(label).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    # Some Smṛti editions organize their contents by named prakaraṇas rather
    # than a single numeric chapter sequence. Their source manifest records
    # the exact Devanāgarī heading-to-page mapping under ``contents``.
    # Chapter labels can be fully qualified with nested division names
    # (division — khaṇḍa — adhyāya). Match the leaf chapter title so the
    # exact source page remains attached to every generated unit.
    heading = re.split(r"\s+[—–-]\s+", str(label))[-1]
    normalize_heading = lambda value: re.sub(r"[\s्‌‍ः।॥.,;:—–-]+", "", str(value))
    target_heading = normalize_heading(heading)
    route_key_depth = route.get("keyDepth")
    if route_key_depth is None and work["id"] in {"katha-upanisad", "brahma-sutras", "bhagavata-purana", "visnu-purana", "skanda-purana"}:
        route_key_depth = 2
    route_division_match = re.search(r"(?:division|adhyaya)-(\d+)", unit_id)
    route_division_number = route_division_match.group(1) if route_division_match else None
    if route_division_number is None and work["id"] == "ramayana":
        ramayana_divisions = {
            "balakanda": "1", "ayodhyakanda": "2", "aranyakanda": "3",
            "kiskindhakanda": "4", "sundarakanda": "5", "yuddhakanda": "6",
            "uttarakanda": "7",
        }
        route_division_number = next((number for key, number in ramayana_divisions.items() if key in unit_id), None)
    if target_heading:
        content_divisions = route.get("contents", [])
        matching_divisions = [
            division for division in content_divisions
            if re.search(r"(?:^|-)" + re.escape(_slug(str(division.get("id", "")))) + r"-", unit_id)
        ]
        content_matches = []
        for division in matching_divisions:
            for unit in division.get("units", []):
                # The route's own unit id is the stable key for grouped source
                # pages (such as Skanda Purāṇa's chapter ranges). Match it
                # before interpreting the visible label as chapter numbers.
                source_unit_id = str(unit.get("id", ""))
                if source_unit_id and (unit_id == source_unit_id or unit_id.endswith("-" + source_unit_id)):
                    source_key = str(unit.get("page", ""))
                    if source_key in pages:
                        return pages[source_key]
                if normalize_heading(unit.get("label", "")) == target_heading:
                    source_key = str(unit.get("page", ""))
                    if source_key in pages:
                        content_matches.append(pages[source_key])
        if len(content_matches) == 1:
            return content_matches[0]
        if not matching_divisions:
            # A bare chapter label like “अध्यायः १” is common in many source
            # divisions. Use it only when the pinned contents index has one
            # unique match across the whole work.
            unique_matches = []
            for division in content_divisions:
                for unit in division.get("units", []):
                    if normalize_heading(unit.get("label", "")) != target_heading:
                        continue
                    source_key = str(unit.get("page", ""))
                    if source_key in pages:
                        unique_matches.append(pages[source_key])
            if len(unique_matches) == 1:
                return unique_matches[0]
        if not content_matches:
            label_matches = []
            for source_key, source_heading in route.get("chapterLabels", {}).items():
                if route_key_depth is not None and int(route_key_depth) == 2 and route_division_number:
                    if str(source_key).split(".", 1)[0] != route_division_number:
                        continue
                if normalize_heading(source_heading) == target_heading and str(source_key) in pages:
                    label_matches.append(pages[str(source_key)])
            if len(label_matches) == 1:
                return label_matches[0]
    if work["id"] == "markandeya-purana":
        _division, chapter = _chapter_numbers(ascii_label)
        if chapter is not None:
            candidates = []
            for record in pages.values():
                source_name = str(record.get("title", "")).rsplit("/", 1)[-1]
                match = re.search(
                    r"अध्याय(?:ः|ाः)\s*([०-९0-9]+)\s*(?:‌?[-–]\s*([०-९0-9]+))?",
                    source_name,
                )
                if not match:
                    continue
                start = int(match.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789")))
                end = int((match.group(2) or match.group(1)).translate(str.maketrans("०१२३४५६७८९", "0123456789")))
                if start <= chapter <= end:
                    candidates.append((end - start, start, record))
            if candidates:
                # Prefer the largest non-overlapping source batch when a
                # single chapter also has an older standalone witness.
                return max(candidates, key=lambda candidate: (candidate[0], -candidate[1]))[2]
    numbers = re.findall(r"\d+", ascii_label)
    key = numbers[0] if numbers else ""
    key_depth = route_key_depth
    if key_depth and len(numbers) >= int(key_depth):
        key = ".".join(str(int(part)) for part in numbers[: int(key_depth)])
    elif key_depth is not None and int(key_depth) == 2 and numbers:
        # Sanskrit parent headings are often Devanāgarī-only (for example,
        # बालकाण्डम्), so the division number is not present in the visible
        # label. Recover it from the generated anchor path while retaining
        # the child number from its visible chapter label.
        if route_division_number:
            key = route_division_number + "." + str(int(numbers[-1]))
    # A one-level page key such as `1` may exist even when `1.1` is the
    # chapter-specific key. Check only after applying the route's key depth.
    if key and key in pages:
        return pages[key]
    if work["id"] == "taittiriya-upanisad" and not key:
        if "shiksha-valli" in unit_id:
            key = "1"
        elif "brahmavalli" in unit_id:
            key = "2"
        elif "bhrguvalli" in unit_id:
            key = "3"
    # Do not silently substitute the default first chapter when a numbered
    # chapter is missing. A whole-work witness is valid only for a complete
    # text unit or for routes without chapter-specific records.
    if unit_id.endswith("complete-text"):
        return pages.get("default") or route.get("default")
    if not pages:
        return pages.get("default") or route.get("default")
    return None


def _wikisource_records_for_unit(work: dict, edition: dict, label: str, unit_id: str) -> list[dict]:
    """Return pinned source records, grouping Brahma Sūtra pādas by adhyāya."""
    route = _wikisource_manifest().get("routes", {}).get(work["id"] + "/" + edition["id"], {})
    pages = route.get("pages", {})
    # Some English contents entries correspond to an entire source division
    # (for example an Adhyāya represented by several named prakaraṇa pages).
    # Group pages only when the route records that parent-level relationship
    # explicitly; a missing child mapping must never expand to the whole work.
    grouped_divisions = route.get("groupedSourceDivisionsByOutlineId") or {}
    for outline_id, source_division_id in grouped_divisions.items():
        outline_slug = _slug(str(outline_id))
        if not outline_slug or not unit_id.endswith("-" + outline_slug):
            continue
        source_division = next(
            (division for division in route.get("contents", []) if str(division.get("id", "")) == str(source_division_id)),
            None,
        )
        if source_division:
            records = [
                pages[str(unit.get("page", ""))]
                for unit in source_division.get("units", [])
                if str(unit.get("page", "")) in pages
            ]
            if records:
                return records
    if work["id"] == "bhavisya-purana":
        parvan_prefixes = {
            "madhyamaparvan": ("2.", "3.", "4."),
            "uttaraparvan": ("9.",),
        }
        parvan = next((name for name in parvan_prefixes if name in unit_id), "")
        if parvan:
            prefixes = parvan_prefixes[parvan]
            source_keys = sorted(
                (str(key) for key in pages if str(key).startswith(prefixes)),
                key=lambda value: tuple(int(part) for part in re.findall(r"\d+", value)),
            )
            expected_count = 61 if parvan == "madhyamaparvan" else 208
            if len(source_keys) == expected_count:
                return [pages[key] for key in source_keys]
    if work["id"] == "brahmanda-purana" and "doc362938" in unit_id:
        # Wisdomlib exposes Lalitā-māhātmya as a single contents entry. The
        # 1918 printed edition identifies the section as a forty-chapter
        # Lalitopākhyāna, and the pinned Wikisource Uttarakhaṇḍa begins it at
        # chapter 5. Keep the existing English contents structure and render
        # all forty consecutive Sanskrit source chapters under that one entry.
        records = [pages.get(f"4.{chapter}") for chapter in range(5, 45)]
        if all(records):
            return records
    if work["id"] == "garuda-purana":
        _division, chapter = _chapter_numbers(label)
        if chapter is None:
            chapter_match = re.search(r"doc(\d+)", unit_id)
            if chapter_match:
                target_unit = "doc" + chapter_match.group(1)
                chapter = next(
                    (
                        index
                        for division in (work.get("outline") or {}).get("divisions", [])
                        for index, unit in enumerate(division.get("units", []), 1)
                        if str(unit.get("id", "")) == target_unit
                    ),
                    None,
                )
        grouped_pages = (route.get("duttChapterRecords") or {}).get(str(chapter)) if chapter is not None else None
        if isinstance(grouped_pages, list):
            records = []
            for entry in grouped_pages:
                source_key = str(entry.get("page", ""))
                record = pages.get(source_key)
                if record:
                    records.append({
                        **record,
                        "sourceSectionKey": source_key,
                        "sourceVerseStart": entry.get("verseStart", ""),
                        "sourceVerseEnd": entry.get("verseEnd", ""),
                    })
            if records:
                return records
    if work["id"] == "brahma-sutras" and pages:
        chapter = _first_outline_number(label)
        if chapter is not None:
            prefix = f"{chapter}."
            records = [
                pages[key]
                for key in sorted(
                    pages,
                    key=lambda value: tuple(int(part) for part in re.findall(r"\d+", value)),
                )
                if str(key).startswith(prefix)
            ]
            if records:
                return records
    if work["id"] == "brahmavaivarta-purana" and pages:
        # The English contents expose the four Khaṇḍas as the navigable units.
        # Keep those same four anchors and place every chapter from the matching
        # pinned Wikisource Khaṇḍa below its single contents entry.
        division_by_unit = {
            "brahma-khanda": "1.",
            "prakriti-khanda": "2.",
            "krishna-khanda": "3.",
            "ganesha-khanda": "4.",
        }
        division_prefix = next(
            (prefix for unit_key, prefix in division_by_unit.items() if unit_key in unit_id),
            "",
        )
        if division_prefix:
            records = [
                pages[key]
                for key in sorted(
                    pages,
                    key=lambda value: tuple(int(part) for part in re.findall(r"\d+", value)),
                )
                if str(key).startswith(division_prefix)
            ]
            if records:
                return records
    record = _wikisource_record(work, edition, label, unit_id)
    if record:
        return [record]
    # A single complete-text anchor may safely contain the complete pinned
    # witness. Named page keys on a multi-entry outline require an explicit
    # crosswalk; assigning every page to every unmatched chapter duplicates
    # unrelated Sanskrit across the entire reader.
    if pages and unit_id.endswith("complete-text") and not any(
        re.fullmatch(r"\d+(?:\.\d+)*", str(key)) for key in pages
    ):
        unique: dict[str, dict] = {}
        for key, source_record in pages.items():
            unique.setdefault(
                str(source_record.get("file") or source_record.get("revisionUrl") or source_record.get("url") or key),
                source_record,
            )
        return list(unique.values())
    return []


def _sanskrit_wikisource_unit_label(work: dict, edition: dict, label: str, unit_id: str) -> str:
    """Use a pinned source page's own Devanāgarī heading when it identifies a unit."""
    if work["id"] == "chandogya-upanisad" and (
        re.match(r"^Section\s+\d+\.\d+", str(label), re.IGNORECASE)
        or "खण्डः" in str(label)
    ):
        return ""
    if work["id"] == "bhagavad-gita":
        chapter = _first_outline_number(label) or _first_outline_number(unit_id)
        source_title = _gita_sanskrit_chapter_title(chapter)
        if source_title:
            return source_title
    if work["id"] in {
        "brahma-sutras", "brahmavaivarta-purana", "bhavisya-purana",
        "garuda-purana", "markandeya-purana", "naradiya-purana",
    }:
        return ""
    for record in _cached_wikisource_records(work["id"], edition["id"], label, unit_id):
        source_title = str(record.get("title", "")).replace("_", " ").strip()
        if "/" not in source_title:
            continue
        heading = re.sub(r"\s+", " ", source_title.rsplit("/", 1)[-1]).strip(" .·—–:-")
        if not re.search(r"[\u0900-\u097f]", heading) or re.search(r"[A-Za-z]", heading):
            continue
        if re.search(r"[०-९0-9]\s*[‌‍]?\s*[-–]\s*[०-९0-9]", heading):
            continue
        return heading.translate(str.maketrans("0123456789", "०१२३४५६७८९"))
    return ""


@lru_cache(maxsize=32768)
def _cached_wikisource_records(work_id: str, edition_id: str, label: str, unit_id: str) -> tuple[dict, ...]:
    return tuple(_wikisource_records_for_unit({"id": work_id}, {"id": edition_id}, label, unit_id))


def _sanskrit_content_key(work: dict, edition: dict, label: str, unit_id: str) -> tuple:
    """Group contents links that resolve to the same complete Sanskrit source."""
    if work["id"] == "brahma-sutras":
        chapter = _first_outline_number(label)
        if chapter is not None:
            return ("brahma-sutra-adhyaya", chapter)
    local_content = _local_sanskrit_content(work, edition, label, unit_id)
    if local_content:
        digest = hashlib.sha256(local_content.encode("utf-8")).hexdigest()
        return ("local", work["id"], edition["id"], digest)
    records = _cached_wikisource_records(work["id"], edition["id"], label, unit_id)
    if records:
        identities = tuple(sorted(
            str(record.get("file") or record.get("revisionUrl") or record.get("url") or record.get("title", ""))
            for record in records
        ))
        return ("pinned", work["id"], edition["id"], *identities)
    return ("single-fallback", work["id"], edition["id"])


def _local_sanskrit_content(work: dict, edition: dict, label: str, unit_id: str) -> str:
    """Render Sanskrit records already pinned in the repository for one unit."""
    work_id = work["id"]
    division, chapter = _chapter_numbers(label)
    commentary_id = (edition.get("commentary") or {}).get("id", "")

    if work_id == "bhagavad-gita":
        if edition["kind"] == "sanskrit":
            chapters = [chapter] if chapter is not None else list(range(1, 19))
            rendered = []
            for number in chapters:
                verses = _gita_chapter_verses(number)
                blocks = "".join(
                    _sanskrit_block(_gita_normalize_root_verse(verse), class_name="library-sanskrit-text library-sanskrit-plain-verse")
                    for verse in verses
                )
                if blocks:
                    heading = f'<h3 class="library-gita-chapter-title" lang="sa-Deva">{_gita_sanskrit_chapter_title(number)}</h3>' if chapter is None else ""
                    rendered.append(heading + blocks)
            return "".join(rendered)
        if edition["kind"] == "sanskrit-bhashya" and commentary_id == "sridhara":
            chapters = [chapter] if chapter is not None else list(range(1, 19))
            rendered = []
            for number in chapters:
                source = ROOT / "Scriptures/Data/Sridhara/Gita" / f"chapter-{number:02d}.json"
                data = _read_json(str(source)) if source.exists() else {}
                commentary_by_verse = {
                    str(verse_label): str(unit.get("sanskrit", ""))
                    for unit in data.get("units", [])
                    for verse_label in unit.get("source_verse_labels", [])
                }
                for unit in data.get("units", []):
                    unit_numbers = re.fullmatch(r"(\d+)\.(\d+)\.\d+", str(unit.get("id", "")))
                    if unit_numbers and str(unit_numbers.group(1)) == str(number):
                        commentary_by_verse.setdefault(
                            f"{unit_numbers.group(1)}.{unit_numbers.group(2)}",
                            str(unit.get("sanskrit", "")),
                        )
                verses = _gita_chapter_verses(number)
                pairs = []
                for verse in verses:
                    verse_label = _gita_verse_number(verse)
                    pairs.append(_gita_commentary_pair(verse, commentary_by_verse.get(verse_label, "")))
                heading = f'<h3 class="library-gita-chapter-title" lang="sa-Deva">{_gita_sanskrit_chapter_title(number)}</h3>' if chapter is None else ""
                rendered.append(heading + "".join(pairs))
            return "".join(rendered)
        if edition["kind"] == "sanskrit-bhashya" and commentary_id in _GITA_WIKISOURCE_COMMENTARY_TITLES:
            chapters = [chapter] if chapter is not None else list(range(1, 19))
            rendered = []
            for number in chapters:
                verses = _gita_chapter_verses(number)
                groups = list(_gita_wikisource_commentary_groups(number, commentary_id))
                blocks = _gita_grouped_commentary_html(verses, groups)
                heading = (
                    f'<h3 class="library-gita-chapter-title" lang="sa-Deva">{_gita_sanskrit_chapter_title(number)}</h3>'
                    if chapter is None else ""
                )
                if blocks:
                    rendered.append(heading + blocks)
            return "".join(rendered)
        if edition["kind"] == "sanskrit-bhashya" and commentary_id in {
            "ramanuja", "visvanatha-cakravartin", "baladeva-vidyabhusana",
        }:
            chapters = [chapter] if chapter is not None else list(range(1, 19))
            rendered = []
            for number in chapters:
                edition_id = edition["id"]
                route = _wikisource_manifest().get("routes", {}).get(f"{work_id}/{edition_id}", {})
                record = (route.get("pages") or {}).get(str(number), {})
                source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
                source = source_path.read_text(encoding="utf-8") if source_path.is_file() else ""
                groups = (
                    _gita_ramanuja_groups(source, number)
                    if commentary_id == "ramanuja"
                    else _gita_gretil_groups(source, number)
                )
                verses = _gita_chapter_verses(number)
                blocks = _gita_grouped_commentary_html(verses, groups)
                heading = f'<h3 class="library-gita-chapter-title" lang="sa-Deva">{_gita_sanskrit_chapter_title(number)}</h3>' if chapter is None else ""
                if blocks:
                    rendered.append(heading + blocks)
            return "".join(rendered)
        if edition["kind"] == "sanskrit-bhashya" and commentary_id == "shankara":
            chapters = [chapter] if chapter is not None else list(range(1, 19))
            rendered = []
            for number in chapters:
                if number == 18:
                    source = ROOT / "Scriptures/Data/bhagavad-gita-shankara/chapter-18.json"
                    data = _read_json(str(source)) if source.is_file() else {"verses": []}
                    blocks = "".join(
                        _gita_commentary_pair(unit.get("root", ""), unit.get("commentary", ""))
                        for unit in data.get("verses", [])
                    )
                    if not blocks:
                        blocks = "".join(_gita_commentary_pair(verse) for verse in _gita_chapter_verses(number))
                else:
                    intro, verses, groups = _gita_shankara_chapter(number)
                    if not verses:
                        verses = _gita_chapter_verses(number)
                    blocks = _gita_grouped_commentary_html(verses, list(groups))
                    # Chapter 1 has Śaṅkara's prefatory prose but no verse-by-verse
                    # bhāṣya in this witness. Keep that source text on the Chapter 1
                    # reader as well as on the continuous edition page.
                    if intro:
                        introduction = (
                            '<h3 class="library-gita-chapter-title" lang="sa-Deva">उपोद्घातः</h3>'
                            + _sanskrit_block(
                                intro,
                                class_name="library-sanskrit-text library-gita-bhashya",
                            )
                        )
                        blocks = introduction + blocks
                heading = f'<h3 class="library-gita-chapter-title" lang="sa-Deva">{_gita_sanskrit_chapter_title(number)}</h3>' if chapter is None else ""
                if blocks:
                    rendered.append(heading + blocks)
            return "".join(rendered)

        if edition["kind"] == "sanskrit-bhashya":
            chapters = [chapter] if chapter is not None else list(range(1, 19))
            rendered = []
            for number in chapters:
                verses = _gita_chapter_verses(number)
                if not verses:
                    continue
                heading = (
                    f'<h3 class="library-gita-chapter-title" lang="sa-Deva">{_gita_sanskrit_chapter_title(number)}</h3>'
                    if chapter is None else ""
                )
                rendered.append(heading + "".join(_gita_commentary_pair(verse) for verse in verses))
            return "".join(rendered)

    purana_index = {
        "bhagavata-purana": ("Bhagavata", "स्कन्धः"),
        "visnu-purana": ("Vishnu", "अंशः"),
    }.get(work_id)
    if purana_index and edition["kind"] == "sanskrit-bhashya" and commentary_id == "sridhara":
        directory, division_title = purana_index
        root = ROOT / "Scriptures/Data/Sridhara" / directory
        if chapter is not None:
            sources = [root / f"{(division or 1):02d}" / f"chapter-{chapter:02d}.json"]
        else:
            sources = sorted(
                root.glob("*/chapter-*.json"),
                key=lambda path: (int(path.parent.name), int(re.search(r"chapter-(\d+)", path.name).group(1))),
            )
        rendered = []
        for source in sources:
            if source.exists():
                source_division = int(source.parent.name)
                source_chapter = int(re.search(r"chapter-(\d+)", source.name).group(1))
                data = _read_json(str(source))
                blocks = "".join(
                    _commentary_sanskrit_blocks(unit.get("sanskrit", ""))
                    for unit in data.get("units", [])
                )
                if blocks:
                    heading = (
                        f'<h3 lang="sa">{division_title} {_deva_number(source_division)} — '
                        f'अध्यायः {_deva_number(source_chapter)}</h3>'
                        if chapter is None else ""
                    )
                    rendered.append(heading + blocks)
        if rendered:
            return "".join(rendered)

    source = ROOT / "Scriptures/Data/shankara" / f"{work_id}.json"
    if edition["kind"] == "sanskrit" and source.exists():
        data = _read_json(str(source))
        units = data.get("units", [])
        matched = [unit for unit in units if unit.get("id") and unit_id.endswith(str(unit["id"]))]
        if matched:
            units = matched
        elif "complete-text" not in unit_id:
            return ""
        blocks = "".join(_sanskrit_block(unit.get("deva", "")) for unit in units)
        return blocks

    return ""


@lru_cache(maxsize=32)
def _gita_commentary_has_local_chapters(commentary_id: str) -> bool:
    """Return whether all 18 Bhāṣya routes render the canonical root verses."""
    # The catalog item named Yāmuna is the standalone 32-stanza
    # Gītārthasaṅgraha, not a verse-by-verse commentary on the Gītā.
    if commentary_id == "yamuna":
        return False
    catalog = _read_json(str(CATALOG))
    work = next(
        (item for item in catalog.get("works", []) if item.get("id") == "bhagavad-gita"),
        None,
    )
    if not work:
        return False
    commentary = next(
        (item for item in work.get("commentaries", []) if item.get("id") == commentary_id),
        None,
    )
    if not commentary:
        return False
    edition = {
        "id": "sanskrit-with-" + _slug(commentary_id) + "-bhashya",
        "kind": "sanskrit-bhashya",
        "commentary": commentary,
    }
    chapter_content = [
        _local_sanskrit_content(work, edition, f"Chapter {chapter}", f"chapter-{chapter:02d}")
        for chapter in range(1, 19)
    ]
    return (
        all(content and "library-gita-root-verse" in content for content in chapter_content)
    )


def _local_sanskrit_source(work: dict, edition: dict) -> str:
    if work["id"] == "bhagavad-gita":
        if edition["kind"] == "sanskrit-bhashya" and (edition.get("commentary") or {}).get("id") == "sridhara":
            return "https://github.com/vishvAsa/mahAbhAratam/tree/8cd4d2bb95c93b9fa056f667a9faa11869cacbc5/vyAsaH/shlokashaH/bhagavad-gItA-parva/sarva-prastutiH"
        return "https://sa.wikisource.org/wiki/भगवद्गीता"
    purana_index = {
        "bhagavata-purana": ("purANam_vaiShNavam", "dc971cbbfd9be928560eea09ba2a859ddec1f711", "bhAgavatam"),
        "visnu-purana": ("purANam_vaiShNavam", "dc971cbbfd9be928560eea09ba2a859ddec1f711", "viShNu-purANam"),
    }.get(work["id"])
    if purana_index and (edition.get("commentary") or {}).get("id") == "sridhara":
        repository, commit, path = purana_index
        return f"https://github.com/vishvAsa/{repository}/tree/{commit}/{path}"
    source = ROOT / "Scriptures/Data/shankara" / f"{work['id']}.json"
    if edition["kind"] == "sanskrit" and source.exists():
        return str(_read_json(str(source)).get("source", {}).get("url", ""))
    return ""


_IAST_TO_DEVA = {
    "ai": ("vowel", "ऐ", "ै"), "au": ("vowel", "औ", "ौ"),
    "ā": ("vowel", "आ", "ा"), "ī": ("vowel", "ई", "ी"),
    "ū": ("vowel", "ऊ", "ू"), "ṛ": ("vowel", "ऋ", "ृ"),
    "ṝ": ("vowel", "ॠ", "ॄ"), "ḷ": ("vowel", "ऌ", "ॢ"),
    "ḹ": ("vowel", "ॡ", "ॣ"), "a": ("vowel", "अ", ""),
    "i": ("vowel", "इ", "ि"), "u": ("vowel", "उ", "ु"),
    "e": ("vowel", "ए", "े"), "o": ("vowel", "ओ", "ो"),
    "kh": ("consonant", "ख", ""), "gh": ("consonant", "घ", ""),
    "ṅ": ("consonant", "ङ", ""), "ch": ("consonant", "छ", ""),
    "jh": ("consonant", "झ", ""), "ñ": ("consonant", "ञ", ""),
    "ṭh": ("consonant", "ठ", ""), "ḍh": ("consonant", "ढ", ""),
    "ṇ": ("consonant", "ण", ""), "th": ("consonant", "थ", ""),
    "dh": ("consonant", "ध", ""), "ph": ("consonant", "फ", ""),
    "bh": ("consonant", "भ", ""), "k": ("consonant", "क", ""),
    "g": ("consonant", "ग", ""), "c": ("consonant", "च", ""),
    "j": ("consonant", "ज", ""), "ṭ": ("consonant", "ट", ""),
    "ḍ": ("consonant", "ड", ""), "t": ("consonant", "त", ""),
    "d": ("consonant", "द", ""), "n": ("consonant", "न", ""),
    "p": ("consonant", "प", ""), "b": ("consonant", "ब", ""),
    "m": ("consonant", "म", ""), "y": ("consonant", "य", ""),
    "r": ("consonant", "र", ""), "l": ("consonant", "ल", ""),
    "v": ("consonant", "व", ""), "ś": ("consonant", "श", ""),
    "ṣ": ("consonant", "ष", ""), "s": ("consonant", "स", ""),
    "h": ("consonant", "ह", ""), "ḻ": ("consonant", "ळ", ""),
}
_IAST_TOKENS = sorted(_IAST_TO_DEVA, key=len, reverse=True)
_LATIN_LETTER_NAMES_DEVA = {
    "a": "ए", "b": "बी", "c": "सी", "d": "डी", "e": "ई", "f": "एफ्",
    "g": "जी", "h": "एच्", "i": "आई", "j": "जे", "k": "के", "l": "एल्",
    "m": "एम्", "n": "एन", "o": "ओ", "p": "पी", "q": "क्यू", "r": "आर्",
    "s": "एस्", "t": "टी", "u": "यू", "v": "वी", "w": "डब्ल्यू",
    "x": "एक्स्", "y": "वाय्", "z": "ज़ेड्",
}


def _iast_to_devanagari(value: str) -> str:
    """Transliterate an existing IAST structural label without translating it."""
    result: list[str] = []
    index = 0
    pending_consonant = False
    while index < len(value):
        lower_rest = value[index:].lower()
        token = next((candidate for candidate in _IAST_TOKENS if lower_rest.startswith(candidate)), None)
        if token:
            kind, independent, dependent = _IAST_TO_DEVA[token]
            if kind == "consonant":
                if pending_consonant:
                    result.append("्")
                result.append(independent)
                pending_consonant = True
            else:
                if pending_consonant:
                    if dependent:
                        result.append(dependent)
                else:
                    result.append(independent)
                pending_consonant = False
            index += len(token)
            continue
        character = value[index]
        # A consonant at the end of an IAST word is written with virāma in
        # Devanāgarī. The previous helper only emitted virāma before another
        # consonant, silently changing forms such as mantrān to मन्त्रान.
        # Close the consonant before whitespace and punctuation, and at end
        # of input, while leaving vocalic diacritics to their own handling.
        if pending_consonant and (character.isspace() or character in ".,;:!?()[]{}—–-/\\|"):
            result.append("्")
        if character == "ṃ":
            result.append("ं")
        elif character == "ḥ":
            result.append("ः")
        elif character in {"’", "'"}:
            result.append("ऽ")
        else:
            result.append(character)
        pending_consonant = False
        index += 1
    if pending_consonant:
        result.append("्")
    return "".join(result)


def _devanagari_number(value: str) -> str:
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def _sanskrit_outline_label(work: dict, label: str) -> str:
    """Render a structural label in Devanāgarī, omitting English chapter titles."""
    label = str(label).strip()
    work_id = work["id"]
    if work_id == "brahma-sutras":
        if label.casefold() == "introduction":
            return "प्रस्तावना"
        pada = re.fullmatch(r"Section\s+([IVXLCDM]+|[0-9]+)", label, re.IGNORECASE)
        if pada:
            number = _roman_number(pada.group(1)) if not pada.group(1).isdigit() else int(pada.group(1))
            if number is not None:
                return "पादः " + _devanagari_number(str(number))
        adhikarana = re.fullmatch(r"Adhikaraṇa\s+([IVXLCDM]+|[0-9]+)", label, re.IGNORECASE)
        if adhikarana:
            number = _roman_number(adhikarana.group(1)) if not adhikarana.group(1).isdigit() else int(adhikarana.group(1))
            if number is not None:
                return "अधिकरणम् " + _devanagari_number(str(number))
    if work_id == "mundaka-upanisad":
        mundaka = re.fullmatch(r"Muṇḍaka\s+([1-3])", label, re.IGNORECASE)
        if mundaka:
            return {
                "1": "प्रथममुण्डकम्",
                "2": "द्वितीयमुण्डकम्",
                "3": "तृतीयमुण्डकम्",
            }[mundaka.group(1)]
    if work_id == "kena-upanisad":
        part = re.fullmatch(r"Part\s+(One|Two|Three|Four)", label, re.IGNORECASE)
        if part:
            return {
                "one": "प्रथमः खण्डः", "two": "द्वितीयः खण्डः",
                "three": "तृतीयः खण्डः", "four": "चतुर्थः खण्डः",
            }[part.group(1).casefold()]
        verse = re.fullmatch(r"Verse\s+(\d+)", label, re.IGNORECASE)
        if verse:
            return "मन्त्रः " + _devanagari_number(verse.group(1))
    if work_id == "mandukya-upanisad" and label.casefold() == "upaniṣad mantras":
        return "मन्त्राः"
    if work_id == "taittiriya-upanisad" and label.casefold() in {"vallīs", "vallis"}:
        return "वल्ल्यः"
    if work_id in {"aitareya-upanisad", "svetasvatara-upanisad", "kausitaki-upanisad"} and label.casefold() == "contents":
        return "अध्यायाः"
    if work_id == "maitrayaniya-upanisad" and label.casefold() == "contents":
        return "प्रपाठकाः"
    if work_id == "chandogya-upanisad":
        section = re.fullmatch(r"Section\s+(\d+)\.(\d+)", label, re.IGNORECASE)
        if section:
            return "खण्डः " + _devanagari_number(section.group(2))
    if work_id == "brhadaranyaka-upanisad":
        section = re.match(r"Section\s+([IVXLCDM]+)(?:\s*[-–—:]|$)", label, re.IGNORECASE)
        if section:
            number = _roman_number(section.group(1))
            if number is not None:
                return "ब्राह्मणः " + _devanagari_number(number)
    if work["id"] == "isa-upanisad" and label.casefold() == "kāṇva recension":
        return "काण्वशाखा"
    if work["id"] == "bhavisya-purana":
        bhavisya_parvans = {
            "brahmaparvan": "ब्रह्मपर्व",
            "brāhmaparvan": "ब्रह्मपर्व",
            "pratisargaparvan": "प्रतिसर्गपर्व",
            "madhyamaparvan": "मध्यमपर्व",
            "uttaraparvan": "उत्तरपर्व",
        }
        if label.casefold() in bhavisya_parvans:
            return bhavisya_parvans[label.casefold()]
    if re.search(r"[\u0900-\u097f]", label):
        if re.search(r"[A-Za-z]", label):
            runs = re.findall(r"[\u0900-\u097f०-९0-9][\u0900-\u097f०-९0-9\s।॥:;,.·—–-]*", label)
            devanagari_runs = [
                cleaned
                for run in runs
                if (cleaned := run.strip(" .·—–:-"))
                and not re.fullmatch(r"[०-९0-9]+", cleaned)
            ]
            label = " — ".join(devanagari_runs)
        return label.translate(str.maketrans("0123456789", "०१२३४५६७८९"))
    key = label.casefold()
    simple_labels = {
        "contents": "विषयसूची", "cantos": "अध्यायाः", "chapters": "अध्यायाः",
        "adhyāyas": "अध्यायाः", "adhyayas": "अध्यायाः", "sargas": "सर्गाः",
        "parts": "भागाः", "books": "भागाः", "sections": "विभागाः",
        "numbered divisions": "विभागाः", "fragments": "अंशाः", "praśnas": "प्रश्नाः",
    }
    if key in simple_labels:
        return simple_labels[key]

    locator_match = re.match(
        r"^(?:Verse|Śloka|Sloka|Text\s+)?\s*(?P<locator>[IVXLCDM0-9]+(?:[.·/-][IVXLCDM0-9]+)*)$",
        label,
        re.IGNORECASE,
    )
    if locator_match:
        locator = ".".join(
            _devanagari_number(_arabic_number(part))
            for part in re.split(r"[.·/-]", locator_match.group("locator"))
        )
        return "श्लोकः " + locator

    english_heading_words = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "the", "to", "with"}
    number_match = re.match(
        r"^(?P<kind>Chapter|Adhyāya|Adhyaya|Sarga|Canto|Praśna|Prasna|Mantra|Book|Part|Section|Pāda|Pada|Adhikaraṇa|Adhikarana|Kāṇḍa|Kanda|Khaṇḍa|Khanda|Skandha|Muṇḍaka|Mundaka|Vallī|Valli|Prapāṭhaka|Prapathaka|Parva|Aṃśa|Amsa)"
        r"\s+(?P<number>[0-9]+(?:\.[0-9]+)*(?:[-–][0-9]+)?[a-z]?|[IVXLCDM]+)\b",
        label,
        re.IGNORECASE,
    )
    if number_match:
        kind = number_match.group("kind").casefold()
        number_source = number_match.group("number")
        suffix_match = re.match(r"^(\d+)([a-z])$", number_source, re.IGNORECASE)
        suffix = _LATIN_LETTER_NAMES_DEVA.get(suffix_match.group(2).casefold(), "") if suffix_match else ""
        number_source = suffix_match.group(1) if suffix_match else number_source
        if re.fullmatch(r"\d+(?:\.\d+)*", number_source):
            number = ".".join(_devanagari_number(part) for part in number_source.split("."))
        else:
            number = _devanagari_number(_arabic_number(number_source))
        if kind in {"chapter", "adhyāya", "adhyaya", "canto"}:
            term = "स्कन्धः" if kind == "canto" and work["id"] in {"bhagavata-purana", "devibhagavata-purana"} and "-" not in label else "अध्यायः"
        elif kind == "sarga":
            term = "सर्गः"
        elif kind in {"praśna", "prasna"}:
            term = "प्रश्नः"
        elif kind == "mantra":
            term = "मन्त्रः"
        elif kind == "adhikaraṇa":
            term = "अधिकरणम्"
        elif kind in {"pāda", "pada"}:
            term = "पादः"
        elif kind == "section":
            term = "विभागः"
        elif kind in {"kāṇḍa", "kanda"}:
            term = "काण्डः"
        elif kind in {"khaṇḍa", "khanda"}:
            term = "खण्डः"
        elif kind in {"muṇḍaka", "mundaka"}:
            term = "मुण्डकः"
        elif kind == "skandha":
            term = "स्कन्धः"
        elif kind in {"vallī", "valli"}:
            term = "वल्ली"
        elif kind in {"prapāṭhaka", "prapathaka"}:
            term = "प्रपाठकः"
        elif kind == "parva":
            term = "पर्व"
        elif kind in {"aṃśa", "amsa"}:
            term = "अंशः"
        elif kind in {"book", "part"} and re.search(r"\bskandha\b", label, re.IGNORECASE):
            term = "स्कन्धः"
        else:
            term = "भागः"
        rendered_label = f"{term} {number}{' ' + suffix if suffix else ''}"
        title = label[number_match.end():].strip(" -–—:")
        title_words = re.findall(r"[A-Za-z\u00c0-\u024f\u1e00-\u1eff]+", title)
        has_sanskrit_script = bool(re.search(r"[\u0900-\u097f]", title))
        iast_diacritics = r"[āīūṛṝḷṃḥśṣṭḍṇṅñĀĪŪṚṜḶṂḤŚṢṬḌṆṄÑ]"
        all_words_are_iast = bool(title_words) and all(re.search(iast_diacritics, word) for word in title_words)
        if title and (has_sanskrit_script or all_words_are_iast):
            rendered_title = title if has_sanskrit_script else _iast_to_devanagari(title)
            rendered_label += " — " + rendered_title
        return rendered_label

    # Parent divisions are source IAST names, not English summaries. Convert only
    # labels with Sanskrit diacritics; translated chapter titles use numbered labels.
    words = {word.casefold() for word in re.findall(r"[A-Za-z\u00c0-\u024f\u1e00-\u1eff]+", label)}
    if not words.intersection(english_heading_words) and re.search(r"[āīūṛṝḷṃḥśṣṭḍṇṅñĀĪŪṚṜḶṂḤŚṢṬḌṆṄÑ]", label):
        rendered = _iast_to_devanagari(label)
        return re.sub(r"[0-9]", lambda match: _devanagari_number(match.group(0)), rendered)
    return "विभागः"


def _sanskrit_source_section_key(work: dict, label: str, unit_number: int | None = None) -> str:
    """Return the numeric chapter path used to split a cached multi-chapter source."""
    if work["id"] == "markandeya-purana" and unit_number is not None:
        return str(unit_number)
    ascii_label = str(label).translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    numbers = re.findall(r"\d+", ascii_label)
    if len(numbers) >= 2:
        return ".".join(numbers[-2:])
    if numbers:
        return numbers[-1]
    return ""


_MAHABHARATA_PARVA_NUMBERS = {
    "adi-parva": 1, "sabha-parva": 2, "aranyaka-parva": 3, "virata-parva": 4,
    "udyoga-parva": 5, "bhisma-parva": 6, "drona-parva": 7, "karna-parva": 8,
    "salya-parva": 9, "sauptika-parva": 10, "stri-parva": 11, "shanti-parva": 12, "santi-parva": 12,
    "anusasana-parva": 13, "asvamedhika-parva": 14, "asramavasika-parva": 15,
    "mausala-parva": 16, "mahaprasthanika-parva": 17, "svargarohana-parva": 18,
}


def _chapter_unit_label(label: str) -> bool:
    return bool(re.match(r"^(?:Chapter|Adhyāya|Adhyaya|Sarga|Canto)\b", str(label), re.IGNORECASE))


def _outline_chapter_count(outline: dict) -> int:
    """Count actual chapter-like units, excluding sections, verses, and subtopics."""
    if isinstance(outline.get("chapterCount"), int):
        return outline["chapterCount"]
    def division_count(division: dict) -> int:
        label = str(division.get("label", ""))
        unit_label = str(division.get("unitLabel", ""))
        if "count" in division:
            if _chapter_unit_label(unit_label):
                return int(division["count"])
            if _chapter_unit_label(label):
                return 1
            return 0
        if _chapter_unit_label(label):
            return 1
        if division.get("children"):
            return sum(division_count(child) for child in division["children"])
        units = division.get("units") or []
        total = 0
        for unit in units:
            if unit.get("children") or unit.get("units") or "count" in unit:
                total += division_count(unit)
            elif _chapter_unit_label(str(unit.get("label", ""))) or _chapter_unit_label(unit_label):
                total += 1
        return total

    return sum(division_count(division) for division in outline.get("divisions", []))


def _gita_yamuna_stanzas() -> tuple[tuple[int, str], ...]:
    """Read the pinned 32-stanza Gītārthasaṅgraha witness."""
    source = ROOT / "Scriptures/Data/WikisourceSanskrit/78a7d8ed5c44b416.txt"
    if not source.is_file():
        raise RuntimeError("The pinned Gītārthasaṅgraha Sanskrit witness is missing.")
    blocks = [block.strip() for block in re.split(r"\n\s*\n", source.read_text(encoding="utf-8")) if block.strip()]
    stanzas: list[tuple[int, str]] = []
    for block in blocks:
        match = re.search(r"॥\s*([०-९0-9]+)\s*॥\s*$", block)
        if not match:
            continue
        number = int(match.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789")))
        stanzas.append((number, block))
    if [number for number, _ in stanzas] != list(range(1, 33)):
        raise RuntimeError("The pinned Gītārthasaṅgraha witness must contain numbered stanzas 1–32 in order.")
    if any(re.search(r"[A-Za-z]", stanza) for _, stanza in stanzas):
        raise RuntimeError("The pinned Gītārthasaṅgraha witness contains non-Devanāgarī stanza text.")
    return tuple(stanzas)


def _gita_yamuna_contents_page(canonical: str, edition: dict) -> str:
    """Link each digest stanza to the single complete reader page."""
    reader_href = f"{BASE}/bhagavad-gita/{edition['id']}/chapters/chapter-1/"
    items = "".join(
        f'<li><a class="library-unit-link" lang="sa-Deva" href="{reader_href}#verse-{number}">श्लोकः {_deva_number(number)}</a></li>'
        for number, _ in _gita_yamuna_stanzas()
    )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>गीतार्थसंग्रहः — विषयसूची | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-gita-edition library-sanskrit-edition">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <h1 class="hp-home-title" lang="sa-Deva">गीतार्थसंग्रहः — विषयसूची</h1>
    </header>
    <section class="hp-panel library-edition-contents" id="contents">
      <h2 class="hp-section-title" lang="sa-Deva">श्लोकाः</h2>
      <ul class="hp-link-list catalog-grid-list library-unit-list">{items}</ul>
    </section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _gita_yamuna_reader_page(canonical: str, edition: dict) -> str:
    """Render the full standalone Gītārthasaṅgraha as one clean reader page."""
    verse_blocks: list[str] = []
    for number, stanza in _gita_yamuna_stanzas():
        block = _sanskrit_block(
            stanza,
            class_name="library-sanskrit-text library-sanskrit-plain-verse",
        )
        verse_blocks.append(block.replace('<p class="', f'<p id="verse-{number}" class="', 1))
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>गीतार्थसंग्रहः | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-gita-edition library-sanskrit-edition" data-edition="{escape(edition['id'], quote=True)}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="{BASE}/bhagavad-gita/{edition['id']}/" lang="sa-Deva">विषयसूची</a></p>
      <h1 class="hp-home-title" lang="sa-Deva">गीतार्थसंग्रहः</h1>
    </header>
    <section class="library-sanskrit-content" lang="sa-Deva">{"".join(verse_blocks)}</section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _gita_sanskrit_contents_page(canonical: str, edition: dict) -> str:
    """Render the same contents list, routed to each sourced edition's chapters."""
    chapter_items: list[str] = []
    commentary_id = (edition.get("commentary") or {}).get("id", "")
    if commentary_id == "yamuna":
        return _gita_yamuna_contents_page(canonical, edition)
    has_commentary_chapters = (
        edition.get("kind") == "sanskrit-bhashya"
        and _gita_commentary_has_local_chapters(commentary_id)
    )
    chapter_route = (
        f"{BASE}/bhagavad-gita/{edition['id']}/chapters"
        if has_commentary_chapters else f"{BASE}/bhagavad-gita/chapters"
    )
    for number in range(1, 19):
        chapter_title = _gita_sanskrit_chapter_title(number)
        chapter_label = f"अध्यायः {_deva_number(number)} — {chapter_title}"
        chapter_href = f"{chapter_route}/chapter-{number}/"
        chapter_items.append(
            f'<li><a class="library-unit-link" lang="sa-Deva" href="{chapter_href}">'
            f'{escape(chapter_label)}</a></li>'
        )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>भगवद्गीता — विषयसूची | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-gita-edition library-sanskrit-edition" data-chapter-count="18">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <h1 class="hp-home-title" lang="sa-Deva">भगवद्गीता — विषयसूची</h1>
    </header>
    <section class="hp-panel library-edition-contents" id="contents">
      <h2 class="hp-section-title" lang="sa-Deva">अध्यायाः</h2>
      <ul class="hp-link-list catalog-grid-list library-unit-list">{"".join(chapter_items)}</ul>
    </section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _gita_sanskrit_chapter_page(
    chapter: int,
    canonical: str,
    edition: dict | None = None,
    work: dict | None = None,
) -> str:
    """Render one Sanskrit Gītā chapter, pairing sourced bhāṣya with each root verse."""
    work = work or {"id": "bhagavad-gita", "sanskritTitleDeva": "भगवद्गीता"}
    chapter_label = f"अध्यायः {_deva_number(chapter)} — {_gita_sanskrit_chapter_title(chapter)}"
    edition_id = str((edition or {}).get("id", "sanskrit-text"))
    contents_href = f"{BASE}/bhagavad-gita/{edition_id}/"
    if edition and edition.get("kind") == "sanskrit-bhashya":
        commentary = edition.get("commentary") or {}
        verse_html = _local_sanskrit_content(
            work,
            edition,
            f"Chapter {chapter}",
            f"chapter-{chapter:02d}",
        )
        if not verse_html:
            raise RuntimeError(
                f"Gītā {commentary.get('id', edition_id)} chapter {chapter} has no sourced Sanskrit content"
            )
        page_heading = f"{work['sanskritTitleDeva']} — {commentary.get('sanskritTitleDeva', '')}".strip(" —")
        chapter_heading = f'<h2 class="library-gita-chapter-title" lang="sa-Deva">{escape(chapter_label)}</h2>'
        edition_class = " library-gita-commentary-edition"
    else:
        verses = _gita_chapter_verses(chapter)
        if not verses:
            raise RuntimeError(f"Gītā chapter {chapter} has no Sanskrit verses to render")
        verse_html = "".join(
            _sanskrit_block(
                _gita_normalize_root_verse(verse),
                class_name="library-sanskrit-text library-sanskrit-plain-verse",
            )
            for verse in verses
        )
        page_heading = chapter_label
        chapter_heading = ""
        edition_class = ""
    document_title = (
        f"{page_heading} — {chapter_label}"
        if edition and edition.get("kind") == "sanskrit-bhashya"
        else chapter_label
    )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(document_title)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-gita-edition library-sanskrit-edition{edition_class}" data-chapter-number="{chapter}" data-edition="{escape(edition_id, quote=True)}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(contents_href, quote=True)}" lang="sa-Deva">विषयसूची</a></p>
      <h1 class="hp-home-title" lang="sa-Deva">{escape(page_heading)}</h1>
      {chapter_heading}
    </header>
    <section class="library-sanskrit-content" lang="sa-Deva">{verse_html}</section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


_SANSKRIT_CONTENTS_READER_WORKS = {
    "brahma-sutras",
    "isa-upanisad",
    "kena-upanisad",
    "katha-upanisad",
    "prasna-upanisad",
    "mundaka-upanisad",
    "mandukya-upanisad",
    "taittiriya-upanisad",
    "aitareya-upanisad",
    "chandogya-upanisad",
    "brhadaranyaka-upanisad",
    "svetasvatara-upanisad",
    "kausitaki-upanisad",
    "maitrayaniya-upanisad",
}


def _brahma_sutra_root_pairs(chapter: int) -> str:
    """Render the canonical Brahma Sūtras as muted roots for an unpaired bhāṣya route."""
    route = _wikisource_manifest().get("routes", {}).get("brahma-sutras/sanskrit-text", {})
    record = (route.get("pages") or {}).get(str(chapter), {})
    source_file = ROOT / "Scriptures/Data" / str(record.get("file", ""))
    if not source_file.is_file():
        return ""
    source_text = source_file.read_text(encoding="utf-8")
    tagged_root_pattern = re.compile(
        r"(?m)^(.+?)\s+ब्रसू[-–.]\s*([०-९0-9]+)\.([०-९0-9]+)\.([०-९0-9]+[a-z]?)\s*$"
    )
    tagged_roots = tagged_root_pattern.findall(source_text)
    if tagged_roots:
        roots = []
        current_pada = ""
        for text, chapter_text, pada_text, sutra_text in tagged_roots:
            if int(chapter_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))) != chapter:
                continue
            pada_number = int(pada_text.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
            sutra_number = re.match(r"[०-९0-9]+", sutra_text).group(0).translate(
                str.maketrans("०१२३४५६७८९", "0123456789")
            )
            if str(pada_number) != current_pada:
                roots.append(
                    f'<h2 class="hp-section-title library-unit-title" lang="sa-Deva">पादः {_deva_number(pada_number)}</h2>'
                )
                current_pada = str(pada_number)
            root = _sanskrit_block(
                text.strip(),
                class_name="library-sanskrit-text library-commentary-root-verse",
            )
            roots.append(
                f'<div class="library-commentary-verse" data-sutra-locator="{chapter}.{pada_number}.{sutra_number}">{root}</div>'
            )
        return "".join(roots)

    # Compatibility with the earlier Wikisource snapshots, which carry the
    # chapter, pāda, and sūtra locator inside each bold source line.
    root_pattern = re.compile(
        r"(?m)^'''([^\n]*?)\(\s*ब्रसू[-–.]\s*([०-९0-9]+)\s*,\s*([०-९0-9]+)\.([०-९0-9]+)"
        r"\s*।?\s*\)",
    )
    roots = []
    current_pada = ""
    for text, chapter_text, pada_text, sutra_text in root_pattern.findall(source_text):
        if int(chapter_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))) != chapter:
            continue
        pada_number = int(pada_text.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
        sutra_number = sutra_text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
        if str(pada_number) != current_pada:
            roots.append(
                f'<h2 class="hp-section-title library-unit-title" lang="sa-Deva">पादः {_deva_number(pada_number)}</h2>'
            )
            current_pada = str(pada_number)
        root = _sanskrit_block(
            text.strip(),
            class_name="library-sanskrit-text library-commentary-root-verse",
        )
        roots.append(
            f'<div class="library-commentary-verse" data-sutra-locator="{chapter}.{pada_number}.{sutra_number}">{root}</div>'
        )
    return "".join(roots)


def _text_page(
    work: dict,
    edition: dict,
    reader_division: tuple[int, dict] | None = None,
) -> str:
    title = escape(work["title"])
    edition_label = escape(str(edition.get("label", "")))
    canonical = "https://hinduismlibrary.github.io" + _url(work["id"], edition["id"])
    deva = escape(work["sanskritTitleDeva"])
    outline = _outline_for_edition(work, edition)
    source_route = _wikisource_manifest().get("routes", {}).get(work["id"] + "/" + edition["id"], {})
    divisions = outline.get("divisions") or []
    is_sanskrit = edition["kind"] in {"sanskrit", "sanskrit-bhashya"}
    separate_reader = is_sanskrit and work["id"] in _SANSKRIT_CONTENTS_READER_WORKS
    reader_number = reader_division[0] if reader_division else None
    if reader_division:
        canonical += f"chapters/chapter-{reader_number}/"
        divisions = [reader_division[1]]
    if work["id"] == "bhagavad-gita" and is_sanskrit:
        return _gita_sanskrit_contents_page(canonical, edition)
    page_title = _sanskrit_edition_title(work, edition) if is_sanskrit else f"{title} — {edition_label}"
    chapter_count = _outline_chapter_count(outline)
    body_classes = "home-page library-catalog-home vd-chrome-page library-edition-page"
    if work["id"] == "bhagavad-gita":
        body_classes += " library-gita-edition"
    if is_sanskrit:
        body_classes += " library-sanskrit-edition"
    if edition["kind"] == "sanskrit-bhashya":
        body_classes += " library-sanskrit-bhashya-edition"
    if chapter_count > 100:
        body_classes += " library-edition-wide-toc"
    contents_source_edition = (
        {"id": "sanskrit-text", "kind": "sanskrit"}
        if is_sanskrit and work["id"] in _SANSKRIT_CONTENTS_READER_WORKS
        else edition
    )

    def display_label(label: str, *, unit: bool = False, unit_id: str = "", fallback_label: str = "") -> str:
        if is_sanskrit:
            if work["id"] == "bhagavad-gita" and unit:
                chapter = _first_outline_number(label) or _first_outline_number(unit_id)
                source_title = _gita_sanskrit_chapter_title(chapter)
                if source_title:
                    return f"अध्यायः {_deva_number(chapter)} — {source_title}"
            if unit_id and (
                work["id"] not in _SANSKRIT_CONTENTS_READER_WORKS
                or not re.search(r"[\u0900-\u097f]", label)
            ):
                source_label = _sanskrit_wikisource_unit_label(
                    work, contents_source_edition, label, unit_id
                )
                if source_label:
                    return source_label
            return _sanskrit_outline_label(work, fallback_label or label)
        return _english_outline_label(label, unit=unit)

    def content_heading(parts: tuple[str, ...]) -> str:
        return " — ".join(part for part in parts if part and part not in {"Contents", "विषयसूची", "अध्यायाः", "सर्गाः", "पादाः"})

    page_heading = escape(page_title)
    browser_title = page_title
    page_language = "sa-Deva" if is_sanskrit else "en"
    contents_label = (
        "अध्यायाः" if work["id"] == "bhagavad-gita" and is_sanskrit
        else "विषयसूची" if is_sanskrit
        else "Chapters"
    )
    return_label = "विषयसूची" if is_sanskrit else "Chapters"
    complete_label = "पूर्णपाठः" if is_sanskrit else "Complete text"

    source_credit_html = ""
    source_credit_after_html = ""
    source_credits = source_route.get("sourceCredits", [])
    if not separate_reader and source_credits:
        credit_rows: list[str] = []
        for credit in source_credits:
            credit = credit if isinstance(credit, dict) else {}
            credit_url = str(credit.get("sourceHtmlUrl") or credit.get("sourceUrl") or "").strip()
            credit_name = str(credit.get("source") or "Source edition").strip()
            credit_source = (
                f'<a href="{escape(credit_url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                f'{escape(credit_name)}</a>'
                if credit_url else escape(credit_name)
            )
            credit_parts = [credit_source]
            credit_attribution = str(credit.get("attribution") or "").strip().rstrip(". ")
            if credit_attribution:
                credit_parts.append(escape(credit_attribution))
            credit_license = str(credit.get("license") or "").strip().rstrip(". ")
            credit_license_url = str(credit.get("licenseUrl") or "").strip()
            if credit_license and "GFDL" in credit_license.upper():
                share_url = credit_license_url or "https://creativecommons.org/licenses/by-sa/4.0/deed.en"
                license_parts = [
                    f'<a href="{escape(share_url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                    "CC BY-SA 4.0</a>",
                    '<a href="https://www.gnu.org/licenses/fdl-1.3.html" target="_blank" '
                    'rel="noopener noreferrer">GFDL 1.3</a>',
                ]
                if "displayed" in credit_license.casefold():
                    license_parts.append("as displayed by the source page")
                credit_parts.append("License: " + " / ".join(license_parts))
            elif credit_license and credit_license_url:
                credit_parts.append(
                    "License: "
                    f'<a href="{escape(credit_license_url, quote=True)}" target="_blank" '
                    f'rel="noopener noreferrer">{escape(credit_license)}</a>'
                )
            elif credit_license:
                credit_parts.append("License: " + escape(credit_license))
            credit_rows.append(". ".join(credit_parts) + ".")
        if credit_rows:
            source_credit_html = (
                '<p class="library-source-attribution library-source-license" lang="en">'
                + "<br>".join(credit_rows)
                + "</p>"
            )
    if not separate_reader and work["id"] == "mahabharata" and is_sanskrit:
        source_credit_html = (
            '<p class="library-source-attribution library-source-license" lang="en">'
            'Critical edition text from <a href="https://indology.info/bombay/mahabharata/welcome.html" '
            'target="_blank" rel="noopener noreferrer">Bombay Indology</a>; '
            '© 1999 Bhandarkar Oriental Research Institute.</p>'
        )
    license_name = str(source_route.get("license", "")).strip().rstrip(". ")
    if not separate_reader and not source_credit_html and (license_name or source_route.get("licenseUrl")):
        attribution = str(source_route.get("attribution", "")).strip().rstrip(". ")
        license_url = str(source_route.get("licenseUrl", "")).strip()
        source_record = next(
            iter((source_route.get("pages") or {}).values()),
            source_route.get("default") or {},
        )
        source_url = str(
            source_route.get("sourceHtmlUrl")
            or source_route.get("sourceUrl")
            or source_record.get("revisionUrl")
            or source_record.get("url")
            or ""
        ).strip()
        source_hint = str(source_route.get("source", "")).strip()
        source_name = (
            "GRETIL" if "gretil" in (source_url + " " + source_hint).casefold()
            else "Sanskrit Wikisource" if "wikisource" in (source_url + " " + source_hint).casefold()
            else "Source edition"
        )
        source_link = (
            f'<a href="{escape(source_url, quote=True)}" target="_blank" rel="noopener noreferrer">'
            f'{escape(source_name)}</a>'
            if source_url else escape(source_name)
        )
        if "GFDL" in license_name.upper():
            cc_url = license_url or "https://creativecommons.org/licenses/by-sa/4.0/deed.en"
            license_parts = [
                f'<a href="{escape(cc_url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                "CC BY-SA 4.0</a>",
                '<a href="https://www.gnu.org/licenses/fdl-1.3.html" '
                'target="_blank" rel="noopener noreferrer">GFDL 1.3</a>',
            ]
            if "displayed" in license_name.casefold():
                license_parts.append("as displayed by the source page")
            license_html = " / ".join(license_parts)
        elif license_url:
            license_html = (
                f'<a href="{escape(license_url, quote=True)}" target="_blank" rel="noopener noreferrer">'
                f'{escape(license_name)}</a>'
            )
        elif "CC BY-SA 4.0" in license_name:
            license_html = (
                '<a href="https://creativecommons.org/licenses/by-sa/4.0/deed.en" '
                'target="_blank" rel="noopener noreferrer">CC BY-SA 4.0</a>'
            )
        else:
            license_html = escape(license_name)
        credit_parts = [source_link]
        if attribution:
            credit_parts.append(escape(attribution))
        if license_name:
            credit_parts.append("License: " + license_html)
        source_credit_html = (
            '<p class="library-source-attribution library-source-license" lang="en">'
            + ". ".join(credit_parts) + ".</p>"
        )

    # Keep Gītā source and license details available, but out of the visible
    # chapter contents. Render them as plain text so source links do not look
    # like chapter navigation or send readers away from the library.
    if work["id"] == "bhagavad-gita" and source_credit_html:
        source_credit_text = re.sub(r"<a\b[^>]*>(.*?)</a>", r"\1", source_credit_html, flags=re.DOTALL)
        plain_license_url = str(source_route.get("licenseUrl", "")).strip()
        if plain_license_url:
            source_credit_text = re.sub(
                r"</p>\s*$",
                f" License URI: {escape(plain_license_url)}</p>",
                source_credit_text,
            )
        source_credit_after_html = (
            '<details class="library-source-credit-details"><summary>Source and license</summary>'
            + source_credit_text
            + "</details>"
        )
        source_credit_html = ""

    def field(label: str, slot: str, language: str = "") -> str:
        lang_attr = f' lang="{language}"' if language else ""
        return (
            f'<section class="library-template-field" data-template-slot="{escape(slot, quote=True)}">'
            f'<h3{lang_attr}>{escape(label)}</h3><div class="library-template-slot" aria-hidden="true"></div></section>'
        )

    def fields() -> str:
        kind = edition["kind"]
        if kind == "english":
            return '<div class="library-template-fields">' + field("English translation", "translation", "en") + "</div>"
        if kind == "sanskrit":
            return (
                '<div class="library-template-fields">'
                + field("मूलपाठः", "sanskrit-deva", "sa-Deva")
                + "</div>"
            )
        if kind == "sanskrit-bhashya":
            return (
                '<div class="library-template-fields">'
                + field("मूलपाठः", "sanskrit-deva", "sa-Deva")
                + field("भाष्यम् / टीका", "bhashya-deva", "sa-Deva")
                + "</div>"
            )
        return (
            '<div class="library-template-fields">'
            + field("Sanskrit — Devanāgarī", "sanskrit-deva", "sa-Deva")
            + field("Sanskrit — IAST", "sanskrit-iast", "sa-Latn")
            + field("English translation", "translation", "en")
            + field("Bhāṣya — Devanāgarī", "bhashya-deva", "sa-Deva")
            + field("Bhāṣya — IAST", "bhashya-iast", "sa-Latn")
            + field("Bhāṣya — English translation", "bhashya-translation", "en")
            + "</div>"
        )

    unit_templates: list[tuple[str, str, str, str]] = []
    root_route_numbers = {
        str(division.get("id", division.get("label", ""))): number
        for number, division in enumerate(outline.get("divisions") or [], 1)
    }

    def chapter_route(number: int) -> str:
        return f"{_url(work['id'], edition['id'])}chapters/chapter-{number}/"

    def template_target(label: str, unit_id: str, proposed_target: str) -> tuple[str, bool]:
        # Keep a distinct anchor for every contents entry. Batched source
        # pages are split by their printed chapter markers in the reader.
        return proposed_target, True

    def division_units(division: dict) -> list[dict]:
        if "count" in division:
            unit_label = str(division.get("unitLabel") or "").strip()
            if not unit_label:
                raise RuntimeError(
                    f"{work['id']} outline division {division.get('id', division.get('label'))!r} has a count but no unitLabel."
                )
            return [
                {"id": f"{_slug(unit_label)}-{number}", "label": f"{unit_label} {number}"}
                for number in range(1, int(division["count"]) + 1)
            ]
        return division.get("units") or []

    def unit_template(label: str, unit_id: str, source_label: str, source_section_key: str = "") -> str:
        if is_sanskrit:
            critical_source = work.get("criticalEditionSourceUrl", "") if work["id"] in {"mahabharata", "ramayana"} else ""
            source_content = _local_sanskrit_content(work, edition, source_label or label, unit_id)
            if work["id"] == "brahma-sutras":
                brahma_pages = _wikisource_manifest().get("routes", {}).get(
                    work["id"] + "/" + edition["id"], {}
                ).get("pages", {})
                if edition["kind"] == "sanskrit":
                    record = brahma_pages.get(source_section_key)
                elif edition["id"] in {
                    "sanskrit-with-vachaspati-misra-bhashya",
                    "sanskrit-with-govindananda-bhashya",
                    "sanskrit-with-ramanuja-bhashya",
                    "sanskrit-with-nimbarka-bhashya",
                }:
                    # Bhāmatī and Ratnaprabhā source files are isolated by
                    # explicit Pāda boundaries. Śrībhāṣya uses two volumes,
                    # with Adhyāya locators inside volume 2. Resolve through
                    # the edition-specific mapper rather than selecting a
                    # raw page key that can repeat an entire volume or miss
                    # Adhyāyas 3–4.
                    record = _wikisource_record(work, edition, source_label or label, unit_id)
                else:
                    chapter_number = _first_outline_number(source_label or label)
                    record = brahma_pages.get(str(chapter_number)) if chapter_number is not None else None
                    if record is None:
                        record = _wikisource_record(work, edition, source_label or label, unit_id)
                wikisource_records = (record,) if record else ()
            else:
                wikisource_records = _cached_wikisource_records(work["id"], edition["id"], source_label or label, unit_id)
            source_route = _wikisource_manifest().get("routes", {}).get(work["id"] + "/" + edition["id"], {})
            has_batched_source = not source_route.get("pages") or any(
                re.search(r"[०-९0-9]+\s*[‌‍]?\s*[-–]\s*[‌‍]?\s*[०-९0-9]+", str(record.get("title", "")))
                for record in wikisource_records
            )
            active_section_key = source_section_key if has_batched_source else ""
            brahma_sutra_root_source_file = ""
            brahma_sutra_root_source_files: dict[str, str] = {}
            if work["id"] == "brahma-sutras" and edition["id"] in {
                "sanskrit-with-vachaspati-misra-bhashya",
                "sanskrit-with-govindananda-bhashya",
                "sanskrit-with-ramanuja-bhashya",
                "sanskrit-with-nimbarka-bhashya",
            }:
                root_route = _wikisource_manifest().get("routes", {}).get(
                    "brahma-sutras/sanskrit-text", {}
                )
                chapter_number = _first_outline_number(source_label or label)
                if edition["id"] == "sanskrit-with-ramanuja-bhashya" and chapter_number:
                    brahma_sutra_root_source_files = {
                        f"{chapter_number}.{pada}": str((root_route.get("pages") or {}).get(
                            f"{chapter_number}.{pada}", {}
                        ).get("file", ""))
                        for pada in range(1, 5)
                    }
                    brahma_sutra_root_source_files = {
                        key: path for key, path in brahma_sutra_root_source_files.items() if path
                    }
                root_source_key = source_section_key
                if not re.fullmatch(r"[1-4]\.[1-4]", root_source_key):
                    pada_number = _first_outline_number(unit_id)
                    root_source_key = f"{chapter_number}.{pada_number}" if chapter_number and pada_number else ""
                root_record = (root_route.get("pages") or {}).get(root_source_key, {})
                brahma_sutra_root_source_file = str(root_record.get("file", ""))
            if work["id"] == "mahabharata" and source_section_key and "." in source_section_key:
                parva_number, _chapter_number = source_section_key.split(".", 1)
                critical_text_url = f"https://indology.info/bombay/mahabharata/text/UD/MBh{int(parva_number):02d}.txt"
                content_html = (
                    '<div class="library-critical-edition-loader" '
                    f'data-source-url="{escape(critical_text_url, quote=True)}" '
                    f'data-chapter-key="{escape(source_section_key, quote=True)}">'
                    '<p lang="sa-Deva">आलोचनात्मकसंस्करणस्य पाठः लोड्यते…</p></div>'
                )
            elif critical_source and not wikisource_records:
                content_html = (
                    '<div class="library-critical-source"><p class="library-source-attribution" lang="sa">'
                    f'<a href="{escape(critical_source, quote=True)}" target="_blank" '
                    'rel="noopener noreferrer">आलोचनात्मकसंस्करणम्</a></p></div>'
                )
            elif source_content:
                source_url = _local_sanskrit_source(work, edition)
                source_link = (
                    f'<p class="library-source-attribution" lang="sa"><a href="{escape(source_url, quote=True)}" '
                    'target="_blank" rel="noopener noreferrer">स्रोतः</a></p>'
                    if source_url and work["id"] != "bhagavad-gita" else ""
                )
                content_html = f'<div class="library-sanskrit-content">{source_content}{source_link}</div>'
            elif wikisource_records:
                source_hosts = []
                root_source_attribute = (
                    f' data-brahma-sutra-root-source-file="{escape(brahma_sutra_root_source_file, quote=True)}"'
                    if brahma_sutra_root_source_file else ""
                )
                root_source_files_attribute = (
                    " data-brahma-sutra-root-source-files=\""
                    + escape(json.dumps(brahma_sutra_root_source_files, ensure_ascii=False, separators=(",", ":")), quote=True)
                    + "\""
                    if brahma_sutra_root_source_files else ""
                )
                for wikisource_record in wikisource_records:
                    source_url = str(wikisource_record.get("revisionUrl") or wikisource_record.get("url") or "")
                    record_section_key = str(wikisource_record.get("sourceSectionKey") or active_section_key)
                    verse_start = str(wikisource_record.get("sourceVerseStart", ""))
                    verse_end = str(wikisource_record.get("sourceVerseEnd", ""))
                    if wikisource_record.get("sourceLinkOnly") and source_url:
                        source_title = str(wikisource_record.get("sourceTitle", ""))
                        source_hosts.append(
                            '<div class="library-critical-source"><p class="library-source-attribution" lang="sa-Deva">'
                            f'<a href="{escape(source_url, quote=True)}" title="{escape(source_title, quote=True)}" '
                            'target="_blank" rel="noopener noreferrer">मुद्रितसंस्करणम्</a></p></div>'
                        )
                    elif wikisource_record.get("file"):
                        source_hosts.append(
                            '<div class="library-wikisource-local" '
                            f'data-source-file="{escape(wikisource_record["file"], quote=True)}" '
                            f'data-source-section-key="{escape(record_section_key, quote=True)}" '
                            f'data-source-verse-start="{escape(verse_start, quote=True)}" '
                            f'data-source-verse-end="{escape(verse_end, quote=True)}" '
                            f'data-source-title="{escape(str(wikisource_record.get("title", "")), quote=True)}" '
                            f'data-source-url="{escape(source_url, quote=True)}"{root_source_attribute}{root_source_files_attribute}>'
                            '<p lang="sa-Deva">संस्कृतपाठः लोड्यते…</p></div>'
                        )
                    else:
                        source_hosts.append(
                            '<div class="library-wikisource-api" '
                            f'data-source-section-key="{escape(record_section_key, quote=True)}" '
                            f'data-source-verse-start="{escape(verse_start, quote=True)}" '
                            f'data-source-verse-end="{escape(verse_end, quote=True)}" '
                            f'data-source-title="{escape(str(wikisource_record.get("title", "")), quote=True)}" '
                            f'data-source-url="{escape(source_url, quote=True)}">'
                            '<p lang="sa-Deva">संस्कृतपाठः लोड्यते…</p></div>'
                        )
                content_html = "".join(source_hosts)
            elif work["id"] == "brahma-sutras" and edition["kind"] == "sanskrit-bhashya":
                chapter_number = _first_outline_number(source_label or label)
                root_pairs = _brahma_sutra_root_pairs(chapter_number) if chapter_number is not None else ""
                content_html = f'<div class="library-sanskrit-content">{root_pairs}</div>'
            elif work["id"] == "garuda-purana" and source_route.get("sourceUrl"):
                # The English Dutt chapter numbering is not a continuous
                # crosswalk to the available Sanskrit witness. Keep the
                # contents page and expose its source index without silently
                # placing an unrelated chapter's verses here.
                content_html = (
                    '<div class="library-critical-source"><p class="library-source-attribution" lang="sa-Deva">'
                    f'<a href="{escape(str(source_route["sourceUrl"]), quote=True)}" target="_blank" '
                    'rel="noopener noreferrer">स्रोतः</a></p></div>'
                )
            else:
                commentary_title = str((edition.get("commentary") or {}).get("sanskritTitleDeva", ""))
                commentary_author = str((edition.get("commentary") or {}).get("author", ""))
                commentary_author_deva = _iast_to_devanagari(commentary_author) if commentary_author else ""
                edition_source = str((edition.get("commentary") or {}).get("source", ""))
                full_work_fallback = _sanskrit_content_key(work, edition, source_label or label, unit_id)[0] == "single-fallback"
                chapter_title = (
                    ""
                    if unit_id.endswith("complete-text") or full_work_fallback
                    else display_label(source_label or label, unit=True, unit_id=unit_id, fallback_label=label)
                )
                content_html = (
                    '<div class="library-wikisource-loader" '
                    f'data-source-section-key="{escape(source_section_key, quote=True)}" '
                    f'data-work-title="{escape(work["sanskritTitleDeva"], quote=True)}" '
                    f'data-commentary-title="{escape(commentary_title, quote=True)}" '
                    f'data-commentary-author="{escape(commentary_author_deva, quote=True)}" '
                    f'data-edition-source="{escape(edition_source, quote=True)}" '
                    f'data-chapter-title="{escape(chapter_title, quote=True)}">'
                    '<p lang="sa-Deva">संस्कृतपाठः अन्विष्यते…</p>'
                    '</div>'
                )
        else:
            content_html = fields()
        return_link = (
            "" if is_sanskrit else
            f'<p class="library-template-return"><a href="#contents">{return_label}</a></p>'
        )
        return (
            f'<section class="library-template-unit" id="{escape(unit_id, quote=True)}">'
            f'<h2 class="hp-section-title library-unit-title" lang="{page_language}">{escape(label)}</h2>{content_html}'
            f'{return_link}</section>'
        )

    def render_division(
        division: dict,
        parent_labels: tuple[str, ...] = (),
        parent_ids: tuple[str, ...] = (),
    ) -> str:
        source_label = str(division.get("label", "Contents"))
        label = display_label(source_label)
        division_key = str(division.get("id", source_label))
        path_ids = parent_ids + (division_key,)
        division_id = _slug(work["id"] + "-" + "-".join(path_ids))
        is_template_unit = _division_is_template_unit(division)
        if reader_division and (
            not parent_ids or division.get("children") or division.get("units") or "count" in division
        ):
            is_template_unit = False
        suppress_heading = not parent_labels and label == contents_label
        heading = "" if suppress_heading else escape(label)
        root_number = root_route_numbers.get(path_ids[0], 1)

        if reader_division and work["id"] == "brahma-sutras" and not parent_ids:
            chapter_label = display_label(source_label)
            if edition["kind"] == "sanskrit" or edition["id"] in {
                "sanskrit-with-vachaspati-misra-bhashya",
                "sanskrit-with-govindananda-bhashya",
                "sanskrit-with-nimbarka-bhashya",
            }:
                padas = division.get("children") or division.get("units") or []
                for pada_number, pada in enumerate(padas, 1):
                    unit_templates.append((
                        display_label(str(pada.get("label", f"Section {pada_number}"))),
                        f"pada-{pada_number}",
                        f"Chapter {reader_number} — Section {pada_number}",
                        f"{reader_number}.{pada_number}",
                    ))
            else:
                unit_templates.append((
                    chapter_label,
                    "chapter-text",
                    f"Chapter {reader_number}",
                    str(reader_number),
                ))
            return f'<section class="library-outline-group" id="{escape(division_id, quote=True)}"></section>'

        if is_template_unit:
            full_label = content_heading(parent_labels + (label,))
            proposed_target = _slug("-".join((work["id"], *path_ids, "chapter-text")))
            lookup_label = content_heading(parent_labels + (label,))
            target_id, should_render = template_target(lookup_label, proposed_target, proposed_target)
            if should_render and not separate_reader:
                unit_templates.append((full_label, target_id, lookup_label, _sanskrit_source_section_key(work, lookup_label)))
            target_href = chapter_route(root_number) if separate_reader else f"#{escape(target_id, quote=True)}"
            heading = (
                f'<a class="library-unit-link library-division-link" lang="{page_language}" href="{escape(target_href, quote=True)}">'
                f'{escape(label)}</a>'
            )
        heading_html = f'<h3 class="hp-subsection-title" lang="{page_language}">{heading}</h3>' if heading else ""
        if division.get("children"):
            content = "".join(
                render_division(child, parent_labels + (label,), path_ids)
                for child in division["children"]
            )
            return (
                f'<section class="library-outline-group" id="{escape(division_id, quote=True)}">'
                f'{heading_html}{content}</section>'
            )

        units = division_units(division)

        if not units:
            if is_template_unit:
                return (
                    f'<section class="library-outline-group" id="{escape(division_id, quote=True)}">'
                    f'{heading_html}</section>'
                )
            unit_id = _slug("-".join((work["id"], *path_ids, "entry")))
            unit_label = display_label(source_label, unit=True) if is_sanskrit else label
            lookup_label = content_heading(parent_labels + (label, unit_label))
            if is_sanskrit and (
                work["id"] not in _SANSKRIT_CONTENTS_READER_WORKS
                or not re.search(r"[\u0900-\u097f]", unit_label)
            ):
                unit_label = _sanskrit_wikisource_unit_label(work, edition, lookup_label, unit_id) or unit_label
            if not separate_reader or reader_division is not None:
                unit_templates.append((content_heading(parent_labels + (unit_label,)), unit_id, lookup_label, _sanskrit_source_section_key(work, lookup_label)))
            if separate_reader and work["id"] == "brahma-sutras":
                target_href = (
                    f"{chapter_route(root_number)}#pada-1"
                    if edition["kind"] == "sanskrit" else chapter_route(root_number)
                )
            else:
                target_href = f"{chapter_route(root_number)}#{unit_id}" if separate_reader else f"#{unit_id}"
            return (
                f'<section class="library-outline-group" id="{escape(division_id, quote=True)}">'
                f'{heading_html}'
                f'<ul class="hp-link-list catalog-grid-list library-unit-list">'
                f'<li><a class="library-unit-link" lang="{page_language}" href="{escape(target_href, quote=True)}">{escape(unit_label)}</a></li></ul>'
                '</section>'
            )

        items = []
        for number, unit in enumerate(units, 1):
            source_unit_label = str(unit.get("label") or f'{division.get("unitLabel", "Unit")} {number}')
            unit_id = str(unit.get("id") or f"unit-{number}")
            if unit.get("children") or unit.get("units") or "count" in unit:
                unit_label = display_label(source_unit_label, unit=True)
                items.append(
                    '<li class="library-unit-group">'
                    + render_division(unit, parent_labels + (label,), path_ids)
                    + '</li>'
                )
            else:
                proposed_target = _slug("-".join((work["id"], *path_ids, unit_id)))
                unit_label = display_label(source_unit_label, unit=True)
                lookup_label = content_heading(parent_labels + (label, unit_label))
                source_section_key = _sanskrit_source_section_key(work, lookup_label, number)
                if is_sanskrit and work["id"] == "markandeya-purana":
                    unit_label = f"अध्यायः {_deva_number(number)}"
                    lookup_label = unit_label
                if is_sanskrit and work["id"] == "mahabharata":
                    parva_number = next((
                        parva for path_id, parva in _MAHABHARATA_PARVA_NUMBERS.items()
                        if path_id in path_ids
                    ), None)
                    chapter_number = _first_outline_number(source_unit_label)
                    if parva_number is not None and chapter_number is not None:
                        source_section_key = f"{parva_number}.{chapter_number}"
                if is_sanskrit and work["id"] == "bhagavad-gita":
                    unit_label = display_label(source_unit_label, unit=True, unit_id=proposed_target)
                elif is_sanskrit and (
                    work["id"] not in _SANSKRIT_CONTENTS_READER_WORKS
                    or not re.search(r"[\u0900-\u097f]", unit_label)
                ):
                    unit_label = _sanskrit_wikisource_unit_label(work, edition, lookup_label, proposed_target) or unit_label
                full_label = unit_label if is_sanskrit and work["id"] == "markandeya-purana" else content_heading(parent_labels + (label, unit_label))
                target_id, should_render = template_target(lookup_label, proposed_target, proposed_target)
                if separate_reader:
                    destination_query = ""
                    if work["id"] == "brahma-sutras":
                        range_record = _brahma_sutra_adhikarana_ranges().get(unit_id)
                        if range_record:
                            start = str(range_record.get("start", ""))
                            end = str(range_record.get("end", ""))
                            locator_match = re.fullmatch(r"([1-4])\.([1-4])\.(\d+)", start)
                            adhikarana_match = re.fullmatch(r"Adhikaraṇa\s+([IVXLCDM]+)", source_unit_label, re.IGNORECASE)
                            adhikarana_number = _roman_number(adhikarana_match.group(1)) if adhikarana_match else None
                            if locator_match and re.fullmatch(r"[1-4]\.[1-4]\.\d+", end) and adhikarana_number:
                                pada_number = int(locator_match.group(2))
                                destination_query = f"?sutra-range={start}-{end}&adhikarana={adhikarana_number}"
                                pada_reader_editions = {
                                    "sanskrit-text",
                                    "sanskrit-with-vachaspati-misra-bhashya",
                                    "sanskrit-with-govindananda-bhashya",
                                    "sanskrit-with-nimbarka-bhashya",
                                }
                                destination_fragment = (
                                    f"pada-{pada_number}"
                                    if edition["id"] in pada_reader_editions
                                    else "chapter-text"
                                )
                            else:
                                destination_fragment = ""
                        else:
                            destination_fragment = ""
                    else:
                        destination_fragment = target_id
                    target_href = (
                        f"{chapter_route(root_number)}{destination_query}#{destination_fragment}"
                        if destination_fragment
                        else chapter_route(root_number)
                    )
                elif work["id"] == "brahma-purana" and unit_id == "doc216071":
                    target_href = _url("brahma-purana", "chapter-1")
                else:
                    target_href = f"#{escape(target_id, quote=True)}"
                items.append(
                    f'<li><a class="library-unit-link" lang="{page_language}" href="{escape(target_href, quote=True)}">'
                    f'{escape(unit_label)}</a></li>'
                )
                if should_render and not (work["id"] == "brahma-purana" and unit_id == "doc216071") and (not separate_reader or reader_division is not None):
                    unit_templates.append((full_label, target_id, lookup_label, source_section_key))
        list_class = "hp-link-list catalog-grid-list library-unit-list"
        return (
            f'<section class="library-outline-group" id="{escape(division_id, quote=True)}">'
            f'{heading_html}'
            f'<ul class="{list_class}">{"".join(items)}</ul></section>'
        )

    outline_html = "".join(render_division(division) for division in divisions)
    if not outline_html:
        unit_id = _slug(work["id"] + "-complete-text")
        outline_html = (
            '<section class="library-outline-group">'
            '<ul class="hp-link-list catalog-grid-list library-unit-list">'
            f'<li><a class="library-unit-link" href="#{unit_id}">{complete_label}</a></li></ul></section>'
        )
        if not separate_reader:
            unit_templates.append((complete_label, unit_id, complete_label, ""))

    if separate_reader and reader_division is None:
        contents_heading = escape(page_title)
        nimbarka_source_credit_html = ""
        if work["id"] == "brahma-sutras" and edition["id"] == "sanskrit-with-nimbarka-bhashya":
            source_route = _wikisource_manifest().get("routes", {}).get(
                "brahma-sutras/sanskrit-with-nimbarka-bhashya", {}
            )
            source_url = str(source_route.get("sourceUrl") or "https://grantha.jiva.org/index.php?e_no=837&show=entry")
            nimbarka_source_credit_html = (
                '<details class="library-source-credit-details"><summary>स्रोतः</summary>'
                '<p class="library-source-attribution library-source-license" lang="en">'
                'Typed Sanskrit e-text from <a href="' + escape(source_url, quote=True) + '" '
                'target="_blank" rel="noopener noreferrer">Gaudiya Grantha Mandira</a>, represented in Pramāṇa. '
                'Non-commercial reuse with credit and a source link; the underlying works are public domain.'
                '</p></details>'
            )
        return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(browser_title)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="{body_classes}" data-chapter-count="{chapter_count}" data-work-id="{escape(work['id'], quote=True)}" data-edition="{escape(edition['id'], quote=True)}" data-hide-source-credit="true">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header"><h1 class="hp-home-title" lang="sa-Deva">{contents_heading}</h1></header>
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      <section class="hp-panel library-edition-contents" id="contents"><h2 class="hp-section-title" lang="{page_language}">{contents_label}</h2>{outline_html}</section>
      {nimbarka_source_credit_html}
    </div></div>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''

    if separate_reader and reader_division is not None:
        reader_label = display_label(str(reader_division[1].get("label", "")))
        reader_label_heading = (
            "" if reader_label in {contents_label, "विषयसूची"}
            else f'<h2 class="library-gita-chapter-title" lang="sa-Deva">{escape(reader_label)}</h2>'
        )
        template_html = "".join(
            unit_template(label, unit_id, source_label, section_key)
            for label, unit_id, source_label, section_key in unit_templates
        )
        root_only_attr = ' data-root-only-text="true"' if work["id"] == "brahma-sutras" and edition["kind"] == "sanskrit" else ""
        brahma_sutra_reader_attr = ""
        if work["id"] == "brahma-sutras":
            root_counts = ",".join(str(count) for count in _brahma_sutra_pada_root_counts(reader_number or 1))
            brahma_sutra_reader_attr = f' data-brahma-sutra-pada-counts="{root_counts}"'
        return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(reader_label)} — {escape(browser_title)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="{body_classes} library-sanskrit-reader-full" data-chapter-count="{chapter_count}" data-work-id="{escape(work['id'], quote=True)}" data-edition="{escape(edition['id'], quote=True)}" data-hide-source-credit="true"{root_only_attr}{brahma_sutra_reader_attr}>
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(_url(work['id'], edition['id']), quote=True)}" lang="sa-Deva">विषयसूची</a></p>
      <h1 class="hp-home-title" lang="sa-Deva">{page_heading}</h1>
      {reader_label_heading}
    </header>
    <section class="library-sanskrit-content" lang="sa-Deva">{template_html}</section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
  <script src="/advaita/assets/js/library-sanskrit-source.js?v=20261231-nimbarka-layers-10"></script>
</body>
</html>
'''

    template_html = "".join(unit_template(label, unit_id, source_label, section_key) for label, unit_id, source_label, section_key in unit_templates)

    return f'''<!doctype html>
<html lang="{page_language}" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(browser_title)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="{body_classes}" data-chapter-count="{chapter_count}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <h1 class="hp-home-title" lang="{'sa-Deva' if is_sanskrit else page_language}">{page_heading}</h1>
    </header>
    {source_credit_html}
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      <section class="hp-panel library-edition-contents" id="contents"><h2 class="hp-section-title" lang="{page_language}">{contents_label}</h2>{outline_html}</section>
    </div></div>
    <section class="library-template-targets" aria-label="{'पाठरूपम्' if is_sanskrit else 'Text template'}">{template_html}</section>
    {source_credit_after_html}
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
  <script src="/advaita/assets/js/library-sanskrit-source.js?v=20261231-nimbarka-layers-10"></script>
</body>
</html>
'''


def _work_page(site: Path, work: dict) -> str:
    title = escape(work["title"])
    canonical = "https://hinduismlibrary.github.io" + _url(work["id"])
    deva = escape(work["sanskritTitleDeva"])
    iast = escape(work["sanskritTitleIast"])
    work_id = work["id"]
    english_id = "english-translation"
    sanskrit_id = "sanskrit-text"

    def link(label: str, href: str) -> str:
        return f'<li><a href="{escape(href, quote=True)}">{label}</a></li>'

    options = [
        {
            "id": english_id,
            "kind": "english",
            "label": "English translation",
        }
    ]
    for commentary in work.get("commentaries", []):
        options.append(
            {
                "id": "with-" + _slug(commentary["id"]) + "-bhashya",
                "kind": "bhashya",
                "label": f'with {commentary["author"]}’s {commentary.get("work", "Bhāṣya")}',
                "commentary": commentary,
            }
        )
    options.append({"id": sanskrit_id, "kind": "sanskrit", "label": "संस्कृतपाठः"})
    for commentary in work.get("commentaries", []):
        options.append(
            {
                "id": "sanskrit-with-" + _slug(commentary["id"]) + "-bhashya",
                "kind": "sanskrit-bhashya",
                "label": commentary["sanskritTitleDeva"],
                "commentary": commentary,
            }
        )

    for option in options:
        output = site / "pages" / "library-work" / work_id / option["id"] / "index.html"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(_text_page(work, option), encoding="utf-8")

    contents = [link(escape(title + " — " + options[0]["label"]), _url(work_id, english_id))]
    commentary_links = [
        link(escape(title + " " + option["label"]), _url(work_id, option["id"]))
        for option in options
        if option["kind"] == "bhashya"
    ]
    sanskrit_options = [option for option in options if option["kind"] in {"sanskrit", "sanskrit-bhashya"}]
    sanskrit_links = [
        link(escape(_sanskrit_edition_title(work, option)), _url(work_id, option["id"]))
        for option in sanskrit_options
    ]
    commentary_section = (
        '<section class="hp-panel"><h2 class="hp-section-title">Bhāṣyas</h2>'
        '<ul class="hp-link-list">' + "".join(commentary_links) + "</ul></section>"
        if commentary_links
        else ""
    )
    existing = work.get("existingEditions", [])
    existing_section = (
        '<section class="hp-panel"><h2 class="hp-section-title">Existing editions</h2><ul class="hp-link-list">'
        + "".join(link(escape(item["label"]), item["href"]) for item in existing)
        + "</ul></section>"
        if existing
        else ""
    )
    return f'''<!doctype html>
<html lang="en" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{title} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261231-brahma-parity-6">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-work-page">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="/advaita/">Library</a></p>
      <h1 class="hp-home-title">{title}</h1>
      <p class="library-script-name"><span lang="sa-Deva">{deva}</span><span lang="sa-Latn">{iast}</span></p>
    </header>
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      <section class="hp-panel"><h2 class="hp-section-title">English editions</h2><ul class="hp-link-list">{''.join(contents)}</ul></section>
      {commentary_section}
      <section class="hp-panel"><h2 class="hp-section-title" lang="sa-Deva">संस्कृतपाठाः</h2><ul class="hp-link-list">{''.join(sanskrit_links)}</ul></section>
      {existing_section}
    </div></div>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _replace_home_links(site: Path, works: list[dict]) -> tuple[int, int]:
    by_label = {work.get("homeLabel", work["title"]): work["id"] for work in works}
    by_label.update(HOME_LABEL_OVERRIDES)

    home_path = site / "index.html"
    home = home_path.read_text(encoding="utf-8")
    found_home: set[str] = set()

    anchor_pattern = re.compile(r'<a\b([^>]*\bhref="[^"]*"[^>]*)>(.*?)</a>', re.DOTALL)

    def rewrite_anchor(match: re.Match) -> str:
        attributes, body = match.groups()
        label = unescape(re.sub(r"<[^>]+>", "", body)).strip()
        work_id = by_label.get(label)
        if not work_id:
            return match.group(0)
        found_home.add(work_id)
        href = _url(work_id)
        attributes = re.sub(r'\bhref="[^"]*"', f'href="{href}"', attributes, count=1)
        return f"<a{attributes}>{body}</a>"

    home = anchor_pattern.sub(rewrite_anchor, home)
    home_path.write_text(home, encoding="utf-8")

    advaita_paths = [
        site / "pages" / "advaita-treatises-and-stotrams" / "index.html",
        site / "books" / "adi-shankaracharya" / "index.html",
    ]
    advaita_ids = {work["id"] for work in works if work["group"] == "advaita"}
    found_advaita: set[str] = set()

    def rewrite_advaita(match: re.Match) -> str:
        attributes, body = match.groups()
        href_match = re.search(r'\bhref="([^"]*)"', attributes)
        if not href_match:
            return match.group(0)
        parsed_href = urlparse(href_match.group(1))
        template_match = re.fullmatch(r"/(?:advaita|HinduismLibrary)/pages/library-work/([^/]+)/?", parsed_href.path)
        if template_match:
            work_id = template_match.group(1)
        else:
            query = parse_qs(parsed_href.query)
            ids = query.get("work", [])
            work_id = ids[0] if ids else ""
        if work_id not in advaita_ids:
            return match.group(0)
        found_advaita.add(work_id)
        attributes = re.sub(r'\bhref="[^"]*"', f'href="{_url(work_id)}"', attributes, count=1)
        return f"<a{attributes}>{body}</a>"

    for advaita_path in advaita_paths:
        advaita = advaita_path.read_text(encoding="utf-8")
        advaita = anchor_pattern.sub(rewrite_advaita, advaita)
        advaita_path.write_text(advaita, encoding="utf-8")

    required_home = {work["id"] for work in works if work["group"] not in {"advaita"}}
    missing_home = sorted(required_home - found_home)
    missing_advaita = sorted(advaita_ids - found_advaita)
    if missing_home or missing_advaita:
        raise RuntimeError(
            f"Library links not found: homepage={missing_home}; Advaita index={missing_advaita}"
        )
    return len(found_home), len(found_advaita)


def generate_library_work_template_pages(site: Path) -> tuple[int, int, int]:
    """Create work pages and linked blank edition/content templates for all catalog texts."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    combined_manifest = _wikisource_manifest()
    manifest_output = site / "assets/data/wikisource-sanskrit-sources.json"
    manifest_output.parent.mkdir(parents=True, exist_ok=True)
    manifest_output.write_text(
        json.dumps(combined_manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    works = catalog.get("works", [])
    if not works or len({work.get("id") for work in works}) != len(works):
        raise RuntimeError("Library work catalog is empty or contains duplicate work IDs.")
    gita_verse_groups = sum(len(_gita_chapter_verses(chapter)) for chapter in range(1, 19))
    if gita_verse_groups != 701:
        raise RuntimeError(f"Sanskrit Gītā source and chapter-13 opening contain {gita_verse_groups} ślokas; expected 701 source-counted units.")
    work_count = 0
    edition_count = 0
    unit_count = 0
    def division_units(division: dict) -> int:
        own = 1 if _division_is_template_unit(division) else 0
        if "count" in division:
            return own + int(division["count"])
        if division.get("children"):
            return own + sum(division_units(child) for child in division["children"])
        if "units" in division:
            units = division.get("units", [])
            if not units:
                return own + (0 if own else 1)
            return own + sum(
                division_units(unit)
                if unit.get("children") or unit.get("units") or "count" in unit
                else 1
                for unit in units
            )
        return own or 1

    def outline_units(outline: dict) -> int:
        return sum(division_units(division) for division in outline.get("divisions", [])) or 1

    for work in works:
        for required in ("id", "group", "title", "sanskritTitleIast", "sanskritTitleDeva", "outline"):
            if not work.get(required):
                raise RuntimeError(f"Catalog work {work.get('id')} is missing {required}.")
        english_outline = _outline_for_edition(work, {"id": "english-translation", "kind": "english"})
        sanskrit_outline = _outline_for_edition(work, {"id": "sanskrit-text", "kind": "sanskrit"})
        if work["id"] == "brahma-sutras" and (
            english_outline != work["outline"] or sanskrit_outline != work["outline"]
        ):
            raise RuntimeError("Brahma Sūtra editions must share the full source-backed contents outline.")
        if work["id"] not in _SANSKRIT_CONTENTS_READER_WORKS and english_outline != sanskrit_outline:
            raise RuntimeError(f"{work['id']} Sanskrit contents do not match the English translation contents.")
        for commentary in work.get("commentaries", []):
            english_id = "with-" + _slug(commentary["id"]) + "-bhashya"
            sanskrit_id = "sanskrit-" + english_id
            english_commentary_outline = _outline_for_edition(work, {"id": english_id, "kind": "bhashya"})
            sanskrit_commentary_outline = _outline_for_edition(
                work,
                {"id": sanskrit_id, "kind": "sanskrit-bhashya", "commentary": commentary},
            )
            if work["id"] == "brahma-sutras":
                if (
                    english_commentary_outline != work["outline"]
                    or sanskrit_commentary_outline != work["outline"]
                ):
                    raise RuntimeError(
                        f"{work['id']}/{commentary['id']} does not use the shared full Brahma Sūtra contents outline."
                    )
            elif work["id"] in _SANSKRIT_CONTENTS_READER_WORKS:
                if sanskrit_outline != sanskrit_commentary_outline:
                    raise RuntimeError(
                        f"{work['id']}/{commentary['id']} Sanskrit contents differ from the shared root-text contents."
                    )
            elif english_commentary_outline != sanskrit_commentary_outline:
                raise RuntimeError(f"{work['id']}/{commentary['id']} Sanskrit contents do not match the English commentary contents.")
        work_path = site / "pages" / "library-work" / work["id"] / "index.html"
        work_path.parent.mkdir(parents=True, exist_ok=True)
        work_path.write_text(_work_page(site, work), encoding="utf-8")
        work_count += 1
        english_commentary_ids = [
            "with-" + _slug(commentary["id"]) + "-bhashya"
            for commentary in work.get("commentaries", [])
        ]
        sanskrit_commentary_ids = [
            "sanskrit-with-" + _slug(commentary["id"]) + "-bhashya"
            for commentary in work.get("commentaries", [])
        ]
        edition_definitions = [
            {"id": "english-translation", "kind": "english"},
            {"id": "sanskrit-text", "kind": "sanskrit"},
        ]
        edition_definitions.extend(
            {"id": edition_id, "kind": "bhashya"} for edition_id in english_commentary_ids
        )
        edition_definitions.extend(
            {
                "id": edition_id,
                "kind": "sanskrit-bhashya",
                "commentary": commentary,
            }
            for edition_id, commentary in zip(sanskrit_commentary_ids, work.get("commentaries", []))
        )
        edition_count += len(edition_definitions)
        for edition in edition_definitions:
            unit_count += outline_units(_outline_for_edition(work, edition))
            if work["id"] in _SANSKRIT_CONTENTS_READER_WORKS and edition["kind"] in {"sanskrit", "sanskrit-bhashya"}:
                edition_outline = _outline_for_edition(work, edition)
                for chapter_number, division in enumerate(edition_outline.get("divisions", []), 1):
                    chapter_route = (
                        site / "pages" / "library-work" / work["id"] / edition["id"]
                        / "chapters" / f"chapter-{chapter_number}"
                    )
                    chapter_route.mkdir(parents=True, exist_ok=True)
                    chapter_url = (
                        f"https://hinduismlibrary.github.io{BASE}/{work['id']}/"
                        f"{edition['id']}/chapters/chapter-{chapter_number}/"
                    )
                    (chapter_route / "index.html").write_text(
                        _text_page(work, edition, (chapter_number, division)),
                        encoding="utf-8",
                    )
        if work["id"] == "brahma-purana":
            chapter_route = site / "pages" / "library-work" / "brahma-purana" / "chapter-1"
            chapter_route.mkdir(parents=True, exist_ok=True)
            (chapter_route / "index.html").write_text(
                _brahma_purana_chapter_one_page(work),
                encoding="utf-8",
            )
        if work["id"] == "bhagavad-gita":
            for chapter in range(1, 19):
                chapter_route = site / "pages" / "library-work" / "bhagavad-gita" / "chapters" / f"chapter-{chapter}"
                chapter_route.mkdir(parents=True, exist_ok=True)
                chapter_url = f"https://hinduismlibrary.github.io{BASE}/bhagavad-gita/chapters/chapter-{chapter}/"
                (chapter_route / "index.html").write_text(
                    _gita_sanskrit_chapter_page(chapter, chapter_url, work=work),
                    encoding="utf-8",
                )
            for edition in edition_definitions:
                commentary_id = (edition.get("commentary") or {}).get("id", "")
                if edition.get("kind") == "sanskrit-bhashya" and commentary_id == "yamuna":
                    reader_route = (
                        site / "pages" / "library-work" / "bhagavad-gita"
                        / edition["id"] / "chapters" / "chapter-1"
                    )
                    reader_route.mkdir(parents=True, exist_ok=True)
                    reader_url = (
                        f"https://hinduismlibrary.github.io{BASE}/bhagavad-gita/"
                        f"{edition['id']}/chapters/chapter-1/"
                    )
                    (reader_route / "index.html").write_text(
                        _gita_yamuna_reader_page(reader_url, edition),
                        encoding="utf-8",
                    )
                    continue
                if edition.get("kind") != "sanskrit-bhashya" or not _gita_commentary_has_local_chapters(commentary_id):
                    continue
                for chapter in range(1, 19):
                    chapter_route = (
                        site / "pages" / "library-work" / "bhagavad-gita"
                        / edition["id"] / "chapters" / f"chapter-{chapter}"
                    )
                    chapter_route.mkdir(parents=True, exist_ok=True)
                    chapter_url = (
                        f"https://hinduismlibrary.github.io{BASE}/bhagavad-gita/"
                        f"{edition['id']}/chapters/chapter-{chapter}/"
                    )
                    (chapter_route / "index.html").write_text(
                        _gita_sanskrit_chapter_page(chapter, chapter_url, edition, work),
                        encoding="utf-8",
                    )
    linked_home, linked_advaita = _replace_home_links(site, works)
    if linked_home + linked_advaita != len(works):
        raise RuntimeError("Not all catalog works received a homepage or Advaita index link.")
    return work_count, edition_count, unit_count
