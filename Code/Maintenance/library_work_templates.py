"""Generate consistent work and edition navigation templates for the library."""

from html import escape, unescape
import json
from pathlib import Path
import re
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "Scriptures/Data/library-work-template-catalog.json"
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


def _outline_for_edition(work: dict, edition: dict) -> dict:
    edition_outlines = work.get("editionOutlines") or {}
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
        return title + " — संस्कृतपाठः"
    if edition["kind"] == "sanskrit-bhashya":
        commentary_title = str(edition["commentary"].get("sanskritTitleDeva", "")).strip()
        if not commentary_title:
            raise RuntimeError(f"{work['id']} has a Sanskrit commentary route without a Devanāgarī title.")
        return title + " — " + commentary_title
    raise ValueError(f"{edition['kind']} is not a Sanskrit edition.")


def _division_is_template_unit(division: dict) -> bool:
    """Chapter-level parent headings also need their own linked text template."""
    return bool(re.match(r"^(?:Chapter|Adhyāya|Adhyaya|Sarga)\b", str(division.get("label", ""))))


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
    return "".join(result)


def _devanagari_number(value: str) -> str:
    return str(value).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def _sanskrit_outline_label(work: dict, label: str) -> str:
    """Render a structural label in Devanāgarī, omitting English chapter titles."""
    label = str(label).strip()
    key = label.casefold()
    simple_labels = {
        "contents": "विषयसूची", "cantos": "अध्यायाः", "chapters": "अध्यायाः",
        "adhyāyas": "अध्यायाः", "adhyayas": "अध्यायाः", "sargas": "सर्गाः",
        "parts": "भागाः", "books": "भागाः", "sections": "विभागाः",
        "numbered divisions": "विभागाः", "fragments": "अंशाः", "praśnas": "प्रश्नाः",
    }
    if key in simple_labels:
        return simple_labels[key]

    english_heading_words = {"a", "an", "and", "as", "at", "by", "for", "from", "in", "of", "on", "the", "to", "with"}
    number_match = re.match(
        r"^(?P<kind>Chapter|Adhyāya|Adhyaya|Sarga|Canto|Praśna|Prasna|Book|Part|Section|Pāda|Pada|Adhikaraṇa|Adhikarana|Kāṇḍa|Kanda|Khaṇḍa|Khanda|Skandha|Vallī|Valli|Prapāṭhaka|Prapathaka|Parva|Aṃśa|Amsa)"
        r"\s+(?P<number>[0-9]+(?:[-–][0-9]+)?[a-z]?|[IVXLCDM]+)\b",
        label,
        re.IGNORECASE,
    )
    if number_match:
        kind = number_match.group("kind").casefold()
        number_source = number_match.group("number")
        suffix_match = re.match(r"^(\d+)([a-z])$", number_source, re.IGNORECASE)
        suffix = _LATIN_LETTER_NAMES_DEVA.get(suffix_match.group(2).casefold(), "") if suffix_match else ""
        number_source = suffix_match.group(1) if suffix_match else number_source
        number = _devanagari_number(_arabic_number(number_source))
        if kind in {"chapter", "adhyāya", "adhyaya", "canto"}:
            term = "स्कन्धः" if kind == "canto" and work["id"] in {"bhagavata-purana", "devibhagavata-purana"} and "-" not in label else "अध्यायः"
        elif kind == "sarga":
            term = "सर्गः"
        elif kind in {"praśna", "prasna"}:
            term = "प्रश्नः"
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
    words = {word.casefold() for word in re.findall(r"[A-Za-z]+", label)}
    if not words.intersection(english_heading_words) and re.search(r"[āīūṛṝḷṃḥśṣṭḍṇṅñĀĪŪṚṜḶṂḤŚṢṬḌṆṄÑ]", label):
        rendered = _iast_to_devanagari(label)
        return re.sub(r"[0-9]", lambda match: _devanagari_number(match.group(0)), rendered)
    return "विभागः"


def _chapter_unit_label(label: str) -> bool:
    return bool(re.match(r"^(?:Chapter|Adhyāya|Adhyaya|Sarga|Canto)\b", str(label), re.IGNORECASE))


def _outline_chapter_count(outline: dict) -> int:
    """Count actual chapter-like units, excluding sections, verses, and subtopics."""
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


