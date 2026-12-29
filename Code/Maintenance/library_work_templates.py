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
    "Bhagavad Gītā with Śrīdhara Bhāṣya": "bhagavad-gita",
    "Mūlamadhyamakakārikā with Candrakīrti’s Commentary": "mulamadhyamakakarika",
}


def _slug(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9-]+", "-", value.lower()).strip("-")
    return re.sub(r"-+", "-", value) or "unit"


def _url(work_id: str, edition_id: str | None = None) -> str:
    path = f"{BASE}/{work_id}/"
    return path if edition_id is None else f"{path}{edition_id}/"


def _text_page(work: dict, edition: dict) -> str:
    title = escape(work["title"])
    edition_label = escape(edition["label"])
    canonical = "https://hinduismlibrary.github.io" + _url(work["id"], edition["id"])
    deva = escape(work["sanskritTitleDeva"])
    iast = escape(work["sanskritTitleIast"])
    outline = work.get("outline") or {}
    divisions = outline.get("divisions") or []
    page_title = f"{title} — {edition_label}"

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
                + field("Sanskrit — Devanāgarī", "sanskrit-deva", "sa-Deva")
                + field("Sanskrit — IAST", "sanskrit-iast", "sa-Latn")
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

    def unit_details(label: str, unit_id: str) -> str:
        unit_id = _slug(unit_id)
        return (
            f'<li><details class="library-template-unit" id="{escape(unit_id, quote=True)}">'
            f'<summary>{escape(label)}</summary>{fields()}</details></li>'
        )

    def render_division(division: dict, prefix: str = "") -> str:
        label = str(division.get("label", "Contents"))
        division_id = _slug(prefix + "-" + str(division.get("id", label)))
        if division.get("children"):
            content = "".join(render_division(child, division_id) for child in division["children"])
            return (
                f'<section class="hp-panel library-outline-group" id="{escape(division_id, quote=True)}">'
                f'<h3 class="hp-subsection-title">{escape(label)}</h3>{content}</section>'
            )

        if "count" in division:
            count = int(division["count"])
            unit_label = str(division.get("unitLabel", "Section"))
            units = [
                {"id": f'{division_id}-{unit_label.lower()}-{number}', "label": f"{unit_label} {number}"}
                for number in range(1, count + 1)
            ]
        else:
            units = division.get("units") or []

        if not units:
            return (
                f'<section class="hp-panel library-outline-group" id="{escape(division_id, quote=True)}">'
                f'<h3 class="hp-subsection-title">{escape(label)}</h3>'
                f'<ul class="hp-link-list">{unit_details(label + " — contents template", division_id + "-contents")}</ul></section>'
            )

        items = []
        for number, unit in enumerate(units, 1):
            unit_label = str(unit.get("label") or f'{division.get("unitLabel", "Section")} {number}')
            unit_id = str(unit.get("id") or f"unit-{number}")
            if unit.get("children"):
                items.append(render_division(unit, division_id))
            else:
                items.append(unit_details(unit_label, division_id + "-" + unit_id))
        list_class = "hp-link-list catalog-grid-list library-unit-list"
        return (
            f'<section class="hp-panel library-outline-group" id="{escape(division_id, quote=True)}">'
            f'<h3 class="hp-subsection-title">{escape(label)}</h3>'
            f'<ul class="{list_class}">{"".join(items)}</ul></section>'
        )

    outline_html = "".join(render_division(division, work["id"]) for division in divisions)
    if not outline_html:
        outline_html = (
            '<section class="hp-panel library-outline-group"><h2 class="hp-section-title">Contents</h2>'
            '<ul class="hp-link-list">'
            + unit_details("Contents template", "contents-template")
            + "</ul></section>"
        )

    return f'''<!doctype html>
<html lang="en" class="home-library-shell">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="color-scheme" content="light dark">
  <title>{escape(page_title)} | Viveka Dṛṣṭi</title>
  <link rel="canonical" href="{escape(canonical, quote=True)}">
  <link rel="icon" type="image/svg+xml" href="/advaita/favicon.svg">
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261229-library-template-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-edition-page">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="{escape(_url(work['id']), quote=True)}">{title}</a></p>
      <h1 class="hp-home-title">{escape(page_title)}</h1>
      <p class="library-script-name"><span lang="sa-Deva">{deva}</span><span lang="sa-Latn">{iast}</span></p>
    </header>
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      <section class="hp-panel"><h2 class="hp-section-title">Contents</h2>{outline_html}</section>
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
            "label": work["title"] + " — English translation",
        }
    ]
    for commentary in work.get("commentaries", []):
        options.append(
            {
                "id": "with-" + _slug(commentary["id"]) + "-bhashya",
                "kind": "bhashya",
                "label": f'{work["title"]} with {commentary["author"]}’s {commentary.get("work", "Bhāṣya")}',
                "commentary": commentary,
            }
        )
    options.append({"id": sanskrit_id, "kind": "sanskrit", "label": work["title"] + " — Sanskrit text"})

    for option in options:
        output = site / "pages" / "library-work" / work_id / option["id"] / "index.html"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(_text_page(work, option), encoding="utf-8")

    contents = [link(escape(options[0]["label"]), _url(work_id, english_id))]
    commentary_links = [
        link(escape(option["label"]), _url(work_id, option["id"]))
        for option in options
        if option["kind"] == "bhashya"
    ]
    sanskrit_label = escape(options[-1]["label"])
    sanskrit_link = link(sanskrit_label, _url(work_id, sanskrit_id))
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
  <link rel="stylesheet" href="/advaita/assets/css/home-library.css?v=20261229-library-template-2">
</head>
<body id="home-directory" class="home-page library-catalog-home vd-chrome-page library-work-page">
  <main class="site-main"><article class="hp-home">
    <header class="hp-home-header">
      <p class="library-back"><a href="/advaita/">Library</a></p>
      <h1 class="hp-home-title">{title}</h1>
      <p class="library-script-name"><span lang="sa-Deva">{deva}</span><span lang="sa-Latn">{iast}</span></p>
    </header>
    <div class="hp-directory library-catalog-grid"><div class="hp-column">
      <section class="hp-panel"><h2 class="hp-section-title">English translation</h2><ul class="hp-link-list">{''.join(contents)}</ul></section>
      {commentary_section}
      <section class="hp-panel"><h2 class="hp-section-title">Sanskrit text</h2><ul class="hp-link-list">{sanskrit_link}</ul></section>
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
        if "count" in division:
            return int(division["count"])
        if division.get("children"):
            return sum(division_units(child) for child in division["children"])
        if "units" in division:
            return max(1, len(division.get("units", [])))
        return 1

    for work in works:
        for required in ("id", "group", "title", "sanskritTitleIast", "sanskritTitleDeva", "outline"):
            if not work.get(required):
                raise RuntimeError(f"Catalog work {work.get('id')} is missing {required}.")
        work_path = site / "pages" / "library-work" / work["id"] / "index.html"
        work_path.parent.mkdir(parents=True, exist_ok=True)
        work_path.write_text(_work_page(site, work), encoding="utf-8")
        work_count += 1
        edition_count += 2 + len(work.get("commentaries", []))
        for division in (work.get("outline") or {}).get("divisions", []):
            unit_count += division_units(division)
    linked_home, linked_advaita = _replace_home_links(site, works)
    if linked_home + linked_advaita != len(works):
        raise RuntimeError("Not all catalog works received a homepage or Advaita index link.")
    return work_count, edition_count, unit_count
