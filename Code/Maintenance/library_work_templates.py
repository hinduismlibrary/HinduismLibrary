"""Generate consistent work and edition navigation templates for the library."""

from html import escape, unescape
from functools import lru_cache
import gzip
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse

from purana_chapter_sources import chapter_index as _purana_chapter_index_data
from purana_chapter_sources import chapter_source_text as _purana_chapter_source_text


ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "Scriptures/Data/library-work-template-catalog.json"
BRAHMA_SUTRA_ADHIKARANA_RANGES = ROOT / "Scriptures/Data/brahma-sutra-adhikarana-ranges.json"
BASE = "/advaita/pages/library-work"
_BRAHMA_SUTRA_PADA_EDITIONS = {
    "sanskrit-with-vachaspati-misra-bhashya",
    "sanskrit-with-govindananda-bhashya",
    "sanskrit-with-nimbarka-bhashya",
    "sanskrit-with-bhaskara-bhashya",
    "sanskrit-with-madhva-bhashya",
    "sanskrit-with-srikantha-bhashya",
    "sanskrit-with-sripati-bhashya",
    "sanskrit-with-anandagiri-tika-bhashya",
    "sanskrit-with-amalananda-bhashya",
    "sanskrit-with-appayya-diksita-bhashya",
    "sanskrit-with-baladeva-bhashya",
    "sanskrit-with-vallabha-bhashya",
    "sanskrit-with-vijnanabhikshu-bhashya",
}
_BRAHMA_SUTRA_PADA_READER_EDITIONS = _BRAHMA_SUTRA_PADA_EDITIONS | {"sanskrit-text"}
_BRAHMA_SUTRA_PADA_ROOT_EDITIONS = _BRAHMA_SUTRA_PADA_EDITIONS | {"sanskrit-with-ramanuja-bhashya"}
HOME_LABEL_OVERRIDES = {
    "Mūlamadhyamakakārikā with Candrakīrti’s Commentary": "mulamadhyamakakarika",
}
_PURANA_WORK_IDS = {
    "brahma-purana",
    "padma-purana",
    "visnu-purana",
    "vayu-purana",
    "bhagavata-purana",
    "naradiya-purana",
    "markandeya-purana",
    "agni-purana",
    "bhavisya-purana",
    "brahmavaivarta-purana",
    "linga-purana",
    "varaha-purana",
    "skanda-purana",
    "vamana-purana",
    "kurma-purana",
    "matsya-purana",
    "garuda-purana",
    "brahmanda-purana",
    "siva-purana",
    "devibhagavata-purana",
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


@lru_cache(maxsize=1)
def _brahma_purana_outline() -> dict:
    labels = json.loads(
        (ROOT / "Scriptures/Data/brahma-purana-contents-en.json").read_text(encoding="utf-8")
    )
    units = [
        {"id": f"brahma-chapter-{number}", "label": str(labels[str(number)])}
        for number in range(1, 247)
    ]
    return {
        "status": "source-indexed",
        "chapterCount": len(units),
        "divisions": [{"id": "chapters", "label": "Chapters", "units": units}],
    }


def _outline_for_edition(work: dict, edition: dict) -> dict:
    if work["id"] == "brahma-purana":
        return _brahma_purana_outline()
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


_BRAHMA_PURANA_CHAPTER_VERSE_COUNTS = {1: 56, 2: 57, 3: 126, 4: 122, 5: 64, 6: 54, 7: 109, 8: 95, 9: 36, 10: 68, 11: 61, 12: 51, 13: 213, 14: 57, 15: 62, 16: 59, 17: 40, 18: 62, 19: 29, 20: 99, 21: 27, 22: 50, 23: 44, 24: 26, 25: 86, 26: 37, 27: 80, 28: 64, 29: 61, 30: 92, 31: 39, 32: 109, 33: 49, 35: 64, 36: 135, 37: 30, 38: 40, 40: 137, 41: 93, 42: 49, 43: 89, 44: 79, 45: 89, 46: 30, 47: 98, 48: 12, 49: 71, 50: 59, 51: 68, 52: 19, 53: 43, 54: 25, 55: 35, 56: 74, 57: 61, 58: 77, 59: 91, 60: 65, 61: 57, 62: 23, 63: 22, 64: 20, 65: 99, 66: 23, 67: 81, 68: 77, 69: 43, 70: 41, 71: 42, 72: 36, 73: 69, 74: 88, 75: 50, 76: 22, 77: 15, 78: 77, 79: 22, 80: 93, 81: 22, 82: 16, 83: 29, 84: 20, 85: 24, 86: 50, 87: 70, 88: 26, 89: 47, 90: 36, 91: 12, 92: 49, 93: 27, 94: 50, 95: 32, 96: 27, 97: 33, 98: 22, 99: 12, 100: 31, 101: 20, 102: 11, 103: 12, 104: 90, 105: 30, 106: 57, 107: 69, 108: 123, 109: 57, 111: 86, 112: 28, 113: 23, 114: 25, 115: 20, 116: 25, 117: 20, 119: 20, 120: 18, 121: 26, 122: 105, 124: 140, 125: 56, 126: 40, 127: 64, 128: 84, 129: 127, 130: 34, 131: 57, 132: 9, 133: 26, 134: 16, 135: 27, 136: 43, 137: 41, 138: 41, 139: 20, 140: 40, 141: 30, 142: 14, 143: 17, 144: 27, 145: 14, 146: 45, 147: 23, 148: 27, 149: 19, 150: 23, 151: 29, 152: 42}
_BRAHMA_EXTRA_READER_DATA_PATH = ROOT / "Scriptures/Data/brahma-purana-extra-reader-data.json"
_brahma_extra_reader_data = {}
if _BRAHMA_EXTRA_READER_DATA_PATH.is_file():
    _brahma_extra_reader_data = json.loads(_BRAHMA_EXTRA_READER_DATA_PATH.read_text(encoding="utf-8"))
    for _chapter_text, _entry in _brahma_extra_reader_data.items():
        _chapter_number = int(_chapter_text)
        _BRAHMA_PURANA_CHAPTER_VERSE_COUNTS[_chapter_number] = _entry["verse_count"]
_BRAHMA_PURANA_CHAPTER_SOURCES = {chapter: chapter for chapter in _BRAHMA_PURANA_CHAPTER_VERSE_COUNTS}
_BRAHMA_PURANA_TRANSLATED_CHAPTERS = frozenset(
    chapter
    for chapter in _BRAHMA_PURANA_CHAPTER_VERSE_COUNTS
    if (ROOT / f"Scriptures/Data/brahma-purana-chapter-{chapter}-reading.json").is_file()
)


@lru_cache(maxsize=4)
def _brahma_purana_chapter_source(chapter: int) -> dict:
    """Read the exact locally pinned Wikisource chapter and retain its boundaries."""
    expected_count = _BRAHMA_PURANA_CHAPTER_VERSE_COUNTS.get(chapter)
    if expected_count is None:
        raise RuntimeError(f"Brahma Purāṇa chapter {chapter} has no configured verse count.")
    source_chapter = _BRAHMA_PURANA_CHAPTER_SOURCES.get(chapter, chapter)
    route = _wikisource_manifest().get("routes", {}).get("brahma-purana/sanskrit-text", {})
    record = (route.get("pages") or {}).get(str(source_chapter)) or {}
    source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
    if not source_path.is_file():
        raise RuntimeError(f"Brahma Purāṇa chapter {chapter} has no local pinned Sanskrit source.")
    source_bytes = source_path.read_bytes()
    expected_sha256 = str(record.get("sha256", ""))
    if expected_sha256 and hashlib.sha256(source_bytes).hexdigest() != expected_sha256:
        raise RuntimeError(
            f"Brahma Purāṇa chapter {chapter} pinned Sanskrit source does not match its manifest sha256."
        )
    source = source_bytes.decode("utf-8")
    poem_matches = re.findall(r"<poem\b[^>]*>([\s\S]*?)</poem>", source, flags=re.IGNORECASE)
    if not poem_matches:
        raise RuntimeError(f"Brahma Purāṇa chapter {chapter} source has no poem block.")
    if source_chapter in {118, 237}:
        poem_text = "\n".join(poem_matches)
    elif source_chapter in {10, 110}:
        colophon_poems = [p for p in poem_matches if "इति श्री" in p]
        poem_text = max(colophon_poems, key=len) if colophon_poems else max(poem_matches, key=len)
    else:
        poem_text = max(poem_matches, key=len)
    if source_chapter == 133:
        poem_text = re.sub(
            r"सर्वसिद्धिप्रदायिनाम्।।\s*१३३\.२६\s*।।\s*(?:<br\s*/?>)?\s*\n\s*उभयोस्तीरयोः सप्त सहस्राण्यपराणि च।",
            "सर्वसिद्धिप्रदायिनाम्।।\nउभयोस्तीरयोः सप्त सहस्राण्यपराणि च।। १३३.२६ ।।",
            poem_text,
        )

    if source_chapter in {2, 179}:
        marker = re.compile(r"[ \t]*(?P<verse>[०-९0-9]+)\s*(?P<close>(?:॥|।)+)\s*$")
    elif source_chapter in {7, 25}:
        marker = re.compile(r"[ \t]*(?P<verse>[०-९0-9]+)\s*$")
    elif source_chapter in {121, 132, 198}:
        marker = re.compile(r"[ \t]+(?P<verse>[०-९0-9]+)\s*$")
    elif source_chapter == 123:
        marker = re.compile(r"॥\s*(?P<verse>[०-९0-9]+)\s*॥")
    else:
        marker = re.compile(
            r"(?<![०-९0-9])(?:(?P<open>(?:॥|।)+)\s*)?(?P<chapter>[०-९0-9]+)\s*\.\s*"
            r"(?P<verse>[०-९0-9]+)\s*(?P<close>(?:॥|।)*)"
        )
    opening: list[str] = []
    pending: list[str] = []
    verses: list[dict] = []
    seen_first = False
    next_verse = 1
    to_ascii = str.maketrans("०१२३४५६७८९", "0123456789")

    for raw_line in poem_text.splitlines():
        line = re.sub(r"<[^>]*>", "", raw_line)
        line = re.sub(r"\[\[([^]|]+)\|([^]]+)\]\]", r"\2", line)
        line = re.sub(r"\[\[([^]]+)\]\]", r"\1", line)
        is_bold = "'''" in line
        line = re.sub(r"'{2,5}", "", line)
        line = unescape(line).strip()
        if not line or not line.strip(" ।॥"):
            continue
        if source_chapter == 103:
            line = line.replace("१०.३.४", "१०३.४")
        if source_chapter == 96 and "९३.३ ।।" in line:
            line = line.replace("९३.३ ।।", "९६.३ ।।")
        if source_chapter == 108:
            line = line.replace("अधायायः।। १०८.१२४ ।।", "अधायायः।।")
        if source_chapter == 122:
            line = line.replace("१२०.९ ।।", "१२२.९ ।।")
        if source_chapter == 139 and line.startswith("तुलनीय ["):
            line = "कवष ऐलूषकवष उवाच"
        if source_chapter == 149 and "सर्वरक्षाविधायकम्" in line:
            line = line.replace("।। १४९ ।।", "।। १४९.१ ।।")
        if source_chapter == 171 and line.endswith("सर्वदुर्गतिनाशनम्।"):
            line += "।। १७१.४८ ।।"
        if source_chapter == 179 and re.search(r"[०-९]\s*$", line):
            line += " ।।"
        if source_chapter == 229 and line.endswith("मृतं च कं शोचसि नष्टबुद्धिः।"):
            line += "।। २२९.५४ ।।"
        if source_chapter == 34 and line == "कन्यायां शाखिनाञ्चैव प्राप्ते वै चाक्षुषान्तरे।":
            line += "॥ ३४.३२ ॥"
        if source_chapter == 214:
            line = line.replace("।।१२१।।", "।। २१४.१२१ ।।")
            if line.endswith("स्त्रियं मित्रं निरायुधम्।। २१४.१२२ ।।"):
                line = line.replace("२१४.१२२", "२१४.१२३")
            elif line.endswith("विषवहिनप्रदाश्च ये।। २१४.१२३ ।।"):
                line = line.replace("२१४.१२३", "२१४.१२४")
            elif line.endswith("ये सदाऽनृतवादिनः।। २१४.१२४ ।।"):
                line = line.replace("२१४.१२४", "२१४.१२५")
        if source_chapter == 123:
            line = re.sub(r"॥\s*\*\s*([०-९]+)\s*॥", r"॥ \1 ॥", line)
            line = re.sub(r"([०-९]+)\s*$", r" ॥ \1 ॥", line)
        if source_chapter == 209:
            if "जगन्निराकृतं" in line:
                line = line.replace("२०९.१२", "२०९.२१")
            elif "कर्माण्यपरिमेयानि" in line:
                line = line.replace("२०९.१३", "२०९.२२")
            else:
                def _remap_209(match):
                    value = int(match.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789")))
                    if 10 <= value <= 21:
                        value -= 1
                    return "२०९." + str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))
                line = re.sub(r"२०९\.([०-९]+)", _remap_209, line)
        # Drop external-link note artifacts embedded in the source markup;
        # only the source text itself belongs in the reading edition.
        line = re.sub(r"\[https?://[^\]]*\]", "", line)
        line = re.sub(r"[ \t]+", " ", line)
        match = marker.search(line)
        matches_expected = False
        if match and source_chapter == 123:
            marker_verse_123 = int(match.group("verse").translate(to_ascii))
            if marker_verse_123 == next_verse - 1 and verses:
                body_part = line[:match.start()].strip()
                verses[-1]["deva"] = verses[-1]["deva"] + ("\n" + body_part if body_part else "")
                pending = []
                continue
        if match and source_chapter == 219:
            marker_verse_219 = int(match.group("verse").translate(to_ascii))
            if marker_verse_219 == 116 and next_verse == 117 and verses:
                body_part = line[:match.start()].strip()
                verses[-1]["deva"] = verses[-1]["deva"] + ("\n" + body_part if body_part else "")
                pending = []
                continue
        if match:
            chapter_match = match.groupdict().get("chapter")
            marker_chapter = int(chapter_match.translate(to_ascii)) if chapter_match else source_chapter
            marker_verse = int(match.group("verse").translate(to_ascii))
            if source_chapter == 119 and marker_chapter == 119 and 20 <= marker_verse <= 30:
                marker_verse -= 10
            chapter_matches = marker_chapter == source_chapter or (
                source_chapter == 29 and marker_chapter == 20
            ) or (
                source_chapter == 96 and marker_chapter == 93 and marker_verse == 3
            )
            matches_expected = (
                chapter_matches
                and marker_verse == next_verse
                and next_verse <= expected_count
            )
        if matches_expected:
            body_part = line[:match.start()].strip()
            if body_part:
                pending.append(body_part)
            lines = [item for item in pending if item and not item.startswith(("वर्गः:", "Category:"))]
            speaker = ""
            body_lines: list[str] = []
            for item in lines:
                speaker_candidate = re.sub(r"[\u0951\u0952\u200c\u200d]", "", item).strip("{} \t")
                speaker_candidate = re.sub(r"[ \t]+", " ", speaker_candidate)
                speaker_candidate = re.sub(r"^\?B", "", speaker_candidate)
                if not speaker and len(speaker_candidate) <= 30 and re.search(r"(?:उवाच|ऊचुः|ऊचतुः|[ुूो]वाच|ूचतुः)\s*(?:॥|।)*$", speaker_candidate):
                    speaker = re.sub(r"(?:॥|।)+$", "", speaker_candidate).strip()
                else:
                    body_lines.append(item)
            if not body_lines:
                raise RuntimeError(f"Brahma Purāṇa {chapter}.{next_verse} has no Sanskrit verse text.")
            marker_punctuation = match.groupdict().get("open") or match.groupdict().get("close") or ""
            body_lines[-1] = body_lines[-1].rstrip() + marker_punctuation
            verses.append({
                "number": f"{chapter}.{next_verse}",
                "deva": "\n".join(body_lines),
                "speaker": speaker,
            })
            pending = []
            seen_first = True
            next_verse += 1
            continue
        if (
            is_bold
            and not seen_first
            and not re.search(r"(?:उवाच|ऊचुः|ऊचतुः|[ुूो]वाच|ूचतुः)\s*(?:॥|।)*$", line)
        ):
            opening.append(line.strip(" ।॥"))
        else:
            pending.append(line)

    after_verses = [item for item in pending if item and not item.startswith(("वर्गः:", "Category:"))]
    expected_numbers = [f"{chapter}.{number}" for number in range(1, expected_count + 1)]
    actual_numbers = [verse["number"] for verse in verses]
    if actual_numbers != expected_numbers:
        raise RuntimeError(
            f"Brahma Purāṇa chapter {chapter} source units differ from "
            f"{chapter}.1–{chapter}.{expected_count}: {actual_numbers[:3]}…{actual_numbers[-3:]}"
        )
    if not after_verses and chapter not in {28, 56, 123, 178}:
        raise RuntimeError(f"Brahma Purāṇa chapter {chapter} colophon is missing.")
    if chapter == 1 and len(opening) != 2:
        raise RuntimeError("Brahma Purāṇa chapter 1 opening is incomplete.")
    return {"opening": opening, "verses": verses, "colophon": "\n".join(after_verses), "record": record}


def _brahma_purana_chapter_one_source() -> dict:
    """Backward-compatible alias for the chapter 1 source record."""
    return _brahma_purana_chapter_source(1)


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
            '<span class="library-brahma-gloss-separator" aria-hidden="true">|</span>'
            f'<span lang="sa-Latn">{escape(_devanagari_to_iast(deva))}</span>'
            '</span>'
            '<span class="library-brahma-gloss-separator" aria-hidden="true">|</span>'
            f'<span class="library-brahma-gloss-meaning" lang="en">{escape(gloss)}</span></li>'
        )
    return '<ol class="library-brahma-gloss-list">' + "".join(rows) + "</ol>"


def _brahma_script_block(deva: str, iast_text: str = "") -> tuple[str, str]:
    deva_lines = [line.strip() for line in deva.splitlines() if line.strip()]
    iast_lines = [line.strip() for line in iast_text.splitlines() if line.strip()]
    if iast_lines and len(iast_lines) != len(deva_lines):
        raise RuntimeError("A paired Sanskrit reading must have matching Devanāgarī and IAST line counts.")
    deva_html = "".join(
        f'<span class="library-brahma-deva-line">{escape(line)}</span>' for line in deva_lines
    )
    iast_html = "".join(
        f'<span class="library-brahma-iast-line">{escape(line)}</span>'
        for line in iast_lines
    ) if iast_lines else "".join(
        f'<span class="library-brahma-iast-line">{escape(_devanagari_to_iast(line))}</span>'
        for line in deva_lines
    )
    return deva_html, iast_html


def _brahma_reading_unit(
    label: str,
    deva: str,
    translation: str,
    words: list[dict],
    *,
    iast_text: str = "",
) -> str:
    deva_html, iast_html = _brahma_script_block(deva, iast_text)
    gloss_html = _brahma_word_gloss(words, source_text=deva, label=label)
    heading = f'<h2 class="library-brahma-verse-number">{escape(label)}</h2>' if re.fullmatch(r"\d+(?:\.\d+){1,2}", label) else ""
    return f'''<article class="library-brahma-verse" data-verse-number="{escape(label, quote=True)}">
      {heading}
      <div class="library-brahma-script-pair" role="group" aria-label="Sanskrit and transliteration">
        <p class="library-brahma-deva" lang="sa-Deva">{deva_html}</p>
        <p class="library-brahma-iast" lang="sa-Latn">{iast_html}</p>
      </div>
      <p class="library-brahma-translation" lang="en" aria-label="English translation">{escape(translation)}</p>
      <details class="library-brahma-word-for-word"><summary>Word for word</summary>{gloss_html}</details>
    </article>'''


@lru_cache(maxsize=1)
def _bhagavata_purana_chapter_one_reading() -> tuple[dict, ...]:
    """Read the Firehymn-aligned Chapter 1 text and its independently written glosses."""
    path = ROOT / "Scriptures/Data/bhagavatam-canto1-ch01-firehymn.md"
    if not path.is_file():
        raise RuntimeError("Bhāgavata Purāṇa Chapter 1 has no local Firehymn-aligned reading source.")
    source = path.read_text(encoding="utf-8")
    chunks = re.split(r"(?m)^## Text\s+(\d+)\s*$", source)
    records: list[dict] = []
    for index in range(1, len(chunks), 2):
        number = int(chunks[index])
        block = chunks[index + 1]
        headings = list(re.finditer(r"(?m)^### ([^\n]+)\s*$", block))
        fields: dict[str, str] = {}
        for position, heading in enumerate(headings):
            end = headings[position + 1].start() if position + 1 < len(headings) else len(block)
            fields[heading.group(1).strip()] = block[heading.end():end].strip()
        required = ("Devanagari", "Verse text", "Synonyms", "Translation")
        if any(not fields.get(name) for name in required):
            raise RuntimeError(f"Bhāgavata Purāṇa 1.1.{number} is missing a required reading field.")
        words = []
        for item in fields["Synonyms"].split(";"):
            item = item.strip()
            if not item:
                continue
            if " — " not in item:
                raise RuntimeError(f"Bhāgavata Purāṇa 1.1.{number} has a malformed word-for-word entry: {item}")
            deva, gloss = item.split(" — ", 1)
            words.append({"deva": deva.strip(), "gloss": gloss.strip()})
        records.append({
            "number": number,
            "deva": fields["Devanagari"],
            "iast": fields["Verse text"],
            "translation": fields["Translation"],
            "words": words,
        })
    if [record["number"] for record in records] != list(range(1, 24)):
        raise RuntimeError("Bhāgavata Purāṇa Chapter 1 must contain verses 1–23 in order.")
    return tuple(records)


def _bhagavata_purana_chapter_one_html() -> str:
    verses = "".join(
        _brahma_reading_unit(
            f"1.1.{record['number']}",
            record["deva"],
            record["translation"],
            record["words"],
            iast_text=record["iast"],
        )
        for record in _bhagavata_purana_chapter_one_reading()
    )
    source_note = (
        '<details class="library-source-credit-details"><summary>Text and translation source</summary>'
        '<p class="library-source-attribution library-source-license" lang="en">'
        'The displayed Devanāgarī, IAST, and English translation follow '
        '<a href="https://firehymn.github.io/posts/srimad-bhagavatam-01/" '
        'target="_blank" rel="noopener noreferrer">Firehymn’s Śrīmad Bhāgavatam, Canto 1</a>. '
        'That page attributes its Sanskrit to Sanskrit Wikisource, says it was checked against '
        'the Nirṇaya Sāgara (Bombay, 1916) edition, and follows Gītā Press verse numbering.'
        '</p></details>'
    )
    return verses + source_note


def _brahma_speaker_unit(deva: str, translation: str, words: list[dict]) -> str:
    deva_html, iast_html = _brahma_script_block(deva)
    gloss_html = _brahma_word_gloss(words, source_text=deva, label="speaker")
    return f'''<aside class="library-brahma-speaker-unit" aria-label="Speaker">
      <div class="library-brahma-script-pair" role="group" aria-label="Sanskrit and transliteration">
        <p class="library-brahma-deva" lang="sa-Deva">{deva_html}</p>
        <p class="library-brahma-iast" lang="sa-Latn">{iast_html}</p>
      </div>
      <p class="library-brahma-translation" lang="en" aria-label="English translation">{escape(translation)}</p>
      <details class="library-brahma-word-for-word"><summary>Word for word</summary>{gloss_html}</details>
    </aside>'''