def _text_page(work: dict, edition: dict) -> str:
    title = escape(work["title"])
    edition_label = escape(edition["label"])
    canonical = "https://hinduismlibrary.github.io" + _url(work["id"], edition["id"])
    deva = escape(work["sanskritTitleDeva"])
    outline = _outline_for_edition(work, edition)
    divisions = outline.get("divisions") or []
    is_sanskrit = edition["kind"] in {"sanskrit", "sanskrit-bhashya"}
    page_title = _sanskrit_edition_title(work, edition) if is_sanskrit else f"{title} — {edition_label}"
    chapter_count = _outline_chapter_count(outline)
    body_classes = "home-page library-catalog-home vd-chrome-page library-edition-page"
    if chapter_count > 100:
        body_classes += " library-edition-wide-toc"

    def display_label(label: str, *, unit: bool = False) -> str:
        if is_sanskrit:
            return _sanskrit_outline_label(work, label)
        return _english_outline_label(label, unit=unit)

    page_heading = escape(page_title)
    browser_title = page_title
    page_language = "sa" if is_sanskrit else "en"
    contents_label = "विषयसूची" if is_sanskrit else "Chapters"
    return_label = "विषयसूची" if is_sanskrit else "Chapters"
    complete_label = "पूर्णपाठः" if is_sanskrit else "Complete text"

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

    unit_templates: list[tuple[str, str]] = []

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

    def unit_template(label: str, unit_id: str) -> str:
        return (
            f'<section class="library-template-unit" id="{escape(unit_id, quote=True)}">'
            f'<h2 class="hp-section-title library-unit-title">{escape(label)}</h2>{fields()}'
            f'<p class="library-template-return"><a href="#contents">{return_label}</a></p></section>'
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
        suppress_heading = not parent_labels and label == contents_label
        heading = "" if suppress_heading else escape(label)
        if is_template_unit:
            target_id = _slug("-".join((work["id"], *path_ids, "chapter-text")))
            unit_templates.append((" — ".join(parent_labels + (label,)), target_id))
            heading = (
                f'<a class="library-unit-link library-division-link" href="#{escape(target_id, quote=True)}">'
                f'{escape(label)}</a>'
            )
        heading_html = f'<h3 class="hp-subsection-title">{heading}</h3>' if heading else ""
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
            unit_label = display_label(source_label) if is_sanskrit else label
            unit_id = _slug("-".join((work["id"], *path_ids, "entry")))
            unit_templates.append((" — ".join(parent_labels + (label,)), unit_id))
            return (
                f'<section class="library-outline-group" id="{escape(division_id, quote=True)}">'
                f'{heading_html}'
                f'<ul class="hp-link-list catalog-grid-list library-unit-list">'
                f'<li><a class="library-unit-link" href="#{unit_id}">{escape(unit_label)}</a></li></ul>'
                '</section>'
            )

        items = []
        for number, unit in enumerate(units, 1):
            source_unit_label = str(unit.get("label") or f'{division.get("unitLabel", "Unit")} {number}')
            unit_label = display_label(source_unit_label, unit=True)
            unit_id = str(unit.get("id") or f"unit-{number}")
            if unit.get("children") or unit.get("units") or "count" in unit:
                items.append(
                    '<li class="library-unit-group">'
                    + render_division(unit, parent_labels + (label,), path_ids)
                    + '</li>'
                )
            else:
                target_id = _slug("-".join((work["id"], *path_ids, unit_id)))
                full_label = " — ".join(parent_labels + (label, unit_label))
                items.append(
                    f'<li><a class="library-unit-link" href="#{escape(target_id, quote=True)}">'
                    f'{escape(unit_label)}</a></li>'
                )
                unit_templates.append((full_label, target_id))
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
        unit_templates.append((complete_label, unit_id))

    template_html = "".join(unit_template(label, unit_id) for label, unit_id in unit_templates)

    return f'''<!doctype html>
<html lang="{page_language}" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(browser_title)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261229-library-edition-wide-1">
</head>
<body id="home-directory" class="{body_classes}" data-chapter-count="{chapter_count}">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <h1 class="hp-home-title" lang="{page_language}">{page_heading}</h1>
    </header>
    <section class="library-template-targets" aria-label="{'पाठरूपम्' if is_sanskrit else 'Text template'}">{template_html}</section>
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      <section class="hp-panel library-edition-contents" id="contents"><h2 class="hp-section-title" lang="{page_language}">{contents_label}</h2>{outline_html}</section>
    </div></div>
  </article></main>
  <script src="/advaita/assets/js/site-chrome.js?v=20261224-firehymn-reader-6"></script>
  <script src="/advaita/assets/js/site.js?v=20261120-hide-devanagari-1"></script>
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261229-library-edition-wide-1">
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
        template_match = re.fullmatch(r"/advaita/pages/library-work/([^/]+)/?", parsed_href.path)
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
    works = catalog.get("works", [])
    if not works or len({work.get("id") for work in works}) != len(works):
        raise RuntimeError("Library work catalog is empty or contains duplicate work IDs.")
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
    linked_home, linked_advaita = _replace_home_links(site, works)
    if linked_home + linked_advaita != len(works):
        raise RuntimeError("Not all catalog works received a homepage or Advaita index link.")
    return work_count, edition_count, unit_count