_BRAHMA_PURANA_CHAPTER_VIEWS = {
    1: {
        "heading_deva": "आदिसर्गवर्णनम्",
        "subtitle": "Description of the First Creation",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the first chapter is named ‘Description of the First Creation.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "आदिसर्गवर्णनं", "gloss": "description of the first creation"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "प्रथमोऽध्यायः", "gloss": "the first chapter"},
            {"deva": "१", "gloss": "one"},
        ],
        "previous": None,
        "next": 2,
    },
    2: {
        "heading_deva": "स्वायम्भुवमनुवंशवर्णनम्",
        "subtitle": "Description of the Svāyambhuva Manu Lineage",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the second chapter is named ‘The Account of Creation.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सृष्टिकथनं", "gloss": "the account of creation"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वितीयोऽध्यायः", "gloss": "the second chapter"},
            {"deva": "२", "gloss": "two"},
        ],
        "previous": 1,
        "next": 3,
    },
    3: {
        "heading_deva": "देवदानवोत्पत्तिवर्णनम्",
        "subtitle": "Origin of the Gods and Demons",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the third chapter is named ‘The Account of the Origin of the Gods and Demons.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "देवसुराणामुत्पत्तिकथनं", "gloss": "the account of the origin of the gods and demons"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "तृतीयोऽध्यायः", "gloss": "the third chapter"},
            {"deva": "३", "gloss": "three"},
        ],
        "previous": 2,
        "next": 4,
    },
    4: {
        "heading_deva": "पृथोर्जन्ममाहात्म्यकथनम्",
        "subtitle": "Birth and Greatness of Pṛthu",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the fourth chapter is named ‘The Account of Pṛthu's Birth and Greatness.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "पृथोर्जन्ममाहात्म्यकथनं", "gloss": "the account of Pṛthu's birth and greatness"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुर्थोऽध्यायः", "gloss": "the fourth chapter"},
            {"deva": "४", "gloss": "four"},
        ],
        "previous": 3,
        "next": 5,
    },
    5: {
        "heading_deva": "मन्वन्तरवर्णनम्",
        "subtitle": "Description of the Manvantaras",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the fifth chapter is named ‘The Account of the Manvantaras.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "मन्वन्तरकीर्त्तनं", "gloss": "the account of the Manvantaras"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चमोऽध्यायः", "gloss": "the fifth chapter"},
            {"deva": "५", "gloss": "five"},
        ],
        "previous": 4,
        "next": 6,
    },
    6: {
        "heading_deva": "आदित्योत्पत्तिकथनम्",
        "subtitle": "The Origin of Āditya",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the sixth chapter is named ‘The Account of the Origin of Āditya.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्रह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "आदित्योत्पत्तिकथनं", "gloss": "the account of the origin of Āditya"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षष्ठोऽध्यायः", "gloss": "the sixth chapter"},
            {"deva": "६", "gloss": "six"},
        ],
        "previous": 5,
        "next": 7,
    },
    7: {
        "heading_deva": "सूर्यवंशवर्णनम्",
        "subtitle": "Description of the Solar Race",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the seventh chapter is named ‘The Exposition of the Solar Race.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सूर्यवंशनिरूपणं", "gloss": "the exposition of the solar race"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तमोऽध्यायः", "gloss": "the seventh chapter"},
            {"deva": "७", "gloss": "seven"},
        ],
        "previous": 6,
        "next": 8,
    },
    8: {
        "heading_deva": "सूर्यवंशवर्णनम्",
        "subtitle": "Kings of the Solar Race",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the eighth chapter is named ‘The Account of the Solar Race.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "आदित्यवंसानुकीर्त्तनं", "gloss": "the account of the solar race"},
            {"deva": "नामाष्टमोऽध्यायः", "gloss": "named the eighth chapter"},
            {"deva": "८", "gloss": "eight"},
        ],
        "previous": 7,
        "next": 9,
    },
    9: {
        "heading_deva": "सोमोत्पत्तिवर्णनम्",
        "subtitle": "Origin of Soma",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the ninth chapter is named ‘The Account of the Origin of Soma.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीबाह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सोमोत्पत्तिकथनं", "gloss": "the account of the origin of Soma"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "नवमोऽध्यायः", "gloss": "the ninth chapter"},
            {"deva": "९", "gloss": "nine"},
        ],
        "previous": 8,
        "next": 10,
    },
    10: {
        "heading_deva": "सोमवंशेऽमावसुवंशानुकीर्त्तनम्",
        "subtitle": "The story of Purūravas",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the tenth chapter is named ‘The Account of Amāvasu's Lineage in the Lunar Dynasty.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सोमवंशेऽमावसुवंशानुकीर्त्तनं", "gloss": "the account of Amāvasu's lineage in the lunar dynasty"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "दशमोऽध्यायः", "gloss": "the tenth chapter"},
            {"deva": "१०", "gloss": "ten"},
        ],
        "previous": 9,
        "next": 11,
    },
    11: {
        "heading_deva": "सोमवंशवर्णनम्",
        "subtitle": "The lunar dynasty and the Vṛddhakṣatra lineage",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the eleventh chapter is named ‘The Account of the Origin of the Vṛddhakṣatras in the Lunar Dynasty.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सोमवंशे", "gloss": "in the lunar dynasty"},
            {"deva": "वृद्धक्षत्रप्रसूतिनिरूपणं", "gloss": "the account of the origin of the Vṛddhakṣatras"},
            {"deva": "नामैकादशोऽध्यायः", "gloss": "named the eleventh chapter"},
            {"deva": "११", "gloss": "eleven"},
        ],
        "previous": 10,
        "next": 12,
    },
    12: {
        "heading_deva": "आयुवंशवर्णनम्",
        "subtitle": "The story of Yayāti",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twelfth chapter is named ‘The Account of Yayāti's Conduct in the Lunar Dynasty.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सोमवंशे", "gloss": "in the lunar dynasty"},
            {"deva": "ययातिचरितनिरूपणं", "gloss": "the account of Yayāti's conduct"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वादशोऽध्यायः", "gloss": "the twelfth chapter"},
            {"deva": "१२", "gloss": "twelve"},
        ],
        "previous": 11,
        "next": 13,
    },
    13: {
        "heading_deva": "पुरुवंशवर्णनम्",
        "subtitle": "The descendants of Yayāti",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the thirteenth chapter is named ‘The Account of Yayāti's Lineage.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "ययातिवंशानुकीर्त्तनं", "gloss": "the account of Yayāti's lineage"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रयोदशोऽध्यायः", "gloss": "the thirteenth chapter"},
            {"deva": "१३", "gloss": "thirteen"},
        ],
        "previous": 12,
        "next": 14,
    },
    14: {
        "heading_deva": "क्रोष्टुवंशवर्णनम्",
        "subtitle": "The lineage of Kroṣṭu, son of Yadu",
        "colophon_translation": "Thus, in the revered Brahma Purāṇa, the fourteenth chapter is named ‘The Account of Kṛṣṇa's Birth.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मपुराणे", "gloss": "in the revered Brahma Purāṇa"},
            {"deva": "कृष्णजन्मानुकीर्त्तनं", "gloss": "the account of Kṛṣṇa's birth"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुर्दशोऽध्यायः", "gloss": "the fourteenth chapter"},
            {"deva": "१४", "gloss": "fourteen"},
        ],
        "previous": 13,
        "next": 15,
    },
    15: {
        "heading_deva": "वृष्णिवंशवर्णनम्",
        "subtitle": "The Vṛṣṇi dynasty",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the fifteenth chapter is named ‘The Account of the Vṛṣṇi Dynasty.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "वृष्णिवंशनिरूपणं", "gloss": "the account of the Vṛṣṇi dynasty"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चदशोऽध्यायः", "gloss": "the fifteenth chapter"},
            {"deva": "१५", "gloss": "fifteen"},
        ],
        "previous": 14,
        "next": 16,
    },
    16: {
        "heading_deva": "स्यमन्तकप्रत्यानयनवर्णनम्",
        "subtitle": "Recovery of the Syamantaka jewel",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the sixteenth chapter is named ‘The Account of Bringing Back the Syamantaka Jewel.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "स्यमन्तकप्रत्यानयननिरूपणं", "gloss": "the account of bringing back the Syamantaka jewel"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षोडशोऽध्यायः", "gloss": "the sixteenth chapter"},
            {"deva": "१६", "gloss": "sixteen"},
        ],
        "previous": 15,
        "next": 17,
    },
    17: {
        "heading_deva": "स्यमन्तकोपाख्यानवर्णनम्",
        "subtitle": "Akrūra obtains the Syamantaka jewel",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the seventeenth chapter is named ‘The Account of the Lunar Dynasty.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सोमवंशकथनं", "gloss": "the account of the lunar dynasty"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तदशोऽध्यायः", "gloss": "the seventeenth chapter"},
            {"deva": "१७", "gloss": "seventeen"},
        ],
        "previous": 16,
        "next": 18,
    },
    18: {
        "heading_deva": "भुवनकोशद्वीपवर्णनम्",
        "subtitle": "The continents of the world",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the eighteenth chapter is named ‘The Description of the Continents of the World.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्रह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "भुवनकोशद्वीपवर्णनं", "gloss": "the description of the continents of the world"},
            {"deva": "नामाष्टादशोऽध्यायः", "gloss": "named the eighteenth chapter"},
            {"deva": "१८", "gloss": "eighteen"},
        ],
        "previous": 17,
        "next": 19,
    },
    19: {
        "heading_deva": "जम्बूद्वीपवर्णनम्",
        "subtitle": "Jambūdvīpa",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the nineteenth chapter is named ‘The Description of Jambūdvīpa.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "जम्बूद्वीपनिरुपणं", "gloss": "the description of Jambūdvīpa"},
            {"deva": "नामैकोनविंशोऽध्यायः", "gloss": "named the nineteenth chapter"},
            {"deva": "१९", "gloss": "nineteen"},
        ],
        "previous": 18,
        "next": 20,
    },
    20: {
        "heading_deva": "जम्बूद्वीपवर्णनम्",
        "subtitle": "The dimensions of the oceans and continents",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twentieth chapter is named ‘The Description of the Measure of the Oceans and Continents.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "समुद्रद्वीपपरिमाणवर्णनं", "gloss": "the description of the measure of the oceans and continents"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "विंशोऽधायायः", "gloss": "the twentieth chapter"},
            {"deva": "२०", "gloss": "twenty"},
        ],
        "previous": 19,
        "next": 21,
    },
    21: {
        "heading_deva": "पातालप्रमाणवर्णनम्",
        "subtitle": "The dimensions of the netherworlds",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-first chapter is named ‘The Account of the Measure of the Netherworlds.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "पातालप्रमाणकीर्त्तनं", "gloss": "the account of the measure of the netherworlds"},
            {"deva": "नामैकविंशोऽध्यायः", "gloss": "named the twenty-first chapter"},
            {"deva": "२१", "gloss": "twenty-one"},
        ],
        "previous": 20,
        "next": 22,
    },
    22: {
        "heading_deva": "नरकवर्णनम्",
        "subtitle": "The hells of the netherworld",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-second chapter is named ‘The Account of the Hells of the Netherworld.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "पातालनरककीर्त्तनं", "gloss": "the account of the hells of the netherworld"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वाविंशोऽध्यायः", "gloss": "the twenty-second chapter"},
            {"deva": "२२", "gloss": "twenty-two"},
        ],
        "previous": 21,
        "next": 23,
    },
    23: {
        "heading_deva": "भूर्भुवःस्वरादिवर्णनम्",
        "subtitle": "The upper regions: Bhūr, Bhuvaḥ and Svar",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-third chapter is named ‘The Account of Bhūr, Bhuvaḥ, Svar and the Regions Above.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "भूर्भुवःस्वरादिकीर्त्तनं", "gloss": "the account of Bhūr, Bhuvaḥ, Svar and the regions above"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रयोविंशोऽध्यायः", "gloss": "the twenty-third chapter"},
            {"deva": "२३", "gloss": "twenty-three"},
        ],
        "previous": 22,
        "next": 24,
    },
    24: {
        "heading_deva": "ध्रुवसंस्थितिनिरूपणम्",
        "subtitle": "The position of Dhruva",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-fourth chapter is named ‘The Account of Dhruva's Station.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "ध्रुवसंस्थितिनिरूपणं", "gloss": "the account of Dhruva's station"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुर्व्विंशोऽध्यायः", "gloss": "the twenty-fourth chapter"},
            {"deva": "२४", "gloss": "twenty-four"},
        ],
        "previous": 23,
        "next": 25,
    },
    25: {
        "heading_deva": "तीर्थमाहात्म्यवर्णनम्",
        "subtitle": "The greatness of holy places",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-fifth chapter is named ‘The Description of the Greatness of Holy Places.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "तीर्थमाहात्म्यवर्णनं", "gloss": "the description of the greatness of holy places"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चविंशोऽध्यायः", "gloss": "the twenty-fifth chapter"},
            {"deva": "२५", "gloss": "twenty-five"},
        ],
        "previous": 24,
        "next": 26,
    },
    26: {
        "heading_deva": "स्वयम्भूब्रह्मर्षिसंवादवर्णनम्",
        "subtitle": "Dialogue between Svayambhū and the sages",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-sixth chapter is named ‘The Account of the Question in the Dialogue of Svayambhū and the Sages.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "स्वयम्भूब्रह्मर्षिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "प्रश्ननिरूपणं", "gloss": "the account of the question"},
            {"deva": "नामषड्\u200cविंशोऽध्यायः", "gloss": "named the twenty-sixth chapter"},
            {"deva": "२६", "gloss": "twenty-six"},
        ],
        "previous": 25,
        "next": 27,
    },
    27: {
        "heading_deva": "भारतवर्षवर्णनम्",
        "subtitle": "Bhāratavarṣa",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-seventh chapter is named ‘The Account of Bhāratavarṣa.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "भारतवर्षानुकीर्त्तनं", "gloss": "the account of Bhāratavarṣa"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तविंशोऽध्यायः", "gloss": "the twenty-seventh chapter"},
            {"deva": "२७", "gloss": "twenty-seven"},
        ],
        "previous": 26,
        "next": 28,
    },
    28: {
        "heading_deva": "कोणादित्यमाहात्म्यवर्णनम्",
        "subtitle": "The greatness of Koṇāditya",
        "colophon_translation": "",
        "colophon_words": [],
        "previous": 27,
        "next": 29,
    },
    29: {
        "heading_deva": "सूर्यपूजावर्णनम्",
        "subtitle": "Worship of the Sun",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the twenty-ninth chapter is named ‘Sun-Worship and Related Matters.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "सूर्य्यपूजादि", "gloss": "sun-worship and related matters"},
            {"deva": "नामैकोनत्रिंशोऽध्यायः", "gloss": "named the twenty-ninth chapter"},
            {"deva": "२९", "gloss": "twenty-nine"},
        ],
        "previous": 28,
        "next": 30,
    },
    30: {
        "heading_deva": "आदित्यमाहात्म्यवर्णनम्",
        "subtitle": "The greatness of Āditya",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the thirtieth chapter is named ‘The Description of the Greatness of Āditya.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "आदित्यमाहात्म्यवर्मनं", "gloss": "the description of the greatness of Āditya"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिंशोऽध्यायः", "gloss": "the thirtieth chapter"},
            {"deva": "३०", "gloss": "thirty"},
        ],
        "previous": 29,
        "next": 31,
    },
    31: {
        "heading_deva": "आदित्यमाहात्म्यवर्णनम्",
        "subtitle": "The twenty-one names of Mārtāṇḍa",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the thirty-first chapter is named ‘The Account of the Twenty-One Names of Mārtāṇḍa.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "मार्त्तण्डस्यैकविंशतिनामानुकीर्त्तनं", "gloss": "the account of the twenty-one names of Mārtāṇḍa"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "एकत्रिंशोऽध्यायः", "gloss": "the thirty-first chapter"},
            {"deva": "३१", "gloss": "thirty-one"},
        ],
        "previous": 30,
        "next": 32,
    },
    32: {
        "heading_deva": "मार्तण्डजन्ममाहात्म्यवर्णनम्",
        "subtitle": "The birth and body of Mārtāṇḍa",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, the thirty-second chapter is named ‘The Writing of the Birth and Body of Mārtāṇḍa.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "मार्त्तण्डजन्मशरीरलिखनं", "gloss": "the writing of the birth and body of Mārtāṇḍa"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वात्रिंशोऽध्यायः", "gloss": "the thirty-second chapter"},
            {"deva": "३२", "gloss": "thirty-two"},
        ],
        "previous": 31,
        "next": 33,
    },
    33: {
        "heading_deva": "मार्तण्डमाहात्म्यवर्णनम्",
        "subtitle": "The one hundred and eight names of the Sun",
        "colophon_translation": "Thus, in the revered Ādibrāhma Great Purāṇa, in the dialogue of Svayambhū and the sages, the thirty-third chapter is named ‘The Hundred and Eight Names of the Sun.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्री", "gloss": "the revered"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "सूर्य्यनामाष्टोत्तरशतं", "gloss": "the hundred and eight names of the Sun"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रयस्त्रिंशोऽध्यायः", "gloss": "the thirty-third chapter"},
            {"deva": "३३", "gloss": "thirty-three"},
        ],
        "previous": 32,
        "next": 35,
    },
    35: {
        "heading_deva": "पार्वत्युपाख्यानवर्णनम्",
        "subtitle": "The story of Pārvatī",
        "colophon_translation": "Thus, in the revered Great Brahma Purāṇa, in the dialogue of Svayambhū and the sage, the thirty-fifth chapter is named ‘The Manifestation of Pārvatī's Nature.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीब्राह्मे", "gloss": "in the revered Brahma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "स्वयम्भु-ऋषि-संवादे", "gloss": "in the dialogue of Svayambhū and the sage"},
            {"deva": "पार्व्वत्यः", "gloss": "of Pārvatī"},
            {"deva": "सत्त्वदर्शनं", "gloss": "the manifestation of nature"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चत्रिंशोऽध्यायः", "gloss": "the thirty-fifth chapter"},
            {"deva": "३५", "gloss": "thirty-five"},
        ],
        "previous": 33,
        "next": 36,
    },
    36: {
        "heading_deva": "उमाहेश्वरविवाहवर्णनम्",
        "subtitle": "The marriage of Umā and Maheśvara",
        "colophon_translation": "Thus, in the revered Ādibrāhma Great Purāṇa, in the dialogue of Svayambhū and the sage, the thirty-sixth chapter is named ‘The Account of the Marriage of Umā and Maheśvara.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीआदिब्राह्मे", "gloss": "in the revered Ādibrāhma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "स्वयंभु-ऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sage"},
            {"deva": "उमाहेश्वरयोर्विवाहनिरूपणं", "gloss": "the account of the marriage of Umā and Maheśvara"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षट्\u200cत्रिंशोऽध्यायः", "gloss": "the thirty-sixth chapter"},
            {"deva": "३६.३६", "gloss": "source colophon marker"},
        ],
        "previous": 35,
        "next": 37,
    },
    37: {
        "heading_deva": "शिवस्तुतिवर्णनम्",
        "subtitle": "Hymn in praise of Śiva",
        "colophon_translation": "Thus, in the revered Ādibrāhma Great Purāṇa, in the dialogue of Svayambhū and the sage, the thirty-seventh chapter is named ‘The Account of the Hymn to Śiva.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्री", "gloss": "the revered"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "स्वयम्भुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sage"},
            {"deva": "शिवस्तुतिनिरूपणं", "gloss": "the account of the hymn to Śiva"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तत्रिंशोऽध्यायः", "gloss": "the thirty-seventh chapter"},
            {"deva": "३७", "gloss": "thirty-seven"},
        ],
        "previous": 36,
        "next": 38,
    },
    38: {
        "heading_deva": "हिमवत्परित्यागवर्णनम्",
        "subtitle": "Umā and Maheśvara leave Himavat",
        "colophon_translation": "Thus, in the revered Ādibrāhma Great Purāṇa, in the dialogue of Svayambhū and the sages, the thirty-eighth chapter is named ‘The Account of Umā and Maheśvara's Departure from Himavat.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीआदिब्राह्मे", "gloss": "in the revered Ādibrāhma"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "स्वयम्भुऋषिसंवाद", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "उमा-महेश्वरयोर्हिमवत्परित्यागनिरूपणं", "gloss": "the account of Umā and Maheśvara's departure from Himavat"},
            {"deva": "नामाष्टात्रिंशोऽध्यायः", "gloss": "named the thirty-eighth chapter"},
            {"deva": "३८", "gloss": "thirty-eight"},
        ],
        "previous": 37,
        "next": 40,
    },
    40: {
        "heading_deva": "दक्षकृतशिवस्तुतिवर्णनम्",
        "subtitle": "The prayer by Dakṣa",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fortieth chapter is named ‘The Account of Dakṣa's Hymn.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्ववृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "दक्षस्तवन्रूपणं", "gloss": "the account of Dakṣa's hymn"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चत्वारिंशोऽध्यायः", "gloss": "the fortieth chapter"},
            {"deva": "४०", "gloss": "forty"},
        ],
        "previous": 38,
        "next": 41,
    },
    41: {
        "heading_deva": "एकाम्रक्षेत्रमाहात्म्यवर्णनम्",
        "subtitle": "The greatness of the holy place Ekāmra",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the forty-first chapter is named ‘The Description of the Greatness of Ekāmra Kṣetra.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवाद", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "एकाम्रक्षेत्रमाहात्म्यवर्णनं", "gloss": "the description of the greatness of Ekāmra Kṣetra"},
            {"deva": "नामै", "gloss": "named"},
            {"deva": "कचत्वारिंशोऽध्यायः", "gloss": "the forty-first chapter"},
            {"deva": "४१", "gloss": "forty-one"},
        ],
        "previous": 40,
        "next": 42,
    },
    42: {
        "heading_deva": "उत्कलक्षेत्रवर्णनम्",
        "subtitle": "The holy place Utkala",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sage, the forty-second chapter is named ‘The Description of the Utkala Region.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभु-ऋषिसंवाद", "gloss": "in the dialogue of Svayambhū and the sage"},
            {"deva": "उत्कलक्षेत्रवर्णनं", "gloss": "the description of the Utkala region"},
            {"deva": "ना", "gloss": "named"},
            {"deva": "द्विचत्वारिंशोऽध्यायः", "gloss": "the forty-second chapter"},
            {"deva": "४२", "gloss": "forty-two"},
        ],
        "previous": 41,
        "next": 43,
    },
    43: {
        "heading_deva": "अवन्तिकावर्णनम्",
        "subtitle": "Avantikā",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the forty-third chapter is named ‘The Description of Avantikā.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्ये", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादेऽवन्तिकावर्णनं", "gloss": "in the dialogue of Svayambhū and the sages, the description of Avantikā"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिचत्वारिंशोऽध्यायः", "gloss": "the forty-third chapter"},
            {"deva": "४३", "gloss": "forty-three"},
        ],
        "previous": 42,
        "next": 44,
    },
    44: {
        "heading_deva": "क्षेत्रदर्शनवर्णनम्",
        "subtitle": "Indradyumna visits the southern shore",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the forty-fourth chapter is named ‘The Vision of the Holy Field.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "क्षेत्रदर्शनं", "gloss": "the vision of the holy field"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुश्चत्वारिंशोऽध्यायः", "gloss": "the forty-fourth chapter"},
            {"deva": "४४", "gloss": "forty-four"},
        ],
        "previous": 43,
        "next": 45,
    },
    45: {
        "heading_deva": "पुरुषोत्तमक्षेत्रवर्णनम्",
        "subtitle": "Review of past events",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the forty-fifth chapter is named ‘The Account of Former Events.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मेस्वयंभुऋषिसंवादे", "gloss": "in Ādibrāhma, in the dialogue of Svayambhū and the sages"},
            {"deva": "पूर्ववृत्तानुवर्णनं", "gloss": "the account of former events"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चचत्वारिंशोऽध्यायः", "gloss": "the forty-fifth chapter"},
            {"deva": "४५", "gloss": "forty-five"},
        ],
        "previous": 44,
        "next": 46,
    },
    46: {
        "heading_deva": "पुरुषोत्तमक्षेत्रवर्णनम्",
        "subtitle": "Description of the holy place",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the forty-sixth chapter is named ‘The Description of the Holy Field.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "क्षेत्रवर्णनं", "gloss": "the description of the holy field"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षट्चत्वारिंशोऽ्ध्यायः", "gloss": "the forty-sixth chapter"},
            {"deva": "४६", "gloss": "forty-six"},
        ],
        "previous": 45,
        "next": 47,
    },
    47: {
        "heading_deva": "प्रासादकरणवर्णनम्",
        "subtitle": "Construction of the temple",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the forty-seventh chapter is named ‘The Construction of the Temple.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराम", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "प्रासादकरणं", "gloss": "the construction of the temple"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तचत्वारिंशोऽध्यायः", "gloss": "the forty-seventh chapter"},
            {"deva": "४७", "gloss": "forty-seven"},
        ],
        "previous": 46,
        "next": 48,
    },
    48: {
        "heading_deva": "इन्द्रद्युम्नप्रतिमानिर्माणम्",
        "subtitle": "The making of the idol",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, the forty-eighth chapter is named ‘The Procedure for Making Indradyumna's Image.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "इन्द्रद्युम्नस्य", "gloss": "of Indradyumna"},
            {"deva": "प्रतिमानिर्मामविधानं", "gloss": "the procedure for making the image"},
            {"deva": "नामाष्टचत्वारिंशोऽध्यायः", "gloss": "named the forty-eighth chapter"},
            {"deva": "४८", "gloss": "forty-eight"},
        ],
        "previous": 47,
        "next": 49,
    },
    49: {
        "heading_deva": "भगवत्स्तुतिवर्णनम्",
        "subtitle": "Indradyumna's praise of the Lord",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the forty-ninth chapter is named ‘The Hymn of Compassion.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "कारुण्यस्तवर्णनं", "gloss": "the hymn of compassion"},
            {"deva": "नामैकोनपञ्चाशत्तमोऽध्यायः", "gloss": "named the forty-ninth chapter"},
            {"deva": "४९", "gloss": "forty-nine"},
        ],
        "previous": 48,
        "next": 50,
    },
    50: {
        "heading_deva": "प्रतिमोत्पत्तिकथनम्",
        "subtitle": "The origin of the idol",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the dialogue of Svayambhū and the sages, the fiftieth chapter is named ‘The Account of the Origin of the Image.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "ब्राह्मे", "gloss": "Brāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "प्रतिमोत्पत्तिकथनं", "gloss": "the account of the origin of the image"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चाशत्तमोऽध्यायः", "gloss": "the fiftieth chapter"},
            {"deva": "५०", "gloss": "fifty"},
        ],
        "previous": 49,
        "next": 51,
    },
    51: {
        "heading_deva": "भगवदिन्द्रद्युम्नसंवादवर्णनम्",
        "subtitle": "Description of Puruṣottama",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fifty-first chapter is named ‘The Description of Puruṣottama.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "पुरुषोत्तमवर्णनं", "gloss": "the description of Puruṣottama"},
            {"deva": "नामैकपञ्चाशत्तमोऽध्यायः", "gloss": "named the fifty-first chapter"},
            {"deva": "५१", "gloss": "fifty-one"},
        ],
        "previous": 50,
        "next": 52,
    },
    52: {
        "heading_deva": "वटदर्शनवर्णनम्",
        "subtitle": "Mārkaṇḍeya sees the banyan tree",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fifty-second chapter is named ‘Mārkaṇḍeya's Vision of the Banyan Tree.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "मार्कण्डेयेन", "gloss": "by Mārkaṇḍeya"},
            {"deva": "वटदर्शनं", "gloss": "the vision of the banyan tree"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्विपऋ्चाशत्तमोऽध्यायः", "gloss": "the fifty-second chapter"},
            {"deva": "५२", "gloss": "fifty-two"},
        ],
        "previous": 51,
        "next": 53,
    },
    53: {
        "heading_deva": "मार्कण्डेयप्रलयदर्शनवर्णनम्",
        "subtitle": "Mārkaṇḍeya witnesses the dissolution",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the dialogue of Svayambhū and the sages, the fifty-third chapter is named ‘Mārkaṇḍeya's Vision of the Dissolution.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "ब्राह्मे", "gloss": "Brāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "मार्कण्डेयप्रलयदर्शनं", "gloss": "Mārkaṇḍeya's vision of the dissolution"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-third chapter"},
            {"deva": "५३", "gloss": "fifty-three"},
        ],
        "previous": 52,
        "next": 54,
    },
    54: {
        "heading_deva": "मार्कण्डेयकुक्षिपरिवर्तनवर्णनम्",
        "subtitle": "Mārkaṇḍeya in the belly of the Lord",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fifty-fourth chapter is named ‘Mārkaṇḍeya's Wandering in the Belly of the Lord.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "मार्कण्डेयस्य", "gloss": "of Mārkaṇḍeya"},
            {"deva": "भगवत्कुक्षिपरिवर्तनं", "gloss": "the wandering in the belly of the Lord"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुष्पश्चाशत्त्मोध्यायः", "gloss": "the fifty-fourth chapter"},
            {"deva": "५४", "gloss": "fifty-four"},
        ],
        "previous": 53,
        "next": 55,
    },
    55: {
        "heading_deva": "भगवत्स्तुतिवर्णनम्",
        "subtitle": "Mārkaṇḍeya's hymn to the Lord",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fifty-fifth chapter is named ‘The Account of the Hymn to the Lord.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "भगवत्स्तवनिरूपणं", "gloss": "the account of the hymn to the Lord"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-fifth chapter"},
            {"deva": "५५", "gloss": "fifty-five"},
        ],
        "previous": 54,
        "next": 56,
    },
    56: {
        "heading_deva": "विष्णुमार्कण्डेयसंवादवर्णनम्",
        "subtitle": "The dialogue between Viṣṇu and Mārkaṇḍeya",
        "colophon_translation": "",
        "colophon_words": [],
        "previous": 55,
        "next": 57,
    },
    57: {
        "heading_deva": "पञ्चतीर्थविधिवर्णनम्",
        "subtitle": "Mode of procedure for a holy dip in the ocean",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fifty-seventh chapter is named ‘The Greatness of Seeing Kṛṣṇa.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराण", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "कृष्णदर्शनमाहत्म्यं", "gloss": "the greatness of seeing Kṛṣṇa"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-seventh chapter"},
            {"deva": "५७", "gloss": "fifty-seven"},
        ],
        "previous": 56,
        "next": 58,
    },
    58: {
        "heading_deva": "नरसिंहमाहात्म्यवर्णनम्",
        "subtitle": "The greatness of Narasiṃha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fifty-eighth chapter is named ‘The Description of the Greatness of Narasiṃha.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "नरसिंहमाहात्म्यवर्णनं", "gloss": "the description of the greatness of Narasiṃha"},
            {"deva": "नामाष्टपञ्चाशत्तमोऽध्यायः", "gloss": "named the fifty-eighth chapter"},
            {"deva": "५८", "gloss": "fifty-eight"},
        ],
        "previous": 57,
        "next": 59,
    },
    59: {
        "heading_deva": "श्वेतमाधवमाहात्म्यवर्णनम्",
        "subtitle": "The greatness of Śveta Mādhava",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the fifty-ninth chapter is named ‘The Description of the Greatness of Śveta Mādhava.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "श्वेतमाधवमाहात्म्यवर्णनं", "gloss": "the description of the greatness of Śveta Mādhava"},
            {"deva": "नामैकोनषष्टितमोऽध्यायः", "gloss": "named the fifty-ninth chapter"},
            {"deva": "५९", "gloss": "fifty-nine"},
        ],
        "previous": 58,
        "next": 60,
    },
    60: {
        "heading_deva": "समुद्रस्नानविधिवर्णनम्",
        "subtitle": "The rules for bathing in the ocean",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixtieth chapter is named ‘The Account of the Procedure for Bathing in the Ocean.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "समुद्रस्नानविधिनिरूपणं", "gloss": "the account of the procedure for bathing in the ocean"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षष्टितमोऽध्यायः", "gloss": "the sixtieth chapter"},
            {"deva": "६०", "gloss": "sixty"},
        ],
        "previous": 59,
        "next": 61,
    },
    61: {
        "heading_deva": "पूजाविधिकथनम्",
        "subtitle": "The rules of worship",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-first chapter is named ‘The Account of the Rules of Worship.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "पूजाविधिकथनं", "gloss": "the account of the rules of worship"},
            {"deva": "नामैकषष्टितमोऽध्यायः", "gloss": "named the sixty-first chapter"},
            {"deva": "६१", "gloss": "sixty-one"},
        ],
        "previous": 60,
        "next": 62,
    },
    62: {
        "heading_deva": "समुद्रस्नानमाहात्म्यवर्णनम्",
        "subtitle": "The merit of bathing in the ocean",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-second chapter is named ‘The Description of the Merit of Bathing in the Ocean.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "समुद्रस्नानमाहात्म्यवर्णनं", "gloss": "the description of the merit of bathing in the ocean"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्विषष्टितमोऽध्यायः", "gloss": "the sixty-second chapter"},
            {"deva": "६२", "gloss": "sixty-two"},
        ],
        "previous": 61,
        "next": 63,
    },
    63: {
        "heading_deva": "पञ्चतीर्थमाहात्म्यनिरूपणम्",
        "subtitle": "The greatness of the five holy places (1)",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-third chapter is named ‘The Account of the Greatness of the Five Holy Places.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "पञ्चतीर्थोमाहात्म्निरूपणं", "gloss": "the account of the greatness of the five holy places"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिषष्टितमोऽध्यायः", "gloss": "the sixty-third chapter"},
            {"deva": "६३", "gloss": "sixty-three"},
        ],
        "previous": 62,
        "next": 64,
    },
    64: {
        "heading_deva": "महाज्यैष्ठीप्रशंसावर्णनम्",
        "subtitle": "In praise of Mahājyeṣṭhī",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-fourth chapter is named ‘The Description of the Praise of Mahājyeṣṭhī.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "महाज्येष्ठीप्रशंसावर्णनं", "gloss": "the description of the praise of Mahājyeṣṭhī"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुःषष्टितमोऽध्यायः", "gloss": "the sixty-fourth chapter"},
            {"deva": "६४", "gloss": "sixty-four"},
        ],
        "previous": 63,
        "next": 65,
    },
    65: {
        "heading_deva": "कृष्णस्नानमाहात्म्यवर्णनम्",
        "subtitle": "The merit of bathing for Kṛṣṇa",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-fifth chapter is named ‘The Description of the Merit of Bathing for Kṛṣṇa.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "कृष्णस्नानमाहात्म्यवर्णनं", "gloss": "the description of the merit of bathing for Kṛṣṇa"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चषष्टितमोऽध्यायः", "gloss": "the sixty-fifth chapter"},
            {"deva": "६५", "gloss": "sixty-five"},
        ],
        "previous": 64,
        "next": 66,
    },
    66: {
        "heading_deva": "गुडिवायात्रामाहात्म्यकथनम्",
        "subtitle": "The greatness of the Guḍivā pilgrimage",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-sixth chapter is named ‘The Account of the Greatness of the Guḍivā Pilgrimage.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "गुडिवायात्रामाहात्म्यनिरूपणं", "gloss": "the account of the greatness of the Guḍivā pilgrimage"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षट्षष्टितमोऽध्यायः", "gloss": "the sixty-sixth chapter"},
            {"deva": "६६", "gloss": "sixty-six"},
        ],
        "previous": 65,
        "next": 67,
    },
    67: {
        "heading_deva": "द्वादशयात्रामाहात्म्यवर्णनम्",
        "subtitle": "The greatness of the twelve pilgrimages",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-seventh chapter is named ‘The Account of the Fruit and Greatness of the Twelve Pilgrimages.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "द्वादशयात्राफलमाहात्म्यनिरूपणं", "gloss": "the account of the fruit and greatness of the twelve pilgrimages"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तषष्टितमोऽध्यायः", "gloss": "the sixty-seventh chapter"},
            {"deva": "६७", "gloss": "sixty-seven"},
        ],
        "previous": 66,
        "next": 68,
    },
    68: {
        "heading_deva": "विष्णुलोकवर्णनम्",
        "subtitle": "Description of the world of Viṣṇu",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-eighth chapter is named ‘The Recollection of the World of Viṣṇu.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "विष्णुलोकानुकीर्तनंनामाष्टषष्टितमोऽध्यायः", "gloss": "the recollection of the world of Viṣṇu, the sixty-eighth chapter"},
            {"deva": "६८", "gloss": "sixty-eight"},
        ],
        "previous": 67,
        "next": 69,
    },
    69: {
        "heading_deva": "पुरुषोत्तममाहात्म्यनिरूपणम्",
        "subtitle": "The greatness of Puruṣottama",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the sixty-ninth chapter is named ‘The Account of the Greatness of Puruṣottama.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "पुरुषोत्तममाहात्म्यनिरूपणं", "gloss": "the account of the greatness of Puruṣottama"},
            {"deva": "नामैकोनसप्ततितमोऽध्यायः", "gloss": "named the sixty-ninth chapter"},
            {"deva": "६९", "gloss": "sixty-nine"},
        ],
        "previous": 68,
        "next": 70,
    },
    70: {
        "heading_deva": "तीर्थभेदवर्णनम्",
        "subtitle": "The distinctions among the holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the seventieth chapter is named ‘The Description of the Distinctions among the Holy Places’; the first chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "स्वंयभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "तीर्थभेदवर्णंनं", "gloss": "the description of the distinctions among the holy places"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्ततितमोऽध्यायः", "gloss": "the seventieth chapter"},
            {"deva": "७०", "gloss": "seventy"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "प्रथमोऽध्यायः", "gloss": "the first chapter"},
            {"deva": "१", "gloss": "one"},
        ],
        "previous": 69,
        "next": 71,
    },
    71: {
        "heading_deva": "गङ्गोत्पत्तिकथोपक्रमः",
        "subtitle": "The beginning of the account of the origin of the Ganges",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the origin of the Ganges, the seventy-first chapter is named ‘The Origin of Śambhu's Marriage’; the second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "गङ्गोत्पत्तौ", "gloss": "in the origin of the Ganges"},
            {"deva": "शंभुविवाहसंभवो", "gloss": "the origin of Śambhu's marriage"},
            {"deva": "नामैकसप्ततितमोऽध्यायः", "gloss": "named the seventy-first chapter"},
            {"deva": "७१", "gloss": "seventy-one"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्वितीयोऽध्यायः", "gloss": "the second chapter"},
            {"deva": "२", "gloss": "two"},
        ],
        "previous": 70,
        "next": 72,
    },
    72: {
        "heading_deva": "ब्रह्मकमण्डलुदानवर्णनम्",
        "subtitle": "Brahmā's gift of his water vessel",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, in the origin of the Ganges, the seventy-second chapter is named ‘The Gift of Brahmā's Water Vessel’; the third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "गङ्गोत्पत्तौ", "gloss": "in the origin of the Ganges"},
            {"deva": "ब्रह्मकमण्डलुदानं", "gloss": "the gift of Brahmā's water vessel"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्विसप्ततितमोऽध्यायः", "gloss": "the seventy-second chapter"},
            {"deva": "७२", "gloss": "seventy-two"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "तृतीयोध्यायः", "gloss": "the third chapter"},
            {"deva": "३", "gloss": "three"},
        ],
        "previous": 71,
        "next": 73,
    },
    73: {
        "heading_deva": "महेश्वरजटागमननिरूपणम्",
        "subtitle": "Gaṅgā enters Śiva's matted hair",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the seventy-third chapter is named ‘The Account of the Ganges' Coming into Maheśvara's Matted Hair’; the fourth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "ब्राह्मो", "gloss": "Brāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "गंगाया", "gloss": "of the Ganges"},
            {"deva": "महेश्वरजटागमननिरूपणं", "gloss": "the account of coming into Maheśvara's matted hair"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिसप्ततिमोऽध्यायः", "gloss": "the seventy-third chapter"},
            {"deva": "७३", "gloss": "seventy-three"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चतुर्थोऽध्यायः", "gloss": "the fourth chapter"},
            {"deva": "४", "gloss": "four"},
        ],
        "previous": 72,
        "next": 74,
    },
    74: {
        "heading_deva": "विनायकगौतमव्यापारनिरूपणम्",
        "subtitle": "The deeds of Vināyaka and Gautama",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the seventy-fourth chapter is named ‘The Account of the Deeds of Vināyaka and Gautama’; the fifth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "विनायकगौतमव्यापारनिरूपणं", "gloss": "the account of the deeds of Vināyaka and Gautama"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुःसप्ततितमोऽध्यायः", "gloss": "the seventy-fourth chapter"},
            {"deva": "७४", "gloss": "seventy-four"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चमोऽध्यायः", "gloss": "the fifth chapter"},
            {"deva": "५", "gloss": "five"},
        ],
        "previous": 73,
        "next": 75,
    },
    75: {
        "heading_deva": "गौतम्यानयनम्",
        "subtitle": "The bringing of Gautamī",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the seventy-fifth chapter is named ‘The Bringing of the Gautamī’; the sixth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "गौतम्यानयनं", "gloss": "the bringing of the Gautamī"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चसप्ततितमोऽध्यायः", "gloss": "the seventy-fifth chapter"},
            {"deva": "७५", "gloss": "seventy-five"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षष्ठोऽध्यायः", "gloss": "the sixth chapter"},
            {"deva": "६", "gloss": "six"},
        ],
        "previous": 74,
        "next": 76,
    },
    76: {
        "heading_deva": "गङ्गागमनवर्णनम्",
        "subtitle": "Gaṅgā's descent in fifteen streams",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the seventy-sixth chapter is named ‘Gaṅgā's Descent in Fifteen Streams’; the seventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "षट्सप्ततितमोऽध्यायः", "gloss": "the seventy-sixth chapter"},
            {"deva": "७६", "gloss": "seventy-six"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तमोऽध्यायः", "gloss": "the seventh chapter"},
            {"deva": "७", "gloss": "seven"},
        ],
        "previous": 75,
        "next": 77,
    },
    77: {
        "heading_deva": "गौतमीमहत्त्ववर्णनम्",
        "subtitle": "The greatness of Gautamī",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the greatness of the holy places, the seventy-seventh chapter is described; the eighth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मो", "gloss": "Brāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "सप्तसप्ततितमोऽध्यायः", "gloss": "the seventy-seventh chapter"},
            {"deva": "७७", "gloss": "seventy-seven"},
            {"deva": "गौतमीमाहात्म्येऽष्टमोऽध्यायः", "gloss": "the eighth chapter in the greatness of the Gautamī"},
            {"deva": "८", "gloss": "eight"},
        ],
        "previous": 76,
        "next": 78,
    },
    78: {
        "heading_deva": "भागीरथ्यवतरणम्",
        "subtitle": "The descent of Bhāgīrathī",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the seventy-eighth chapter is named ‘The Descent of Bhāgīrathī’; the ninth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "भागीरथ्यवतरणं", "gloss": "the descent of Bhāgīrathī"},
            {"deva": "नामाष्टसप्ततितमोऽध्यायः", "gloss": "named the seventy-eighth chapter"},
            {"deva": "७८", "gloss": "seventy-eight"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "नवमोऽध्यायः", "gloss": "the ninth chapter"},
            {"deva": "९", "gloss": "nine"},
        ],
        "previous": 77,
        "next": 79,
    },
    79: {
        "heading_deva": "वराहतीर्थवर्णनम्",
        "subtitle": "Varāha Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the seventy-ninth chapter is named ‘The Description of Varāha Tīrtha’; the tenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "वराहतीर्थवर्णनं", "gloss": "the description of Varāha Tīrtha"},
            {"deva": "नामोनाशीतितमोऽध्यायः", "gloss": "named the seventy-ninth chapter"},
            {"deva": "७९", "gloss": "seventy-nine"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "दशमोऽध्यायः", "gloss": "the tenth chapter"},
            {"deva": "१०", "gloss": "ten"},
        ],
        "previous": 78,
        "next": 80,
    },
    80: {
        "heading_deva": "कपोततीर्थवर्णनम्",
        "subtitle": "Kapota Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eightieth chapter is named ‘The Description of Kapota Tīrtha’; the eleventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "कपोततीर्थवर्णनं", "gloss": "the description of Kapota Tīrtha"},
            {"deva": "नामाशीतितमोऽध्यायः", "gloss": "named the eightieth chapter"},
            {"deva": "८०", "gloss": "eighty"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकादशोऽध्यायः", "gloss": "the eleventh chapter"},
            {"deva": "११", "gloss": "eleven"},
        ],
        "previous": 79,
        "next": 81,
    },
    81: {
        "heading_deva": "कुमारतीर्थवर्णनम्",
        "subtitle": "Kumāra Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the greatness of the holy places, the eighty-first chapter is named ‘The Description of Kumāra Tīrtha’; the twelfth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मो", "gloss": "Brāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "कुमारतीर्थवर्णनं", "gloss": "the description of Kumāra Tīrtha"},
            {"deva": "नामैकाशीतितमोऽध्यायः", "gloss": "named the eighty-first chapter"},
            {"deva": "८१", "gloss": "eighty-one"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्वादशोऽध्यायः", "gloss": "the twelfth chapter"},
            {"deva": "१२", "gloss": "twelve"},
        ],
        "previous": 80,
        "next": 82,
    },
    82: {
        "heading_deva": "कृत्तिकातीर्थवर्णनम्",
        "subtitle": "Kṛttikā Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-second chapter is named ‘The Description of Kṛttikā Tīrtha’; the thirteenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "कृत्तिकातीर्थवर्णनं", "gloss": "the description of Kṛttikā Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वयशीतितमोऽध्यायः", "gloss": "the eighty-second chapter"},
            {"deva": "८२", "gloss": "eighty-two"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रयोदशोध्यायः", "gloss": "the thirteenth chapter"},
            {"deva": "१३", "gloss": "thirteen"},
        ],
        "previous": 81,
        "next": 83,
    },
    83: {
        "heading_deva": "दशाश्वमेधतीर्थवर्णनम्",
        "subtitle": "Daśāśvamedha Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-third chapter is named ‘The Description of Daśāśvamedha Tīrtha’; the fourteenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "दशाश्वमेधतीर्थवर्णनं", "gloss": "the description of Daśāśvamedha Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्र्यशीतितमोऽध्यायः", "gloss": "the eighty-third chapter"},
            {"deva": "८३", "gloss": "eighty-three"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चतुर्दशोऽध्यायः", "gloss": "the fourteenth chapter"},
            {"deva": "१४", "gloss": "fourteen"},
        ],
        "previous": 82,
        "next": 84,
    },
    84: {
        "heading_deva": "पैशाचतीर्थवर्णनम्",
        "subtitle": "Paiśāca Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-fourth chapter is named ‘The Description of Paiśāca Tīrtha’; the fifteenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "क्षीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "पैशाचतीर्थवर्णनं", "gloss": "the description of Paiśāca Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुरशीतितमोऽध्यायः", "gloss": "the eighty-fourth chapter"},
            {"deva": "८४", "gloss": "eighty-four"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चदशोऽध्यायः", "gloss": "the fifteenth chapter"},
            {"deva": "१५", "gloss": "fifteen"},
        ],
        "previous": 83,
        "next": 85,
    },
    85: {
        "heading_deva": "क्षुधातीर्थवर्णनम्",
        "subtitle": "Kṣudhā Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-fifth chapter is named ‘The Description of Kṣudhā Tīrtha’; the sixteenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "क्षुधातीर्थवर्णनं", "gloss": "the description of Kṣudhā Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चाशीतितमोऽध्यायः", "gloss": "the eighty-fifth chapter"},
            {"deva": "८५", "gloss": "eighty-five"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षोडशोऽध्यायः", "gloss": "the sixteenth chapter"},
            {"deva": "१६", "gloss": "sixteen"},
        ],
        "previous": 84,
        "next": 86,
    },
    86: {
        "heading_deva": "चक्रतीर्थगणिकासंगमवर्णनम्",
        "subtitle": "Cakra Tīrtha and Gaṇikā Saṅgama",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-sixth chapter is named ‘The Description of Cakra Tīrtha and Gaṇikā Saṅgama’; the seventeenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "चक्रतीर्थगणिकासंगमवर्णनं", "gloss": "the description of Cakra Tīrtha and Gaṇikā Saṅgama"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "ष़डशीतितमोऽध्यायः", "gloss": "the eighty-sixth chapter"},
            {"deva": "८६", "gloss": "eighty-six"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तदशोऽध्यायः", "gloss": "the seventeenth chapter"},
            {"deva": "१७", "gloss": "seventeen"},
        ],
        "previous": 85,
        "next": 87,
    },
    87: {
        "heading_deva": "अहल्यासंगमेन्द्रतीर्थवर्णनम्",
        "subtitle": "Ahalyā Saṅgama and Indra Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-seventh chapter is named ‘The Description of Ahalyā Saṅgama and Indra Tīrtha’; the eighteenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्येऽहल्यासंगमेन्द्रतीर्थवर्णनं", "gloss": "in the greatness of the holy places, the description of Ahalyā Saṅgama and Indra Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्ताशीतितमोऽध्यायः", "gloss": "the eighty-seventh chapter"},
            {"deva": "८७", "gloss": "eighty-seven"},
            {"deva": "गौतमीमाहात्म्येऽष्टादशोऽध्यायः", "gloss": "the eighteenth chapter in the greatness of the Gautamī"},
            {"deva": "१८", "gloss": "eighteen"},
        ],
        "previous": 86,
        "next": 88,
    },
    88: {
        "heading_deva": "जनस्थानतीर्थवर्णनम्",
        "subtitle": "Janasthāna Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-eighth chapter is named ‘The Description of Janasthāna Tīrtha’; the nineteenth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "जनस्थानतीर्थवर्णनं", "gloss": "the description of Janasthāna Tīrtha"},
            {"deva": "नामाष्टाशीतिमोऽध्यायः", "gloss": "named the eighty-eighth chapter"},
            {"deva": "८८", "gloss": "eighty-eight"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकोनविंशोऽध्यायः", "gloss": "the nineteenth chapter"},
            {"deva": "१९", "gloss": "nineteen"},
        ],
        "previous": 87,
        "next": 89,
    },
    89: {
        "heading_deva": "अरुणासंगमाश्वभानुतीर्थवर्णनम्",
        "subtitle": "Aruṇā Saṅgama and Aśvabhānu Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the eighty-ninth chapter is named ‘The Description of Aruṇā Saṅgama and Aśvabhānu Tīrtha’; the twentieth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्येऽरुणासंगमाश्वभानुतीर्थवर्णनं", "gloss": "in the greatness of the holy places, the description of Aruṇā Saṅgama and Aśvabhānu Tīrtha"},
            {"deva": "नामोननवतितमोऽध्यायः", "gloss": "named the eighty-ninth chapter"},
            {"deva": "८९", "gloss": "eighty-nine"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "विंशतितमोऽध्यायः", "gloss": "the twentieth chapter"},
            {"deva": "२०", "gloss": "twenty"},
        ],
        "previous": 88,
        "next": 90,
    },
    90: {
        "heading_deva": "गरुडतीर्थवर्णनम्",
        "subtitle": "Garuḍa Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the ninetieth chapter is named ‘The Description of Garuḍa Tīrtha’; the twenty-first chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "गरुडतीर्थवर्णनं", "gloss": "the description of Garuḍa Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "नवतितमोऽध्यायः", "gloss": "the ninetieth chapter"},
            {"deva": "९०", "gloss": "ninety"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकविंशतितमोऽध्यायः", "gloss": "the twenty-first chapter"},
            {"deva": "२१", "gloss": "twenty-one"},
        ],
        "previous": 89,
        "next": 91,
    },
    91: {
        "heading_deva": "गोवर्धनतीर्थवर्णनम्",
        "subtitle": "Govardhana Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the ninety-first chapter is named ‘The Description of Govardhana Tīrtha’; the twenty-second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "गोवर्धनतीर्थवर्णनं", "gloss": "the description of Govardhana Tīrtha"},
            {"deva": "नामैकनवतितमोऽध्यायः", "gloss": "named the ninety-first chapter"},
            {"deva": "९१", "gloss": "ninety-one"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्वाविंशोऽध्यायः", "gloss": "the twenty-second chapter"},
            {"deva": "२२", "gloss": "twenty-two"},
        ],
        "previous": 90,
        "next": 92,
    },
    92: {
        "heading_deva": "धौतपापमाहात्म्यनिरूपणम्",
        "subtitle": "Dhautapāpa Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the Gautamī, the ninety-second chapter is named ‘The Account of the Greatness of Dhautapāpa’; the twenty-third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "धौतपापमाहात्म्यनिरूपणं", "gloss": "the account of the greatness of Dhautapāpa"},
            {"deva": "द्विनवतितमोऽध्यायः", "gloss": "the ninety-second chapter"},
            {"deva": "९२", "gloss": "ninety-two"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रयोविंशोऽध्यायः", "gloss": "the twenty-third chapter"},
            {"deva": "२३", "gloss": "twenty-three"},
        ],
        "previous": 91,
        "next": 93,
    },
    93: {
        "heading_deva": "विश्वामित्रतीर्थवर्णनम्",
        "subtitle": "Viśvāmitra Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the ninety-third chapter is named ‘The Description of Viśvāmitra Tīrtha’; the twenty-fourth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "विश्वामित्रतीर्थवर्णनं", "gloss": "the description of Viśvāmitra Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिनवतितमोऽध्यायः", "gloss": "the ninety-third chapter"},
            {"deva": "९३", "gloss": "ninety-three"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चतुर्विंशोऽध्यायः", "gloss": "the twenty-fourth chapter"},
            {"deva": "२४", "gloss": "twenty-four"},
        ],
        "previous": 92,
        "next": 94,
    },
    94: {
        "heading_deva": "श्वेततीर्थवर्णनम्",
        "subtitle": "Śveta Tīrtha and the holy places on both banks",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the ninety-fourth chapter is named ‘The Description of the One Lakh Twelve Thousand Holy Places on the Northern Bank and the Thirty Thousand Holy Places on the Southern Bank.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "उत्तरतीरस्थैकलक्षद्वादशसहस्रतीर्थदक्षिणतीरस्थत्रिंशत्सहस्रतीर्थवर्णनं", "gloss": "the description of the one lakh twelve thousand holy places on the northern bank and the thirty thousand holy places on the southern bank"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुर्नवतितमोऽध्यायः", "gloss": "the ninety-fourth chapter"},
            {"deva": "९४", "gloss": "ninety-four"},
        ],
        "previous": 93,
        "next": 95,
    },
    95: {
        "heading_deva": "मृतसंजीविनीतीर्थमाहात्म्यनिरूपणम्",
        "subtitle": "Mṛtasañjīvinī Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the ninety-fifth chapter is named ‘The Account of the Greatness of Mṛtasañjīvinī Tīrtha’; the twenty-sixth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "मृतसंजीविनीतीर्थमाहात्म्यनिरूपणं", "gloss": "the account of the greatness of Mṛtasañjīvinī Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चनवतितमोऽध्यायः", "gloss": "the ninety-fifth chapter"},
            {"deva": "९५", "gloss": "ninety-five"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षड्विशोऽध्यायः", "gloss": "the twenty-sixth chapter"},
            {"deva": "२६", "gloss": "twenty-six"},
        ],
        "previous": 94,
        "next": 96,
    },
    96: {
        "heading_deva": "पुण्यासिक्तासंगमेन्द्रतीर्थादिसप्तसहस्रतीर्थवर्णनम्",
        "subtitle": "Puṇyāsiktā Saṅgama and seven thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the ninety-sixth chapter is named ‘The Description of Puṇyāsiktā Saṅgama and the Seven Thousand Holy Places Beginning with Indra Tīrtha’; the twenty-seventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "पुण्यासिक्तासंगमेन्द्रतीर्थादिसप्तसहस्रतीर्थवर्णनं", "gloss": "the description of Puṇyāsiktā Saṅgama and the seven thousand holy places beginning with Indra Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षण्णावतितमोऽध्यायः", "gloss": "the ninety-sixth chapter"},
            {"deva": "९६", "gloss": "ninety-six"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तविंशोऽध्यायः", "gloss": "the twenty-seventh chapter"},
            {"deva": "२७", "gloss": "twenty-seven"},
        ],
        "previous": 95,
        "next": 97,
    },
    97: {
        "heading_deva": "पौलस्त्यतीर्थवर्णनम्",
        "subtitle": "Paulastya Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the ninety-seventh chapter is named ‘The Description of Paulastya Tīrtha’; the twenty-eighth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "पौलस्त्यतीर्थवर्णनं", "gloss": "the description of Paulastya Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तनवतितमोऽध्यायः", "gloss": "the ninety-seventh chapter"},
            {"deva": "९७", "gloss": "ninety-seven"},
            {"deva": "गौतमीमाहात्म्येऽष्टाविंशोऽध्यायः", "gloss": "the twenty-eighth chapter in the greatness of the Gautamī"},
            {"deva": "२८", "gloss": "twenty-eight"},
        ],
        "previous": 96,
        "next": 98,
    },
    98: {
        "heading_deva": "अग्नितीर्थवर्णनम्",
        "subtitle": "Agni Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the greatness of the holy places, the ninety-eighth chapter is named ‘The Description of Agni Tīrtha’; the twenty-ninth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मो", "gloss": "Brāhma"},
            {"deva": "तीर्थमाहात्म्येऽग्नितीर्थवर्णनं", "gloss": "in the greatness of the holy places, the description of Agni Tīrtha"},
            {"deva": "नामाष्टनवतितमोऽध्यायः", "gloss": "named the ninety-eighth chapter"},
            {"deva": "९८", "gloss": "ninety-eight"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकोनत्रिंशत्तमोऽध्यायः", "gloss": "the twenty-ninth chapter"},
            {"deva": "२९", "gloss": "twenty-nine"},
        ],
        "previous": 97,
        "next": 99,
    },
    99: {
        "heading_deva": "ऋणप्रमोचनतीर्थवर्णनम्",
        "subtitle": "Ṛṇapramocana Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the ninety-ninth chapter is named ‘The Description of Ṛṇamocana Tīrtha’; the thirtieth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्मये", "gloss": "in the greatness of the holy places"},
            {"deva": "ऋषमोचनतीर्थवर्णनं", "gloss": "the description of Ṛṣamocana Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "नवनवतितमोऽध्यायः", "gloss": "the ninety-ninth chapter"},
            {"deva": "९९", "gloss": "ninety-nine"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रिंशोऽध्यायः", "gloss": "the thirtieth chapter"},
            {"deva": "३०", "gloss": "thirty"},
        ],
        "previous": 98,
        "next": 100,
    },
    100: {
        "heading_deva": "कद्रूसुपर्णासंगमतीर्थवर्णनम्",
        "subtitle": "Kadrū-Suparṇā Saṅgama",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the hundredth chapter is named ‘The Description of Kadrū-Suparṇā Saṅgama Tīrtha’; the thirty-first chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "कद्रूसुपर्णासंगमतीर्थवर्णनं", "gloss": "the description of Kadrū-Suparṇā Saṅgama Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "शततमोऽध्यायः", "gloss": "the hundredth chapter"},
            {"deva": "१००", "gloss": "one hundred"},
            {"deva": "गौतमीमाहात्म्यये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकत्रिंसोऽध्यायः", "gloss": "the thirty-first chapter"},
            {"deva": "३१", "gloss": "thirty-one"},
        ],
        "previous": 99,
        "next": 101,
    },
    101: {
        "heading_deva": "सरस्वतीसंगमपुरूरवसब्रह्मतीर्थसिद्धेश्वरवर्णनम्",
        "subtitle": "Sarasvatī Saṅgama and Siddheśvara",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-first chapter is named ‘The Description of Sarasvatī Saṅgama, Purūravas, Brahma Tīrtha, and Siddheśvara’; the thirty-second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "सरस्वतीसंगमपुरूरवसब्रतीर्थसिद्धेश्वरवर्णनं", "gloss": "the description of Sarasvatī Saṅgama, Purūravas, Brahma Tīrtha, and Siddheśvara"},
            {"deva": "नामैकाधिकशततमोऽध्यायः", "gloss": "named the hundred-and-first chapter"},
            {"deva": "१०१", "gloss": "one hundred one"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्वात्रिंशोऽध्यायः", "gloss": "the thirty-second chapter"},
            {"deva": "३२", "gloss": "thirty-two"},
        ],
        "previous": 100,
        "next": 102,
    },
    102: {
        "heading_deva": "पञ्चतीर्थमाहात्म्यनिरूपणम्",
        "subtitle": "The greatness of the five holy places (2)",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-second chapter is named ‘The Account of the Greatness of the Five Holy Places’; the thirty-third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "पञ्चतीर्थमाहात्म्यनिरूपणं", "gloss": "the account of the greatness of the five holy places"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्व्यधिकशततमोऽध्यायः", "gloss": "the hundred-and-second chapter"},
            {"deva": "१०२", "gloss": "one hundred two"},
            {"deva": "गौतमीमाहात्म्य", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रयस्त्रिंशोऽध्यायः", "gloss": "the thirty-third chapter"},
            {"deva": "३३", "gloss": "thirty-three"},
        ],
        "previous": 101,
        "next": 103,
    },
    103: {
        "heading_deva": "शम्यादितीर्थवर्णनम्",
        "subtitle": "Śamyādi Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the hundred-and-third chapter is named ‘The Description of Śamyādi Tīrtha’; the thirty-fourth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "शम्यादितीर्थवर्णनं", "gloss": "the description of Śamyādi Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्र्यधिकशाततमोऽध्यायः", "gloss": "the hundred-and-third chapter"},
            {"deva": "१०३", "gloss": "one hundred three"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चतुस्त्रिंशोऽध्यायः", "gloss": "the thirty-fourth chapter"},
            {"deva": "३४", "gloss": "thirty-four"},
        ],
        "previous": 102,
        "next": 104,
    },
    104: {
        "heading_deva": "विश्वामित्रादिद्वाविंशतिसहस्रतीर्थवर्णनम्",
        "subtitle": "Viśvāmitra and twenty-two thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the hundred-and-fourth chapter is named ‘The Description of the Twenty-Two Thousand Holy Places Beginning with Viśvāmitra’; the thirty-fifth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "विश्वमित्रदिद्वाविंशतिसहस्रतीर्थवर्णनं", "gloss": "the description of the twenty-two thousand holy places beginning with Viśvāmitra"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुरधिकशततमोऽध्यायः", "gloss": "the hundred-and-fourth chapter"},
            {"deva": "१०४", "gloss": "one hundred four"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चत्रिंशोऽध्यायः", "gloss": "the thirty-fifth chapter"},
            {"deva": "३५", "gloss": "thirty-five"},
        ],
        "previous": 103,
        "next": 105,
    },
    105: {
        "heading_deva": "सोमतीर्थवर्णनम्",
        "subtitle": "Soma Tīrtha (1)",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the hundred-and-fifth chapter is named ‘The Description of the Confluence of the Twenty-Five Rivers Beginning with Pūrṇā, the Divine River, and the Rivers’; the thirty-sixth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "पूर्णादिपञ्चविंशतिनदीदेवनदीनदसंगमवर्णनं", "gloss": "the description of the confluence of the twenty-five rivers beginning with Pūrṇā, the divine river, and the rivers"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चाधिकशततमोऽध्यायः", "gloss": "the hundred-and-fifth chapter"},
            {"deva": "१०५", "gloss": "one hundred five"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षट्त्रिंशत्तमोऽध्यायः", "gloss": "the thirty-sixth chapter"},
            {"deva": "३६", "gloss": "thirty-six"},
        ],
        "previous": 104,
        "next": 106,
    },
    106: {
        "heading_deva": "शिवप्रेरितामृतासंगमादितीर्थवर्णनम्",
        "subtitle": "Amṛtā Saṅgama Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the hundred-and-sixth chapter is named ‘The Description of Amṛtā Saṅgama and Other Holy Places Impelled by Śiva’; the thirty-seventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "शिवप्रेरितामृतासंगमादितीर्थवर्णनं", "gloss": "the description of Amṛtā Saṅgama and other holy places impelled by Śiva"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षडधिकशततमोऽध्यायः", "gloss": "the hundred-and-sixth chapter"},
            {"deva": "१०६", "gloss": "one hundred six"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तत्रिंशोऽध्यायः", "gloss": "the thirty-seventh chapter"},
            {"deva": "३७", "gloss": "thirty-seven"},
        ],
        "previous": 105,
        "next": 107,
    },
    107: {
        "heading_deva": "वृद्धासंगमाद्युभयतटसप्तदशतीर्थवर्णनम्",
        "subtitle": "Vṛddhā Saṅgama and seventeen holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the greatness of the holy places, the hundred-and-seventh chapter is named ‘The Description of Vṛddhā Saṅgama and the Seventeen Holy Places on Both Banks’; the thirty-eighth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मो", "gloss": "Brāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "वृद्धासंगमाद्युभयतटसप्तदशतीर्थवर्णनं", "gloss": "the description of Vṛddhā Saṅgama and the seventeen holy places on both banks"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्ताधिकशततमोऽध्यायः", "gloss": "the hundred-and-seventh chapter"},
            {"deva": "१०७", "gloss": "one hundred seven"},
            {"deva": "गौतमीमाहात्म्येऽष्टात्रिंशोऽध्यायः", "gloss": "the thirty-eighth chapter in the greatness of the Gautamī"},
            {"deva": "३८", "gloss": "thirty-eight"},
        ],
        "previous": 106,
        "next": 108,
    },
    108: {
        "heading_deva": "इलातीर्थवर्णनम्",
        "subtitle": "Ilā Tīrtha and sixteen thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the hundred-and-eighth chapter is named ‘The Description of the Sixteen Thousand Holy Places Beginning with Budha, Ilā, Purūravas, Vasiṣṭha, Nṛtyagīta, Saubhāgya, and Iḷeśvara’; the thirty-ninth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभवृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "बुधेलापुरूरवोवसिष्ठनृत्यगीतसौभाग्येलेश्वरादिषोडशसहस्रतीर्थवर्णनं", "gloss": "the description of the sixteen thousand holy places beginning with Budha, Ilā, Purūravas, Vasiṣṭha, Nṛtyagīta, Saubhāgya, and Iḷeśvara"},
            {"deva": "नामाष्टाधिकशततमोऽधायायः", "gloss": "named the hundred-and-eighth chapter"},
            {"deva": "१०८.१२४", "gloss": "one hundred eight, one hundred twenty-four"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकोनचत्वारिंशत्तमोऽध्यायः", "gloss": "the thirty-ninth chapter"},
            {"deva": "३९", "gloss": "thirty-nine"},
        ],
        "previous": 107,
        "next": 109,
    },
    109: {
        "heading_deva": "चक्रतीर्थवर्णनम्",
        "subtitle": "Cakra Tīrtha",
        "colophon_translation": "Thus, in Śrama Purāṇa, Ādibrāhma, the hundred-and-ninth chapter is named ‘The Description of Cakra Tīrtha’; the fortieth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रमापुराणे", "gloss": "in Śrama Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "चक्रतीर्थवर्णनं", "gloss": "the description of Cakra Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "नवाधिकशततमोऽध्यायः", "gloss": "the hundred-and-ninth chapter"},
            {"deva": "१०९", "gloss": "one hundred nine"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चत्वारिंशत्तमोऽध्यायः", "gloss": "the fortieth chapter"},
            {"deva": "४०", "gloss": "forty"},
        ],
        "previous": 108,
        "next": 111,
    },
    111: {
        "heading_deva": "नागतीर्थवर्णनम्",
        "subtitle": "Nāga Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-eleventh chapter is named ‘The Description of Nāga Tīrtha’; the forty-second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "नागतीर्थवर्णनं", "gloss": "the description of Nāga Tīrtha"},
            {"deva": "नामैकादशाधिकशततमोऽध्यायः", "gloss": "named the hundred-and-eleventh chapter"},
            {"deva": "१११", "gloss": "one hundred eleven"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्विचत्वारिंशत्तमोऽध्यायः", "gloss": "the forty-second chapter"},
            {"deva": "४२", "gloss": "forty-two"},
        ],
        "previous": 109,
        "next": 112,
    },
    112: {
        "heading_deva": "देवतीर्थमातृतीर्थप्रतिष्ठानवर्णनम्",
        "subtitle": "Deva Tīrtha, Mātṛ Tīrtha and Pratiṣṭhāna",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, the hundred-and-twelfth chapter is named ‘The Description of Deva Tīrtha, Mātṛ Tīrtha, and Pratiṣṭhāna’; the forty-third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभुऋषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "देवतीर्थमातृतीर्थप्रतिष्ठानवर्णनं", "gloss": "the description of Deva Tīrtha, Mātṛ Tīrtha, and Pratiṣṭhāna"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वादशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-twelfth chapter"},
            {"deva": "११२", "gloss": "one hundred twelve"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रिचत्वारिंशत्तमोऽध्यायः", "gloss": "the forty-third chapter"},
            {"deva": "४३", "gloss": "forty-three"},
        ],
        "previous": 111,
        "next": 113,
    },
    113: {
        "heading_deva": "ब्रह्मतीर्थब्रह्मशिरोलिङ्गशिवतीर्थसूर्यतीर्थादिषडशीतितीर्थवर्णनम्",
        "subtitle": "Brahma Tīrtha and eighty-six holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirteenth chapter is named ‘The Description of the Eighty-Six Holy Places Beginning with Brahma Tīrtha, Brahmaśiro Liṅga, Śiva Tīrtha, and Sūrya Tīrtha’; the forty-fourth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "ब्रह्मतीर्थब्रह्मशिरोलिङ्गशिवतीर्थसूर्यतीर्थादिषडशीतितीर्थवर्णनं", "gloss": "the description of the eighty-six holy places beginning with Brahma Tīrtha, Brahmaśiro Liṅga, Śiva Tīrtha, and Sūrya Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रयोदशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirteenth chapter"},
            {"deva": "११३", "gloss": "one hundred thirteen"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चतुश्चत्वारिंशत्तमोऽध्यायः", "gloss": "the forty-fourth chapter"},
            {"deva": "४४", "gloss": "forty-four"},
        ],
        "previous": 112,
        "next": 114,
    },
    114: {
        "heading_deva": "अविघ्नतीर्थवर्णनम्",
        "subtitle": "Avighna Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-fourteenth chapter is named ‘The Description of Avighna Tīrtha’; the forty-fifth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्येऽविघ्नतीर्थवर्णनं", "gloss": "in the greatness of the holy places, the description of Avighna Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुर्दशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-fourteenth chapter"},
            {"deva": "११४", "gloss": "one hundred fourteen"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चचत्वारिंशोऽध्यायः", "gloss": "the forty-fifth chapter"},
            {"deva": "११४", "gloss": "one hundred fourteen"},
        ],
        "previous": 113,
        "next": 115,
    },
    115: {
        "heading_deva": "शेषतीर्थवर्णनम्",
        "subtitle": "Śeṣa Tīrtha and twenty-one hundred holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-fifteenth chapter is named ‘The Description of the Twenty-One Hundred Holy Places on Both Banks Beginning with Śeṣa Tīrtha, Śeṣeśvara, Śūleśvara, Agnikuṇḍa, Rasātala, and Saṅgameśa Tīrtha.’",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "उभयतीरगतशेषतीर्थशेषेश्वरशूलेश्वराग्निकुण्डरसातलङ्गसंगमेष्णतीर्थाद्येकविंशतिशततीर्थवर्णनं", "gloss": "the description of the twenty-one hundred holy places on both banks beginning with Śeṣa Tīrtha, Śeṣeśvara, Śūleśvara, Agnikuṇḍa, Rasātala, and Saṅgameśa Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चदशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-fifteenth chapter"},
            {"deva": "११५", "gloss": "one hundred fifteen"},
        ],
        "previous": 114,
        "next": 116,
    },
    116: {
        "heading_deva": "वडवादिसहस्रतीर्थवर्णनम्",
        "subtitle": "Vaḍavā and one thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the greatness of the holy places, the hundred-and-sixteenth chapter is named ‘The Description of the Thousand Holy Places Beginning with Vaḍavā’; the forty-seventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मो", "gloss": "Brāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "व़डवादिसहस्रतीर्थवर्णनं", "gloss": "the description of the thousand holy places beginning with Vaḍavā"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षोडशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-sixteenth chapter"},
            {"deva": "११६", "gloss": "one hundred sixteen"},
            {"deva": "गौतमिमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तचत्वारिंशोऽध्यायः", "gloss": "the forty-seventh chapter"},
            {"deva": "४७", "gloss": "forty-seven"},
        ],
        "previous": 115,
        "next": 117,
    },
    117: {
        "heading_deva": "आत्मतीर्थवर्णनम्",
        "subtitle": "Ātma Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-seventeenth chapter is named ‘The Description of Ātma Tīrtha’; the forty-eighth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्य", "gloss": "in the greatness of the holy places"},
            {"deva": "आत्मतीर्थवर्णनं", "gloss": "the description of Ātma Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-seventeenth chapter"},
            {"deva": "११७", "gloss": "one hundred seventeen"},
            {"deva": "गौतमीमाहात्म्येऽष्टचत्वारिंशत्तमोऽघ्यायः", "gloss": "the forty-eighth chapter in the greatness of the Gautamī"},
            {"deva": "४८", "gloss": "forty-eight"},
        ],
        "previous": 116,
        "next": 119,
    },
    119: {
        "heading_deva": "सोमतीर्थवर्णनम्",
        "subtitle": "Soma Tīrtha (2)",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-nineteenth chapter is named ‘The Description of Soma Tīrtha’; the fiftieth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "सोमतीर्थवर्णनं", "gloss": "the description of Soma Tīrtha"},
            {"deva": "नामोनविंशत्यधिकशततमोध्यायः", "gloss": "named the hundred-and-nineteenth chapter"},
            {"deva": "११९", "gloss": "one hundred nineteen"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चाशत्तमोऽध्यायः", "gloss": "the fiftieth chapter"},
            {"deva": "५०", "gloss": "fifty"},
        ],
        "previous": 117,
        "next": 120,
    },
    120: {
        "heading_deva": "धान्यतीर्थादिषट्शताधिकसहस्रतीर्थवर्णनम्",
        "subtitle": "Dhānya Tīrtha and sixteen hundred holy places",
        "colophon_translation": "Thus, in the Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-twentieth chapter is named ‘The Description of the Sixteen-Hundred-Plus Holy Places Beginning with Dhānya Tīrtha’; the fifty-first chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "महापुराणे", "gloss": "in the Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "धान्यतीर्थादिषट्शताधिकसहस्रतीर्थवर्णनं", "gloss": "the description of the sixteen-hundred-plus holy places beginning with Dhānya Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "विंशत्यधिकशततमोऽघ्यायः", "gloss": "the hundred-and-twentieth chapter"},
            {"deva": "१२०", "gloss": "one hundred twenty"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-first chapter"},
            {"deva": "५१", "gloss": "fifty-one"},
        ],
        "previous": 119,
        "next": 121,
    },
    121: {
        "heading_deva": "विदर्भासंगमरेवतीसंगमादितीर्थवर्णनम्",
        "subtitle": "Vidarbhā Saṅgama and Revatī Saṅgama",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-twenty-first chapter is named ‘The Description of the Holy Places Beginning with Vidarbhā Saṅgama and Revatī Saṅgama’; the fifty-second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "विदर्भासंगमरेवतीसंगमादितीर्थवर्णनं", "gloss": "the description of the holy places beginning with Vidarbhā Saṅgama and Revatī Saṅgama"},
            {"deva": "नामैकविंशत्यधिकशततमोऽध्यायः", "gloss": "named the hundred-and-twenty-first chapter"},
            {"deva": "१२१", "gloss": "one hundred twenty-one"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्विपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-second chapter"},
            {"deva": "५२", "gloss": "fifty-two"},
        ],
        "previous": 120,
        "next": 122,
    },
    122: {
        "heading_deva": "पूर्णादितीर्थवर्णनम्",
        "subtitle": "Pūrṇā Tīrtha and the holy places on both banks",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-twenty-second chapter is named ‘The Description of the Thirty-Seven Thousand Holy Places on Both Banks Beginning with Pūrṇā Tīrtha, Maṅgalā Saṅgama, Govinda, and Siddheśvara’; the fifty-third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्य", "gloss": "in the greatness of the holy places"},
            {"deva": "उभयोस्तीरयोः", "gloss": "on both banks"},
            {"deva": "पूर्णतीर्थमङ्गलासंगमगोविन्दसिद्धेश्वरादिसप्तत्रिंशत्सहस्रतीर्थवर्णनं", "gloss": "the description of the thirty-seven thousand holy places beginning with Pūrṇā Tīrtha, Maṅgalā Saṅgama, Govinda, and Siddheśvara"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वाविंशत्यधिकशततमोऽध्यायः", "gloss": "the hundred-and-twenty-second chapter"},
            {"deva": "१२२", "gloss": "one hundred twenty-two"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रिपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-third chapter"},
            {"deva": "५३", "gloss": "fifty-three"},
        ],
        "previous": 121,
        "next": 124,
    },
    124: {
        "heading_deva": "पुत्रतीर्थवर्णनम्",
        "subtitle": "Putra Tīrtha and one lakh holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the hundred-and-twenty-fourth chapter is named ‘The Description of the One Lakh Holy Places Beginning with Putra Tīrtha’; the fifty-fifth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "पुत्रतीर्थादिलक्षतीर्थवर्णनं", "gloss": "the description of the one lakh holy places beginning with Putra Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुर्विंशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-twenty-fourth chapter"},
            {"deva": "१२४", "gloss": "one hundred twenty-four"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-fifth chapter"},
            {"deva": "५५", "gloss": "fifty-five"},
        ],
        "previous": 122,
        "next": 125,
    },
    125: {
        "heading_deva": "यमतीर्थवर्णनम्",
        "subtitle": "Yama Tīrtha and three thousand three hundred ninety holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-twenty-fifth chapter is named ‘The Description of the Three Thousand Three Hundred Ninety Holy Places Beginning with Yama, Agni, and Others’; the fifty-sixth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "यमाग्न्यादिनवत्युत्तरत्रिशताधिकत्रिसहस्रोतीर्थवर्णनं", "gloss": "the description of the three thousand three hundred ninety holy places beginning with Yama, Agni, and others"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चविंशाधिकशततमोध्यायः", "gloss": "the hundred-and-twenty-fifth chapter"},
            {"deva": "१२५", "gloss": "one hundred twenty-five"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षट्पञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-sixth chapter"},
            {"deva": "५६", "gloss": "fifty-six"},
        ],
        "previous": 124,
        "next": 126,
    },
    126: {
        "heading_deva": "तपस्तीर्थवर्णनम्",
        "subtitle": "Tapas Tīrtha and fourteen hundred holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Brāhma, in the greatness of the holy places, the hundred-and-twenty-sixth chapter is named ‘The Description of the Fourteen Hundred Holy Places Beginning with Tapas Tīrtha’; the fifty-seventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मो", "gloss": "Brāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "तपस्तीर्थादिचतुर्दशशततीर्थवर्णनं", "gloss": "the description of the fourteen hundred holy places beginning with Tapas Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "ष़ड्विंशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-twenty-sixth chapter"},
            {"deva": "१२६", "gloss": "one hundred twenty-six"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-seventh chapter"},
            {"deva": "५७", "gloss": "fifty-seven"},
        ],
        "previous": 125,
        "next": 127,
    },
    127: {
        "heading_deva": "देवतीर्थवर्णनम्",
        "subtitle": "Deva Tīrtha and fifteen thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-twenty-seventh chapter is named ‘The Description of the Fifteen Thousand Plus One Hundred Eight Holy Places Beginning with Ārṣṭiṣeṇa’; the fifty-eighth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "आर्ष्टिषेणाद्यष्टोत्तरशताधिकपञ्चदशासहस्रतीर्थवर्णनं", "gloss": "the description of the fifteen thousand plus one hundred eight holy places beginning with Ārṣṭiṣeṇa"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तविंशाधिकशततमोऽध्यायः", "gloss": "the hundred-and-twenty-seventh chapter"},
            {"deva": "१२७", "gloss": "one hundred twenty-seven"},
            {"deva": "गौतमीमाहात्म्येऽष्टपञ्चाशत्तमोऽध्यायः", "gloss": "the fifty-eighth chapter in the greatness of the Gautamī"},
            {"deva": "५८", "gloss": "fifty-eight"},
        ],
        "previous": 126,
        "next": 128,
    },
    128: {
        "heading_deva": "तपोवनादितीर्थवर्णनम्",
        "subtitle": "Tapovana and Nandinī Saṅgama",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-twenty-eighth chapter is named ‘The Description of the Thirty Thousand Holy Places Beginning with Tapovana, Nandinī Saṅgama, Siṃheśvara, Devī, Dākṣāyaṇī, Siddheśvara, Vaiṣṇava, Śārdūla, and Agnicakra Tīrtha’; the fifty-ninth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "तपोवननन्दिनीसंगमेश्वरदेवीदाक्षायणीसिद्धेश्वरवैष्णवशार्दूलाग्निचक्रतीर्थादित्रिंशत्सहस्रतीर्थवर्णनं", "gloss": "the description of the thirty thousand holy places beginning with Tapovana, Nandinī Saṅgama, Siṃheśvara, Devī, Dākṣāyaṇī, Siddheśvara, Vaiṣṇava, Śārdūla, and Agnicakra Tīrtha"},
            {"deva": "नामाष्टाविंशत्यधिकशततमोऽध्यायः", "gloss": "named the hundred-and-twenty-eighth chapter"},
            {"deva": "१२८", "gloss": "one hundred twenty-eight"},
            {"deva": "गौतमीमाहात्म्य", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकोनषष्टितमोऽध्यायः", "gloss": "the fifty-ninth chapter"},
            {"deva": "४९", "gloss": "forty-nine"},
        ],
        "previous": 127,
        "next": 129,
    },
    129: {
        "heading_deva": "इन्द्रतीर्थवर्णनम्",
        "subtitle": "Indra Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-twenty-ninth chapter is named ‘The Description of the Seven Thousand Holy Places on the Northern Bank of the Gautamī Beginning with Indreśvara, and the Eleven Holy Places on the Southern Bank Beginning with Āpastamba, Someśvara, Phenā Saṅgama, Vṛṣākapa, Abjaka, Vaiṣṇava, and Hanūmattīrtha, Māṛjāra, and Others’; the sixtieth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "गौतम्युत्तरकूलस्थेन्द्रेश्वरादिसप्तसहस्रतीर्थदक्षिणकूलस्थापस्तम्बसोमेश्वरफेनासंगमवृषाकपाब्जकवैष्णवहनूमत्तीर्थमार्जारेत्याद्येकादशतीर्थवर्णनं", "gloss": "the description of the seven thousand holy places on the northern bank of the Gautamī beginning with Indreśvara and the eleven holy places on the southern bank beginning with Āpastamba, Someśvara, Phenā Saṅgama, Vṛṣākapa, Abjaka, Vaiṣṇava, Hanūmattīrtha, and Mārjāra"},
            {"deva": "नामैकोनत्रिंशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-twenty-ninth chapter"},
            {"deva": "१२९", "gloss": "one hundred twenty-nine"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षष्टितमोऽध्यायः", "gloss": "the sixtieth chapter"},
            {"deva": "६०", "gloss": "sixty"},
        ],
        "previous": 128,
        "next": 130,
    },
    130: {
        "heading_deva": "आपस्तम्बतीर्थवर्णनम्",
        "subtitle": "Āpastamba Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirtieth chapter is named ‘The Description of Āpastamba and Someśvara Tīrtha on the Southern Bank’; the sixty-first chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "दक्षिणकूलस्थापस्तम्बसोमेश्वरतीर्थवर्णनं", "gloss": "the description of Āpastamba and Someśvara Tīrtha on the southern bank"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirtieth chapter"},
            {"deva": "१३०", "gloss": "one hundred thirty"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकषष्टितमोऽध्यायः", "gloss": "the sixty-first chapter"},
            {"deva": "६१", "gloss": "sixty-one"},
        ],
        "previous": 129,
        "next": 131,
    },
    131: {
        "heading_deva": "यमतीर्थवर्णनम्",
        "subtitle": "Yama Tīrtha and eight thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-first chapter is named ‘The Description of the Eight Thousand Three Hundred Holy Places Beginning with Bāṇa Tīrtha, Śārṅgapāṇīya, Godvīpa, Devayajana, Brahma Tīrtha, Śakti, Yamāditya, Suparṇa, Daityasūdana, Yameśvara, and Pitṛ Tīrtha’; the sixty-second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "बाणतीर्थशार्ङगपाणीयगोद्वीपदेवयजनब्रह्मतीर्थशक्तियमादित्यसुपर्णदैत्यसूदनयमेश्वरपितृतीर्थादि", "gloss": "beginning with Bāṇa Tīrtha, Śārṅgapāṇīya, Godvīpa, Devayajana, Brahma Tīrtha, Śakti, Yamāditya, Suparṇa, Daityasūdana, Yameśvara, and Pitṛ Tīrtha"},
            {"deva": "त्र्यधिकाष्टसहस्रतीर्थवर्णनं", "gloss": "the description of the eight thousand three hundred holy places"},
            {"deva": "नामैकत्रिंशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-thirty-first chapter"},
            {"deva": "१३१", "gloss": "one hundred thirty-one"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्विषष्टितमोऽध्यायः", "gloss": "the sixty-second chapter"},
            {"deva": "६२", "gloss": "sixty-two"},
        ],
        "previous": 130,
        "next": 132,
    },
    132: {
        "heading_deva": "यक्षिणीसंगमतीर्थवर्णनम्",
        "subtitle": "Yakṣiṇī Saṅgama and Durgā Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-second chapter is named ‘The Description of Yakṣiṇī Saṅgama and Durgā Tīrtha’; the sixty-third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "यक्षिणीसंगमदुर्गादितीर्थवर्णनं", "gloss": "the description of Yakṣiṇī Saṅgama and Durgā Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्वात्रिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirty-second chapter"},
            {"deva": "१३२", "gloss": "one hundred thirty-two"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रिषष्टितमोऽध्यायः", "gloss": "the sixty-third chapter"},
            {"deva": "६३", "gloss": "sixty-three"},
        ],
        "previous": 131,
        "next": 133,
    },
    133: {
        "heading_deva": "शुक्लतीर्थवर्णनम्",
        "subtitle": "Śukla Tīrtha and seven thousand holy places",
        "colophon_translation": "In the greatness of the holy places, the hundred-and-thirty-third chapter is named ‘The Description of the Seven Thousand Holy Places on Both Banks Beginning with Śukla Tīrtha’; the sixty-fourth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "शुक्लतीर्थाद्युभयतीरस्थसप्तसहस्रतीर्थवर्णनं", "gloss": "the description of the seven thousand holy places on both banks beginning with Śukla Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रयस्त्रिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirty-third chapter"},
            {"deva": "१३३", "gloss": "one hundred thirty-three"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चतुःषष्टितमोऽध्यायः", "gloss": "the sixty-fourth chapter"},
            {"deva": "६४", "gloss": "sixty-four"},
        ],
        "previous": 132,
        "next": 134,
    },
    134: {
        "heading_deva": "चक्रतीर्थवर्णनम्",
        "subtitle": "Cakra Tīrtha and five hundred holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-fourth chapter is named ‘The Description of Five Hundred Holy Places Beginning with Cakra Tīrtha’; the sixty-fifth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "चक्रतीर्थादिपञ्चशततीर्थवर्णनं", "gloss": "the description of five hundred holy places beginning with Cakra Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुस्त्रिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirty-fourth chapter"},
            {"deva": "१३४", "gloss": "one hundred thirty-four"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चषष्टितमोऽध्यायः", "gloss": "the sixty-fifth chapter"},
            {"deva": "६५", "gloss": "sixty-five"},
        ],
        "previous": 133,
        "next": 135,
    },
    135: {
        "heading_deva": "वाणीसंगमतीर्थवर्णनम्",
        "subtitle": "Vāṇī Saṅgama and nineteen hundred holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-fifth chapter is named ‘The Description of the Nineteen Hundred Holy Places on Both Banks Beginning with Vāṇī Saṅgama and Vāgīśvara’; the sixty-sixth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "वाणीसंगमवागीश्वराद्युभयतटस्थैकोनविंशतिशततीर्थवर्णनं", "gloss": "the description of the nineteen hundred holy places on both banks beginning with Vāṇī Saṅgama and Vāgīśvara"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चत्रिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirty-fifth chapter"},
            {"deva": "१३५", "gloss": "one hundred thirty-five"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षट्षष्टिमोऽध्यायः", "gloss": "the sixty-sixth chapter"},
            {"deva": "६६", "gloss": "sixty-six"},
        ],
        "previous": 134,
        "next": 136,
    },
    136: {
        "heading_deva": "विष्णुतीर्थवर्णनम्",
        "subtitle": "Viṣṇu Tīrtha and eleven thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-sixth chapter is named ‘The Description of the Eleven Thousand Holy Places Beginning with Maudgalya and Viṣṇu Tīrtha’; the sixty-seventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "मौद्\u200cगल्यविष्णुतीर्थाद्येकादशसहस्रतीर्थवर्णनं", "gloss": "the description of the eleven thousand holy places beginning with Maudgalya and Viṣṇu Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षट्\u200cत्रिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirty-sixth chapter"},
            {"deva": "१३६", "gloss": "one hundred thirty-six"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तषष्टितमोऽध्यायः", "gloss": "the sixty-seventh chapter"},
            {"deva": "६७", "gloss": "sixty-seven"},
        ],
        "previous": 135,
        "next": 137,
    },
    137: {
        "heading_deva": "लक्ष्मीतीर्थवर्णनम्",
        "subtitle": "Lakṣmī Tīrtha and six thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-seventh chapter is named ‘The Description of the Six Thousand Holy Places Beginning with Lakṣmī Tīrtha’; the sixty-eighth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "लक्ष्मीतीर्थादिषट्\u200cसहस्रतीर्थवर्णनं", "gloss": "the description of the six thousand holy places beginning with Lakṣmī Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तत्रिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-thirty-seventh chapter"},
            {"deva": "१३७", "gloss": "one hundred thirty-seven"},
            {"deva": "गौतमीमाहात्म्येऽष्टषष्टितमोऽध्यायः", "gloss": "the sixty-eighth chapter in the greatness of the Gautamī"},
            {"deva": "६८", "gloss": "sixty-eight"},
        ],
        "previous": 136,
        "next": 138,
    },
    138: {
        "heading_deva": "भान्वादित्रिसहस्रतीर्थवर्णनम्",
        "subtitle": "Bhānu Āditya and three thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-eighth chapter is named ‘The Description of the Three Thousand Holy Places Beginning with Bhānu Āditya’; the sixty-ninth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "भान्वादित्रिसहस्रतीर्थवर्णनं", "gloss": "the description of the three thousand holy places beginning with Bhānu Āditya"},
            {"deva": "नामाष्टत्रिंशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-thirty-eighth chapter"},
            {"deva": "१३८", "gloss": "one hundred thirty-eight"},
            {"deva": "गौतमीमाहात्म्य", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकोनसप्ततितमोऽध्यायः", "gloss": "the sixty-ninth chapter"},
            {"deva": "६९", "gloss": "sixty-nine"},
        ],
        "previous": 137,
        "next": 139,
    },
    139: {
        "heading_deva": "खड्गतीर्थवर्णनम्",
        "subtitle": "Khaḍga Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-thirty-ninth chapter is named ‘The Description of Khaḍga Tīrtha’; the seventieth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "खड्गतीर्थवर्णनं", "gloss": "the description of Khaḍga Tīrtha"},
            {"deva": "नामैकोनचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-thirty-ninth chapter"},
            {"deva": "१३९", "gloss": "one hundred thirty-nine"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्ततितमोऽध्यायः", "gloss": "the seventieth chapter"},
        ],
        "previous": 138,
        "next": 140,
    },
    140: {
        "heading_deva": "अन्विन्द्रात्रेयादितीर्थवर्णनम्",
        "subtitle": "Anvindra, Ātreya and five thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-fortieth chapter is named ‘The Description of the Five Thousand Holy Places Beginning with Anvindra and Ātreya’; the seventy-first chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्येऽन्विन्द्रात्रेयादिपञ्चसहस्रतीर्थवर्णनं", "gloss": "in the greatness of the holy places, the description of the five thousand holy places beginning with Anvindra and Ātreya"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चत्वारिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-fortieth chapter"},
            {"deva": "१४०", "gloss": "one hundred forty"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "एकसप्ततितमोऽध्यायः", "gloss": "the seventy-first chapter"},
            {"deva": "७१", "gloss": "seventy-one"},
        ],
        "previous": 139,
        "next": 141,
    },
    141: {
        "heading_deva": "कपिलासंगमाख्यानवर्णनम्",
        "subtitle": "Kapilā Saṅgama and eighty-eight thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the dialogue of Svayambhū and the sages, in the greatness of the holy places, the hundred-and-forty-first chapter is named ‘The Description of the Account of Kapilā Saṅgama and the Eighty-Eight Thousand Holy Places’; the seventy-second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "स्वयंभ्वृषिसंवादे", "gloss": "in the dialogue of Svayambhū and the sages"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "कपिलासंगमाद्यष्टाशीतिसहस्रतीर्थवर्णनं", "gloss": "the description of the eighty-eight thousand holy places beginning with Kapilā Saṅgama"},
            {"deva": "नामैकचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-forty-first chapter"},
            {"deva": "१४१", "gloss": "one hundred forty-one"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "द्विसप्ततितमोऽध्यायः", "gloss": "the seventy-second chapter"},
            {"deva": "७२", "gloss": "seventy-two"},
        ],
        "previous": 140,
        "next": 142,
    },
    142: {
        "heading_deva": "देवस्थानाख्यातीर्थवर्णनम्",
        "subtitle": "Devasthāna and eighteen holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-forty-second chapter is named ‘The Description of the Eighteen Holy Places Beginning with Devasthāna’; the seventy-third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "देवस्थानाद्यष्टादशतीर्थवर्णनं", "gloss": "the description of the eighteen holy places beginning with Devasthāna"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "द्विचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-forty-second chapter"},
            {"deva": "१४२", "gloss": "one hundred forty-two"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "त्रिसप्ततितमोऽध्यायः", "gloss": "the seventy-third chapter"},
            {"deva": "७३", "gloss": "seventy-three"},
        ],
        "previous": 141,
        "next": 143,
    },
    143: {
        "heading_deva": "सिद्धतीर्थवर्णनम्",
        "subtitle": "Siddha Tīrtha and one hundred eight holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-forty-third chapter is named ‘The Description of the One Hundred Eight Holy Places Beginning with Siddha Tīrtha’; the seventy-fourth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "सिद्धतीर्थाद्यष्टोत्तरशततीर्थवर्णनं", "gloss": "the description of the one hundred eight holy places beginning with Siddha Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "त्रिचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-forty-third chapter"},
            {"deva": "१४३", "gloss": "one hundred forty-three"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "चतुःसप्ततितमोध्यायः", "gloss": "the seventy-fourth chapter"},
            {"deva": "७४", "gloss": "seventy-four"},
        ],
        "previous": 142,
        "next": 144,
    },
    144: {
        "heading_deva": "परुष्णीसंगमतीर्थवर्णनम्",
        "subtitle": "Paruṣṇī Saṅgama and three thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-forty-fourth chapter is named ‘The Description of the Three Thousand Holy Places Beginning with Paruṣṇī Saṅgama’; the seventy-fifth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "परुष्णीसंगमादित्रिसहस्रतीर्थवर्णनं", "gloss": "the description of the three thousand holy places beginning with Paruṣṇī Saṅgama"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "चतुश्चत्वारिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-forty-fourth chapter"},
            {"deva": "१४४", "gloss": "one hundred forty-four"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "पञ्चसप्ततितमोऽध्यायः", "gloss": "the seventy-fifth chapter"},
            {"deva": "७५", "gloss": "seventy-five"},
        ],
        "previous": 143,
        "next": 145,
    },
    145: {
        "heading_deva": "मार्कण्डेयतीर्थवर्णनम्",
        "subtitle": "Mārkaṇḍeya Tīrtha and ninety-eight holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-forty-fifth chapter is named ‘The Description of the Ninety-Eight Holy Places Beginning with Mārkaṇḍeya’; the seventy-sixth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "मार्कण्डेयाद्यष्टनवतितीर्थवर्णनं", "gloss": "the description of the ninety-eight holy places beginning with Mārkaṇḍeya"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "पञ्चचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-forty-fifth chapter"},
            {"deva": "१४५", "gloss": "one hundred forty-five"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "षट्\u200cसप्ततितमोऽध्यायः", "gloss": "the seventy-sixth chapter"},
            {"deva": "७६", "gloss": "seventy-six"},
        ],
        "previous": 144,
        "next": 146,
    },
    146: {
        "heading_deva": "कालञ्जरतीर्थवर्णनम्",
        "subtitle": "Kālañjara Tīrtha and one hundred eight holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-forty-sixth chapter is named ‘The Description of the One Hundred Eight Holy Places Beginning with Kālañjara’; the seventy-seventh chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "कालंजराद्यष्टोत्तरशततीर्थवर्णनं", "gloss": "the description of the one hundred eight holy places beginning with Kālañjara"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "षट्\u200cचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-forty-sixth chapter"},
            {"deva": "१४६", "gloss": "one hundred forty-six"},
            {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"},
            {"deva": "सप्तसप्ततितमोऽध्यायः", "gloss": "the seventy-seventh chapter"},
            {"deva": "७७", "gloss": "seventy-seven"},
        ],
        "previous": 145,
        "next": 147,
    },
    147: {
        "heading_deva": "अप्सरोयुगसंगमतीर्थवर्णनम्",
        "subtitle": "Apsaroyuga Saṅgama Tīrtha",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-forty-seventh chapter is named ‘The Description of Apsaroyuga Saṅgama Tīrtha’; the seventy-eighth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्येऽप्सरोयुगसंगमतीर्थवर्णनं", "gloss": "in the greatness of the holy places, the description of Apsaroyuga Saṅgama Tīrtha"},
            {"deva": "नाम", "gloss": "named"},
            {"deva": "सप्तचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-forty-seventh chapter"},
            {"deva": "१४७", "gloss": "one hundred forty-seven"},
            {"deva": "गौतमीमाहात्म्येऽष्टसप्ततितमोऽध्यायः", "gloss": "the seventy-eighth chapter in the greatness of the Gautamī"},
            {"deva": "७८", "gloss": "seventy-eight"},
        ],
        "previous": 146,
        "next": 148,
    },
    148: {
        "heading_deva": "कोटितीर्थवर्णनम्",
        "subtitle": "Kāṇva Tīrtha and forty-nine holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrahma, in the greatness of the holy places, the hundred-and-forty-eighth chapter is named ‘The Description of the Forty-Nine Holy Places Beginning with Kāṇva’; the seventy-ninth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्रह्मे", "gloss": "Ādibrahma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "काण्वाद्येकोनपञ्चाशत्तीर्थवर्णनं", "gloss": "the description of the forty-nine holy places beginning with Kāṇva"},
            {"deva": "नामाष्टचत्वारिंशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-forty-eighth chapter"},
            {"deva": "१४८", "gloss": "one hundred forty-eight"},
            {"deva": "गौतमीमाहात्म्य", "gloss": "in the greatness of the Gautamī"},
            {"deva": "ऊनाशीतितमोऽध्यायः", "gloss": "the seventy-ninth chapter"},
            {"deva": "७९", "gloss": "seventy-nine"},
        ],
        "previous": 147,
        "next": 149,
    },
    149: {
        "heading_deva": "नारसिंहतीर्थवर्णनम्",
        "subtitle": "Nārasiṃha Tīrtha and eight holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-forty-ninth chapter is named ‘The Description of the Eight Holy Places Beginning with Nārasiṃha’; the eightieth chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"},
            {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"},
            {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"},
            {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"},
            {"deva": "नारसिंहाद्यष्टतीर्थवर्णनं", "gloss": "the description of the eight holy places beginning with Nārasiṃha"},
            {"deva": "नामैकोनपञ्चाशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-forty-ninth chapter"},
            {"deva": "१४९", "gloss": "one hundred forty-nine"},
            {"deva": "गौतमीमाहात्म्येऽशीतितमोऽध्यायः", "gloss": "the eightieth chapter in the greatness of the Gautamī"},
            {"deva": "८०", "gloss": "eighty"},
        ],
        "previous": 148,
        "next": 150,
    },
    150: {
        "heading_deva": "पैशाचतीर्थवर्णनम्",
        "subtitle": "Paiśāca Tīrtha and three hundred holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-fiftieth chapter is named ‘The Description of the Three Hundred Holy Places Beginning with Paiśāca’; the eighty-first chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"}, {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"}, {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"}, {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"}, {"deva": "पैशाचादिशतत्रयतीर्थवर्णनं", "gloss": "the description of the three hundred holy places beginning with Paiśāca"}, {"deva": "नाम", "gloss": "named"}, {"deva": "पञ्चाशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-fiftieth chapter"}, {"deva": "१५०", "gloss": "one hundred fifty"}, {"deva": "गौतमीमाहात्म्य", "gloss": "in the greatness of the Gautamī"}, {"deva": "एकाशीतितमोऽध्यायः", "gloss": "the eighty-first chapter"}, {"deva": "८१", "gloss": "eighty-one"},
        ],
        "previous": 149,
        "next": 151,
    },
    151: {
        "heading_deva": "निम्नभेदतीर्थवर्णनम्",
        "subtitle": "Nimnabheda Tīrtha and seven hundred holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-fifty-first chapter is named ‘The Description of the Seven Hundred Holy Places Beginning with Nimnabheda’; the eighty-second chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"}, {"deva": "श्रीमहापुराणे", "gloss": "in the revered Great Purāṇa"}, {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"}, {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"}, {"deva": "निम्नभेदादिसप्तशततीर्थवर्णनं", "gloss": "the description of the seven hundred holy places beginning with Nimnabheda"}, {"deva": "नामैकपञ्चाशदधिकशततमोऽध्यायः", "gloss": "named the hundred-and-fifty-first chapter"}, {"deva": "१५१", "gloss": "one hundred fifty-one"}, {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"}, {"deva": "द्व्यशीतितमोऽध्यायः", "gloss": "the eighty-second chapter"}, {"deva": "८२", "gloss": "eighty-two"},
        ],
        "previous": 150,
        "next": 152,
    },
    152: {
        "heading_deva": "आनंदतीर्थवर्णनम्",
        "subtitle": "Ānanda Tīrtha and five thousand holy places",
        "colophon_translation": "Thus, in the revered Great Purāṇa, Ādibrāhma, in the greatness of the holy places, the hundred-and-fifty-second chapter is named ‘The Description of the Five Thousand Holy Places Beginning with Ānanda Tīrtha’; the eighty-third chapter in the greatness of the Gautamī.",
        "colophon_words": [
            {"deva": "इति", "gloss": "thus"}, {"deva": "श्रीमाहपुराणे", "gloss": "in the revered Great Purāṇa"}, {"deva": "आदिब्राह्मे", "gloss": "Ādibrāhma"}, {"deva": "तीर्थमाहात्म्ये", "gloss": "in the greatness of the holy places"}, {"deva": "आनन्दतीर्थादिपञ्चसहस्रतीर्थवर्णनं", "gloss": "the description of the five thousand holy places beginning with Ānanda Tīrtha"}, {"deva": "नाम", "gloss": "named"}, {"deva": "द्विपञ्चाशदधिकशततमोऽध्यायः", "gloss": "the hundred-and-fifty-second chapter"}, {"deva": "१५२", "gloss": "one hundred fifty-two"}, {"deva": "गौतमीमाहात्म्ये", "gloss": "in the greatness of the Gautamī"}, {"deva": "त्र्यशीतितमोऽध्यायः", "gloss": "the eighty-third chapter"}, {"deva": "८३", "gloss": "eighty-three"},
        ],
        "previous": 151,
        "next": None,
    },
}
if _brahma_extra_reader_data:
    for _chapter_text, _entry in _brahma_extra_reader_data.items():
        _chapter_number = int(_chapter_text)
        if (ROOT / f"Scriptures/Data/brahma-purana-chapter-{_chapter_number}-reading.json").is_file():
            _BRAHMA_PURANA_CHAPTER_VIEWS[_chapter_number] = {
                key: value for key, value in _entry.items() if key != "verse_count"
            }


def _brahma_purana_chapter_page(work: dict, chapter: int) -> str:
    """Render the requested chapter as aligned Devanāgarī, IAST, and English units."""
    view = _BRAHMA_PURANA_CHAPTER_VIEWS.get(chapter)
    if view is None:
        raise RuntimeError(f"Brahma Purāṇa chapter {chapter} has no reader view metadata.")
    source = _brahma_purana_chapter_source(chapter)
    expected_count = _BRAHMA_PURANA_CHAPTER_VERSE_COUNTS[chapter]
    data_path = ROOT / f"Scriptures/Data/brahma-purana-chapter-{chapter}-reading.json"
    data = _read_json(str(data_path))
    data_source = data.get("source") or {}
    source_record = source.get("record") or {}
    if source_record.get("sha256") and data_source.get("sha256") != source_record["sha256"]:
        raise RuntimeError(
            f"Brahma Purāṇa chapter {chapter} reading source sha256 does not match its pinned source record."
        )
    if source_record.get("revisionUrl") and data_source.get("url") != source_record["revisionUrl"]:
        raise RuntimeError(
            f"Brahma Purāṇa chapter {chapter} reading source URL does not match its pinned source record."
        )
    records = data.get("verses") or []
    by_number = {str(record.get("number", "")): record for record in records}
    if len(records) != expected_count or len(by_number) != expected_count:
        raise RuntimeError(
            f"Brahma Purāṇa chapter {chapter} needs exactly {expected_count} unique translation records."
        )

    speaker_translations = {
        "मुनय ऊचुः": "The sages said",
        "ऋषय ऊचुः": "The sages said",
        "लोमहर्षण उवाच": "Lomaharṣaṇa said",
        "सवर्णोवाच": "Savarṇā said",
        "संज्ञोवाच": "Saṃjñā said",
        "त्वष्टोवाच": "Tvaṣṭā said",
        "विवस्वानुवाच": "Vivasvān said",
        "इलोवाच": "Ilā said",
        "मित्रावरुणावूचतुः": "Mitra and Varuṇa said",
        "उत्तङ्क उवाच": "Uttaṅka said",
        "बृहदश्व उवाच": "Bṛhadaśva said",
        "वसिष्ठ उवाच": "Vasiṣṭha said",
        "भगीरथ उवाच": "Bhagīratha said",
        "कपिल उवाच": "Kapila said",
        "कपोत्युवाच": "The female pigeon said",
        "कपोत उवाच": "The pigeon said",
        "लुब्धक उवाच": "The hunter said",
        "कपोतक्युवाच": "The female pigeon said",
        "ब्रह्मो उवाच": "Brahmā said",
        "दंपती ऊचतुः": "The couple said",
        "नारद उवाच": "Nārada said",
        "वेण उवाच": "Vena said",
        "पृथुरुवाच": "Pṛthu said",
        "वसुधोवाच": "Vasudhā said",
        "ऋचीक उवाच": "Ṛcīka said",
        "देवासुरा ऊचुः": "The gods and demons said",
        "रजिरुवाच": "Raji said",
        "दानवा ऊचुः": "The Dānavas said",
        "यदुरुवाच": "Yadu said",
        "ययातिरुवाच": "Yayāti said",
        "ब्राह्मणाःऊचुः": "The brahmins said",
        "राजोवाच": "The king said",
        "स्कन्द उवाच": "Skanda said",
        "कश्यपभौवनावूचतुः": "Kaśyapa and Bhauvana said",
        "आकाशवगुवाच": "The divine voice in the sky said",
        "पृथिव्युवाच": "Pṛthivī said",
        "भूम्युवाच": "Bhūmī said",
        "कण्व उवाच": "Kaṇva said",
        "गङ्गाक्षुधे ऊचतुः": "Gaṅgā and Kṣudhā said",
        "इन्द्र उवाच": "Indra said",
        "सूर्य उवाच": "Sūrya said",
        "शक्र उवाच": "Śakra said",
        "धरोवाच": "Dhara said",
        "सिद्धकिंनरा ऊचुः": "The siddhas and kiṃnaras said",
        "मेनकोवाच": "Menakā said",
        "अहल्योवाच": "Ahalyā said",
        "रक्षिण ऊचुः": "The guards said",
        "वरुण उवाच": "Varuṇa said",
        "जनक उवाच": "Janaka said",
        "भानुरुवाच": "Bhānu said",
        "गरुड उवाच": "Garuḍa said",
        "नन्दिकेश्वर उवाच": "Nandikeśvara said",
        "कमलोवाच": "Kamalā said",
        "ब्राह्मण उवाच": "The brāhmaṇa said",
        "गालव उवाच": "Gālava said",
        "ब्रह्मण उवाच": "Brahmā said",
        "बन्धक्युवाच": "The female slave said",
        "वेश्योवाच": "The courtesan said",
        "विश्वामित्र उवाच": "Viśvāmitra said",
        "अग्निरूवाच": "Agni said",
        "चित्रक उवाच": "Citraka said",
        "दूता ऊचुः": "The messengers said",
        "दण्ड्युवाच": "Daṇḍya said",
        "मृत्युरुवाच": "Mṛtyu said",
        "ऋषी ऊचतुः": "The sages said",
        "धनद उवाच": "Dhanada said",
        "रावणमातोवाच": "Rāvaṇa's mother said",
        "पुलस्त्य उवाच": "Pulastya said",
        "पितर ऊचुः": "The ancestors said",
        "वालखिल्या ऊचुः": "The Vālakhilyas said",
        "उर्वस्युवाच": "Urvaśī said",
        "रोहित उवाच": "Rohita said",
        "हरिश्चन्द्र उवाच": "Hariścandra said",
        "अजीगर्त उवाच": "Ajīgarta said",
        "नारदपर्वतावूचतुः": "Nārada and Parvata said",
        "आकाशवागुवाच": "The divine voice in the sky said",
        "सुरा ऊचुः": "The gods said",
        "देवदैत्या ऊचुः": "The gods and demons said",
        "वृद्धोवाच": "Vṛddha said",
        "सुश्यामोवाच": "Suśyāma said",
        "अगस्त्य उवाच": "Agastya said",
        "गौतम्युवाच": "Gautamī said",
        "बुध उवाच": "Budha said",
        "यक्ष उवाच": "A yakṣa said",
        "यक्षिण्युवाच": "A yakṣiṇī said",
        "पुरूरवा उवाच": "Purūravas said",
        "ऐल उवाच": "Aila said",
        "इल उवाच": "Ilā said",
        "समोवाच": "Sama said",
        "पुत्र उवाच": "The son said",
        "श्रीदेव्युवाच": "Śrīdevī said",
        "सर्प उवाच": "The serpent said",
        "भोगवत्युवाच": "Bhogaśayanā said",
        "शूरसेन उवाच": "Śūrasena said",
        "वृद्धामात्य उवाच": "The old minister said",
        "अमात्या ऊचुः": "The ministers said",
        "अमात्य उवाच": "The minister said",
        "राजपत्न्युवाच": "The queen said",
        "धात्रिकोवाच": "The nurse said",
        "पितोवाच": "The father said",
        "गणेश उवाच": "Gaṇeśa said",
        "शेष उवाच": "Śeṣa said",
        "असुरा ऊचुः": "The demons said",
        "दत्त उवाच": "Datta said",
        "अत्रिरुवाच": "Atri said",
        "आत्रेय उवाच": "Ātreya said",
        "ओषध्य ऊचुः": "The herbs said",
        "कठ उवाच": "Kaṭha said",
        "भरद्वाज उवाच": "Bharadvāja said",
        "नृप उवाच": "The king said",
        "धन्वन्तरिरुवाच": "Dhanvantari said",
        "इन्द्रबृहस्पती ऊचतुः": "Indra and Bṛhaspati said",
        "हरिहरावूचतुः": "Hari and Hara said",
        "प्रमदोवाच": "Pramada said",
        "मय उवाच": "Maya said",
        "शंकर उवाच": "Śaṅkara said",
        "गर्भस्थ उवाच": "The one in the womb said",
        "शंभुरुवाच": "Śambhu said",
        "परमेष्ठिपुत्र उवाच": "The son of Parameṣṭhin said",
        "दितिरुवाच": "Diti said",
        "दनुरुवाच": "Danu said",
        "जातवेदा उवाच": "Jātavedas said",
        "पक्षिणावूचतुः": "The two birds said",
        "देवावूचतुः": "The two gods said",
        "उलूक्युवाच": "The female owl said",
        "हेतुरुवाच": "Hetu said",
        "अग्निरुवाच": "Agni said",
        "दैवी वागुवाच": "The divine voice said",
        "भूमिरुवाच": "Bhūmi said",
        "मातोवाच": "The mother said",
        "अग्न्यादय ऊचुः": "Agni and the others said",
        "ऋत्विज ऊचुः": "The officiating priests said",
        "देवापिरुवाच": "Devāpi said",
        "सुरासुरा ऊचुः": "The gods and demons said",
        "भर उवाच": "Bhara said",
        "वेदा ऊचुः": "The Vedas said",
        "इन्द्राण्युवाच": "Indrāṇī said",
        "महाशनिरुवाच": "Mahāśani said",
        "आपस्तम्ब उवाच": "Āpastamba said",
        "सरमोवाच": "Saramā said",
        "रक्ष उवाच": "The rākṣasa said",
        "राक्षस उवाच": "The rākṣasa said",
        "यज्ञघ्न उवाच": "The destroyer of sacrifices said",
        "श्रीविष्णुरुवाच": "Śrī Viṣṇu said",
        "ऋषिरुवाच": "The sage said",
        "जाबालोवाच": "Jābāla said",
        "मौद्गल्य उवाच": "Maudgalya said",
        "श्रीलक्ष्मीरुवाच": "Śrī Lakṣmī said",
        "दरिद्रोवाच": "Daridra said",
        "मधुच्छन्दा उवाच": "Madhucchandas said",
        "पैलूष उवाच": "Pailūṣa said",
        "कवष ऐलूषकवष उवाच": "Kavaṣa, descendant of Ilūṣa, said",
        "मुनिगणा ऊचुः": "The hosts of sages said",
        "मह्युवाच": "Mahī said",
        "देवर्षय ऊचुः": "The divine sages said",
        "रावण उवाच": "Rāvaṇa said",
        "आत्रेय्युवाच": "Ātreyī said",
        "ज्वलन उवाच": "Jvalana said",
        "स्नुषोवाच": "The daughter-in-law said",
        "देवयान्युवाच": "Devayānī said",
        "पूरुरुवाच": "Pūru said",
        "गम्भीरातिगम्भीरे ऊचतुः": "Gambhīrā and Atigambhīrā said",
        "गुरुरुवाच": "The guru said",
        "राम उवाच": "Rāma said",
        "विभीषण उवाच": "Vibhīṣaṇa said",
        "आङ्गिरसा ऊचुः": "The Aṅgirasas said",
        "कद्रुरुवाच": "Kadru said",
        "कद्रूरुवाच": "Kadrū said",
        "बह्मोवाच": "Brahmā said",
        "रह्मोवाच": "Brahmā said",
        "विनतोवाच": "Vinatā said",
        "सर्पमातोवाच": "The mother of serpents said",
        "सर्पा ऊचुः": "The serpents said",
        "मन्युरुवाच": "Manyu said",
        "जनार्दन उवाच": "Janārdana said",
        "परशुरुवाच": "Paraśu said",
        "शाकल्य उवाच": "Śākalya said",
        "चिच्चिक उवाच": "Ciccika said",
        "विष्टिरुवाच": "Viṣṭi said",
        "हर्षण उवाच": "Harṣaṇa said",
        "द्विज उवाच": "The twice-born one said",
        "भार्योवाच": "The wife said",
        "राक्षस्युवाच": "The rākṣasī said",
        "आदिकेश उवाच": "Ādikeśa said",
        "वेद उवाच": "The Veda said",
        "विप्र उवाच": "The brāhmaṇa said",
        "वैभीषणिरुवाच": "Vaibhīṣaṇi said",
        "वैश्य उवाच": "The vaiśya said",
        "चित्रसेन उवाच": "Citrasena said",
        "प्रमतिपुत्र उवाच": "The son of Pramati said",
        "प्रमतिरुवाच": "Pramati said",
        "विश्वावसुरुवाच": "Viśvāvasu said",
        "सुमति रुवाच": "Sumati said",
        "सिन्धुरुवाच": "Sindhu said",
        "विश्वरूप उवाच": "Viśvarūpa said",
        "गजवक्त्र उवाच": "Gajavaktra said",
        "गणेश्वर उवाच": "Gaṇeśvara said",
        "धरण्युवाच": "Dharaṇī said",
        "देवक्युवाच": "Devakī said",
        "योगमायोवाच": "Yogamāyā said",
        "वसुदेव उवाच": "Vasudeva said",
        "कंस उवाच": "Kaṃsa said",
        "नन्दगोप उवाच": "Nandagopa said",
        "व्साय उवाच": "Vyāsa said",
        "कालीय उवाच": "Kāliya said",
        "गोपा ऊचुः": "The cowherds said",
        "कृष्ण उवाच": "Kṛṣṇa said",
        "नन्द उवाच": "Nanda said",
        "गोपार ऊचुः": "The cowherds said",
        "गोविन्द उवाच": "Govinda said",
        "अक्रूर उवाच": "Akrūra said",
        "कुब्जोवाच": "Kubjā said",
        "स्त्रिय ऊचुः": "The women said",
        "प्रद्युम्न उवाच": "Pradyumna said",
        "रुक्मिण्युवाच": "Rukmiṇī said",
        "कलिङ्गादय ऊचुः": "The Kāliṅgas and others said",
        "रुक्म्युवाच": "Rukmī said",
        "वनपाला ऊचुः": "The forest guards said",
        "सत्यभामोवाच": "Satyabhāmā said",
        "उषोवाच": "Uṣā said",
        "गौर्युवाच": "Gaurī said",
        "बाण उवाच": "Bāṇa said",
        "रुद्र उवाच": "Rudra said",
        "जना ऊचुः": "The people said",
        "दूत उवाच": "The messenger said",
        "कौरवा ऊचुः": "The Kauravas said",
        "बलदेव उवाच": "Baladeva said",
        "उद्धव उवाच": "Uddhava said",
        "कुमारा ऊचुः": "The youths said",
        "अपसरस ऊचुः": "The apsarases said",
        "अर्जुन उवाच": "Arjuna said",
        "अष्टावक्र उवाच": "Aṣṭāvakra said",
        "आभीरा ऊचुः": "The Ābhīras said",
        "वासुदेव उवाच": "Vāsudeva said",
        "हिरण्यकशिपुरुवाच": "Hiraṇyakaśipu said",
        "चित्रगुप्त उवाच": "Citragupta said",
        "यमदूता ऊचुः": "The messengers of Yama said",
        "यम्या ऊचुः": "The female attendants of Yama said",
        "उमोवाच": "Umā said",
        "महेश्वर उवाच": "Maheśvara said",
        "उर्वश्युवाच": "Urvaśī said",
        "ब्रह्मराक्षस उवाच": "The Brahma-rākṣasa said",
        "मातङ्ग उवाच": "Mātaṅga said",
        "मूर्खब्राह्मण उवाच": "The foolish brāhmaṇa said",
        "व्यास् उवाच": "Vyāsa said",
        "करालजनक उवाच": "Karāla and Janaka said",
        "लोमर्हषण उवाच": "Lomaharṣaṇa said",
        "सत्युवाच": "Satya said",
        "दधीचिरुवाच": "Dadhīci said",
        "वीरभद्र उवाच": "Vīrabhadra said",
        "गोसुरा ऊचुः": "The Gosuras said",
        "चन्द्र उवाच": "Candra said",
        "पिप्पलाद उवाच": "Pippalāda said",
        "पिप्पालाद उवाच": "Pippālāda said",
        "प्रतिथेय्युवाच": "Pratitheyi said",
        "प्रातिथेय्युवाच": "Prātitheyi said",
        "व़डवोवाच": "Vaḍavā said",
        "वृक्षा ऊचुः": "The trees said",
        "सोम उवाच": "Soma said",
        "सौरिरुवाच": "Sauri said",
        "आकाशवाण्युवाच": "The celestial voice said",
        "कैकेय्युवाच": "Kaikeyī said",
        "दशरथ उवाच": "Daśaratha said",
        "यमकिंकरा ऊचुः": "The servants of Yama said",
        "यमदूत उवाच": "The messenger of Yama said",
        "लक्ष्मण उवाच": "Lakṣmaṇa said",
        "वायुरुवाच": "Vāyu said",
        "वृद्धावूचतुः": "The two elders said",
        "सीतारामलक्ष्मणा ऊचुः": "Sītā, Rāma, and Lakṣmaṇa said",
        "सीतोवाच": "Sītā said",
        "कण्डुरुवाच": "Kaṇḍu said",
        "प्रम्लोचोवाच": "Pramlocā said",
        "मुनिरुवाच": "The sage said",
        "मुनिपुत्र उवाच": "The sage's son said",
        "मातापितरावूचतुः": "The mother and father said",
        "द्विविद उवाच": "Dvivida said",
        "धात्र्युवाच": "Dhātrī said",
        "नुनय ऊचुः": "The sages said",
        "व्यास उवाच": "Vyāsa said",
        "श्रीकृष्ण उवाच": "Śrī Kṛṣṇa said",
        "बलराम उवाच": "Balarāma said",
        "ब्रह्मोवाच": "Brahmā said",
        "मित्र उवाच": "Mitra said",
        "छायोवाच": "Chāyā said",
        "अदितिरुवाच": "Aditi said",
        "कश्यप उवाच": "Kaśyapa said",
        "वागुवाच": "Vāc said",
        "यम उवाच": "Yama said",
        "रविरुवाच": "Ravi said",
        "विश्वकर्मोवाच": "Viśvakarman said",
        "देवा ऊचुः": "The gods said",
        "बृहस्पतिरुवाच": "Bṛhaspati said",
        "देव्युवाच": "The goddess said",
        "ग्राह उवाच": "Grāha said",
        "शिव उवाच": "Śiva said",
        "बलिरुवाच": "Bali said",
        "शुक्र उवाच": "Śukra said",
        "भगवानुवाच": "The Lord said",
        "गौतम उवाच": "Gautama said",
        "गौतम् उवाच": "Gautama said",
        "ईश्वर उवाच": "Īśvara said",
        "गङ्गोवाच": "Gaṅgā said",
        "विनायक उवाच": "Vināyaka said",
        "ब्राह्मणा ऊचुः": "The brāhmaṇas said",
        "विघ्नराज उवाच": "Vighnarāja said",
        "गणाधिप उवाच": "Gaṇādhipa said",
        "शैलेन्द्र उवाच": "Śailendra said",
        "बाल उवाच": "Bāla said",
        "पार्वत्युवाच": "Pārvatī said",
        "हिमवानुवाच": "Himavān said",
        "श्रीशङ्कर उवाच": "Śrī Śaṅkara said",
        "देव ऊचुः": "The gods said",
        "मेनोवाच": "Menā said",
        "देव उवाच": "The god said",
        "उमामहेश्वरावूचतुः": "Umā and Maheśvara said",
        "दक्ष उवाच": "Dakṣa said",
        "श्रीभगवानुवाच": "The Blessed Lord said",
        "श्रीशिव उवाच": "Śrī Śiva said",
        "श्रीरुवाच": "Śrī said",
        "धर्मराज उवाच": "Dharmarāja said",
        "ब्रहमोवाच": "Brahmā said",
        "विष्णुरुवाच": "Viṣṇu said",
        "इन्द्रद्युम्न उवाच": "Indradyumna said",
        "मार्कण्डेय उवाच": "Mārkaṇḍeya said",
        "ब्रहोवाच": "Brahmā said",
        "श्वेत उवाच": "Śveta said",
    }
    speaker_glosses = {
        "मुनय ऊचुः": [{"deva": "मुनय", "gloss": "the sages"}, {"deva": "ऊचुः", "gloss": "said"}],
        "ऋषय ऊचुः": [{"deva": "ऋषय", "gloss": "the sages"}, {"deva": "ऊचुः", "gloss": "said"}],
        "लोमहर्षण उवाच": [{"deva": "लोमहर्षण", "gloss": "Lomaharṣaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "सवर्णोवाच": [{"deva": "सवर्णोवाच", "gloss": "Savarṇā said"}],
        "संज्ञोवाच": [{"deva": "संज्ञोवाच", "gloss": "Saṃjñā said"}],
        "त्वष्टोवाच": [{"deva": "त्वष्टोवाच", "gloss": "Tvaṣṭā said"}],
        "विवस्वानुवाच": [{"deva": "विवस्वानुवाच", "gloss": "Vivasvān said"}],
        "इलोवाच": [{"deva": "इलोवाच", "gloss": "Ilā said"}],
        "मित्रावरुणावूचतुः": [{"deva": "मित्रावरुणावूचतुः", "gloss": "Mitra and Varuṇa said"}],
        "उत्तङ्क उवाच": [{"deva": "उत्तङ्क", "gloss": "Uttaṅka"}, {"deva": "उवाच", "gloss": "said"}],
        "बृहदश्व उवाच": [{"deva": "बृहदश्व", "gloss": "Bṛhadaśva"}, {"deva": "उवाच", "gloss": "said"}],
        "वसिष्ठ उवाच": [{"deva": "वसिष्ठ", "gloss": "Vasiṣṭha"}, {"deva": "उवाच", "gloss": "said"}],
        "भगीरथ उवाच": [{"deva": "भगीरथ", "gloss": "Bhagīratha"}, {"deva": "उवाच", "gloss": "said"}],
        "कपिल उवाच": [{"deva": "कपिल", "gloss": "Kapila"}, {"deva": "उवाच", "gloss": "said"}],
        "कपोत्युवाच": [{"deva": "कपोत्युवाच", "gloss": "The female pigeon said"}],
        "कपोत उवाच": [{"deva": "कपोत", "gloss": "the pigeon"}, {"deva": "उवाच", "gloss": "said"}],
        "लुब्धक उवाच": [{"deva": "लुब्धक", "gloss": "the hunter"}, {"deva": "उवाच", "gloss": "said"}],
        "कपोतक्युवाच": [{"deva": "कपोतक्युवाच", "gloss": "The female pigeon said"}],
        "ब्रह्मो उवाच": [{"deva": "ब्रह्मो", "gloss": "Brahmā"}, {"deva": "उवाच", "gloss": "said"}],
        "दंपती ऊचतुः": [{"deva": "दंपती", "gloss": "the couple"}, {"deva": "ऊचतुः", "gloss": "said"}],
        "नारद उवाच": [{"deva": "नारद", "gloss": "Nārada"}, {"deva": "उवाच", "gloss": "said"}],
        "वेण उवाच": [{"deva": "वेण", "gloss": "Vena"}, {"deva": "उवाच", "gloss": "said"}],
        "पृथुरुवाच": [{"deva": "पृथुरुवाच", "gloss": "Pṛthu said"}],
        "वसुधोवाच": [{"deva": "वसुधोवाच", "gloss": "Vasudhā said"}],
        "ऋचीक उवाच": [{"deva": "ऋचीक", "gloss": "Ṛcīka"}, {"deva": "उवाच", "gloss": "said"}],
        "देवासुरा ऊचुः": [{"deva": "देवासुरा", "gloss": "the gods and demons"}, {"deva": "ऊचुः", "gloss": "said"}],
        "रजिरुवाच": [{"deva": "रजिरुवाच", "gloss": "Raji said"}],
        "दानवा ऊचुः": [{"deva": "दानवा", "gloss": "the Dānavas"}, {"deva": "ऊचुः", "gloss": "said"}],
        "यदुरुवाच": [{"deva": "यदुरुवाच", "gloss": "Yadu said"}],
        "ययातिरुवाच": [{"deva": "ययातिरुवाच", "gloss": "Yayāti said"}],
        "ब्राह्मणाःऊचुः": [{"deva": "ब्राह्मणाःऊचुः", "gloss": "The brahmins said"}],
        "राजोवाच": [{"deva": "राजोवाच", "gloss": "The king said"}],
        "स्कन्द उवाच": [{"deva": "स्कन्द", "gloss": "Skanda"}, {"deva": "उवाच", "gloss": "said"}],
        "कश्यपभौवनावूचतुः": [{"deva": "कश्यपभौवनावूचतुः", "gloss": "Kaśyapa and Bhauvana said"}],
        "आकाशवगुवाच": [{"deva": "आकाशवगुवाच", "gloss": "The divine voice in the sky said"}],
        "पृथिव्युवाच": [{"deva": "पृथिव्युवाच", "gloss": "Pṛthivī said"}],
        "भूम्युवाच": [{"deva": "भूम्युवाच", "gloss": "Bhūmī said"}],
        "कण्व उवाच": [{"deva": "कण्व", "gloss": "Kaṇva"}, {"deva": "उवाच", "gloss": "said"}],
        "गङ्गाक्षुधे ऊचतुः": [{"deva": "गङ्गाक्षुधे", "gloss": "Gaṅgā and Kṣudhā"}, {"deva": "ऊचतुः", "gloss": "said"}],
        "इन्द्र उवाच": [{"deva": "इन्द्र", "gloss": "Indra"}, {"deva": "उवाच", "gloss": "said"}],
        "सूर्य उवाच": [{"deva": "सूर्य", "gloss": "Sūrya"}, {"deva": "उवाच", "gloss": "said"}],
        "शक्र उवाच": [{"deva": "शक्र", "gloss": "Śakra"}, {"deva": "उवाच", "gloss": "said"}],
        "धरोवाच": [{"deva": "धरोवाच", "gloss": "Dhara said"}],
        "सिद्धकिंनरा ऊचुः": [{"deva": "सिद्धकिंनरा", "gloss": "the siddhas and kiṃnaras"}, {"deva": "ऊचुः", "gloss": "said"}],
        "मेनकोवाच": [{"deva": "मेनकोवाच", "gloss": "Menakā said"}],
        "अहल्योवाच": [{"deva": "अहल्योवाच", "gloss": "Ahalyā said"}],
        "रक्षिण ऊचुः": [{"deva": "रक्षिण", "gloss": "the guards"}, {"deva": "ऊचुः", "gloss": "said"}],
        "वरुण उवाच": [{"deva": "वरुण", "gloss": "Varuṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "जनक उवाच": [{"deva": "जनक", "gloss": "Janaka"}, {"deva": "उवाच", "gloss": "said"}],
        "भानुरुवाच": [{"deva": "भानुरुवाच", "gloss": "Bhānu said"}],
        "गरुड उवाच": [{"deva": "गरुड", "gloss": "Garuḍa"}, {"deva": "उवाच", "gloss": "said"}],
        "नन्दिकेश्वर उवाच": [{"deva": "नन्दिकेश्वर", "gloss": "Nandikeśvara"}, {"deva": "उवाच", "gloss": "said"}],
        "कमलोवाच": [{"deva": "कमलोवाच", "gloss": "Kamalā said"}],
        "ब्राह्मण उवाच": [{"deva": "ब्राह्मण", "gloss": "the brāhmaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "गालव उवाच": [{"deva": "गालव", "gloss": "Gālava"}, {"deva": "उवाच", "gloss": "said"}],
        "ब्रह्मण उवाच": [{"deva": "ब्रह्मण", "gloss": "Brahmā"}, {"deva": "उवाच", "gloss": "said"}],
        "बन्धक्युवाच": [{"deva": "बन्धक्युवाच", "gloss": "The female slave said"}],
        "वेश्योवाच": [{"deva": "वेश्योवाच", "gloss": "The courtesan said"}],
        "विश्वामित्र उवाच": [{"deva": "विश्वामित्र", "gloss": "Viśvāmitra"}, {"deva": "उवाच", "gloss": "said"}],
        "अग्निरूवाच": [{"deva": "अग्निरूवाच", "gloss": "Agni said"}],
        "चित्रक उवाच": [{"deva": "चित्रक", "gloss": "Citraka"}, {"deva": "उवाच", "gloss": "said"}],
        "दूता ऊचुः": [{"deva": "दूता", "gloss": "the messengers"}, {"deva": "ऊचुः", "gloss": "said"}],
        "दण्ड्युवाच": [{"deva": "दण्ड्युवाच", "gloss": "Daṇḍya said"}],
        "मृत्युरुवाच": [{"deva": "मृत्युरुवाच", "gloss": "Mṛtyu said"}],
        "ऋषी ऊचतुः": [{"deva": "ऋषी", "gloss": "the sages"}, {"deva": "ऊचतुः", "gloss": "said"}],
        "धनद उवाच": [{"deva": "धनद", "gloss": "Dhanada"}, {"deva": "उवाच", "gloss": "said"}],
        "रावणमातोवाच": [{"deva": "रावणमातोवाच", "gloss": "Rāvaṇa's mother said"}],
        "पुलस्त्य उवाच": [{"deva": "पुलस्त्य", "gloss": "Pulastya"}, {"deva": "उवाच", "gloss": "said"}],
        "पितर ऊचुः": [{"deva": "पितर", "gloss": "the ancestors"}, {"deva": "ऊचुः", "gloss": "said"}],
        "वालखिल्या ऊचुः": [{"deva": "वालखिल्या", "gloss": "the Vālakhilyas"}, {"deva": "ऊचुः", "gloss": "said"}],
        "उर्वस्युवाच": [{"deva": "उर्वस्युवाच", "gloss": "Urvaśī said"}],
        "रोहित उवाच": [{"deva": "रोहित", "gloss": "Rohita"}, {"deva": "उवाच", "gloss": "said"}],
        "हरिश्चन्द्र उवाच": [{"deva": "हरिश्चन्द्र", "gloss": "Hariścandra"}, {"deva": "उवाच", "gloss": "said"}],
        "अजीगर्त उवाच": [{"deva": "अजीगर्त", "gloss": "Ajīgarta"}, {"deva": "उवाच", "gloss": "said"}],
        "नारदपर्वतावूचतुः": [{"deva": "नारदपर्वतावूचतुः", "gloss": "Nārada and Parvata said"}],
        "आकाशवागुवाच": [{"deva": "आकाशवागुवाच", "gloss": "The divine voice in the sky said"}],
        "सुरा ऊचुः": [{"deva": "सुरा", "gloss": "the gods"}, {"deva": "ऊचुः", "gloss": "said"}],
        "देवदैत्या ऊचुः": [{"deva": "देवदैत्या", "gloss": "the gods and demons"}, {"deva": "ऊचुः", "gloss": "said"}],
        "वृद्धोवाच": [{"deva": "वृद्धोवाच", "gloss": "Vṛddha said"}],
        "सुश्यामोवाच": [{"deva": "सुश्यामोवाच", "gloss": "Suśyāma said"}],
        "अगस्त्य उवाच": [{"deva": "अगस्त्य", "gloss": "Agastya"}, {"deva": "उवाच", "gloss": "said"}],
        "गौतम्युवाच": [{"deva": "गौतम्युवाच", "gloss": "Gautamī said"}],
        "बुध उवाच": [{"deva": "बुध", "gloss": "Budha"}, {"deva": "उवाच", "gloss": "said"}],
        "यक्ष उवाच": [{"deva": "यक्ष", "gloss": "a yakṣa"}, {"deva": "उवाच", "gloss": "said"}],
        "यक्षिण्युवाच": [{"deva": "यक्षिण्युवाच", "gloss": "A yakṣiṇī said"}],
        "पुरूरवा उवाच": [{"deva": "पुरूरवा", "gloss": "Purūravas"}, {"deva": "उवाच", "gloss": "said"}],
        "ऐल उवाच": [{"deva": "ऐल", "gloss": "Aila"}, {"deva": "उवाच", "gloss": "said"}],
        "इल उवाच": [{"deva": "इल", "gloss": "Ilā"}, {"deva": "उवाच", "gloss": "said"}],
        "समोवाच": [{"deva": "समोवाच", "gloss": "Sama said"}],
        "पुत्र उवाच": [{"deva": "पुत्र", "gloss": "the son"}, {"deva": "उवाच", "gloss": "said"}],
        "श्रीदेव्युवाच": [{"deva": "श्रीदेव्युवाच", "gloss": "Śrīdevī said"}],
        "सर्प उवाच": [{"deva": "सर्प", "gloss": "the serpent"}, {"deva": "उवाच", "gloss": "said"}],
        "भोगवत्युवाच": [{"deva": "भोगवत्युवाच", "gloss": "Bhogaśayanā said"}],
        "शूरसेन उवाच": [{"deva": "शूरसेन", "gloss": "Śūrasena"}, {"deva": "उवाच", "gloss": "said"}],
        "वृद्धामात्य उवाच": [{"deva": "वृद्धामात्य", "gloss": "the old minister"}, {"deva": "उवाच", "gloss": "said"}],
        "अमात्या ऊचुः": [{"deva": "अमात्या", "gloss": "the ministers"}, {"deva": "ऊचुः", "gloss": "said"}],
        "अमात्य उवाच": [{"deva": "अमात्य", "gloss": "the minister"}, {"deva": "उवाच", "gloss": "said"}],
        "राजपत्न्युवाच": [{"deva": "राजपत्न्युवाच", "gloss": "The queen said"}],
        "धात्रिकोवाच": [{"deva": "धात्रिकोवाच", "gloss": "The nurse said"}],
        "पितोवाच": [{"deva": "पितोवाच", "gloss": "The father said"}],
        "गणेश उवाच": [{"deva": "गणेश", "gloss": "Gaṇeśa"}, {"deva": "उवाच", "gloss": "said"}],
        "शेष उवाच": [{"deva": "शेष", "gloss": "Śeṣa"}, {"deva": "उवाच", "gloss": "said"}],
        "असुरा ऊचुः": [{"deva": "असुरा", "gloss": "the demons"}, {"deva": "ऊचुः", "gloss": "said"}],
        "दत्त उवाच": [{"deva": "दत्त", "gloss": "Datta"}, {"deva": "उवाच", "gloss": "said"}],
        "अत्रिरुवाच": [{"deva": "अत्रिरुवाच", "gloss": "Atri said"}],
        "आत्रेय उवाच": [{"deva": "आत्रेय", "gloss": "Ātreya"}, {"deva": "उवाच", "gloss": "said"}],
        "ओषध्य ऊचुः": [{"deva": "ओषध्य", "gloss": "the herbs"}, {"deva": "ऊचुः", "gloss": "said"}],
        "कठ उवाच": [{"deva": "कठ", "gloss": "Kaṭha"}, {"deva": "उवाच", "gloss": "said"}],
        "भरद्वाज उवाच": [{"deva": "भरद्वाज", "gloss": "Bharadvāja"}, {"deva": "उवाच", "gloss": "said"}],
        "नृप उवाच": [{"deva": "नृप", "gloss": "the king"}, {"deva": "उवाच", "gloss": "said"}],
        "धन्वन्तरिरुवाच": [{"deva": "धन्वन्तरिरुवाच", "gloss": "Dhanvantari said"}],
        "इन्द्रबृहस्पती ऊचतुः": [{"deva": "इन्द्रबृहस्पती", "gloss": "Indra and Bṛhaspati"}, {"deva": "ऊचतुः", "gloss": "said"}],
        "हरिहरावूचतुः": [{"deva": "हरिहरावूचतुः", "gloss": "Hari and Hara said"}],
        "प्रमदोवाच": [{"deva": "प्रमदोवाच", "gloss": "Pramada said"}],
        "मय उवाच": [{"deva": "मय", "gloss": "Maya"}, {"deva": "उवाच", "gloss": "said"}],
        "शंकर उवाच": [{"deva": "शंकर", "gloss": "Śaṅkara"}, {"deva": "उवाच", "gloss": "said"}],
        "गर्भस्थ उवाच": [{"deva": "गर्भस्थ", "gloss": "the one in the womb"}, {"deva": "उवाच", "gloss": "said"}],
        "शंभुरुवाच": [{"deva": "शंभुरुवाच", "gloss": "Śambhu said"}],
        "परमेष्ठिपुत्र उवाच": [{"deva": "परमेष्ठिपुत्र", "gloss": "the son of Parameṣṭhin"}, {"deva": "उवाच", "gloss": "said"}],
        "दितिरुवाच": [{"deva": "दितिरुवाच", "gloss": "Diti said"}],
        "दनुरुवाच": [{"deva": "दनुरुवाच", "gloss": "Danu said"}],
        "जातवेदा उवाच": [{"deva": "जातवेदा", "gloss": "Jātavedas"}, {"deva": "उवाच", "gloss": "said"}],
        "पक्षिणावूचतुः": [{"deva": "पक्षिणावूचतुः", "gloss": "The two birds said"}],
        "देवावूचतुः": [{"deva": "देवावूचतुः", "gloss": "The two gods said"}],
        "उलूक्युवाच": [{"deva": "उलूक्युवाच", "gloss": "The female owl said"}],
        "हेतुरुवाच": [{"deva": "हेतुरुवाच", "gloss": "Hetu said"}],
        "अग्निरुवाच": [{"deva": "अग्निरुवाच", "gloss": "Agni said"}],
        "दैवी वागुवाच": [{"deva": "दैवी", "gloss": "the divine"}, {"deva": "वागुवाच", "gloss": "voice said"}],
        "भूमिरुवाच": [{"deva": "भूमिरुवाच", "gloss": "Bhūmi said"}],
        "मातोवाच": [{"deva": "मातोवाच", "gloss": "The mother said"}],
        "अग्न्यादय ऊचुः": [{"deva": "अग्न्यादय", "gloss": "Agni and the others"}, {"deva": "ऊचुः", "gloss": "said"}],
        "ऋत्विज ऊचुः": [{"deva": "ऋत्विज", "gloss": "the officiating priests"}, {"deva": "ऊचुः", "gloss": "said"}],
        "देवापिरुवाच": [{"deva": "देवापिरुवाच", "gloss": "Devāpi said"}],
        "सुरासुरा ऊचुः": [{"deva": "सुरासुरा", "gloss": "the gods and demons"}, {"deva": "ऊचुः", "gloss": "said"}],
        "भर उवाच": [{"deva": "भर", "gloss": "Bhara"}, {"deva": "उवाच", "gloss": "said"}],
        "वेदा ऊचुः": [{"deva": "वेदा", "gloss": "the Vedas"}, {"deva": "ऊचुः", "gloss": "said"}],
        "इन्द्राण्युवाच": [{"deva": "इन्द्राण्युवाच", "gloss": "Indrāṇī said"}],
        "महाशनिरुवाच": [{"deva": "महाशनिरुवाच", "gloss": "Mahāśani said"}],
        "आपस्तम्ब उवाच": [{"deva": "आपस्तम्ब", "gloss": "Āpastamba"}, {"deva": "उवाच", "gloss": "said"}],
        "सरमोवाच": [{"deva": "सरमोवाच", "gloss": "Saramā said"}],
        "रक्ष उवाच": [{"deva": "रक्ष", "gloss": "the rākṣasa"}, {"deva": "उवाच", "gloss": "said"}],
        "राक्षस उवाच": [{"deva": "राक्षस", "gloss": "the rākṣasa"}, {"deva": "उवाच", "gloss": "said"}],
        "यज्ञघ्न उवाच": [{"deva": "यज्ञघ्न", "gloss": "the destroyer of sacrifices"}, {"deva": "उवाच", "gloss": "said"}],
        "श्रीविष्णुरुवाच": [{"deva": "श्रीविष्णुरुवाच", "gloss": "Śrī Viṣṇu said"}],
        "ऋषिरुवाच": [{"deva": "ऋषिरुवाच", "gloss": "The sage said"}],
        "जाबालोवाच": [{"deva": "जाबालोवाच", "gloss": "Jābāla said"}],
        "मौद्गल्य उवाच": [{"deva": "मौद्गल्य", "gloss": "Maudgalya"}, {"deva": "उवाच", "gloss": "said"}],
        "श्रीलक्ष्मीरुवाच": [{"deva": "श्रीलक्ष्मीरुवाच", "gloss": "Śrī Lakṣmī said"}],
        "दरिद्रोवाच": [{"deva": "दरिद्रोवाच", "gloss": "Daridra said"}],
        "मधुच्छन्दा उवाच": [{"deva": "मधुच्छन्दा", "gloss": "Madhucchandas"}, {"deva": "उवाच", "gloss": "said"}],
        "पैलूष उवाच": [{"deva": "पैलूष", "gloss": "Pailūṣa"}, {"deva": "उवाच", "gloss": "said"}],
        "कवष ऐलूषकवष उवाच": [{"deva": "कवष", "gloss": "Kavaṣa"}, {"deva": "ऐलूषकवष", "gloss": "descendant of Ilūṣa"}, {"deva": "उवाच", "gloss": "said"}],
        "मुनिगणा ऊचुः": [{"deva": "मुनिगणा", "gloss": "the hosts of sages"}, {"deva": "ऊचुः", "gloss": "said"}],
        "मह्युवाच": [{"deva": "मह्युवाच", "gloss": "Mahī said"}],
        "देवर्षय ऊचुः": [{"deva": "देवर्षय", "gloss": "the divine sages"}, {"deva": "ऊचुः", "gloss": "said"}],
        "रावण उवाच": [{"deva": "रावण", "gloss": "Rāvaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "आत्रेय्युवाच": [{"deva": "आत्रेय्युवाच", "gloss": "Ātreyī said"}],
        "ज्वलन उवाच": [{"deva": "ज्वलन", "gloss": "Jvalana"}, {"deva": "उवाच", "gloss": "said"}],
        "स्नुषोवाच": [{"deva": "स्नुषोवाच", "gloss": "The daughter-in-law said"}],
        "देवयान्युवाच": [{"deva": "देवयान्युवाच", "gloss": "Devayānī said"}],
        "पूरुरुवाच": [{"deva": "पूरुरुवाच", "gloss": "Pūru said"}],
        "गम्भीरातिगम्भीरे ऊचतुः": [{"deva": "गम्भीरातिगम्भीरे", "gloss": "Gambhīrā and Atigambhīrā"}, {"deva": "ऊचतुः", "gloss": "said"}],
        "गुरुरुवाच": [{"deva": "गुरुरुवाच", "gloss": "The guru said"}],
        "राम उवाच": [{"deva": "राम", "gloss": "Rāma"}, {"deva": "उवाच", "gloss": "said"}],
        "विभीषण उवाच": [{"deva": "विभीषण", "gloss": "Vibhīṣaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "आङ्गिरसा ऊचुः": [{"deva": "आङ्गिरसा", "gloss": "the Aṅgirasas"}, {"deva": "ऊचुः", "gloss": "said"}],
        "कद्रुरुवाच": [{"deva": "कद्रुरुवाच", "gloss": "Kadru said"}],
        "कद्रूरुवाच": [{"deva": "कद्रूरुवाच", "gloss": "Kadrū said"}],
        "बह्मोवाच": [{"deva": "बह्मोवाच", "gloss": "Brahmā said"}],
        "रह्मोवाच": [{"deva": "रह्मोवाच", "gloss": "Brahmā said"}],
        "विनतोवाच": [{"deva": "विनतोवाच", "gloss": "Vinatā said"}],
        "सर्पमातोवाच": [{"deva": "सर्पमातोवाच", "gloss": "The mother of serpents said"}],
        "सर्पा ऊचुः": [{"deva": "सर्पा", "gloss": "the serpents"}, {"deva": "ऊचुः", "gloss": "said"}],
        "मन्युरुवाच": [{"deva": "मन्युरुवाच", "gloss": "Manyu said"}],
        "जनार्दन उवाच": [{"deva": "जनार्दन", "gloss": "Janārdana"}, {"deva": "उवाच", "gloss": "said"}],
        "परशुरुवाच": [{"deva": "परशुरुवाच", "gloss": "Paraśu said"}],
        "शाकल्य उवाच": [{"deva": "शाकल्य", "gloss": "Śākalya"}, {"deva": "उवाच", "gloss": "said"}],
        "चिच्चिक उवाच": [{"deva": "चिच्चिक", "gloss": "Ciccika"}, {"deva": "उवाच", "gloss": "said"}],
        "विष्टिरुवाच": [{"deva": "विष्टिरुवाच", "gloss": "Viṣṭi said"}],
        "हर्षण उवाच": [{"deva": "हर्षण", "gloss": "Harṣaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "द्विज उवाच": [{"deva": "द्विज", "gloss": "the twice-born one"}, {"deva": "उवाच", "gloss": "said"}],
        "भार्योवाच": [{"deva": "भार्योवाच", "gloss": "The wife said"}],
        "राक्षस्युवाच": [{"deva": "राक्षस्युवाच", "gloss": "The rākṣasī said"}],
        "आदिकेश उवाच": [{"deva": "आदिकेश", "gloss": "Ādikeśa"}, {"deva": "उवाच", "gloss": "said"}],
        "वेद उवाच": [{"deva": "वेद", "gloss": "the Veda"}, {"deva": "उवाच", "gloss": "said"}],
        "विप्र उवाच": [{"deva": "विप्र", "gloss": "the brāhmaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "वैभीषणिरुवाच": [{"deva": "वैभीषणिरुवाच", "gloss": "Vaibhīṣaṇi said"}],
        "वैश्य उवाच": [{"deva": "वैश्य", "gloss": "the vaiśya"}, {"deva": "उवाच", "gloss": "said"}],
        "चित्रसेन उवाच": [{"deva": "चित्रसेन", "gloss": "Citrasena"}, {"deva": "उवाच", "gloss": "said"}],
        "प्रमतिपुत्र उवाच": [{"deva": "प्रमतिपुत्र", "gloss": "the son of Pramati"}, {"deva": "उवाच", "gloss": "said"}],
        "प्रमतिरुवाच": [{"deva": "प्रमतिरुवाच", "gloss": "Pramati said"}],
        "विश्वावसुरुवाच": [{"deva": "विश्वावसुरुवाच", "gloss": "Viśvāvasu said"}],
        "सुमति रुवाच": [{"deva": "सुमति", "gloss": "Sumati"}, {"deva": "रुवाच", "gloss": "said"}],
        "सिन्धुरुवाच": [{"deva": "सिन्धुरुवाच", "gloss": "Sindhu said"}],
        "विश्वरूप उवाच": [{"deva": "विश्वरूप", "gloss": "Viśvarūpa"}, {"deva": "उवाच", "gloss": "said"}],
        "गजवक्त्र उवाच": [{"deva": "गजवक्त्र", "gloss": "Gajavaktra"}, {"deva": "उवाच", "gloss": "said"}],
        "गणेश्वर उवाच": [{"deva": "गणेश्वर", "gloss": "Gaṇeśvara"}, {"deva": "उवाच", "gloss": "said"}],
        "धरण्युवाच": [{"deva": "धरण्युवाच", "gloss": "Dharaṇī said"}],
        "देवक्युवाच": [{"deva": "देवक्युवाच", "gloss": "Devakī said"}],
        "योगमायोवाच": [{"deva": "योगमायोवाच", "gloss": "Yogamāyā said"}],
        "वसुदेव उवाच": [{"deva": "वसुदेव", "gloss": "Vasudeva"}, {"deva": "उवाच", "gloss": "said"}],
        "कंस उवाच": [{"deva": "कंस", "gloss": "Kaṃsa"}, {"deva": "उवाच", "gloss": "said"}],
        "नन्दगोप उवाच": [{"deva": "नन्दगोप", "gloss": "Nandagopa"}, {"deva": "उवाच", "gloss": "said"}],
        "व्साय उवाच": [{"deva": "व्साय", "gloss": "Vyāsa"}, {"deva": "उवाच", "gloss": "said"}],
        "कालीय उवाच": [{"deva": "कालीय", "gloss": "Kāliya"}, {"deva": "उवाच", "gloss": "said"}],
        "गोपा ऊचुः": [{"deva": "गोपा", "gloss": "the cowherds"}, {"deva": "ऊचुः", "gloss": "said"}],
        "कृष्ण उवाच": [{"deva": "कृष्ण", "gloss": "Kṛṣṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "नन्द उवाच": [{"deva": "नन्द", "gloss": "Nanda"}, {"deva": "उवाच", "gloss": "said"}],
        "गोपार ऊचुः": [{"deva": "गोपार", "gloss": "the cowherds"}, {"deva": "ऊचुः", "gloss": "said"}],
        "गोविन्द उवाच": [{"deva": "गोविन्द", "gloss": "Govinda"}, {"deva": "उवाच", "gloss": "said"}],
        "अक्रूर उवाच": [{"deva": "अक्रूर", "gloss": "Akrūra"}, {"deva": "उवाच", "gloss": "said"}],
        "कुब्जोवाच": [{"deva": "कुब्जोवाच", "gloss": "Kubjā said"}],
        "स्त्रिय ऊचुः": [{"deva": "स्त्रिय", "gloss": "the women"}, {"deva": "ऊचुः", "gloss": "said"}],
        "प्रद्युम्न उवाच": [{"deva": "प्रद्युम्न", "gloss": "Pradyumna"}, {"deva": "उवाच", "gloss": "said"}],
        "रुक्मिण्युवाच": [{"deva": "रुक्मिण्युवाच", "gloss": "Rukmiṇī said"}],
        "कलिङ्गादय ऊचुः": [{"deva": "कलिङ्गादय", "gloss": "the Kāliṅgas and others"}, {"deva": "ऊचुः", "gloss": "said"}],
        "रुक्म्युवाच": [{"deva": "रुक्म्युवाच", "gloss": "Rukmī said"}],
        "वनपाला ऊचुः": [{"deva": "वनपाला", "gloss": "the forest guards"}, {"deva": "ऊचुः", "gloss": "said"}],
        "सत्यभामोवाच": [{"deva": "सत्यभामोवाच", "gloss": "Satyabhāmā said"}],
        "उषोवाच": [{"deva": "उषोवाच", "gloss": "Uṣā said"}],
        "गौर्युवाच": [{"deva": "गौर्युवाच", "gloss": "Gaurī said"}],
        "बाण उवाच": [{"deva": "बाण", "gloss": "Bāṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "रुद्र उवाच": [{"deva": "रुद्र", "gloss": "Rudra"}, {"deva": "उवाच", "gloss": "said"}],
        "जना ऊचुः": [{"deva": "जना", "gloss": "the people"}, {"deva": "ऊचुः", "gloss": "said"}],
        "दूत उवाच": [{"deva": "दूत", "gloss": "the messenger"}, {"deva": "उवाच", "gloss": "said"}],
        "कौरवा ऊचुः": [{"deva": "कौरवा", "gloss": "the Kauravas"}, {"deva": "ऊचुः", "gloss": "said"}],
        "बलदेव उवाच": [{"deva": "बलदेव", "gloss": "Baladeva"}, {"deva": "उवाच", "gloss": "said"}],
        "उद्धव उवाच": [{"deva": "उद्धव", "gloss": "Uddhava"}, {"deva": "उवाच", "gloss": "said"}],
        "कुमारा ऊचुः": [{"deva": "कुमारा", "gloss": "the youths"}, {"deva": "ऊचुः", "gloss": "said"}],
        "अपसरस ऊचुः": [{"deva": "अपसरस", "gloss": "the apsarases"}, {"deva": "ऊचुः", "gloss": "said"}],
        "अर्जुन उवाच": [{"deva": "अर्जुन", "gloss": "Arjuna"}, {"deva": "उवाच", "gloss": "said"}],
        "अष्टावक्र उवाच": [{"deva": "अष्टावक्र", "gloss": "Aṣṭāvakra"}, {"deva": "उवाच", "gloss": "said"}],
        "आभीरा ऊचुः": [{"deva": "आभीरा", "gloss": "the Ābhīras"}, {"deva": "ऊचुः", "gloss": "said"}],
        "वासुदेव उवाच": [{"deva": "वासुदेव", "gloss": "Vāsudeva"}, {"deva": "उवाच", "gloss": "said"}],
        "हिरण्यकशिपुरुवाच": [{"deva": "हिरण्यकशिपुरुवाच", "gloss": "Hiraṇyakaśipu said"}],
        "चित्रगुप्त उवाच": [{"deva": "चित्रगुप्त", "gloss": "Citragupta"}, {"deva": "उवाच", "gloss": "said"}],
        "यमदूता ऊचुः": [{"deva": "यमदूता", "gloss": "the messengers of Yama"}, {"deva": "ऊचुः", "gloss": "said"}],
        "यम्या ऊचुः": [{"deva": "यम्या", "gloss": "the female attendants of Yama"}, {"deva": "ऊचुः", "gloss": "said"}],
        "उमोवाच": [{"deva": "उमोवाच", "gloss": "Umā said"}],
        "महेश्वर उवाच": [{"deva": "महेश्वर", "gloss": "Maheśvara"}, {"deva": "उवाच", "gloss": "said"}],
        "उर्वश्युवाच": [{"deva": "उर्वश्युवाच", "gloss": "Urvaśī said"}],
        "ब्रह्मराक्षस उवाच": [{"deva": "ब्रह्मराक्षस", "gloss": "the Brahma-rākṣasa"}, {"deva": "उवाच", "gloss": "said"}],
        "मातङ्ग उवाच": [{"deva": "मातङ्ग", "gloss": "Mātaṅga"}, {"deva": "उवाच", "gloss": "said"}],
        "मूर्खब्राह्मण उवाच": [{"deva": "मूर्खब्राह्मण", "gloss": "the foolish brāhmaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "व्यास् उवाच": [{"deva": "व्यास्", "gloss": "Vyāsa"}, {"deva": "उवाच", "gloss": "said"}],
        "करालजनक उवाच": [{"deva": "करालजनक", "gloss": "Karāla and Janaka"}, {"deva": "उवाच", "gloss": "said"}],
        "लोमर्हषण उवाच": [{"deva": "लोमर्हषण", "gloss": "Lomaharṣaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "सत्युवाच": [{"deva": "सत्युवाच", "gloss": "Satya said"}],
        "दधीचिरुवाच": [{"deva": "दधीचिरुवाच", "gloss": "Dadhīci said"}],
        "वीरभद्र उवाच": [{"deva": "वीरभद्र", "gloss": "Vīrabhadra"}, {"deva": "उवाच", "gloss": "said"}],
        "गोसुरा ऊचुः": [{"deva": "गोसुरा", "gloss": "the Gosuras"}, {"deva": "ऊचुः", "gloss": "said"}],
        "चन्द्र उवाच": [{"deva": "चन्द्र", "gloss": "Candra"}, {"deva": "उवाच", "gloss": "said"}],
        "पिप्पलाद उवाच": [{"deva": "पिप्पलाद", "gloss": "Pippalāda"}, {"deva": "उवाच", "gloss": "said"}],
        "पिप्पालाद उवाच": [{"deva": "पिप्पालाद", "gloss": "Pippālāda"}, {"deva": "उवाच", "gloss": "said"}],
        "प्रतिथेय्युवाच": [{"deva": "प्रतिथेय्युवाच", "gloss": "Pratitheyi said"}],
        "प्रातिथेय्युवाच": [{"deva": "प्रातिथेय्युवाच", "gloss": "Prātitheyi said"}],
        "व़डवोवाच": [{"deva": "व़डवोवाच", "gloss": "Vaḍavā said"}],
        "वृक्षा ऊचुः": [{"deva": "वृक्षा", "gloss": "the trees"}, {"deva": "ऊचुः", "gloss": "said"}],
        "सोम उवाच": [{"deva": "सोम", "gloss": "Soma"}, {"deva": "उवाच", "gloss": "said"}],
        "सौरिरुवाच": [{"deva": "सौरिरुवाच", "gloss": "Sauri said"}],
        "आकाशवाण्युवाच": [{"deva": "आकाशवाण्युवाच", "gloss": "The celestial voice said"}],
        "कैकेय्युवाच": [{"deva": "कैकेय्युवाच", "gloss": "Kaikeyī said"}],
        "दशरथ उवाच": [{"deva": "दशरथ", "gloss": "Daśaratha"}, {"deva": "उवाच", "gloss": "said"}],
        "यमकिंकरा ऊचुः": [{"deva": "यमकिंकरा", "gloss": "the servants of Yama"}, {"deva": "ऊचुः", "gloss": "said"}],
        "यमदूत उवाच": [{"deva": "यमदूत", "gloss": "the messenger of Yama"}, {"deva": "उवाच", "gloss": "said"}],
        "लक्ष्मण उवाच": [{"deva": "लक्ष्मण", "gloss": "Lakṣmaṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "वायुरुवाच": [{"deva": "वायुरुवाच", "gloss": "Vāyu said"}],
        "वृद्धावूचतुः": [{"deva": "वृद्धावूचतुः", "gloss": "The two elders said"}],
        "सीतारामलक्ष्मणा ऊचुः": [{"deva": "सीतारामलक्ष्मणा", "gloss": "Sītā, Rāma, and Lakṣmaṇa"}, {"deva": "ऊचुः", "gloss": "said"}],
        "सीतोवाच": [{"deva": "सीतोवाच", "gloss": "Sītā said"}],
        "कण्डुरुवाच": [{"deva": "कण्डुरुवाच", "gloss": "Kaṇḍu said"}],
        "प्रम्लोचोवाच": [{"deva": "प्रम्लोचोवाच", "gloss": "Pramlocā said"}],
        "मुनिरुवाच": [{"deva": "मुनिरुवाच", "gloss": "The sage said"}],
        "मुनिपुत्र उवाच": [{"deva": "मुनिपुत्र", "gloss": "the sage's son"}, {"deva": "उवाच", "gloss": "said"}],
        "मातापितरावूचतुः": [{"deva": "मातापितरावूचतुः", "gloss": "The mother and father said"}],
        "द्विविद उवाच": [{"deva": "द्विविद", "gloss": "Dvivida"}, {"deva": "उवाच", "gloss": "said"}],
        "धात्र्युवाच": [{"deva": "धात्र्युवाच", "gloss": "Dhātrī said"}],
        "नुनय ऊचुः": [{"deva": "नुनय", "gloss": "the sages"}, {"deva": "ऊचुः", "gloss": "said"}],
        "व्यास उवाच": [{"deva": "व्यास", "gloss": "Vyāsa"}, {"deva": "उवाच", "gloss": "said"}],
        "श्रीकृष्ण उवाच": [{"deva": "श्रीकृष्ण", "gloss": "Śrī Kṛṣṇa"}, {"deva": "उवाच", "gloss": "said"}],
        "बलराम उवाच": [{"deva": "बलराम", "gloss": "Balarāma"}, {"deva": "उवाच", "gloss": "said"}],
        "ब्रह्मोवाच": [{"deva": "ब्रह्मोवाच", "gloss": "Brahmā said"}],
        "मित्र उवाच": [{"deva": "मित्र", "gloss": "Mitra"}, {"deva": "उवाच", "gloss": "said"}],
        "छायोवाच": [{"deva": "छायोवाच", "gloss": "Chāyā said"}],
        "अदितिरुवाच": [{"deva": "अदितिरुवाच", "gloss": "Aditi said"}],
        "कश्यप उवाच": [{"deva": "कश्यप", "gloss": "Kaśyapa"}, {"deva": "उवाच", "gloss": "said"}],
        "वागुवाच": [{"deva": "वागुवाच", "gloss": "Vāc said"}],
        "यम उवाच": [{"deva": "यम", "gloss": "Yama"}, {"deva": "उवाच", "gloss": "said"}],
        "रविरुवाच": [{"deva": "रविरुवाच", "gloss": "Ravi said"}],
        "विश्वकर्मोवाच": [{"deva": "विश्वकर्मोवाच", "gloss": "Viśvakarman said"}],
        "देवा ऊचुः": [{"deva": "देवा", "gloss": "the gods"}, {"deva": "ऊचुः", "gloss": "said"}],
        "बृहस्पतिरुवाच": [{"deva": "बृहस्पतिरुवाच", "gloss": "Bṛhaspati said"}],
        "देव्युवाच": [{"deva": "देव्युवाच", "gloss": "The goddess said"}],
        "ग्राह उवाच": [{"deva": "ग्राह", "gloss": "Grāha"}, {"deva": "उवाच", "gloss": "said"}],
        "शिव उवाच": [{"deva": "शिव", "gloss": "Śiva"}, {"deva": "उवाच", "gloss": "said"}],
        "बलिरुवाच": [{"deva": "बलिरुवाच", "gloss": "Bali said"}],
        "शुक्र उवाच": [{"deva": "शुक्र", "gloss": "Śukra"}, {"deva": "उवाच", "gloss": "said"}],
        "भगवानुवाच": [{"deva": "भगवानुवाच", "gloss": "The Lord said"}],
        "गौतम उवाच": [{"deva": "गौतम", "gloss": "Gautama"}, {"deva": "उवाच", "gloss": "said"}],
        "गौतम् उवाच": [{"deva": "गौतम्", "gloss": "Gautama"}, {"deva": "उवाच", "gloss": "said"}],
        "ईश्वर उवाच": [{"deva": "ईश्वर", "gloss": "Īśvara"}, {"deva": "उवाच", "gloss": "said"}],
        "गङ्गोवाच": [{"deva": "गङ्गोवाच", "gloss": "Gaṅgā said"}],
        "विनायक उवाच": [{"deva": "विनायक", "gloss": "Vināyaka"}, {"deva": "उवाच", "gloss": "said"}],
        "ब्राह्मणा ऊचुः": [{"deva": "ब्राह्मणा", "gloss": "the brāhmaṇas"}, {"deva": "ऊचुः", "gloss": "said"}],
        "विघ्नराज उवाच": [{"deva": "विघ्नराज", "gloss": "Vighnarāja"}, {"deva": "उवाच", "gloss": "said"}],
        "गणाधिप उवाच": [{"deva": "गणाधिप", "gloss": "Gaṇādhipa"}, {"deva": "उवाच", "gloss": "said"}],
        "शैलेन्द्र उवाच": [{"deva": "शैलेन्द्र", "gloss": "Śailendra"}, {"deva": "उवाच", "gloss": "said"}],
        "बाल उवाच": [{"deva": "बाल", "gloss": "Bāla"}, {"deva": "उवाच", "gloss": "said"}],
        "पार्वत्युवाच": [{"deva": "पार्वत्युवाच", "gloss": "Pārvatī said"}],
        "हिमवानुवाच": [{"deva": "हिमवानुवाच", "gloss": "Himavān said"}],
        "श्रीशङ्कर उवाच": [{"deva": "श्रीशङ्कर", "gloss": "Śrī Śaṅkara"}, {"deva": "उवाच", "gloss": "said"}],
        "देव ऊचुः": [{"deva": "देव", "gloss": "the gods"}, {"deva": "ऊचुः", "gloss": "said"}],
        "मेनोवाच": [{"deva": "मेनोवाच", "gloss": "Menā said"}],
        "देव उवाच": [{"deva": "देव", "gloss": "the god"}, {"deva": "उवाच", "gloss": "said"}],
        "उमामहेश्वरावूचतुः": [{"deva": "उमामहेश्वरावूचतुः", "gloss": "Umā and Maheśvara said"}],
        "दक्ष उवाच": [{"deva": "दक्ष", "gloss": "Dakṣa"}, {"deva": "उवाच", "gloss": "said"}],
        "श्रीभगवानुवाच": [{"deva": "श्रीभगवानुवाच", "gloss": "The Blessed Lord said"}],
        "श्रीशिव उवाच": [{"deva": "श्रीशिव", "gloss": "Śrī Śiva"}, {"deva": "उवाच", "gloss": "said"}],
        "श्रीरुवाच": [{"deva": "श्रीरुवाच", "gloss": "Śrī said"}],
        "धर्मराज उवाच": [{"deva": "धर्मराज", "gloss": "Dharmarāja"}, {"deva": "उवाच", "gloss": "said"}],
        "ब्रहमोवाच": [{"deva": "ब्रहमोवाच", "gloss": "Brahmā said"}],
        "विष्णुरुवाच": [{"deva": "विष्णुरुवाच", "gloss": "Viṣṇu said"}],
        "इन्द्रद्युम्न उवाच": [{"deva": "इन्द्रद्युम्न", "gloss": "Indradyumna"}, {"deva": "उवाच", "gloss": "said"}],
        "मार्कण्डेय उवाच": [{"deva": "मार्कण्डेय", "gloss": "Mārkaṇḍeya"}, {"deva": "उवाच", "gloss": "said"}],
        "ब्रहोवाच": [{"deva": "ब्रहोवाच", "gloss": "Brahmā said"}],
        "श्वेत उवाच": [{"deva": "श्वेत", "gloss": "Śveta"}, {"deva": "उवाच", "gloss": "said"}],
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

    colophon_html = (
        _brahma_reading_unit(
            "Colophon",
            source["colophon"],
            view["colophon_translation"],
            view["colophon_words"],
        )
        if source["colophon"]
        else ""
    )
    canonical = "https://hinduismlibrary.github.io" + _url("brahma-purana", f"chapter-{chapter}")
    deva_title = escape(work["sanskritTitleDeva"])
    nav_links = [
        f'<a href="{escape(_url("brahma-purana", "english-translation"), quote=True)}">Brahma Purāṇa contents</a>'
    ]
    if view["previous"]:
        previous_href = escape(
            _url("brahma-purana", f"chapter-{view['previous']}"), quote=True
        )
        nav_links.append(f'<a href="{previous_href}">← Chapter {view["previous"]}</a>')
    if view["next"]:
        next_href = escape(_url("brahma-purana", f"chapter-{view['next']}"), quote=True)
        nav_links.append(f'<a href="{next_href}">Chapter {view["next"]} →</a>')
    return f'''<!doctype html>
<html lang="en" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>Brahma Purāṇa — Chapter {chapter} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-brahma-chapter-page">
  <main class="site-main"><article class="hp-home library-brahma-reader">
    <header class="hp-home-header">
      <p class="library-back">{" · ".join(nav_links)}</p>
      <h1 class="hp-home-title">{deva_title} — Chapter {chapter}</h1>
      <p class="library-brahma-chapter-title" lang="sa-Deva">{escape(view["heading_deva"])}</p>
      <p class="library-brahma-chapter-subtitle" lang="en">{escape(view["subtitle"])}</p>
    </header>
    <section class="library-brahma-content" aria-label="Chapter {chapter} text">
      {''.join(verse_html)}
      {colophon_html}
    </section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _brahma_purana_chapter_one_page(work: dict) -> str:
    """Backward-compatible wrapper for the chapter 1 reader page."""
    return _brahma_purana_chapter_page(work, 1)


_SMRITI_READINGS_DIR = ROOT / "Scriptures/Data/SmritiReadings"


def _smriti_source_record(work_id: str) -> dict | None:
    path = _SMRITI_READINGS_DIR / f"{work_id}-source.json"
    if not path.is_file():
        return None
    return _read_json(str(path))


def _smriti_chapter_records(work_id: str) -> list[tuple[int, dict, dict]]:
    source = _smriti_source_record(work_id)
    if not source:
        return []
    records: list[tuple[int, dict, dict]] = []
    for chapter in source.get("chapters") or []:
        number = int(chapter.get("number", 0))
        reading_path = _SMRITI_READINGS_DIR / f"{work_id}-chapter-{number}-reading.json"
        if not reading_path.is_file():
            continue
        records.append((number, chapter, _read_json(str(reading_path))))
    return records


def _smriti_reader_page(work: dict, chapter: dict, reading: dict, previous: int | None, following: int | None, *, single_chapter: bool = False) -> str:
    work_id = work["id"]
    number = int(chapter["number"])
    source_verses = {str(item["number"]): item for item in chapter.get("verses") or []}
    readings = {str(item.get("number", "")): item for item in reading.get("verses") or []}
    if len(source_verses) != len(readings):
        raise RuntimeError(f"{work_id} chapter {number} reading count differs from source verses.")
    verse_html = []
    for item in chapter.get("verses") or []:
        label = str(item["number"])
        record = readings.get(label)
        if not record or not str(record.get("translation", "")).strip():
            raise RuntimeError(f"{work_id} {label} has no English translation.")
        verse_html.append(
            _brahma_reading_unit(
                label,
                str(item["deva"]),
                str(record["translation"]),
                list(record.get("words") or []),
            )
        )
    canonical_path = "english-translation" if single_chapter else f"english-translation/chapter-{number}"
    canonical = "https://hinduismlibrary.github.io" + _url(work_id, canonical_path)
    title = escape(work["title"])
    deva_title = escape(work["sanskritTitleDeva"])
    browser_title = f"{title} — English translation" if single_chapter else f"{title} — Chapter {number}"
    page_h1 = f"{title} — English translation" if single_chapter else f"{deva_title} — Chapter {number}"
    heading = escape(str(chapter.get("heading_deva") or f"Chapter {number}"))
    topic = str(chapter.get("topic") or "").strip()
    subtitle = escape(topic or str(chapter.get("subtitle") or f"Chapter {number}"))
    if single_chapter:
        nav_links = [f'<a href="{escape(_url(work_id), quote=True)}">{title}</a>']
    else:
        nav_links = [f'<a href="{escape(_url(work_id, "english-translation"), quote=True)}">{title} contents</a>']
        if previous is not None:
            nav_links.append(
                f'<a href="{escape(_url(work_id, f"english-translation/chapter-{previous}"), quote=True)}">← Chapter {previous}</a>'
            )
        if following is not None:
            nav_links.append(
                f'<a href="{escape(_url(work_id, f"english-translation/chapter-{following}"), quote=True)}">Chapter {following} →</a>'
            )
    return f'''<!doctype html>
<html lang="en" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{browser_title} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-brahma-chapter-page">
  <main class="site-main"><article class="hp-home library-brahma-reader">
    <header class="hp-home-header">
      <p class="library-back">{" · ".join(nav_links)}</p>
      <h1 class="hp-home-title">{page_h1}</h1>
      {"" if single_chapter else f'<p class="library-brahma-chapter-title" lang="sa-Deva">{heading}</p>'}
      {"" if single_chapter else f'<p class="library-brahma-chapter-subtitle" lang="en">{subtitle}</p>'}
    </header>
    <section class="library-brahma-content" aria-label="Chapter {number} text">
      {''.join(verse_html)}
    </section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _smriti_reader_index_page(work: dict, records: list[tuple[int, dict, dict]]) -> str:
    work_id = work["id"]
    canonical = "https://hinduismlibrary.github.io" + _url(work_id, "english-translation")
    title = escape(work["title"])
    def chapter_label(number: int, chapter: dict) -> str:
        topic = str(chapter.get("topic") or "").strip()
        if topic:
            return f"Chapter {number} — {escape(topic)}"
        return f"Chapter {number}"

    links = "".join(
        f'<li id="{escape(work_id)}-contents-chapter-{number}"><a class="library-unit-link" href="{escape(_url(work_id, f"english-translation/chapter-{number}"), quote=True)}">'
        f'{chapter_label(number, chapter)}'
        + "</a></li>"
        for number, chapter, _ in records
    )
    return f'''<!doctype html>
<html lang="en" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{title} — English translation | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page" data-chapter-count="{len(records)}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(_url(work_id), quote=True)}">{title}</a></p>
      <h1 class="hp-home-title">{title} — English translation</h1>
    </header>
    <section class="hp-panel library-edition-contents" id="contents"><h2 class="hp-section-title">Chapters</h2><ul class="hp-link-list catalog-grid-list library-unit-list">{links}</ul></section>
  </article></main>
  <script>
  (function () {{
    var m = location.hash.match(/^#([a-z0-9-]+)-contents-chapter-([0-9]+)$/);
    if (m && m[1] === {json.dumps(work_id)}) {{
      location.replace(location.pathname + "chapter-" + m[2] + "/");
    }}
  }})();
  </script>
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
        and edition["id"] in _BRAHMA_SUTRA_PADA_EDITIONS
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
        bhaga_match = re.search(r"madhyamaparvan-bhaga-(\d+)-chapter-(\d+)", unit_id)
        if bhaga_match:
            source_prefix = 1 + int(bhaga_match.group(1))
            return pages.get(f"{source_prefix}.{int(bhaga_match.group(2))}")
        khanda_match = re.search(r"pratisargaparvan-khanda-(\d+)-chapter-(\d+)", unit_id)
        if khanda_match:
            source_prefix = 4 + int(khanda_match.group(1))
            return pages.get(f"{source_prefix}.{int(khanda_match.group(2))}")
        uttara_match = re.search(r"uttarparvan-chapter-(\d+)", unit_id)
        if uttara_match:
            return pages.get(f"9.{int(uttara_match.group(1))}")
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
        if parvan and unit_id.endswith(f"{parvan}-entry"):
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


@lru_cache(maxsize=64)
def _purana_chapter_records(work_id: str) -> tuple[dict, ...]:
    work = _purana_chapter_index_data().get("works", {}).get(work_id) or {}
    return tuple(work.get("chapters") or [])


@lru_cache(maxsize=128)
def _purana_commentary_data(work_id: str, commentary_id: str) -> dict:
    path = ROOT / "Scriptures/Data/PuranaCommentaries" / work_id / f"{commentary_id}.json.gz"
    if not path.is_file():
        return {}
    try:
        return json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
    except (OSError, ValueError, gzip.BadGzipFile):
        return {}


@lru_cache(maxsize=16)
def _purana_commentary_verse_roots(work_id: str) -> dict:
    path = ROOT / "Scriptures/Data/PuranaCommentaryVerses" / f"{work_id}.json.gz"
    if not path.is_file():
        return {}
    try:
        data = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
        return data.get("chapters") or {}
    except (OSError, ValueError, gzip.BadGzipFile):
        return {}


def _purana_verse_range(value: str) -> tuple[int, int] | None:
    value = str(value or "").strip()
    if "-" in value:
        first, last = value.split("-", 1)
        if first.isdigit() and last.isdigit():
            return int(first), int(last)
        return None
    if value.isdigit():
        return int(value), int(value)
    return None


def _purana_display_line(line: str) -> str:
    line = str(line or "").strip()
    if not line:
        return ""
    line = line.replace("।।", "॥")
    line = re.sub(r"\s*([।॥]+)\s*", r" \1 ", line)
    line = re.sub(r"([\u0900-\u0965])([०-९0-9]+)(?=\s*[।॥])", r"\1 \2", line)
    line = re.sub(r"[ \t]{2,}", " ", line).strip()
    return line


def _purana_lines_html(text: str, *, line_class: str = "library-purana-line") -> str:
    chunks: list[str] = []
    for raw_line in str(text or "").replace("\r", "").splitlines():
        line = _purana_display_line(raw_line)
        if not line:
            if chunks:
                chunks.append(
                    f'<span class="{line_class} library-purana-line-gap" '
                    'aria-hidden="true"></span>'
                )
            continue
        chunks.append(
            f'<span class="{line_class}" lang="sa-Deva">{escape(line)}</span>'
        )
    return "".join(chunks)


def _purana_line_ends_verse(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if re.search(
        r"(?:॥|।)\s*[०-९0-9]+(?:\s*[-–]\s*[०-९0-9]+)?\s*(?:॥|।)?\s*$",
        stripped,
    ):
        return True
    if re.search(r"[०-९0-9]+\s*[।॥]\s*$", stripped):
        return True
    if re.search(r"[ \t]+[०-९0-9]+(?:\s*[-–]\s*[०-९0-9]+)?\s*$", stripped):
        return True
    return False


def _purana_root_chapter_html(
    text: str, *, class_name: str = "library-purana-chapter-text"
) -> str:
    blocks: list[str] = []
    current: list[str] = []
    for raw_line in str(text or "").replace("\r", "").splitlines():
        if not raw_line.strip():
            continue
        current.append(raw_line.rstrip())
        if _purana_line_ends_verse(raw_line):
            blocks.append("\n".join(current))
            current = []
    if current:
        blocks.append("\n".join(current))
    if not blocks:
        return ""
    body = "".join(
        '<div class="library-purana-verse">'
        + _purana_lines_html(block)
        + "</div>"
        for block in blocks
    )
    return f'<div class="{class_name}" lang="sa-Deva">{body}</div>'


def _purana_bhashya_paragraphs_html(text: str) -> str:
    paragraphs = [
        item.strip()
        for item in re.split(r"\n\s*\n+", str(text or "").strip())
        if item.strip()
    ]
    return "".join(
        f'<p class="library-purana-bhashya" lang="sa-Deva">{escape(item)}</p>'
        for item in paragraphs
    )


def _purana_commentary_paired_html(
    work_id: str,
    commentary_id: str,
    chapter_key: str,
    entry: dict,
) -> str:
    units = list(entry.get("units") or [])
    roots = list(_purana_commentary_verse_roots(work_id).get(str(chapter_key), []))
    if not units:
        text = str(entry.get("text", "")).strip()
        if not text:
            return (
                '<p class="library-source-gap" lang="sa-Deva">'
                "अस्याध्यायस्य व्याख्यापाठः अस्मिन् उपलब्धस्रोतविन्यासे नास्ति ।</p>"
            )
        return (
            '<div class="library-purana-commentary-text" lang="sa-Deva" '
            f'data-commentary-id="{escape(commentary_id, quote=True)}">'
            + _purana_bhashya_paragraphs_html(text)
            + "</div>"
        )

    ordered_roots: list[tuple[tuple[int, int], dict]] = []
    for root in roots:
        parsed = _purana_verse_range(str(root.get("verse", "")))
        if parsed:
            ordered_roots.append((parsed, root))
    ordered_roots.sort(key=lambda item: item[0])

    unit_for_number: dict[int, int] = {}
    for index, unit in enumerate(units):
        parsed = _purana_verse_range(str(unit.get("verse", "")))
        if not parsed:
            continue
        for number in range(parsed[0], parsed[1] + 1):
            unit_for_number.setdefault(number, index)

    emitted_units: set[int] = set()
    covered_numbers: set[int] = set()
    articles: list[str] = []

    def root_text_for_range(first: int, last: int) -> str:
        pieces: list[str] = []
        for (root_first, root_last), root in ordered_roots:
            if root_first > last or root_last < first:
                continue
            pieces.append(str(root.get("text", "")))
        return "\n\n".join(pieces).strip()

    for (root_first, root_last), root in ordered_roots:
        if root_first in covered_numbers and root_last in covered_numbers:
            continue
        unit_index = unit_for_number.get(root_first)
        if unit_index is None:
            for number in range(root_first, root_last + 1):
                if number in unit_for_number:
                    unit_index = unit_for_number[number]
                    break
        if unit_index is not None and unit_index not in emitted_units:
            unit = units[unit_index]
            parsed = _purana_verse_range(str(unit.get("verse", "")))
            if parsed:
                first, last = parsed
                root_text = root_text_for_range(first, last)
                if not root_text:
                    root_text = str(root.get("text", ""))
                bhashya = _purana_bhashya_paragraphs_html(str(unit.get("text", "")))
                if root_text:
                    articles.append(
                        f'<article class="library-purana-verse-unit" '
                        f'data-verse="{escape(str(unit.get("verse", "")), quote=True)}">'
                        '<div class="library-purana-root-verse" lang="sa-Deva">'
                        + _purana_lines_html(root_text)
                        + "</div>"
                        + bhashya
                        + "</article>"
                    )
                covered_numbers.update(range(first, last + 1))
                emitted_units.add(unit_index)
                continue
        root_text = str(root.get("text", ""))
        if root_text:
            articles.append(
                f'<article class="library-purana-verse-unit" '
                f'data-verse="{escape(str(root.get("verse", "")), quote=True)}">'
                '<div class="library-purana-root-verse" lang="sa-Deva">'
                + _purana_lines_html(root_text)
                + '</div><p class="library-source-gap" lang="sa-Deva">'
                "अस्य श्लोकस्य व्याख्या अस्मिन् उपलब्धस्रोतविन्यासे नास्ति ।"
                "</p></article>"
            )
        covered_numbers.update(range(root_first, root_last + 1))
    return (
        '<div class="library-purana-commentary-text" lang="sa-Deva" '
        f'data-commentary-id="{escape(commentary_id, quote=True)}">'
        + "".join(articles)
        + "</div>"
    )


@lru_cache(maxsize=32768)
def _purana_chapter_key_for_unit(work_id: str, label: str, unit_id: str) -> str:
    record = _wikisource_record(
        {"id": work_id}, {"id": "sanskrit-text"}, label, unit_id
    )
    source_file = str((record or {}).get("file", ""))
    if source_file:
        matches = [
            chapter for chapter in _purana_chapter_records(work_id)
            if chapter.get("source_file") == source_file
        ]
        if len(matches) == 1:
            return str(matches[0].get("source_key") or "")
        if matches:
            numbers = [int(value) for value in re.findall(r"\d+", label)]
            if numbers:
                for chapter in matches:
                    if str(chapter.get("native_number")) == str(numbers[-1]):
                        return str(chapter.get("source_key") or "")
            return str(matches[0].get("source_key") or "")
    if work_id == "visnu-purana":
        book_match = re.search(r"Book\s+([IVXLCDM]+|\d+)", label, re.IGNORECASE)
        chapter_match = re.search(r"Chapter\s+([IVXLCDM]+|\d+)", label, re.IGNORECASE)
        if book_match and chapter_match:
            book = int(book_match.group(1)) if book_match.group(1).isdigit() else _roman_number(book_match.group(1).upper())
            chapter = int(chapter_match.group(1)) if chapter_match.group(1).isdigit() else _roman_number(chapter_match.group(1).upper())
            if book and chapter:
                return f"{book}.{chapter}"
    return ""


def _purana_commentary_html(work_id: str, commentary_id: str, chapter_key: str) -> str:
    data = _purana_commentary_data(work_id, commentary_id)
    if not data:
        return ""
    entry = (data.get("chapters") or {}).get(str(chapter_key or ""))
    if not entry or not str(entry.get("text", "")).strip():
        return (
            '<p class="library-source-gap" lang="sa-Deva">'
            'अस्याध्यायस्य व्याख्यापाठः अस्मिन् उपलब्धस्रोतविन्यासे नास्ति ।</p>'
        )
    return _purana_commentary_paired_html(
        work_id, commentary_id, str(chapter_key or ""), entry
    )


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
        if edition["kind"] == "sanskrit-bhashya" and commentary_id in {"desika", "hanumat"}:
            data = _gita_local_bhashya_data(commentary_id)
            by_chapter = data.get("chapters") or {}
            chapters = [chapter] if chapter is not None else list(range(1, 19))
            rendered = []
            for number in chapters:
                verses = _gita_chapter_verses(number)
                chapter_map = by_chapter.get(str(number)) or {}
                groups = []
                for verse in verses:
                    label = _gita_verse_number(verse)
                    text = str(chapter_map.get(label) or "").strip()
                    if text:
                        groups.append(((label,), text))
                heading = (
                    f'<h3 class="library-gita-chapter-title" lang="sa-Deva">{_gita_sanskrit_chapter_title(number)}</h3>'
                    if chapter is None else ""
                )
                rendered.append(heading + _gita_grouped_commentary_html(verses, groups))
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

    if work_id in _PURANA_WORK_IDS and edition.get("kind") == "sanskrit-bhashya":
        commentary_id = (edition.get("commentary") or {}).get("id", "")
        if commentary_id and _purana_commentary_data(work_id, commentary_id):
            chapter_key = _purana_chapter_key_for_unit(work_id, label, unit_id)
            return _purana_commentary_html(work_id, commentary_id, chapter_key)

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
    # Gītārthasaṅgraha, not a verse-by-verse commentary on the Gītā;
    # Desika's Rakṣā is its 32-stanza commentary.
    if commentary_id in {"yamuna", "desika-raksha"}:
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
        commentary_id = (edition.get("commentary") or {}).get("id")
        if edition["kind"] == "sanskrit-bhashya" and commentary_id == "sridhara":
            return "https://github.com/vishvAsa/mahAbhAratam/tree/8cd4d2bb95c93b9fa056f667a9faa11869cacbc5/vyAsaH/shlokashaH/bhagavad-gItA-parva/sarva-prastutiH"
        if edition["kind"] == "sanskrit-bhashya" and commentary_id in {"desika", "hanumat"}:
            return "https://github.com/vishvAsa/mahAbhAratam/tree/a9c297444dae0f25cbe528f18cce6e0f6ce82c9d/vyAsaH/shlokashaH/bhagavad-gItA-parva/sarva-prastutiH"
        if edition["kind"] == "sanskrit-bhashya" and commentary_id == "desika-raksha":
            return "https://github.com/vishvAsa/mahAbhAratam/blob/a9c297444dae0f25cbe528f18cce6e0f6ce82c9d/vyAsaH/shlokashaH/bhagavad-gItA-parva/meta/yAmuna-gItArtha-sangrahaH/sarva-prastutiH.md"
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


_GITA_LOCAL_BHASHYA_FILES = {
    "desika": "GitaBhashyas/desika-tatparya-candrika.json",
    "hanumat": "GitaBhashyas/hanumat-paisacha-bhashya.json",
    "desika-raksha": "GitaBhashyas/desika-raksha.json",
}


@lru_cache(maxsize=8)
def _gita_local_bhashya_data(commentary_id: str) -> dict:
    relative = _GITA_LOCAL_BHASHYA_FILES.get(commentary_id)
    if not relative:
        return {}
    path = ROOT / "Scriptures/Data" / relative
    if not path.is_file():
        raise RuntimeError(f"Missing local Gītā commentary source: {relative}")
    return _read_json(str(path))


@lru_cache(maxsize=1)
def _gita_raksha_data() -> dict:
    data = _gita_local_bhashya_data("desika-raksha")
    stanzas = data.get("stanzas") or {}
    if sorted(stanzas, key=lambda value: int(value)) != [str(number) for number in range(1, 33)]:
        raise RuntimeError("Gītārthasaṅgraha-rakṣā source must contain stanzas 1–32")
    return data


def _gita_raksha_contents_page(canonical: str, edition: dict) -> str:
    """Link the 32 Yāmuna stanzas to the Gītārthasaṅgraha-rakṣā reader."""
    reader_href = f"{BASE}/bhagavad-gita/{edition['id']}/chapters/chapter-1/"
    items = "".join(
        f'<li><a class="library-unit-link" lang="sa-Deva" href="{reader_href}#verse-{number}">श्लोकः {_deva_number(number)}</a></li>'
        for number in range(1, 33)
    )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>गीतार्थसङ्ग्रहरक्षा — विषयसूची | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-gita-edition library-sanskrit-edition">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <h1 class="hp-home-title" lang="sa-Deva">गीतार्थसङ्ग्रहरक्षा — विषयसूची</h1>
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


def _gita_raksha_reader_page(canonical: str, edition: dict) -> str:
    """Render Yāmuna's stanzas paired with Deśika's Rakṣā commentary."""
    data = _gita_raksha_data()
    preface = str(data.get("preface") or "").strip()
    stanza_pairs: list[str] = []
    for number, stanza in _gita_yamuna_stanzas():
        commentary = str((data.get("stanzas") or {}).get(str(number), {}).get("commentary") or "").strip()
        pair = _gita_commentary_pair(stanza, commentary)
        stanza_pairs.append(pair.replace('<div class="library-gita-commentary-pair">', f'<div id="verse-{number}" class="library-gita-commentary-pair">', 1))
    conclusion = str(data.get("conclusion") or "").strip()
    preface_html = (
        '<p class="library-sanskrit-text library-gita-bhashya" lang="sa-Deva">'
        + escape(_gita_normalize_commentary(preface))
        + "</p>"
        if preface else ""
    )
    conclusion_html = (
        '<p class="library-sanskrit-text library-gita-bhashya" lang="sa-Deva">'
        + escape(_gita_normalize_commentary(conclusion))
        + "</p>"
        if conclusion else ""
    )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>गीतार्थसङ्ग्रहरक्षा | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-gita-edition library-sanskrit-edition" data-edition="{escape(edition['id'], quote=True)}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="{BASE}/bhagavad-gita/{edition['id']}/" lang="sa-Deva">विषयसूची</a></p>
      <h1 class="hp-home-title" lang="sa-Deva">गीतार्थसङ्ग्रहरक्षा</h1>
    </header>
    <section class="library-sanskrit-content" lang="sa-Deva">{preface_html}{"".join(stanza_pairs)}{conclusion_html}</section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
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
    if commentary_id == "desika-raksha":
        return _gita_raksha_contents_page(canonical, edition)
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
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


def _brahma_sutra_root_pairs(chapter: int, pada: int | None = None) -> str:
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
            if pada is not None and pada_number != pada:
                continue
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
        if pada is not None and pada_number != pada:
            continue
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
    if work["id"] in _PURANA_WORK_IDS and edition.get("kind") in {"sanskrit", "sanskrit-bhashya"}:
        return _purana_sanskrit_contents_page(work, edition)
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
    if work["id"] == "bhagavata-purana" and edition["id"] == "english-translation":
        body_classes += " library-brahma-chapter-page library-bhagavata-canto-one-reader"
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
                elif edition["id"] in _BRAHMA_SUTRA_PADA_ROOT_EDITIONS:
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
            if work["id"] == "brahma-sutras" and edition["id"] in _BRAHMA_SUTRA_PADA_ROOT_EDITIONS:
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
                pada_match = re.fullmatch(r"pada-(\d+)", unit_id)
                root_pairs = _brahma_sutra_root_pairs(
                    chapter_number,
                    int(pada_match.group(1)) if pada_match else None,
                ) if chapter_number is not None else ""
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
        elif (
            work["id"] == "bhagavata-purana"
            and edition["id"] == "english-translation"
            and unit_id == "bhagavata-purana-doc1113137-doc1113138"
        ):
            content_html = (
                '<div class="library-template-fields"><section class="library-template-field" '
                'data-template-slot="translation"><h3 lang="en">English translation</h3>'
                '<div class="library-template-slot library-bhagavata-c1-slot">'
                '<section class="library-brahma-content library-bhagavata-c1-reader" '
                'aria-label="Śrīmad Bhāgavatam 1.1">'
                + _bhagavata_purana_chapter_one_html()
                + "</section></div></section></div>"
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
            if edition["id"] in _BRAHMA_SUTRA_PADA_READER_EDITIONS:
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
                brahma_match = (
                    re.fullmatch(r"brahma-chapter-(\d+)", unit_id)
                    if work["id"] == "brahma-purana"
                    else None
                )
                if brahma_match:
                    chapter_number = int(brahma_match.group(1))
                    unit_label = (
                        f"अध्यायः {_deva_number(chapter_number)}"
                        if is_sanskrit
                        else source_unit_label
                    )
                    if chapter_number in _BRAHMA_PURANA_TRANSLATED_CHAPTERS:
                        target_href = _url("brahma-purana", f"chapter-{chapter_number}")
                        items.append(
                            f'<li><a class="library-unit-link" lang="{page_language}" '
                            f'href="{escape(target_href, quote=True)}">{escape(unit_label)}</a></li>'
                        )
                    else:
                        items.append(
                            f'<li><span class="library-unit-pending" lang="{page_language}">'
                            f'{escape(unit_label)}</span></li>'
                        )
                    continue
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
                                destination_fragment = (
                                    f"pada-{pada_number}"
                                    if edition["id"] in _BRAHMA_SUTRA_PADA_READER_EDITIONS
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
                if should_render and (not separate_reader or reader_division is not None):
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
        elif work["id"] == "brahma-sutras" and edition["id"] in {
            "sanskrit-with-bhaskara-bhashya",
            "sanskrit-with-madhva-bhashya",
            "sanskrit-with-srikantha-bhashya",
            "sanskrit-with-sripati-bhashya",
            "sanskrit-with-anandagiri-tika-bhashya",
            "sanskrit-with-amalananda-bhashya",
            "sanskrit-with-appayya-diksita-bhashya",
            "sanskrit-with-baladeva-bhashya",
            "sanskrit-with-vallabha-bhashya",
            "sanskrit-with-vijnanabhikshu-bhashya",
        }:
            source_route = _wikisource_manifest().get("routes", {}).get(
                "brahma-sutras/" + edition["id"], {}
            )
            source_url = str(source_route.get("sourceUrl") or "")
            attribution = str(source_route.get("attribution") or "")
            license_name = str(source_route.get("license") or "")
            if source_url and attribution:
                nimbarka_source_credit_html = (
                    '<details class="library-source-credit-details"><summary>स्रोतः</summary>'
                    '<p class="library-source-attribution library-source-license" lang="en">'
                    + escape(attribution) + ' '
                    + escape(source_url)
                    + ((" " + escape(license_name)) if license_name else "")
                    + '</p></details>'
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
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
  <script src="/advaita/assets/js/library-sanskrit-source.js?v=20270101-brahma-aligned-11"></script>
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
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
  <script src="/advaita/assets/js/library-sanskrit-source.js?v=20270101-brahma-aligned-11"></script>
</body>
</html>
'''


_BRAHMA_SUTRA_SECT_GROUPS = (
    ("Advaita", ("shankara", "vachaspati-misra", "govindananda", "anandagiri-tika", "amalananda", "appayya-diksita")),
    ("Viśiṣṭādvaita", ("ramanuja",)),
    ("Dvaita", ("madhva",)),
    ("Dvaitādvaita", ("nimbarka",)),
    ("Śuddhādvaita", ("vallabha",)),
    ("Bhedābheda", ("bhaskara", "vijnanabhikshu")),
    ("Gauḍīya Vaiṣṇava", ("baladeva",)),
    ("Śaiva", ("srikantha",)),
    ("Vīraśaiva", ("sripati",)),
)


_GITA_SECT_GROUPS = (
    ("Advaita", ("shankara", "anandagiri", "sridhara", "madhusudana", "dhanapati", "nilakantha", "venkatanatha", "hanumat")),
    ("Viśiṣṭādvaita", ("ramanuja", "desika", "desika-raksha", "yamuna")),
    ("Dvaita", ("madhva", "jayatirtha")),
    ("Śuddhādvaita", ("vallabha", "purushottama")),
    ("Gauḍīya Vaiṣṇava", ("baladeva-vidyabhusana", "visvanatha-cakravartin")),
    ("Śaiva", ("abhinavagupta",)),
)


def _sect_groups(options: list[dict], kind: str, groups: tuple[tuple[str, tuple[str, ...]], ...]) -> list[tuple[str, list[dict]]]:
    by_id = {
        str(option["commentary"]["id"]): option
        for option in options
        if option["kind"] == kind
    }
    grouped: list[tuple[str, list[dict]]] = []
    seen: set[str] = set()
    for sect, commentary_ids in groups:
        items = [by_id[commentary_id] for commentary_id in commentary_ids if commentary_id in by_id]
        if not items:
            continue
        grouped.append((sect, items))
        seen.update(str(item["commentary"]["id"]) for item in items)
    remaining = [option for commentary_id, option in by_id.items() if commentary_id not in seen]
    if remaining:
        grouped.append(("Other", remaining))
    return grouped


def _brahma_sutra_sect_groups(options: list[dict], kind: str) -> list[tuple[str, list[dict]]]:
    return _sect_groups(options, kind, _BRAHMA_SUTRA_SECT_GROUPS)


def _gita_sect_groups(options: list[dict], kind: str) -> list[tuple[str, list[dict]]]:
    return _sect_groups(options, kind, _GITA_SECT_GROUPS)


_PURANA_SECT_GROUPS_BY_WORK = {
    "bhagavata-purana": (
        ("Advaita", ("sridhara", "ganga-sahaya", "sukadeva")),
        ("Viśiṣṭādvaita", ("viraraghava", "sudarsana-suri", "yadavarya")),
        ("Dvaita", (
            "vyasatattvajna", "vamsapalli-srinivasa", "lingeri-srinivasa",
            "chalari-sesa", "chatti-vyakhya", "madhva", "vijayadhvaja",
            "satyadharma-tirtha", "satyabhinava-tirtha",
        )),
        ("Gauḍīya Vaiṣṇava", (
            "jiva-laghu-vaisnava-tosani", "sanatana-brhad-vaisnava-tosani",
            "visvanatha-cakravartin", "baladeva-vidyabhusana", "giridhara",
            "jiva-krama", "srinatha-cakravartin", "vamsidhara",
        )),
    ),
    "visnu-purana": (
        ("Advaita / Smārta", ("sridhara",)),
        ("Viśiṣṭādvaita", ("vishnucitta",)),
    ),
    "linga-purana": (("Śaiva", ("shivatosini",)),),
}


def _purana_sect_groups(options: list[dict], kind: str, work_id: str) -> list[tuple[str, list[dict]]]:
    groups = _PURANA_SECT_GROUPS_BY_WORK.get(work_id, ())
    return _sect_groups(options, kind, groups)


_UPANISHAD_SECT_GROUPS = (
    ("Advaita", ("shankara", "ramatirtha", "brahmayogin")),
    ("Viśiṣṭādvaita", ("rangaramanuja", "kuranarayana", "gopalananda")),
    ("Dvaita", ("madhva",)),
)


def _upanishad_sect_groups(options: list[dict], kind: str) -> list[tuple[str, list[dict]]]:
    return _sect_groups(options, kind, _UPANISHAD_SECT_GROUPS)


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

    reading_records = _smriti_chapter_records(work_id)
    for option in options:
        output = site / "pages" / "library-work" / work_id / option["id"] / "index.html"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(_text_page(work, option), encoding="utf-8")

    if reading_records:
        translation_dir = site / "pages" / "library-work" / work_id / english_id
        translation_dir.mkdir(parents=True, exist_ok=True)
        if len(reading_records) == 1:
            chapter_number, chapter, reading = reading_records[0]
            (translation_dir / "index.html").write_text(
                _smriti_reader_page(work, chapter, reading, None, None, single_chapter=True),
                encoding="utf-8",
            )
        else:
            (translation_dir / "index.html").write_text(
                _smriti_reader_index_page(work, reading_records), encoding="utf-8"
            )
            for index, (chapter_number, chapter, reading) in enumerate(reading_records):
                previous = reading_records[index - 1][0] if index > 0 else None
                following = reading_records[index + 1][0] if index + 1 < len(reading_records) else None
                chapter_dir = translation_dir / f"chapter-{chapter_number}"
                chapter_dir.mkdir(parents=True, exist_ok=True)
                (chapter_dir / "index.html").write_text(
                    _smriti_reader_page(work, chapter, reading, previous, following),
                    encoding="utf-8",
                )

    contents = [link(escape(title + " — " + options[0]["label"]), _url(work_id, english_id))]
    sanskrit_options = [option for option in options if option["kind"] in {"sanskrit", "sanskrit-bhashya"}]

    def grouped_links(
        groups: list[tuple[str, list[dict]]],
        render_link,
    ) -> str:
        return "".join(
            '<section class="library-bhashya-group">'
            f'<h3 class="hp-subsection-title">{escape(sect)}</h3>'
            '<ul class="hp-link-list">'
            + "".join(render_link(option) for option in group_options)
            + "</ul></section>"
            for sect, group_options in groups
        )

    smriti_work = work.get("group") == "smritis"
    upanishad_work = work.get("group") == "upanishads"
    paired_work = (
        work_id in {"brahma-sutras", "bhagavad-gita"}
        or work_id in _PURANA_WORK_IDS
        or smriti_work
        or upanishad_work
    )
    if paired_work:
        sanskrit_by_commentary = {
            str(option["commentary"]["id"]): option
            for option in options
            if option["kind"] == "sanskrit-bhashya"
        }

        def paired_link(option: dict) -> str:
            english_option = option
            sanskrit_option = sanskrit_by_commentary.get(str(option["commentary"]["id"]))
            english_label = escape(title + " " + english_option["label"])
            items = [
                f'<a class="library-bhashya-pair-en" href="{escape(_url(work_id, english_option["id"]), quote=True)}">{english_label}</a>'
            ]
            if sanskrit_option is not None:
                items.append(
                    f'<a class="library-bhashya-pair-sanskrit" lang="sa-Deva" href="{escape(_url(work_id, sanskrit_option["id"]), quote=True)}">'
                    f'{escape(_sanskrit_edition_title(work, sanskrit_option))}</a>'
                )
            return '<li class="library-bhashya-pair">' + "".join(items) + "</li>"

        def paired_groups(groups: list[tuple[str, list[dict]]]) -> str:
            return "".join(
                '<section class="library-bhashya-group">'
                f'<h3 class="hp-subsection-title">{escape(sect)}</h3>'
                '<ul class="library-bhashya-pair-list">'
                + "".join(paired_link(option) for option in group_options)
                + "</ul></section>"
                for sect, group_options in groups
            )

        root_english_option = next(option for option in options if option["kind"] == "english")
        root_sanskrit_option = next(option for option in sanskrit_options if option["kind"] == "sanskrit")
        root_section = (
            '<section class="hp-panel"><h2 class="hp-section-title">Root text</h2>'
            '<ul class="library-bhashya-pair-list">'
            '<li class="library-bhashya-pair">'
            f'<a class="library-bhashya-pair-en" href="{escape(_url(work_id, root_english_option["id"]), quote=True)}">'
            f'{escape(title)} — English translation</a>'
            f'<a class="library-bhashya-pair-sanskrit" lang="sa-Deva" href="{escape(_url(work_id, root_sanskrit_option["id"]), quote=True)}">'
            f'{escape(_sanskrit_edition_title(work, root_sanskrit_option))}</a>'
            '</li></ul></section>'
        )
        if smriti_work:
            commentary_pairs = "".join(
                paired_link(option) for option in options if option["kind"] == "bhashya"
            )
            commentary_section = (
                '<section class="hp-panel"><h2 class="hp-section-title">Bhāṣyas</h2>'
                '<ul class="library-bhashya-pair-list">'
                + commentary_pairs
                + "</ul></section>"
                if commentary_pairs
                else ""
            )
        else:
            groups = (
                _brahma_sutra_sect_groups(options, "bhashya")
                if work_id == "brahma-sutras"
                else _gita_sect_groups(options, "bhashya")
                if work_id == "bhagavad-gita"
                else _upanishad_sect_groups(options, "bhashya")
                if upanishad_work
                else _purana_sect_groups(options, "bhashya", work_id)
            )
            commentary_section = (
                '<section class="hp-panel"><h2 class="hp-section-title">Bhāṣyas</h2>'
                + paired_groups(groups)
                + "</section>"
                if groups
                else ""
            )
        sanskrit_section = ""
    else:
        root_section = (
            '<section class="hp-panel"><h2 class="hp-section-title">English editions</h2>'
            '<ul class="library-bhashya-pair-list"><li class="library-bhashya-pair">'
            + ''.join(contents).replace('<li>', '').replace('</li>', '')
            + '</li></ul></section>'
        )
        commentary_links = [
            link(escape(title + " " + option["label"]), _url(work_id, option["id"]))
            for option in options
            if option["kind"] == "bhashya"
        ]
        commentary_section = (
            '<section class="hp-panel"><h2 class="hp-section-title">Bhāṣyas</h2>'
            '<ul class="hp-link-list">' + "".join(commentary_links) + "</ul></section>"
            if commentary_links
            else ""
        )
        sanskrit_links = [
            link(escape(_sanskrit_edition_title(work, option)), _url(work_id, option["id"]))
            for option in sanskrit_options
        ]
        sanskrit_section = (
            '<section class="hp-panel"><h2 class="hp-section-title" lang="sa-Deva">संस्कृतपाठाः</h2>'
            '<ul class="hp-link-list">' + "".join(sanskrit_links) + "</ul></section>"
        )
    purana_reader_section = ""
    if work_id in _PURANA_WORK_IDS and not paired_work:
        purana = (_purana_chapter_index_data().get("works") or {}).get(work_id) or {}
        chapters = purana.get("chapters") or []
        if chapters:
            first = chapters[0]
            last = chapters[-1]
            stats = (
                f'{purana.get("available_chapter_count", 0)} of {purana.get("chapter_count", 0)} '
                "chapters have pinned source text"
            )
            if purana.get("gap_count"):
                stats += f'; {purana["gap_count"]} source gap(s) are shown explicitly'
            purana_reader_section = (
                '<section class="hp-panel"><h2 class="hp-section-title">Chapter-by-chapter Sanskrit reader</h2>'
                f'<p>{escape(stats)}.</p><ul class="hp-link-list">'
                f'<li><a href="{escape(_url(work_id, str(first["route"])), quote=True)}">'
                f'Start at chapter 1</a></li>'
                f'<li><a href="{escape(_url(work_id, str(last["route"])), quote=True)}">'
                f'Go to chapter {last.get("chapter")}</a></li>'
                "</ul></section>"
            )
    existing = work.get("existingEditions", [])
    existing_section = (
        '<section class="hp-panel"><h2 class="hp-section-title">Existing editions</h2><ul class="hp-link-list">'
        + "".join(link(escape(item["label"]), item["href"]) for item in existing)
        + "</ul></section>"
        if existing and not paired_work
        else ""
    )
    work_body_class = (
        " brahma-sutras-work-page library-paired-work-page"
        if work_id == "brahma-sutras"
        else " bhagavad-gita-work-page library-paired-work-page"
        if work_id == "bhagavad-gita"
        else " library-purana-work-page library-paired-work-page"
        if work_id in _PURANA_WORK_IDS
        else " library-upanishad-work-page library-paired-work-page"
        if upanishad_work
        else " library-smriti-work-page library-paired-work-page"
        if smriti_work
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-work-page{work_body_class}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="/advaita/">Library</a></p>
      <h1 class="hp-home-title">{title}</h1>
      <p class="library-script-name"><span lang="sa-Deva">{deva}</span><span lang="sa-Latn">{iast}</span></p>
    </header>
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      {root_section}
      {purana_reader_section}
      {commentary_section}
      {sanskrit_section}
      {existing_section}
    </div></div>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _purana_chapter_page(work: dict, purana: dict, chapter: dict) -> str:
    """Render one Purāṇa chapter as a standalone, crawlable reading page."""
    work_id = work["id"]
    number = int(chapter["chapter"])
    chapters = purana.get("chapters") or []
    position = next((index for index, item in enumerate(chapters) if int(item["chapter"]) == number), -1)
    previous = chapters[position - 1] if position > 0 else None
    following = chapters[position + 1] if 0 <= position < len(chapters) - 1 else None
    canonical = "https://hinduismlibrary.github.io" + _url(work_id, str(chapter["route"]))
    heading = str(chapter.get("label") or f"अध्यायः {_deva_number(number)}")
    division = str(chapter.get("division_label") or "")
    subtitle = f"{work['title']} — Chapter {number}"
    if chapter.get("status") != "available":
        root_html = (
            '<div class="library-purana-source-gap" role="note">'
            '<h2 class="hp-section-title">Source gap</h2>'
            f'<p>{escape(str(chapter.get("gap_reason") or "No verified source text is available for this chapter."))}</p>'
            "</div>"
        )
    else:
        text = _purana_chapter_source_text(chapter)
        if not text:
            raise RuntimeError(f"{work_id} chapter {number} has no extracted Sanskrit text.")
        root_html = _purana_root_chapter_html(text)
    # This is the Sanskrit root chapter reader: keep it to the one chapter's
    # root text.  Bhāṣya chapter readers are separate contents-driven routes.
    commentary_html = ""
    nav = []
    if previous is not None:
        nav.append(
            f'<a rel="prev" href="{escape(_url(work_id, str(previous["route"])), quote=True)}" '
            f'lang="sa-Deva">{escape(str(previous.get("label") or ""))}</a>'
        )
    nav.append(f'<a href="{escape(_url(work_id, "sanskrit-text"), quote=True)}" lang="sa-Deva">विषयसूची</a>')
    if following is not None:
        nav.append(
            f'<a rel="next" href="{escape(_url(work_id, str(following["route"])), quote=True)}" '
            f'lang="sa-Deva">{escape(str(following.get("label") or ""))}</a>'
        )
    division_html = (
        f'<p class="library-purana-division-label" lang="sa-Deva">{escape(division)}</p>'
        if division
        else ""
    )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(work["sanskritTitleDeva"])} — {escape(heading)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
  <link rel="stylesheet" href="/advaita/assets/css/docs-design.css?v=20270102-bhagavatam-library-c1-1">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-brahma-chapter-page library-purana-chapter-page">
  <main class="site-main"><article class="hp-home library-brahma-reader">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(_url(work_id, "sanskrit-text"), quote=True)}" lang="sa-Deva">विषयसूची</a></p>
      <h1 class="hp-home-title" lang="sa-Deva">{escape(work["sanskritTitleDeva"])}</h1>
      {division_html}
      <p class="library-brahma-chapter-title" lang="sa-Deva">{escape(heading)}</p>
    </header>
    <section class="library-brahma-content" aria-label="{escape(heading, quote=True)}">
      {root_html}
      {commentary_html}
      <nav class="library-purana-chapter-nav" aria-label="Chapter navigation">{"".join(nav)}</nav>
    </section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


@lru_cache(maxsize=128)
def _purana_commentary_chapter_records(work_id: str, commentary_id: str) -> tuple[dict, ...]:
    data = _purana_commentary_data(work_id, commentary_id)
    covered = set((data.get("chapters") or {}).keys())
    if not covered:
        return ()
    return tuple(
        chapter for chapter in _purana_chapter_records(work_id)
        if chapter.get("status") == "available" and chapter.get("source_key") in covered
    )


def _purana_contents_groups_html(
    work: dict,
    chapters: list[dict],
    *,
    commentary_id: str = "",
) -> str:
    work_id = work["id"]
    purana = (_purana_chapter_index_data().get("works") or {}).get(work_id) or {}
    divisions = purana.get("divisions") or []
    chapter_numbers = {int(chapter["chapter"]) for chapter in chapters}
    groups: list[str] = []
    for division in divisions:
        division_chapters = [
            chapter for chapter in chapters
            if str(chapter.get("division_id")) == str(division.get("id"))
            and int(chapter["chapter"]) in chapter_numbers
        ]
        if not division_chapters:
            continue
        items = []
        for chapter in division_chapters:
            if commentary_id:
                href = _url(
                    work_id,
                    f"sanskrit-with-{_slug(commentary_id)}-bhashya/chapter-{chapter['chapter']}",
                )
            elif work_id == "brahma-purana":
                href = _url(work_id, f"sanskrit-text/chapter-{chapter['chapter']}")
            else:
                href = _url(work_id, f"chapter-{chapter['chapter']}")
            label = str(chapter.get("label") or f"अध्यायः {_deva_number(chapter['chapter'])}")
            gap_attr = ' data-source-gap="true"' if chapter.get("status") != "available" else ""
            items.append(
                f'<li><a class="library-unit-link" lang="sa-Deva"{gap_attr} '
                f'href="{escape(href, quote=True)}">{escape(label)}</a></li>'
            )
        groups.append(
            '<section class="library-outline-group">'
            f'<h3 class="hp-subsection-title" lang="sa-Deva">{escape(str(division.get("label") or ""))}</h3>'
            '<ul class="hp-link-list catalog-grid-list library-unit-list">'
            + "".join(items)
            + "</ul></section>"
        )
    return "".join(groups)


def _purana_sanskrit_contents_page(work: dict, edition: dict) -> str:
    work_id = work["id"]
    is_commentary = edition.get("kind") == "sanskrit-bhashya"
    commentary_id = (edition.get("commentary") or {}).get("id", "") if is_commentary else ""
    if is_commentary:
        chapters = list(_purana_commentary_chapter_records(work_id, commentary_id))
    else:
        chapters = list(_purana_chapter_records(work_id))
    title = _sanskrit_edition_title(work, edition)
    canonical = "https://hinduismlibrary.github.io" + _url(work_id, edition["id"])
    body_classes = "home-page library-catalog-home vd-chrome-page library-edition-page library-sanskrit-edition library-purana-sanskrit-contents"
    if is_commentary:
        body_classes += " library-sanskrit-bhashya-edition"
    if len(chapters) > 100:
        body_classes += " library-edition-wide-toc"
    if chapters:
        contents_html = (
            '<section class="hp-panel library-edition-contents" id="contents">'
            '<h2 class="hp-section-title" lang="sa-Deva">विषयसूची</h2>'
            + _purana_contents_groups_html(work, chapters, commentary_id=commentary_id)
            + "</section>"
        )
    else:
        contents_html = (
            '<section class="hp-panel library-edition-contents" id="contents">'
            '<h2 class="hp-section-title" lang="sa-Deva">विषयसूची</h2>'
            '<p class="library-source-gap" lang="sa-Deva">'
            'अस्य व्याख्यानस्य संस्कृतपाठः अस्मिन् उपलब्धस्रोतविन्यासे नास्ति ।'
            '</p></section>'
        )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(title)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
</head>
<body id="home-directory" class="{body_classes}" data-chapter-count="{len(chapters)}" data-work-id="{escape(work_id, quote=True)}" data-edition="{escape(edition['id'], quote=True)}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header"><h1 class="hp-home-title" lang="sa-Deva">{escape(title)}</h1></header>
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      {contents_html}
    </div></div>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _purana_sanskrit_chapter_nav(
    *,
    previous: dict | None,
    following: dict | None,
    contents_href: str,
    href_for,
) -> str:
    items = []
    if previous is not None:
        items.append(
            f'<a rel="prev" href="{escape(href_for(previous["chapter"]), quote=True)}" '
            f'lang="sa-Deva">{escape(str(previous.get("label") or ""))}</a>'
        )
    items.append(
        f'<a href="{escape(contents_href, quote=True)}" lang="sa-Deva">विषयसूची</a>'
    )
    if following is not None:
        items.append(
            f'<a rel="next" href="{escape(href_for(following["chapter"]), quote=True)}" '
            f'lang="sa-Deva">{escape(str(following.get("label") or ""))}</a>'
        )
    return (
        '<nav class="library-purana-chapter-nav" aria-label="Chapter navigation">'
        + "".join(items)
        + "</nav>"
    )


def _purana_sanskrit_root_chapter_page(
    work: dict,
    chapter: dict,
    previous: dict | None,
    following: dict | None,
) -> str:
    work_id = work["id"]
    number = int(chapter["chapter"])
    heading = str(chapter.get("label") or f"अध्यायः {_deva_number(number)}")
    division = str(chapter.get("division_label") or "")
    canonical = "https://hinduismlibrary.github.io" + _url(
        work_id, f"sanskrit-text/chapter-{number}"
    )
    text = _purana_chapter_source_text(chapter)
    if not text:
        raise RuntimeError(f"{work_id} Sanskrit chapter {number} has no extracted source text.")
    division_html = (
        f'<p class="library-purana-division-label" lang="sa-Deva">{escape(division)}</p>'
        if division else ""
    )
    nav = _purana_sanskrit_chapter_nav(
        previous=previous,
        following=following,
        contents_href=_url(work_id, "sanskrit-text"),
        href_for=lambda chapter_number: _url(work_id, f"sanskrit-text/chapter-{chapter_number}"),
    )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(work["sanskritTitleDeva"])} — {escape(heading)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
  <link rel="stylesheet" href="/advaita/assets/css/docs-design.css?v=20270102-bhagavatam-library-c1-1">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-brahma-chapter-page library-purana-chapter-page library-purana-sanskrit-chapter-page">
  <main class="site-main"><article class="hp-home library-brahma-reader">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(_url(work_id, "sanskrit-text"), quote=True)}" lang="sa-Deva">विषयसूची</a></p>
      <h1 class="hp-home-title" lang="sa-Deva">{escape(work["sanskritTitleDeva"])}</h1>
      {division_html}
      <p class="library-brahma-chapter-title" lang="sa-Deva">{escape(heading)}</p>
    </header>
    <section class="library-brahma-content" aria-label="{escape(heading, quote=True)}">
      {_purana_root_chapter_html(text)}
      {nav}
    </section>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
</body>
</html>
'''


def _purana_commentary_chapter_page(
    work: dict,
    edition: dict,
    chapter: dict,
    entry: dict,
    previous: dict | None,
    following: dict | None,
) -> str:
    work_id = work["id"]
    commentary_id = str((edition.get("commentary") or {}).get("id", ""))
    number = int(chapter["chapter"])
    heading = str(chapter.get("label") or f"अध्यायः {_deva_number(number)}")
    division = str(chapter.get("division_label") or "")
    edition_title = _sanskrit_edition_title(work, edition)
    canonical = "https://hinduismlibrary.github.io" + _url(
        work_id, f"sanskrit-with-{_slug(commentary_id)}-bhashya/chapter-{number}"
    )
    division_html = (
        f'<p class="library-purana-division-label" lang="sa-Deva">{escape(division)}</p>'
        if division else ""
    )
    nav = _purana_sanskrit_chapter_nav(
        previous=previous,
        following=following,
        contents_href=_url(work_id, f"sanskrit-with-{_slug(commentary_id)}-bhashya"),
        href_for=lambda chapter_number: _url(
            work_id, f"sanskrit-with-{_slug(commentary_id)}-bhashya/chapter-{chapter_number}"
        ),
    )
    return f'''<!doctype html>
<html lang="sa-Deva" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(edition_title)} — {escape(heading)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20270101-purana-verse-readers-2">
  <link rel="stylesheet" href="/advaita/assets/css/docs-design.css?v=20270102-bhagavatam-library-c1-1">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page library-brahma-chapter-page library-purana-chapter-page library-sanskrit-bhashya-edition">
  <main class="site-main"><article class="hp-home library-brahma-reader">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(_url(work_id, f"sanskrit-with-{_slug(commentary_id)}-bhashya"), quote=True)}" lang="sa-Deva">विषयसूची</a></p>
      <h1 class="hp-home-title" lang="sa-Deva">{escape(edition_title)}</h1>
      {division_html}
      <p class="library-brahma-chapter-title" lang="sa-Deva">{escape(heading)}</p>
    </header>
    <section class="library-brahma-content" aria-label="{escape(heading, quote=True)}">
      {_purana_commentary_paired_html(work_id, commentary_id, str(chapter.get("source_key", "")), entry)}
      {nav}
    </section>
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
        if work["id"] in _PURANA_WORK_IDS:
            purana = (_purana_chapter_index_data().get("works") or {}).get(work["id"]) or {}
            purana_chapters = list(purana.get("chapters") or [])
            if work["id"] != "brahma-purana":
                for chapter in purana_chapters:
                    chapter_dir = (
                        site / "pages" / "library-work" / work["id"] / str(chapter["route"])
                    )
                    chapter_dir.mkdir(parents=True, exist_ok=True)
                    (chapter_dir / "index.html").write_text(
                        _purana_chapter_page(work, purana, chapter),
                        encoding="utf-8",
                    )
            else:
                for index, chapter in enumerate(purana_chapters):
                    chapter_dir = (
                        site / "pages" / "library-work" / work["id"]
                        / "sanskrit-text" / f"chapter-{chapter['chapter']}"
                    )
                    chapter_dir.mkdir(parents=True, exist_ok=True)
                    (chapter_dir / "index.html").write_text(
                        _purana_sanskrit_root_chapter_page(
                            work,
                            chapter,
                            purana_chapters[index - 1] if index > 0 else None,
                            purana_chapters[index + 1] if index + 1 < len(purana_chapters) else None,
                        ),
                        encoding="utf-8",
                    )
            for commentary in work.get("commentaries", []):
                commentary_id = str(commentary.get("id", ""))
                data = _purana_commentary_data(work["id"], commentary_id)
                if not data:
                    continue
                covered = list(_purana_commentary_chapter_records(work["id"], commentary_id))
                edition = {
                    "id": "sanskrit-with-" + _slug(commentary_id) + "-bhashya",
                    "kind": "sanskrit-bhashya",
                    "commentary": commentary,
                }
                for index, chapter in enumerate(covered):
                    entry = (data.get("chapters") or {}).get(str(chapter.get("source_key")), {})
                    text = str(entry.get("text", "")).strip()
                    if not text:
                        continue
                    chapter_dir = (
                        site / "pages" / "library-work" / work["id"]
                        / edition["id"] / f"chapter-{chapter['chapter']}"
                    )
                    chapter_dir.mkdir(parents=True, exist_ok=True)
                    (chapter_dir / "index.html").write_text(
                        _purana_commentary_chapter_page(
                            work,
                            edition,
                            chapter,
                            entry,
                            covered[index - 1] if index > 0 else None,
                            covered[index + 1] if index + 1 < len(covered) else None,
                        ),
                        encoding="utf-8",
                    )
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
            for chapter in sorted(_BRAHMA_PURANA_CHAPTER_VIEWS):
                chapter_route = (
                    site / "pages" / "library-work" / "brahma-purana" / f"chapter-{chapter}"
                )
                chapter_route.mkdir(parents=True, exist_ok=True)
                (chapter_route / "index.html").write_text(
                    _brahma_purana_chapter_page(work, chapter),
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
                if edition.get("kind") == "sanskrit-bhashya" and commentary_id in {"yamuna", "desika-raksha"}:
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
                        (
                            _gita_yamuna_reader_page(reader_url, edition)
                            if commentary_id == "yamuna"
                            else _gita_raksha_reader_page(reader_url, edition)
                        ),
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
