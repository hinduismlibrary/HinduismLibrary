#!/usr/bin/env python3
"""Check generated library routes, edition links, and Sanskrit source content."""
from __future__ import annotations

from html.parser import HTMLParser
from html import unescape
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import parse_qs, urlparse


HERE = Path(__file__).resolve()
ROOT = HERE.parents[3] if HERE.parent.name == "site-checks" else HERE.parents[2]
SITE = ROOT / "site"
CATALOG = SITE / "assets/data/library-work-template-catalog.json"
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
from library_work_templates import _BRAHMA_PURANA_TRANSLATED_CHAPTERS, _GITA_CHAPTER_TITLES, _GITA_WIKISOURCE_COMMENTARY_TITLES, _PURANA_WORK_IDS, _SANSKRIT_CONTENTS_READER_WORKS, _brahma_purana_chapter_one_source, _brahma_purana_chapter_source, _brahma_sutra_adhikarana_ranges, _brahma_sutra_pada_root_counts, _brahma_sutra_root_pairs, _deva_number, _gita_chapter_verses, _gita_commentary_has_local_chapters, _gita_local_bhashya_data, _gita_sanskrit_chapter_title, _gita_shankara_chapter, _gita_verse_number, _gita_wikisource_commentary_groups, _outline_chapter_count, _outline_for_edition, _purana_commentary_chapter_records, _purana_chapter_records, _sanskrit_edition_title, _sanskrit_outline_label, _smriti_chapter_records, _wikisource_manifest, _wikisource_record, _wikisource_records_for_unit


class Page(HTMLParser):
    def __init__(self, source: str):
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.templates: list[str] = []
        self.template_classes: list[set[str]] = []
        self.unit_links: list[str] = []
        self.slots: list[str] = []
        self.sanskrit_content = 0
        self.source_loaders = 0
        self.local_sources = 0
        self.local_source_files: list[str] = []
        self.api_sources = 0
        self.critical_sources = 0
        self.critical_edition_loaders = 0
        self.languages: set[str] = set()
        self.ids: list[str] = []
        self.h1_text: list[str] = []
        self.unit_link_texts: list[str] = []
        self.template_title_texts: list[str] = []
        self.heading_texts: list[str] = []
        self.anchor_texts: list[str] = []
        self.body_classes: set[str] = set()
        self.body_attrs: dict[str, str] = {}
        self.body_chapter_count = ""
        self.has_back_link = False
        self.has_script_name = False
        self._in_h1 = False
        self._in_unit_link = False
        self._unit_link_buffer: list[str] = []
        self._in_template_title = False
        self._template_title_buffer: list[str] = []
        self._in_anchor = False
        self._anchor_buffer: list[str] = []
        self._heading_tag = ""
        self._heading_buffer: list[str] = []
        self.feed(source)

    def handle_starttag(self, tag: str, attrs):
        values = {key: value or "" for key, value in attrs}
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])
            self._in_anchor = True
            self._anchor_buffer = []
            if "library-unit-link" in values.get("class", "").split():
                self.unit_links.append(values["href"])
                self._in_unit_link = True
                self._unit_link_buffer = []
        if tag == "body":
            self.body_classes = set(values.get("class", "").split())
            self.body_chapter_count = values.get("data-chapter-count", "")
            self.body_attrs = values
        classes = set(values.get("class", "").split())
        if "library-sanskrit-content" in classes:
            self.sanskrit_content += 1
        if "library-wikisource-loader" in classes:
            self.source_loaders += 1
        if "library-wikisource-local" in classes:
            self.local_sources += 1
            if values.get("data-source-file"):
                self.local_source_files.append(values["data-source-file"])
        if "library-wikisource-api" in classes:
            self.api_sources += 1
        if "library-critical-source" in classes:
            self.critical_sources += 1
        if "library-critical-edition-loader" in classes:
            self.critical_edition_loaders += 1
        self.has_back_link = self.has_back_link or "library-back" in classes
        self.has_script_name = self.has_script_name or "library-script-name" in classes
        if "library-unit-title" in classes:
            self._in_template_title = True
            self._template_title_buffer = []
        if values.get("id"):
            self.ids.append(values["id"])
        classes = set(values.get("class", "").split())
        if "library-template-unit" in classes:
            self.templates.append(values.get("id", ""))
            self.template_classes.append(classes)
        if tag == "h1":
            self._in_h1 = True
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self._heading_tag = tag
            self._heading_buffer = []
        if values.get("data-template-slot"):
            self.slots.append(values["data-template-slot"])
        if values.get("lang"):
            self.languages.add(values["lang"])

    def handle_endtag(self, tag: str):
        if tag == "h1":
            self._in_h1 = False
        if tag == "a" and self._in_unit_link:
            self.unit_link_texts.append("".join(self._unit_link_buffer).strip())
            self._in_unit_link = False
        if tag == "a" and self._in_anchor:
            self.anchor_texts.append("".join(self._anchor_buffer).strip())
            self._in_anchor = False
        if tag == self._heading_tag and self._heading_tag:
            self.heading_texts.append("".join(self._heading_buffer).strip())
            self._heading_tag = ""
        if tag == "h2" and self._in_template_title:
            self.template_title_texts.append("".join(self._template_title_buffer).strip())
            self._in_template_title = False

    def handle_data(self, data: str):
        if self._in_h1:
            self.h1_text.append(data)
        if self._in_unit_link:
            self._unit_link_buffer.append(data)
        if self._in_template_title:
            self._template_title_buffer.append(data)
        if self._in_anchor:
            self._anchor_buffer.append(data)
        if self._heading_tag:
            self._heading_buffer.append(data)


def is_chapter_template_unit(division: dict) -> bool:
    if division.get("template") is False:
        return False
    return bool(re.match(r"^(?:Chapter|Adhyāya|Adhyaya|Sarga)\b", str(division.get("label", ""))))


def division_unit_count(division: dict) -> int:
    own = 1 if is_chapter_template_unit(division) else 0
    if "count" in division:
        return own + int(division["count"])
    if division.get("children"):
        return own + sum(division_unit_count(child) for child in division["children"])
    if "units" in division:
        units = division.get("units", [])
        if not units:
            return own or 1
        return own + sum(
            division_unit_count(unit)
            if unit.get("children") or unit.get("units") or "count" in unit
            else 1
            for unit in units
        )
    return own or 1


def outline_unit_count(outline: dict) -> int:
    return sum(division_unit_count(div) for div in outline.get("divisions", [])) or 1


def route_file(href: str) -> Path:
    parsed = urlparse(href)
    prefixes = ("/advaita/", "/HinduismLibrary/")
    prefix = next((candidate for candidate in prefixes if parsed.path.startswith(candidate)), None)
    if parsed.netloc or prefix is None:
        raise ValueError(f"non-local library route: {href}")
    target = SITE / parsed.path.removeprefix(prefix)
    return target / "index.html" if target.is_dir() or not target.suffix else target


def project_local_path(href: str) -> str:
    path = urlparse(href).path
    for prefix in ("/advaita", "/HinduismLibrary"):
        if path == prefix:
            return "/"
        if path.startswith(prefix + "/"):
            return path[len(prefix):]
    return path


def verify_contents_and_reader_routes(
    work_id: str,
    edition_id: str,
    outline: dict,
    contents_page: Page,
    base: str,
    errors: list[str],
) -> None:
    edition_route = base + edition_id + "/"
    for chapter_number, _division in enumerate(outline.get("divisions", []), 1):
        reader_href = edition_route + f"chapters/chapter-{chapter_number}/"
        reader_file = route_file(reader_href)
        if not reader_file.is_file():
            errors.append(f"{work_id}/{edition_id}: missing reader page {reader_href}")
            continue
        reader_html = reader_file.read_text(encoding="utf-8")
        reader = Page(reader_html)
        if "library-sanskrit-reader-full" not in reader.body_classes:
            errors.append(f"{work_id}/{edition_id}: reader page does not show its full text")
        if reader.body_attrs.get("data-hide-source-credit") != "true":
            errors.append(f"{work_id}/{edition_id}: reader page exposes source credit")
        if not reader.templates:
            errors.append(f"{work_id}/{edition_id}: reader page {reader_href} has no text units")
        if any(urlparse(href).netloc for href in reader.links):
            errors.append(f"{work_id}/{edition_id}: reader page exposes an external source link")
        visible_html = re.sub(r"\s+[A-Za-z_:][-A-Za-z0-9_:.]*=\"[^\"]*\"", "", reader_html)
        if re.search(r"Wikisource|GRETIL|विकिस्रोतसि|स्रोतग्रन्थः|स्रोतः", visible_html, re.IGNORECASE):
            errors.append(f"{work_id}/{edition_id}: reader page visibly names or links to a source site")

    for href in contents_page.unit_links:
        if not href.startswith("/advaita/"):
            errors.append(f"{work_id}/{edition_id}: contents link is not a reader route: {href}")
            continue
        try:
            target = route_file(href)
        except ValueError as exc:
            errors.append(f"{work_id}/{edition_id}: invalid reader link: {exc}")
            continue
        if not target.is_file():
            errors.append(f"{work_id}/{edition_id}: contents link points to a missing reader: {href}")
            continue
        fragment = urlparse(href).fragment
        if fragment:
            target_page = Page(target.read_text(encoding="utf-8"))
            if fragment not in target_page.ids:
                errors.append(f"{work_id}/{edition_id}: contents link target #{fragment} is missing from {href}")


def verify_purana_sanskrit_contents(
    work: dict,
    edition: dict,
    contents_page: Page,
    base: str,
    errors: list[str],
) -> None:
    work_id = work["id"]
    edition_id = edition["id"]
    is_commentary = edition["kind"] == "sanskrit-bhashya"
    if is_commentary:
        commentary_id = str((edition.get("commentary") or {}).get("id", ""))
        chapters = list(_purana_commentary_chapter_records(work_id, commentary_id))
        base_route = base + edition_id + "/"
        expected_links = [
            project_local_path(base_route + f"chapter-{chapter['chapter']}/")
            for chapter in chapters
        ]
    else:
        chapters = list(_purana_chapter_records(work_id))
        if work_id == "brahma-purana":
            expected_links = [
                project_local_path(base + f"sanskrit-text/chapter-{chapter['chapter']}/")
                for chapter in chapters
            ]
        else:
            expected_links = [
                project_local_path(base + f"chapter-{chapter['chapter']}/")
                for chapter in chapters
            ]
    actual_links = [project_local_path(href) for href in contents_page.unit_links]
    if actual_links != expected_links:
        errors.append(
            f"{work_id}/{edition_id}: Sanskrit contents links do not match the source chapters "
            f"({len(actual_links)} vs {len(expected_links)})"
        )
    if contents_page.templates:
        errors.append(f"{work_id}/{edition_id}: Sanskrit contents page must not include chapter text")
    if contents_page.body_chapter_count != str(len(chapters)):
        errors.append(
            f"{work_id}/{edition_id}: Sanskrit contents chapter count {contents_page.body_chapter_count!r} "
            f"differs from {len(chapters)}"
        )
    if not is_commentary and contents_page.templates:
        errors.append(f"{work_id}/{edition_id}: Sanskrit contents must be contents-only")
    if is_commentary and "library-sanskrit-bhashya-edition" not in contents_page.body_classes:
        errors.append(f"{work_id}/{edition_id}: Sanskrit commentary contents lacks bhāṣya edition class")
    if "sa-Deva" not in contents_page.languages:
        errors.append(f"{work_id}/{edition_id}: Sanskrit contents lacks sa-Deva language marker")
    labels = contents_page.unit_link_texts + contents_page.heading_texts + contents_page.h1_text
    if any(re.search(r"[A-Za-z]", label) for label in labels):
        errors.append(f"{work_id}/{edition_id}: Sanskrit contents labels contain Latin script")
    for link, chapter in zip(actual_links, chapters):
        relative = link.removeprefix(project_local_path(base))
        target = SITE / "pages" / "library-work" / work_id / relative / "index.html"
        if not target.is_file():
            errors.append(f"{work_id}/{edition_id}: missing Sanskrit chapter route for chapter {chapter.get('chapter')}")
            continue
        target_html = target.read_text(encoding="utf-8")
        if "library-purana" not in target_html:
            errors.append(f"{work_id}/{edition_id}: chapter {chapter.get('chapter')} is not a Purāṇa reader page")
        if is_commentary:
            if "library-sanskrit-bhashya-edition" not in target_html:
                errors.append(f"{work_id}/{edition_id}: commentary chapter {chapter.get('chapter')} is missing bhāṣya page marker")
            if "library-purana-commentary-text" not in target_html:
                errors.append(f"{work_id}/{edition_id}: commentary chapter {chapter.get('chapter')} has no bhāṣya text")
        elif chapter.get("status") == "available":
            if "library-purana-chapter-text" not in target_html and "library-brahma-verse" not in target_html:
                errors.append(f"{work_id}/{edition_id}: root chapter {chapter.get('chapter')} has no Sanskrit text")


def verify_gita_verse_inventory() -> list[str]:
    """Keep the repository's complete, source-specific Gītā numbering intact."""
    errors: list[str] = []
    root = ROOT / "Scriptures/Data/bhagavad-gita-reader"
    expected_counts = [47, 72, 43, 42, 29, 47, 30, 28, 34, 42, 55, 20, 35, 27, 20, 24, 28, 78]
    seen: set[tuple[int, int]] = set()
    if not root.is_dir():
        return ["Gītā base Sanskrit source directory is missing"]
    for chapter, expected_count in enumerate(expected_counts, 1):
        path = root / f"chapter-{chapter:02d}.json"
        if not path.is_file():
            errors.append(f"Gītā base Sanskrit source is missing chapter {chapter}")
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        verses = data.get("common", {}).get("chapters", [{}])[0].get("verses", [])
        chapter_ids: set[int] = set()
        for verse in verses:
            number = str(verse.get("verse_number", ""))
            match = re.fullmatch(r"(\d+)(?:-(\d+))?", number)
            if not match:
                errors.append(f"Gītā chapter {chapter} has an unrecognized source verse label {number!r}")
                continue
            start = int(match.group(1))
            end = int(match.group(2) or start)
            if end < start or not verse.get("sanskrit_text", "").strip():
                errors.append(f"Gītā chapter {chapter} has an invalid or empty source verse range {number!r}")
            for verse_number in range(start, end + 1):
                key = (chapter, verse_number)
                if key in seen:
                    errors.append(f"Gītā source repeats verse {chapter}.{verse_number}")
                seen.add(key)
                chapter_ids.add(verse_number)
        expected_ids = set(range(1, expected_count + 1))
        if chapter_ids != expected_ids:
            errors.append(f"Gītā source chapter {chapter} numbering differs from its {expected_count}-verse source witness")
    if len(seen) != sum(expected_counts):
        errors.append(f"Gītā source inventory expected {sum(expected_counts)} source verse IDs, found {len(seen)}")
    return errors


def verify_gita_reader_rendering() -> list[str]:
    """Check Sanskrit editions share contents-only pages linked to full chapters."""
    errors: list[str] = []
    root = SITE / "pages/library-work/bhagavad-gita"
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    gita = next(work for work in catalog.get("works", []) if work.get("id") == "bhagavad-gita")
    work_page = (root / "index.html").read_text(encoding="utf-8")
    if 'class="home-page library-catalog-home vd-chrome-page library-work-page bhagavad-gita-work-page library-paired-work-page"' not in work_page:
        errors.append("Gītā work page is missing its paired-list body classes")
    if re.findall(r'<h3 class="hp-subsection-title">(.*?)</h3>', work_page) != [
        "Advaita", "Viśiṣṭādvaita", "Dvaita", "Śuddhādvaita", "Gauḍīya Vaiṣṇava", "Śaiva",
    ]:
        errors.append("Gītā work page sect groups are missing or out of order")
    if work_page.count('class="library-bhashya-pair"') != 20:
        errors.append("Gītā work page should pair the root text and 19 commentaries")
    if any(text in work_page for text in ("English editions", "संस्कृतपाठाः", "Existing editions")):
        errors.append("Gītā work page retains an old unpaired section")
    commentary_ids = [str(commentary["id"]) for commentary in gita.get("commentaries", [])]
    route_ids = [
        "english-translation",
        "sanskrit-text",
        *(f"with-{commentary_id}-bhashya" for commentary_id in commentary_ids),
        *(f"sanskrit-with-{commentary_id}-bhashya" for commentary_id in commentary_ids),
    ]
    pages: dict[str, str] = {}
    for route_id in route_ids:
        page_path = root / route_id / "index.html"
        if not page_path.is_file():
            errors.append(f"Gītā route is missing: {route_id}")
            continue
        pages[route_id] = page_path.read_text(encoding="utf-8")

    anchor_pattern = re.compile(r'<a class="library-unit-link"[^>]*href="#([^"]+)"')
    unit_href_pattern = re.compile(r'<a class="library-unit-link"[^>]*href="([^"]+)"')
    english_targets = anchor_pattern.findall(pages.get("english-translation", ""))
    if len(english_targets) != 18:
        errors.append(f"Gītā English contents should have 18 chapter anchors; found {len(english_targets)}")
    expected_labels = [
        f"अध्यायः {_deva_number(number)} — {_gita_sanskrit_chapter_title(number)}"
        for number in range(1, 19)
    ]
    shared_sanskrit_body = ""
    for route_id, html in pages.items():
        contents_match = re.search(
            r'<section class="hp-panel library-edition-contents" id="contents">(.*?)</section>',
            html,
            flags=re.DOTALL,
        )
        body_match = re.search(r"<body\b[^>]*>.*?</body>", html, flags=re.DOTALL)
        if not contents_match or not body_match:
            errors.append(f"Gītā {route_id} has no complete contents page")
            continue
        body_html = body_match.group(0)
        if re.search(r'<a\b[^>]*href="https?://', body_html):
            errors.append(f"Gītā {route_id} body contains a clickable external source link")

        if route_id.startswith("sanskrit-"):
            contents_html = contents_match.group(1)
            raw_labels = re.findall(r"<li>(.*?)</li>", contents_html, flags=re.DOTALL)
            labels = [unescape(re.sub(r"<[^>]+>", "", item)).strip() for item in raw_labels]
            commentary_id = (
                route_id.removeprefix("sanskrit-with-").removesuffix("-bhashya")
                if route_id.startswith("sanskrit-with-") else ""
            )
            if commentary_id == "yamuna":
                expected_yamuna_labels = [f"श्लोकः {_deva_number(number)}" for number in range(1, 33)]
                expected_reader = (
                    "/advaita/pages/library-work/bhagavad-gita/"
                    "sanskrit-with-yamuna-bhashya/chapters/chapter-1/"
                )
                expected_yamuna_hrefs = [
                    f"{expected_reader}#verse-{number}" for number in range(1, 33)
                ]
                if labels != expected_yamuna_labels:
                    errors.append("Gītārthasaṅgraha contents should link its 32 numbered stanzas")
                if unit_href_pattern.findall(contents_html) != expected_yamuna_hrefs:
                    errors.append("Gītārthasaṅgraha contents links do not target the single reader page")
                if any(re.search(r"[A-Za-z]", label) for label in labels):
                    errors.append("Gītārthasaṅgraha contents contain Latin-script text")
                reader_file = route_file(expected_reader)
                if not reader_file.is_file():
                    errors.append("Gītārthasaṅgraha single-page Sanskrit reader is missing")
                else:
                    reader_html = reader_file.read_text(encoding="utf-8")
                    stanza_ids = re.findall(
                        r'<p id="verse-(\d+)" class="library-sanskrit-text library-sanskrit-plain-verse"',
                        reader_html,
                    )
                    if stanza_ids != [str(number) for number in range(1, 33)]:
                        errors.append("Gītārthasaṅgraha reader does not contain all 32 anchored stanzas in order")
                    if "library-gita-root-verse" in reader_html or "library-gita-bhashya" in reader_html:
                        errors.append("Standalone Gītārthasaṅgraha should not be rendered as verse-by-verse Gītā bhāṣya")
                    reader_body = re.search(r"<body\b[^>]*>(.*?)</body>", reader_html, flags=re.DOTALL)
                    if reader_body and re.search(r"[A-Za-z]", re.sub(r"<[^>]+>", "", reader_body.group(1))):
                        errors.append("Gītārthasaṅgraha Sanskrit reader contains Latin-script body text")
                continue
            if commentary_id == "desika-raksha":
                expected_raksha_labels = [f"श्लोकः {_deva_number(number)}" for number in range(1, 33)]
                expected_reader = (
                    "/advaita/pages/library-work/bhagavad-gita/"
                    "sanskrit-with-desika-raksha-bhashya/chapters/chapter-1/"
                )
                expected_raksha_hrefs = [
                    f"{expected_reader}#verse-{number}" for number in range(1, 33)
                ]
                if labels != expected_raksha_labels:
                    errors.append("Gītārthasaṅgraha-rakṣā contents should link its 32 numbered stanzas")
                if unit_href_pattern.findall(contents_html) != expected_raksha_hrefs:
                    errors.append("Gītārthasaṅgraha-rakṣā contents links do not target the single reader page")
                if any(re.search(r"[A-Za-z]", label) for label in labels):
                    errors.append("Gītārthasaṅgraha-rakṣā contents contain Latin-script text")
                reader_file = route_file(expected_reader)
                if not reader_file.is_file():
                    errors.append("Gītārthasaṅgraha-rakṣā single-page Sanskrit reader is missing")
                else:
                    reader_html = reader_file.read_text(encoding="utf-8")
                    stanza_ids = re.findall(
                        r'<div id="verse-(\d+)" class="library-gita-commentary-pair">',
                        reader_html,
                    )
                    if stanza_ids != [str(number) for number in range(1, 33)]:
                        errors.append("Gītārthasaṅgraha-rakṣā reader does not contain all 32 anchored stanza pairs in order")
                    if reader_html.count("library-gita-root-verse") != 32 or reader_html.count("library-gita-bhashya") < 32:
                        errors.append("Gītārthasaṅgraha-rakṣā reader must pair all 32 roots with commentary")
                    reader_body = re.search(r"<body\b[^>]*>(.*?)</body>", reader_html, flags=re.DOTALL)
                    if reader_body and re.search(
                        r"[A-Za-z]",
                        unescape(re.sub(r"<[^>]+>", "", reader_body.group(1))),
                    ):
                        errors.append("Gītārthasaṅgraha-rakṣā Sanskrit reader contains Latin-script body text")
                continue
            if labels != expected_labels:
                errors.append(f"Gītā {route_id} does not have the shared 18-chapter Sanskrit contents")
            if any(re.search(r"[A-Za-z]", label) for label in labels):
                errors.append(f"Gītā {route_id} Sanskrit contents contain Latin-script text")
            chapter_hrefs = unit_href_pattern.findall(contents_html)
            chapter_prefix = (
                f"/advaita/pages/library-work/bhagavad-gita/{route_id}/chapters"
                if commentary_id and _gita_commentary_has_local_chapters(commentary_id)
                else "/advaita/pages/library-work/bhagavad-gita/chapters"
            )
            expected_hrefs = [f"{chapter_prefix}/chapter-{number}/" for number in range(1, 19)]
            if chapter_hrefs != expected_hrefs:
                errors.append(f"Gītā {route_id} chapter links do not point to their matching local chapter pages")
            if any(marker in html for marker in (
                "library-template-targets", "library-template-unit", "library-gita-verse", "library-sanskrit-plain-verse",
                "library-gita-bhashya", "library-wikisource-loader", "library-wikisource-local",
            )):
                errors.append(f"Gītā {route_id} contents page contains Sanskrit text below the chapter list")
            if 'lang="sa-Deva">भगवद्गीता — विषयसूची</h1>' not in html:
                errors.append(f"Gītā {route_id} does not use the shared Sanskrit contents title")
            body_signature = re.sub(r'href="[^"]+"', 'href="__chapter__"', body_html)
            if shared_sanskrit_body and body_signature != shared_sanskrit_body:
                errors.append(f"Gītā {route_id} is not identical to the other Sanskrit contents pages")
            shared_sanskrit_body = body_signature
        else:
            targets = anchor_pattern.findall(html)
            if targets != english_targets:
                errors.append(f"Gītā {route_id} contents do not match the English chapter anchors")
            hrefs = re.findall(r'<a\b[^>]*href="([^"]+)"', contents_match.group(1))
            if any(not href.startswith("#") for href in hrefs):
                errors.append(f"Gītā {route_id} contents contain a nonlocal source link")

    chapter_verse_total = 0
    for number in range(1, 19):
        chapter_href = f"/advaita/pages/library-work/bhagavad-gita/chapters/chapter-{number}/"
        chapter_file = route_file(chapter_href)
        if not chapter_file.is_file():
            errors.append(f"Gītā Sanskrit chapter page is missing: {number}")
            continue
        chapter_html = chapter_file.read_text(encoding="utf-8")
        expected_heading = f"अध्यायः {_deva_number(number)} — {_gita_sanskrit_chapter_title(number)}"
        if f'<h1 class="hp-home-title" lang="sa-Deva">{expected_heading}</h1>' not in chapter_html:
            errors.append(f"Gītā Sanskrit chapter {number} has the wrong Devanāgarī heading")
        verse_blocks = re.findall(
            r'<p class="library-sanskrit-text library-sanskrit-plain-verse" lang="sa-Deva">(.*?)</p>',
            chapter_html,
            flags=re.DOTALL,
        )
        expected_verses = _gita_chapter_verses(number)
        chapter_verse_total += len(verse_blocks)
        if len(verse_blocks) != len(expected_verses):
            errors.append(f"Gītā Sanskrit chapter {number} has {len(verse_blocks)} verses; expected {len(expected_verses)}")
        if any(re.search(r"[A-Za-z]", unescape(re.sub(r"<[^>]+>", "", verse))) for verse in verse_blocks):
            errors.append(f"Gītā Sanskrit chapter {number} contains Latin-script verse text")
        if f'href="/advaita/pages/library-work/bhagavad-gita/sanskrit-text/"' not in chapter_html:
            errors.append(f"Gītā Sanskrit chapter {number} has no working contents link")
    if chapter_verse_total != 701:
        errors.append(f"Gītā Sanskrit chapter pages should contain all 701 verses; found {chapter_verse_total}")

    supported_commentaries = [
        str(commentary["id"])
        for commentary in gita.get("commentaries", [])
        if _gita_commentary_has_local_chapters(str(commentary["id"]))
    ]
    marker_pattern = re.compile(r"॥\s*([०-९0-9]+)\s*[.-]\s*([०-९0-9]+)\s*॥")
    digit_map = str.maketrans("०१२३४५६७८९", "0123456789")
    for commentary_id in supported_commentaries:
        edition_id = f"sanskrit-with-{commentary_id}-bhashya"
        expected_edition_title = next(
            f"भगवद्गीता — {commentary['sanskritTitleDeva']}"
            for commentary in gita.get("commentaries", [])
            if str(commentary["id"]) == commentary_id
        )
        for number in range(1, 19):
            chapter_file = root / edition_id / "chapters" / f"chapter-{number}" / "index.html"
            if not chapter_file.is_file():
                errors.append(f"Gītā {edition_id} chapter page is missing: {number}")
                continue
            chapter_html = chapter_file.read_text(encoding="utf-8")
            if f'<h1 class="hp-home-title" lang="sa-Deva">{expected_edition_title}</h1>' not in chapter_html:
                errors.append(f"Gītā {edition_id} chapter {number} has the wrong Devanāgarī edition title")
            expected_heading = f'<h2 class="library-gita-chapter-title" lang="sa-Deva">अध्यायः {_deva_number(number)} — {_gita_sanskrit_chapter_title(number)}</h2>'
            if expected_heading not in chapter_html:
                errors.append(f"Gītā {edition_id} chapter {number} has the wrong Devanāgarī chapter heading")
            if f'href="/advaita/pages/library-work/bhagavad-gita/{edition_id}/"' not in chapter_html:
                errors.append(f"Gītā {edition_id} chapter {number} has no edition-specific contents link")
            root_blocks = re.findall(
                r'<p class="library-sanskrit-text (?:library-gita-root-verse|library-sanskrit-plain-verse)" lang="sa-Deva">(.*?)</p>',
                chapter_html,
                flags=re.DOTALL,
            )
            root_text = unescape("\n".join(re.sub(r"<[^>]+>", "", block) for block in root_blocks))
            actual_labels = [
                f"{chapter.translate(digit_map)}.{verse.translate(digit_map)}"
                for chapter, verse in marker_pattern.findall(root_text)
            ]
            expected_labels = [_gita_verse_number(verse) for verse in _gita_chapter_verses(number)]
            if actual_labels != expected_labels:
                errors.append(
                    f"Gītā {edition_id} chapter {number} root verses do not match the complete ordered Sanskrit chapter"
                )
            pairs = re.findall(
                r'<div class="library-gita-commentary-pair">(.*?)</div>',
                chapter_html,
                flags=re.DOTALL,
            )
            for pair in pairs:
                muted_root = "library-gita-root-verse" in pair
                plain_root = "library-sanskrit-plain-verse" in pair
                if not muted_root or plain_root:
                    errors.append(
                        f"Gītā {edition_id} chapter {number} does not keep each bhāṣya-edition root verse muted"
                    )
            pairs = re.findall(
                r'<div class="library-gita-commentary-pair">(.*?)</div>',
                chapter_html,
                flags=re.DOTALL,
            )
            for pair in pairs:
                root_positions = [
                    position
                    for position in (
                        pair.find("library-gita-root-verse"),
                        pair.find("library-sanskrit-plain-verse"),
                    )
                    if position >= 0
                ]
                root_position = min(root_positions) if root_positions else -1
                commentary_position = pair.find("library-gita-bhashya")
                if root_position < 0 or (commentary_position >= 0 and commentary_position < root_position):
                    errors.append(f"Gītā {edition_id} chapter {number} has a commentary block out of verse order")
                    break
            if commentary_id in _GITA_WIKISOURCE_COMMENTARY_TITLES:
                expected_commentaries = len(_gita_wikisource_commentary_groups(number, commentary_id))
                rendered_commentaries = chapter_html.count("library-gita-bhashya")
                if rendered_commentaries != expected_commentaries:
                    errors.append(
                        f"Gītā {edition_id} chapter {number} renders {rendered_commentaries} sourced bhāṣya blocks; expected {expected_commentaries}"
                    )
            elif commentary_id in {"desika", "hanumat"}:
                chapter_map = (_gita_local_bhashya_data(commentary_id).get("chapters") or {}).get(str(number), {})
                expected_commentaries = len(chapter_map)
                rendered_commentaries = chapter_html.count("library-gita-bhashya")
                if rendered_commentaries != expected_commentaries:
                    errors.append(
                        f"Gītā {edition_id} chapter {number} renders {rendered_commentaries} sourced bhāṣya blocks; expected {expected_commentaries}"
                    )

    for commentary_id in _GITA_WIKISOURCE_COMMENTARY_TITLES:
        total_groups = sum(
            len(_gita_wikisource_commentary_groups(number, commentary_id))
            for number in range(1, 19)
        )
        if total_groups < 100:
            errors.append(
                f"Gītā {commentary_id} pinned Sanskrit commentary extraction returned only {total_groups} groups"
            )

    shankara_one_intro, shankara_one_verses, _ = _gita_shankara_chapter(1)
    _, shankara_thirteen_verses, _ = _gita_shankara_chapter(13)
    _, _, shankara_two_groups = _gita_shankara_chapter(2)
    if len(shankara_one_intro) < 1000 or len(shankara_one_verses) != 47:
        errors.append("Śaṅkara Gītā chapter 1 source data must retain its introduction and 47 root verses")
    if (
        len(shankara_thirteen_verses) != 35
        or not shankara_thirteen_verses[0].startswith("अर्जुन उवाच")
        or not shankara_thirteen_verses[1].startswith("इदं शरीरं")
        or _gita_verse_number(shankara_thirteen_verses[-1]) != "13.35"
    ):
        errors.append("Śaṅkara Gītā chapter 13 source data must retain its question and 35 ordered root verses")
    if not any(labels == ("2.62", "2.63") for labels, _ in shankara_two_groups):
        errors.append("Śaṅkara Gītā chapter 2 source data must keep the grouped 2.62–2.63 commentary")

    chapter_18_source = ROOT / "Scriptures/Data/bhagavad-gita-shankara/chapter-18.json"
    if chapter_18_source.is_file():
        data = json.loads(chapter_18_source.read_text(encoding="utf-8"))
        verses = data.get("verses", [])
        if len(verses) != 78 or [unit.get("number") for unit in verses] != list(range(1, 79)):
            errors.append("Śaṅkara Gītā chapter 18 source data must contain all 78 numbered root verses")
        if sum(bool(unit.get("commentary")) for unit in verses) != 77 or verses[-1].get("commentary"):
            errors.append("Śaṅkara Gītā chapter 18 source data must keep 77 bhāṣya blocks without inventing 18.78")
    else:
        errors.append("Śaṅkara Gītā chapter 18 source data file is missing")

    shankara_chapter_one_file = (
        root / "sanskrit-with-shankara-bhashya" / "chapters" / "chapter-1" / "index.html"
    )
    if shankara_chapter_one_file.is_file():
        chapter_one_html = shankara_chapter_one_file.read_text(encoding="utf-8")
        if 'lang="sa-Deva">उपोद्घातः</h3>' not in chapter_one_html:
            errors.append("Śaṅkara Gītā chapter 1 must display its sourced उपोद्घातः on the chapter page")
        if "नारायणः परोऽव्यक्तादण्डमव्यक्तसम्भवम्" not in chapter_one_html:
            errors.append("Śaṅkara Gītā chapter 1 must retain the sourced prefatory Sanskrit prose")
        if chapter_one_html.count("library-gita-root-verse") != 47:
            errors.append("Śaṅkara Gītā chapter 1 must display all 47 root verses")
        if chapter_one_html.count("library-gita-bhashya") != 1:
            errors.append("Śaṅkara Gītā chapter 1 must show its prefatory prose once, without invented verse bhāṣya")
    else:
        errors.append("Śaṅkara Gītā chapter 1 reader page is missing")

    shankara_route = _wikisource_manifest().get("routes", {}).get("bhagavad-gita/sanskrit-with-shankara-bhashya", {})
    shankara_chapter_18 = shankara_route.get("pages", {}).get("18", {})
    shankara_record = _wikisource_record(
        gita,
        {"id": "sanskrit-with-shankara-bhashya", "kind": "sanskrit-bhashya"},
        "Chapter 18 — The Yoga of Liberation and Renunciation",
        "bhagavad-gita-chapters-chapter-18",
    )
    if (
        shankara_chapter_18.get("revisionId") != 422526
        or not shankara_record
        or shankara_record.get("file") != "bhagavad-gita-shankara/chapter-18.json"
    ):
        errors.append("Śaṅkara Gītā chapter 18 must retain its pinned source record")
    return errors


def verify_brahma_sutra_rendering() -> list[str]:
    """Check Brahma Sūtra contents parity and Bhāṣya root styling on all routes."""
    errors: list[str] = []
    root = SITE / "pages/library-work/brahma-sutras"
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    brahma = next(work for work in catalog.get("works", []) if work.get("id") == "brahma-sutras")
    editions = ["sanskrit-text", *(f"sanskrit-with-{item['id']}-bhashya" for item in brahma.get("commentaries", []))]
    expected_root_counts = {1: 134, 2: 157, 3: 186, 4: 78}
    ranges = _brahma_sutra_adhikarana_ranges()
    expected_ranges = {
        f"{item.get('start', '')}-{item.get('end', '')}"
        for item in ranges.values()
    }
    pada_reader_editions = {
        "sanskrit-text",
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
    source_route = _wikisource_manifest().get("routes", {}).get("brahma-sutras/sanskrit-text", {})
    for chapter, expected_count in expected_root_counts.items():
        record = (source_route.get("pages") or {}).get(str(chapter), {})
        source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
        source_text = source_path.read_text(encoding="utf-8") if source_path.is_file() else ""
        root_count = len(
            re.findall(
                r"(?m)^.+\s+ब्रसू[-–.]\s*"
                + str(chapter)
                + r"\.[०-९0-9]+\.[०-९0-9]+[a-z]?\s*$",
                source_text,
            )
        )
        if root_count != expected_count:
            errors.append(
                f"Brahma Sūtra plain Sanskrit chapter {chapter} has {root_count} sourced roots; expected {expected_count}"
            )

    shankara_route = _wikisource_manifest().get("routes", {}).get(
        "brahma-sutras/sanskrit-with-shankara-bhashya", {}
    )
    for chapter, expected_count in expected_root_counts.items():
        record = (shankara_route.get("pages") or {}).get(str(chapter), {})
        source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
        source_text = source_path.read_text(encoding="utf-8") if source_path.is_file() else ""
        root_count = source_text.count("[[ROOT]]")
        if root_count != expected_count or record.get("rootSutraCount") != expected_count:
            errors.append(
                f"Śaṅkara Brahma Sūtra chapter {chapter} has {root_count} explicitly paired roots; expected {expected_count}"
            )

    shared_labels: list[str] | None = None
    for edition_id in editions:
        index = root / edition_id / "index.html"
        if not index.is_file():
            errors.append(f"Brahma Sūtra Sanskrit contents page is missing: {edition_id}")
            continue
        index_page = Page(index.read_text(encoding="utf-8"))
        if len(index_page.unit_link_texts) != 209:
            errors.append(f"Brahma Sūtra {edition_id} contents has {len(index_page.unit_link_texts)} entries; expected 209")
        if shared_labels is None:
            shared_labels = index_page.unit_link_texts
        elif index_page.unit_link_texts != shared_labels:
            errors.append(f"Brahma Sūtra {edition_id} contents differ from the shared Sanskrit contents")
        if "library-sanskrit-bhashya-edition" not in index_page.body_classes and edition_id != "sanskrit-text":
            errors.append(f"Brahma Sūtra {edition_id} is missing its Bhāṣya edition marker")

        if edition_id != "sanskrit-text":
            linked_ranges: set[str] = set()
            adhikarana_links = 0
            for href in index_page.unit_links:
                parsed = urlparse(href)
                query = parse_qs(parsed.query)
                range_value = (query.get("sutra-range") or [""])[0]
                if not range_value:
                    continue
                adhikarana_links += 1
                linked_ranges.add(range_value)
                match = re.fullmatch(r"([1-4])\.([1-4])\.(\d+)-([1-4])\.([1-4])\.(\d+)", range_value)
                expected_path = (
                    f"/advaita/pages/library-work/brahma-sutras/{edition_id}/chapters/chapter-{match.group(1)}/"
                    if match else ""
                )
                expected_fragment = (
                    f"pada-{match.group(2)}"
                    if match and edition_id in pada_reader_editions
                    else "chapter-text"
                )
                if (
                    not match
                    or parsed.path != expected_path
                    or parsed.fragment != expected_fragment
                    or (match.group(1), match.group(2)) != (match.group(4), match.group(5))
                ):
                    errors.append(f"Brahma Sūtra {edition_id} adhikaraṇa link does not target its own sūtra range: {href}")
                    break
            if len(ranges) != 190 or adhikarana_links != 190 or linked_ranges != expected_ranges:
                errors.append(
                    f"Brahma Sūtra {edition_id} Sanskrit links should target all 190 isolated adhikaraṇa ranges; "
                    f"found {adhikarana_links} links"
                )

        if edition_id == "sanskrit-text":
            ranges = _brahma_sutra_adhikarana_ranges()
            expected_ranges = {
                f"{item.get('start', '')}-{item.get('end', '')}"
                for item in ranges.values()
            }
            ranges_by_pada: dict[str, list[tuple[int, int]]] = {}
            for item in ranges.values():
                start_parts = str(item.get("start", "")).split(".")
                end_parts = str(item.get("end", "")).split(".")
                if (
                    len(start_parts) != 3
                    or len(end_parts) != 3
                    or start_parts[:2] != end_parts[:2]
                    or not all(part.isdigit() for part in start_parts + end_parts)
                    or int(end_parts[2]) < int(start_parts[2])
                ):
                    errors.append(f"Brahma Sūtra adhikaraṇa has an invalid root range: {item}")
                    continue
                pada_key = ".".join(start_parts[:2])
                ranges_by_pada.setdefault(pada_key, []).append((int(start_parts[2]), int(end_parts[2])))
            for pada_key, pada_ranges in ranges_by_pada.items():
                cursor = 1
                for start_sutra, end_sutra in sorted(pada_ranges):
                    if start_sutra != cursor:
                        errors.append(f"Brahma Sūtra adhikaraṇa ranges have a gap or overlap at Pāda {pada_key}, sūtra {cursor}")
                        break
                    cursor = end_sutra + 1
                source_record = (_wikisource_manifest().get("routes", {}).get("brahma-sutras/sanskrit-text", {}).get("pages") or {}).get(pada_key, {})
                source_path = ROOT / "Scriptures/Data" / str(source_record.get("file", ""))
                source_text = source_path.read_text(encoding="utf-8") if source_path.is_file() else ""
                source_max = max((int(number) for number in re.findall(r"ब्रसू-" + re.escape(pada_key) + r"\.(\d+)", source_text)), default=0)
                if cursor - 1 != source_max:
                    errors.append(f"Brahma Sūtra adhikaraṇa ranges do not cover the complete root text in Pāda {pada_key}")
            linked_ranges: set[str] = set()
            adhikarana_links = 0
            for href in index_page.unit_links:
                parsed = urlparse(href)
                query = parse_qs(parsed.query)
                range_value = (query.get("sutra-range") or [""])[0]
                if not range_value:
                    continue
                adhikarana_links += 1
                linked_ranges.add(range_value)
                match = re.fullmatch(r"([1-4])\.([1-4])\.(\d+)-([1-4])\.([1-4])\.(\d+)", range_value)
                expected_path = f"/advaita/pages/library-work/brahma-sutras/sanskrit-text/chapters/chapter-{match.group(1)}/" if match else ""
                if (
                    not match
                    or parsed.path != expected_path
                    or parsed.fragment != f"pada-{match.group(2)}"
                    or (match.group(1), match.group(2)) != (match.group(4), match.group(5))
                ):
                    errors.append(f"Brahma Sūtra adhikaraṇa link does not target its matching sūtra range: {href}")
                    break
            if len(ranges) != 190 or adhikarana_links != 190 or linked_ranges != expected_ranges:
                errors.append(
                    f"Brahma Sūtra pure Sanskrit links should target all 190 isolated adhikaraṇa ranges; "
                    f"found {adhikarana_links} links and {len(ranges)} mapped ranges"
                )

        for chapter in range(1, 5):
            page_path = root / edition_id / "chapters" / f"chapter-{chapter}" / "index.html"
            if not page_path.is_file():
                errors.append(f"Brahma Sūtra {edition_id} chapter page is missing: {chapter}")
                continue
            if edition_id != "sanskrit-text":
                chapter_page = page_path.read_text(encoding="utf-8")
                counts = ",".join(str(count) for count in _brahma_sutra_pada_root_counts(chapter))
                if f'data-brahma-sutra-pada-counts="{counts}"' not in chapter_page:
                    errors.append(f"Brahma Sūtra {edition_id} chapter {chapter} is missing its four Pāda root counts")
            page_html = page_path.read_text(encoding="utf-8")
            if edition_id == "sanskrit-text":
                if 'data-root-only-text="true"' not in page_html:
                    errors.append(f"Brahma Sūtra plain Sanskrit chapter {chapter} is not marked root-only")
                continue
            if "library-sanskrit-bhashya-edition" not in page_html:
                errors.append(f"Brahma Sūtra {edition_id} chapter {chapter} is missing its Bhāṣya edition marker")
            if edition_id == "sanskrit-with-ramanuja-bhashya":
                record = _wikisource_record(
                    brahma,
                    {"id": edition_id, "kind": "sanskrit-bhashya"},
                    f"Chapter {chapter}",
                    f"chapter-{chapter}",
                )
                expected_file = (
                    "WikisourceSanskrit/853b1c7d5157a1dd.txt"
                    if chapter == 1
                    else "WikisourceSanskrit/1fbb607c6f755c56.txt"
                )
                expected_section = "" if chapter == 1 else str(chapter)
                if not record or record.get("file") != expected_file:
                    errors.append(
                        f"Rāmānuja Brahma Sūtra chapter {chapter} does not resolve to its pinned source volume"
                    )
                elif str(record.get("sourceSectionKey", "")) != expected_section:
                    errors.append(
                        f"Rāmānuja Brahma Sūtra chapter {chapter} does not select its exact source Adhyāya"
                    )
                emitted_files = re.findall(r'data-source-file="([^"]+)"', page_html)
                emitted_sections = re.findall(r'data-source-section-key="([^"]*)"', page_html)
                if expected_file not in emitted_files or expected_section not in emitted_sections:
                    errors.append(
                        f"Rāmānuja Brahma Sūtra chapter {chapter} reader does not emit its pinned volume and Adhyāya locator"
                    )
            if edition_id in {
                "sanskrit-with-vachaspati-misra-bhashya",
                "sanskrit-with-govindananda-bhashya",
                "sanskrit-with-ramanuja-bhashya",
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
                root_pages = (_wikisource_manifest().get("routes", {}).get(
                    "brahma-sutras/sanskrit-text", {}
                ).get("pages") or {})
                route_pages = (_wikisource_manifest().get("routes", {}).get(
                    f"brahma-sutras/{edition_id}", {}
                ).get("pages") or {})
                expected_root_files = [
                    str((root_pages.get(f"{chapter}.{pada}") or {}).get("file", ""))
                    for pada in range(1, 5)
                    if f"{chapter}.{pada}" in route_pages
                ]
                if edition_id == "sanskrit-with-ramanuja-bhashya":
                    emitted_maps = re.findall(
                        r'data-brahma-sutra-root-source-files="([^"]+)"', page_html
                    )
                    emitted_map = json.loads(unescape(emitted_maps[0])) if len(emitted_maps) == 1 else {}
                    expected_map = {
                        f"{chapter}.{pada}": str((root_pages.get(f"{chapter}.{pada}") or {}).get("file", ""))
                        for pada in range(1, 5)
                        if (root_pages.get(f"{chapter}.{pada}") or {}).get("file")
                    }
                    valid_root_mapping = emitted_map == expected_map and len(expected_map) == 4
                else:
                    emitted_root_files = re.findall(
                        r'data-brahma-sutra-root-source-file="([^"]+)"', page_html
                    )
                    valid_root_mapping = emitted_root_files == expected_root_files and all(expected_root_files) if expected_root_files else True
                if not valid_root_mapping:
                    errors.append(
                        f"Brahma Sūtra {edition_id} chapter {chapter} does not pair every sourced Bhāṣya Pāda with its canonical root text"
                    )
            if "library-wikisource-local" in page_html or "library-wikisource-api" in page_html:
                continue
            expected_roots = _brahma_sutra_root_pairs(chapter).count("library-commentary-root-verse")
            visible_roots = page_html.count("library-commentary-root-verse")
            if expected_roots < 1 or visible_roots != expected_roots:
                errors.append(
                    f"Brahma Sūtra {edition_id} chapter {chapter} has {visible_roots} muted root slots; expected {expected_roots}"
                )
            if "library-sanskrit-plain-verse" in page_html:
                errors.append(f"Brahma Sūtra {edition_id} chapter {chapter} styles a Bhāṣya root as plain Sanskrit")
            if not any(token in page_html for token in (
                "library-wikisource-local",
                "library-wikisource-api",
                "library-critical-edition-loader",
                "library-wikisource-loader",
            )):
                expected_locators = re.findall(
                    r'data-sutra-locator="([^"]+)"',
                    _brahma_sutra_root_pairs(chapter),
                )
                actual_locators = re.findall(r'data-sutra-locator="([^"]+)"', page_html)
                if actual_locators != expected_locators or len(actual_locators) != expected_roots:
                    errors.append(
                        f"Brahma Sūtra {edition_id} chapter {chapter} is missing exact locator tags for its section-filtered root sūtras"
                    )
    return errors


def _verify_brahma_chapter_reader(
    chapter: int, expected_verses: int, expected_speakers: int
) -> list[str]:
    """Check that a dedicated reader keeps every source verse and both edition links."""
    errors: list[str] = []
    label = f"Brahma Purāṇa chapter {chapter}"
    route = f"/advaita/pages/library-work/brahma-purana/chapter-{chapter}/"
    route_file_path = route_file(route)
    if not route_file_path.is_file():
        return [f"{label} combined reader is missing"]
    html = route_file_path.read_text(encoding="utf-8")
    verse_labels = re.findall(
        rf'<article class="library-brahma-verse" data-verse-number="({chapter}\.\d+)">', html
    )
    expected_labels = [f"{chapter}.{number}" for number in range(1, expected_verses + 1)]
    source = _brahma_purana_chapter_source(chapter)
    expected_units = expected_verses + expected_speakers + (1 if source["colophon"] else 0)
    if verse_labels != expected_labels:
        errors.append(
            f"{label} reader must render verses {chapter}.1–{chapter}.{expected_verses} in source order"
        )
    if html.count('class="library-brahma-speaker-unit"') != expected_speakers:
        errors.append(f"{label} must keep all {expected_speakers} speaker text blocks aligned")
    if html.count('class="library-brahma-word-for-word"') != expected_units:
        errors.append(
            f"{label} must render one Word for word disclosure for each of its {expected_units} reading units"
        )
    for class_name in ("library-brahma-script-pair", "library-brahma-deva", "library-brahma-iast", "library-brahma-translation"):
        if html.count(f'class="{class_name}"') != expected_units:
            errors.append(f"{label} must render {class_name} for all aligned reading units")
    if any(f"<h3>{heading}</h3>" in html for heading in ("Devanāgarī", "IAST", "Translation")):
        errors.append(f"{label} must not repeat language labels above each text block")
    if html.count("<summary>Word for word</summary>") != expected_units:
        errors.append(f"{label} must use the Word for word label for all disclosures")
    rendered_headings = re.findall(r'<h2 class="library-brahma-verse-number">([^<]+)</h2>', html)
    if rendered_headings != expected_labels:
        errors.append(f"{label} must show only numbered verse headings")
    if (
        "library-brahma-source-notes" in html
        or "Uncertain source readings" in html
        or "This reading follows the" in html
    ):
        errors.append(f"{label} must omit source notes and explanatory headings")

    for edition_id in ("english-translation", "sanskrit-text"):
        edition_path = route_file(f"/advaita/pages/library-work/brahma-purana/{edition_id}/")
        if not edition_path.is_file():
            errors.append(f"Brahma Purāṇa {edition_id} index is missing")
            continue
        edition_html = edition_path.read_text(encoding="utf-8")
        expected_route = (
            f"/advaita/pages/library-work/brahma-purana/sanskrit-text/chapter-{chapter}/"
            if edition_id == "sanskrit-text"
            else route
        )
        if expected_route not in edition_html:
            errors.append(f"Brahma Purāṇa {edition_id} chapter {chapter} link does not open the aligned reader")
    if [verse["number"] for verse in source["verses"]] != expected_labels:
        errors.append(
            f"{label} pinned source inventory changed from {expected_verses} numbered verses"
        )
    if sum(1 for verse in source["verses"] if verse.get("speaker")) != expected_speakers:
        errors.append(f"{label} pinned source speaker count changed from {expected_speakers}")
    return errors


def verify_brahma_contents() -> list[str]:
    errors: list[str] = []
    expected_hrefs = sorted(
        f"/advaita/pages/library-work/brahma-purana/chapter-{chapter}/"
        for chapter in _BRAHMA_PURANA_TRANSLATED_CHAPTERS
    )
    for edition_id in ("english-translation", "sanskrit-text"):
        edition_path = route_file(f"/advaita/pages/library-work/brahma-purana/{edition_id}/")
        if not edition_path.is_file():
            errors.append(f"Brahma Purāṇa {edition_id} contents are missing")
            continue
        html = edition_path.read_text(encoding="utf-8")
        if edition_id == "sanskrit-text":
            expected_sanskrit_hrefs = [
                f"/advaita/pages/library-work/brahma-purana/sanskrit-text/chapter-{chapter}/"
                for chapter in range(1, 247)
            ]
            hrefs = re.findall(
                r'<a class="library-unit-link"[^>]*href="([^"]*brahma-purana/sanskrit-text/chapter-\d+/)"',
                html,
            )
            if sorted(hrefs) != sorted(expected_sanskrit_hrefs):
                errors.append("Brahma Purāṇa sanskrit-text reader links differ from the 246 Sanskrit chapters")
            pending = html.count('class="library-unit-pending"')
            if pending:
                errors.append(f"Brahma Purāṇa sanskrit-text has {pending} pending entries; expected 0")
            if len(hrefs) != 246:
                errors.append("Brahma Purāṇa sanskrit-text contents do not list all 246 chapters")
            continue
        hrefs = re.findall(
            r'<a class="library-unit-link"[^>]*href="([^"]*brahma-purana/chapter-\d+/)"', html
        )
        if sorted(hrefs) != expected_hrefs:
            errors.append(f"Brahma Purāṇa {edition_id} reader links differ from translated chapters")
        pending = html.count('class="library-unit-pending"')
        if pending != 246 - len(_BRAHMA_PURANA_TRANSLATED_CHAPTERS):
            errors.append(
                f"Brahma Purāṇa {edition_id} has {pending} pending entries; expected "
                f"{246 - len(_BRAHMA_PURANA_TRANSLATED_CHAPTERS)}"
            )
        if len(hrefs) + pending != 246:
            errors.append(f"Brahma Purāṇa {edition_id} contents do not list all 246 chapters")
    english_path = route_file("/advaita/pages/library-work/brahma-purana/english-translation/")
    if english_path.is_file():
        english_html = english_path.read_text(encoding="utf-8")
        if "Chapter 1 - On the first creation" not in english_html or "Chapter 246 - " not in english_html:
            errors.append("Brahma Purāṇa English contents do not show source chapter 1 through 246")
    return errors


def verify_brahma_chapter_one() -> list[str]:
    return _verify_brahma_chapter_reader(1, 56, 2)


def verify_brahma_chapter_two() -> list[str]:
    return _verify_brahma_chapter_reader(2, 57, 3)


def verify_brahma_chapter_three() -> list[str]:
    return _verify_brahma_chapter_reader(3, 126, 6)


def verify_brahma_chapter_four() -> list[str]:
    return _verify_brahma_chapter_reader(4, 122, 7)


def verify_brahma_chapter_five() -> list[str]:
    return _verify_brahma_chapter_reader(5, 64, 2)


def verify_brahma_chapter_six() -> list[str]:
    return _verify_brahma_chapter_reader(6, 54, 6)


def verify_brahma_chapter_seven() -> list[str]:
    return _verify_brahma_chapter_reader(7, 109, 11)


def verify_brahma_chapter_eight() -> list[str]:
    return _verify_brahma_chapter_reader(8, 95, 6)


def verify_brahma_chapter_nine() -> list[str]:
    return _verify_brahma_chapter_reader(9, 36, 1)


def verify_brahma_chapter_ten() -> list[str]:
    return _verify_brahma_chapter_reader(10, 68, 3)


def verify_brahma_chapter_eleven() -> list[str]:
    return _verify_brahma_chapter_reader(11, 61, 5)


def verify_brahma_chapter_twelve() -> list[str]:
    return _verify_brahma_chapter_reader(12, 51, 3)


def verify_brahma_chapter_thirteen() -> list[str]:
    return _verify_brahma_chapter_reader(13, 213, 3)


def verify_brahma_chapter_fourteen() -> list[str]:
    return _verify_brahma_chapter_reader(14, 57, 1)


def verify_brahma_chapter_fifteen() -> list[str]:
    return _verify_brahma_chapter_reader(15, 62, 3)


def verify_brahma_chapter_sixteen() -> list[str]:
    return _verify_brahma_chapter_reader(16, 59, 2)


def verify_brahma_chapter_seventeen() -> list[str]:
    return _verify_brahma_chapter_reader(17, 40, 6)


def verify_brahma_chapter_eighteen() -> list[str]:
    return _verify_brahma_chapter_reader(18, 62, 1)


def verify_brahma_chapter_nineteen() -> list[str]:
    return _verify_brahma_chapter_reader(19, 29, 1)


def verify_brahma_chapter_twenty() -> list[str]:
    return _verify_brahma_chapter_reader(20, 99, 1)


def verify_brahma_chapter_twenty_one() -> list[str]:
    return _verify_brahma_chapter_reader(21, 27, 1)


def verify_brahma_chapter_twenty_two() -> list[str]:
    return _verify_brahma_chapter_reader(22, 50, 1)


def verify_brahma_chapter_twenty_three() -> list[str]:
    return _verify_brahma_chapter_reader(23, 44, 2)


def verify_brahma_chapter_twenty_four() -> list[str]:
    return _verify_brahma_chapter_reader(24, 26, 1)


def verify_brahma_chapter_twenty_five() -> list[str]:
    return _verify_brahma_chapter_reader(25, 86, 2)


def verify_brahma_chapter_twenty_six() -> list[str]:
    return _verify_brahma_chapter_reader(26, 37, 6)


def verify_brahma_chapter_twenty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(27, 80, 2)


def verify_brahma_chapter_twenty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(28, 64, 3)


def verify_brahma_chapter_twenty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(29, 61, 2)


def verify_brahma_chapter_thirty() -> list[str]:
    return _verify_brahma_chapter_reader(30, 92, 6)


def verify_brahma_chapter_thirty_one() -> list[str]:
    return _verify_brahma_chapter_reader(31, 39, 3)


def verify_brahma_chapter_thirty_two() -> list[str]:
    return _verify_brahma_chapter_reader(32, 109, 19)


def verify_brahma_chapter_thirty_three() -> list[str]:
    return _verify_brahma_chapter_reader(33, 49, 5)


def verify_brahma_chapter_thirty_five() -> list[str]:
    return _verify_brahma_chapter_reader(35, 64, 22)


def verify_brahma_chapter_thirty_six() -> list[str]:
    return _verify_brahma_chapter_reader(36, 135, 5)


def verify_brahma_chapter_thirty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(37, 30, 7)


def verify_brahma_chapter_thirty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(38, 40, 14)


def verify_brahma_chapter_forty() -> list[str]:
    return _verify_brahma_chapter_reader(40, 137, 7)


def verify_brahma_chapter_forty_one() -> list[str]:
    return _verify_brahma_chapter_reader(41, 93, 5)


def verify_brahma_chapter_forty_two() -> list[str]:
    return _verify_brahma_chapter_reader(42, 49, 1)


def verify_brahma_chapter_forty_three() -> list[str]:
    return _verify_brahma_chapter_reader(43, 89, 3)


def verify_brahma_chapter_forty_four() -> list[str]:
    return _verify_brahma_chapter_reader(44, 79, 1)


def verify_brahma_chapter_forty_five() -> list[str]:
    return _verify_brahma_chapter_reader(45, 89, 8)


def verify_brahma_chapter_forty_six() -> list[str]:
    return _verify_brahma_chapter_reader(46, 30, 2)


def verify_brahma_chapter_forty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(47, 98, 11)


def verify_brahma_chapter_forty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(48, 12, 2)


def verify_brahma_chapter_forty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(49, 71, 1)


def verify_brahma_chapter_fifty() -> list[str]:
    return _verify_brahma_chapter_reader(50, 59, 8)


def verify_brahma_chapter_fifty_one() -> list[str]:
    return _verify_brahma_chapter_reader(51, 68, 8)


def verify_brahma_chapter_fifty_two() -> list[str]:
    return _verify_brahma_chapter_reader(52, 19, 1)


def verify_brahma_chapter_fifty_three() -> list[str]:
    return _verify_brahma_chapter_reader(53, 43, 10)


def verify_brahma_chapter_fifty_four() -> list[str]:
    return _verify_brahma_chapter_reader(54, 25, 2)


def verify_brahma_chapter_fifty_five() -> list[str]:
    return _verify_brahma_chapter_reader(55, 35, 4)


def verify_brahma_chapter_fifty_six() -> list[str]:
    return _verify_brahma_chapter_reader(56, 74, 12)


def verify_brahma_chapter_fifty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(57, 61, 1)


def verify_brahma_chapter_fifty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(58, 77, 3)


def verify_brahma_chapter_fifty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(59, 91, 13)


def verify_brahma_chapter_sixty() -> list[str]:
    return _verify_brahma_chapter_reader(60, 65, 3)


def verify_brahma_chapter_sixty_one() -> list[str]:
    return _verify_brahma_chapter_reader(61, 57, 1)


def verify_brahma_chapter_sixty_two() -> list[str]:
    return _verify_brahma_chapter_reader(62, 23, 1)


def verify_brahma_chapter_sixty_three() -> list[str]:
    return _verify_brahma_chapter_reader(63, 22, 3)


def verify_brahma_chapter_sixty_four() -> list[str]:
    return _verify_brahma_chapter_reader(64, 20, 1)


def verify_brahma_chapter_sixty_five() -> list[str]:
    return _verify_brahma_chapter_reader(65, 99, 3)


def verify_brahma_chapter_sixty_six() -> list[str]:
    return _verify_brahma_chapter_reader(66, 23, 5)


def verify_brahma_chapter_sixty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(67, 81, 3)


def verify_brahma_chapter_sixty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(68, 77, 2)


def verify_brahma_chapter_sixty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(69, 43, 1)


def verify_brahma_chapter_seventy() -> list[str]:
    return _verify_brahma_chapter_reader(70, 41, 7)


def verify_brahma_chapter_seventy_one() -> list[str]:
    return _verify_brahma_chapter_reader(71, 42, 12)


def verify_brahma_chapter_seventy_two() -> list[str]:
    return _verify_brahma_chapter_reader(72, 36, 3)


def verify_brahma_chapter_seventy_three() -> list[str]:
    return _verify_brahma_chapter_reader(73, 69, 18)


def verify_brahma_chapter_seventy_four() -> list[str]:
    return _verify_brahma_chapter_reader(74, 88, 28)


def verify_brahma_chapter_seventy_five() -> list[str]:
    return _verify_brahma_chapter_reader(75, 50, 11)


def verify_brahma_chapter_seventy_six() -> list[str]:
    return _verify_brahma_chapter_reader(76, 22, 8)


def verify_brahma_chapter_seventy_seven() -> list[str]:
    return _verify_brahma_chapter_reader(77, 15, 3)


def verify_brahma_chapter_seventy_eight() -> list[str]:
    return _verify_brahma_chapter_reader(78, 77, 14)


def verify_brahma_chapter_seventy_nine() -> list[str]:
    return _verify_brahma_chapter_reader(79, 22, 2)


def verify_brahma_chapter_eighty() -> list[str]:
    return _verify_brahma_chapter_reader(80, 93, 19)


def verify_brahma_chapter_eighty_one() -> list[str]:
    return _verify_brahma_chapter_reader(81, 22, 3)


def verify_brahma_chapter_eighty_two() -> list[str]:
    return _verify_brahma_chapter_reader(82, 16, 1)


def verify_brahma_chapter_eighty_three() -> list[str]:
    return _verify_brahma_chapter_reader(83, 29, 10)


def verify_brahma_chapter_eighty_four() -> list[str]:
    return _verify_brahma_chapter_reader(84, 20, 1)


def verify_brahma_chapter_eighty_five() -> list[str]:
    return _verify_brahma_chapter_reader(85, 24, 11)


def verify_brahma_chapter_eighty_six() -> list[str]:
    return _verify_brahma_chapter_reader(86, 50, 22)


def verify_brahma_chapter_eighty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(87, 70, 11)


def verify_brahma_chapter_eighty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(88, 26, 6)


def verify_brahma_chapter_eighty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(89, 47, 8)


def verify_brahma_chapter_ninety() -> list[str]:
    return _verify_brahma_chapter_reader(90, 36, 14)


def verify_brahma_chapter_ninety_one() -> list[str]:
    return _verify_brahma_chapter_reader(91, 12, 1)


def verify_brahma_chapter_ninety_two() -> list[str]:
    return _verify_brahma_chapter_reader(92, 49, 13)


def verify_brahma_chapter_ninety_three() -> list[str]:
    return _verify_brahma_chapter_reader(93, 27, 8)


def verify_brahma_chapter_ninety_four() -> list[str]:
    return _verify_brahma_chapter_reader(94, 50, 14)


def verify_brahma_chapter_ninety_five() -> list[str]:
    return _verify_brahma_chapter_reader(95, 32, 15)


def verify_brahma_chapter_ninety_six() -> list[str]:
    return _verify_brahma_chapter_reader(96, 27, 5)


def verify_brahma_chapter_ninety_seven() -> list[str]:
    return _verify_brahma_chapter_reader(97, 33, 8)


def verify_brahma_chapter_ninety_eight() -> list[str]:
    return _verify_brahma_chapter_reader(98, 22, 3)


def verify_brahma_chapter_ninety_nine() -> list[str]:
    return _verify_brahma_chapter_reader(99, 12, 4)


def verify_brahma_chapter_one_hundred() -> list[str]:
    return _verify_brahma_chapter_reader(100, 31, 4)


def verify_brahma_chapter_one_hundred_one() -> list[str]:
    return _verify_brahma_chapter_reader(101, 20, 6)


def verify_brahma_chapter_one_hundred_two() -> list[str]:
    return _verify_brahma_chapter_reader(102, 11, 1)


def verify_brahma_chapter_one_hundred_three() -> list[str]:
    return _verify_brahma_chapter_reader(103, 12, 1)


def verify_brahma_chapter_one_hundred_four() -> list[str]:
    return _verify_brahma_chapter_reader(104, 90, 40)


def verify_brahma_chapter_one_hundred_five() -> list[str]:
    return _verify_brahma_chapter_reader(105, 30, 5)


def verify_brahma_chapter_one_hundred_six() -> list[str]:
    return _verify_brahma_chapter_reader(106, 57, 12)


def verify_brahma_chapter_one_hundred_seven() -> list[str]:
    return _verify_brahma_chapter_reader(107, 69, 23)


def verify_brahma_chapter_one_hundred_eight() -> list[str]:
    return _verify_brahma_chapter_reader(108, 123, 48)


def verify_brahma_chapter_one_hundred_nine() -> list[str]:
    return _verify_brahma_chapter_reader(109, 57, 12)


def verify_brahma_chapter_one_hundred_ten() -> list[str]:
    return _verify_brahma_chapter_reader(110, 229, 76)


def verify_brahma_chapter_one_hundred_eleven() -> list[str]:
    return _verify_brahma_chapter_reader(111, 86, 36)


def verify_brahma_chapter_one_hundred_twelve() -> list[str]:
    return _verify_brahma_chapter_reader(112, 28, 6)


def verify_brahma_chapter_one_hundred_thirteen() -> list[str]:
    return _verify_brahma_chapter_reader(113, 23, 1)


def verify_brahma_chapter_one_hundred_fourteen() -> list[str]:
    return _verify_brahma_chapter_reader(114, 25, 7)


def verify_brahma_chapter_one_hundred_fifteen() -> list[str]:
    return _verify_brahma_chapter_reader(115, 20, 4)


def verify_brahma_chapter_one_hundred_sixteen() -> list[str]:
    return _verify_brahma_chapter_reader(116, 25, 10)


def verify_brahma_chapter_one_hundred_seventeen() -> list[str]:
    return _verify_brahma_chapter_reader(117, 20, 9)


def verify_brahma_chapter_thirty_four() -> list[str]:
    return _verify_brahma_chapter_reader(34, 101, 23)


def verify_brahma_chapter_thirty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(39, 97, 19)


def verify_brahma_chapter_one_hundred_eighteen() -> list[str]:
    return _verify_brahma_chapter_reader(118, 33, 4)


def verify_brahma_chapter_one_hundred_nineteen() -> list[str]:
    return _verify_brahma_chapter_reader(119, 20, 9)


def verify_brahma_chapter_one_hundred_twenty() -> list[str]:
    return _verify_brahma_chapter_reader(120, 18, 4)


def verify_brahma_chapter_one_hundred_twenty_one() -> list[str]:
    return _verify_brahma_chapter_reader(121, 26, 8)


def verify_brahma_chapter_one_hundred_twenty_two() -> list[str]:
    return _verify_brahma_chapter_reader(122, 105, 22)


def verify_brahma_chapter_one_hundred_twenty_three() -> list[str]:
    return _verify_brahma_chapter_reader(123, 217, 67)


def verify_brahma_chapter_one_hundred_twenty_four() -> list[str]:
    return _verify_brahma_chapter_reader(124, 140, 44)


def verify_brahma_chapter_one_hundred_twenty_five() -> list[str]:
    return _verify_brahma_chapter_reader(125, 56, 24)


def verify_brahma_chapter_one_hundred_twenty_six() -> list[str]:
    return _verify_brahma_chapter_reader(126, 40, 13)


def verify_brahma_chapter_one_hundred_twenty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(127, 64, 27)


def verify_brahma_chapter_one_hundred_twenty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(128, 84, 15)


def verify_brahma_chapter_one_hundred_twenty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(129, 127, 22)


def verify_brahma_chapter_one_hundred_thirty() -> list[str]:
    return _verify_brahma_chapter_reader(130, 34, 11)


def verify_brahma_chapter_one_hundred_thirty_one() -> list[str]:
    return _verify_brahma_chapter_reader(131, 57, 9)


def verify_brahma_chapter_one_hundred_thirty_two() -> list[str]:
    return _verify_brahma_chapter_reader(132, 9, 1)


def verify_brahma_chapter_one_hundred_thirty_three() -> list[str]:
    return _verify_brahma_chapter_reader(133, 26, 7)


def verify_brahma_chapter_one_hundred_thirty_four() -> list[str]:
    return _verify_brahma_chapter_reader(134, 16, 1)


def verify_brahma_chapter_one_hundred_thirty_five() -> list[str]:
    return _verify_brahma_chapter_reader(135, 27, 5)


def verify_brahma_chapter_one_hundred_thirty_six() -> list[str]:
    return _verify_brahma_chapter_reader(136, 43, 11)


def verify_brahma_chapter_one_hundred_thirty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(137, 41, 7)


def verify_brahma_chapter_one_hundred_thirty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(138, 41, 15)


def verify_brahma_chapter_one_hundred_thirty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(139, 20, 6)


def verify_brahma_chapter_one_hundred_forty() -> list[str]:
    return _verify_brahma_chapter_reader(140, 40, 16)


def verify_brahma_chapter_one_hundred_forty_one() -> list[str]:
    return _verify_brahma_chapter_reader(141, 30, 17)


def verify_brahma_chapter_one_hundred_forty_two() -> list[str]:
    return _verify_brahma_chapter_reader(142, 14, 4)


def verify_brahma_chapter_one_hundred_forty_three() -> list[str]:
    return _verify_brahma_chapter_reader(143, 17, 3)


def verify_brahma_chapter_one_hundred_forty_four() -> list[str]:
    return _verify_brahma_chapter_reader(144, 27, 8)


def verify_brahma_chapter_one_hundred_forty_five() -> list[str]:
    return _verify_brahma_chapter_reader(145, 14, 1)


def verify_brahma_chapter_one_hundred_forty_six() -> list[str]:
    return _verify_brahma_chapter_reader(146, 45, 18)


def verify_brahma_chapter_one_hundred_forty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(147, 23, 3)


def verify_brahma_chapter_one_hundred_forty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(148, 27, 1)


def verify_brahma_chapter_one_hundred_forty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(149, 19, 1)


def verify_brahma_chapter_one_hundred_fifty() -> list[str]:
    return _verify_brahma_chapter_reader(150, 23, 1)


def verify_brahma_chapter_one_hundred_fifty_one() -> list[str]:
    return _verify_brahma_chapter_reader(151, 29, 3)


def verify_brahma_chapter_one_hundred_fifty_two() -> list[str]:
    return _verify_brahma_chapter_reader(152, 42, 7)


def verify_brahma_chapter_one_hundred_fifty_three() -> list[str]:
    return _verify_brahma_chapter_reader(153, 16, 1)


def verify_brahma_chapter_one_hundred_fifty_four() -> list[str]:
    return _verify_brahma_chapter_reader(154, 34, 1)


def verify_brahma_chapter_one_hundred_fifty_five() -> list[str]:
    return _verify_brahma_chapter_reader(155, 14, 1)


def verify_brahma_chapter_one_hundred_fifty_six() -> list[str]:
    return _verify_brahma_chapter_reader(156, 11, 1)


def verify_brahma_chapter_one_hundred_fifty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(157, 31, 5)


def verify_brahma_chapter_one_hundred_fifty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(158, 40, 8)


def verify_brahma_chapter_one_hundred_fifty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(159, 49, 24)


def verify_brahma_chapter_one_hundred_sixty() -> list[str]:
    return _verify_brahma_chapter_reader(160, 22, 5)


def verify_brahma_chapter_one_hundred_sixty_one() -> list[str]:
    return _verify_brahma_chapter_reader(161, 78, 14)


def verify_brahma_chapter_one_hundred_sixty_two() -> list[str]:
    return _verify_brahma_chapter_reader(162, 33, 5)


def verify_brahma_chapter_one_hundred_sixty_three() -> list[str]:
    return _verify_brahma_chapter_reader(163, 53, 15)


def verify_brahma_chapter_one_hundred_sixty_four() -> list[str]:
    return _verify_brahma_chapter_reader(164, 54, 12)


def verify_brahma_chapter_one_hundred_sixty_five() -> list[str]:
    return _verify_brahma_chapter_reader(165, 48, 14)


def verify_brahma_chapter_one_hundred_sixty_six() -> list[str]:
    return _verify_brahma_chapter_reader(166, 13, 2)


def verify_brahma_chapter_one_hundred_sixty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(167, 33, 10)


def verify_brahma_chapter_one_hundred_sixty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(168, 38, 7)


def verify_brahma_chapter_one_hundred_sixty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(169, 49, 10)


def verify_brahma_chapter_one_hundred_seventy() -> list[str]:
    return _verify_brahma_chapter_reader(170, 89, 33)


def verify_brahma_chapter_one_hundred_seventy_one() -> list[str]:
    return _verify_brahma_chapter_reader(171, 48, 23)


def verify_brahma_chapter_one_hundred_seventy_two() -> list[str]:
    return _verify_brahma_chapter_reader(172, 20, 3)


def verify_brahma_chapter_one_hundred_seventy_three() -> list[str]:
    return _verify_brahma_chapter_reader(173, 39, 5)


def verify_brahma_chapter_one_hundred_seventy_four() -> list[str]:
    return _verify_brahma_chapter_reader(174, 33, 1)


def verify_brahma_chapter_one_hundred_seventy_five() -> list[str]:
    return _verify_brahma_chapter_reader(175, 90, 20)


def verify_brahma_chapter_one_hundred_seventy_six() -> list[str]:
    return _verify_brahma_chapter_reader(176, 63, 4)


def verify_brahma_chapter_one_hundred_seventy_seven() -> list[str]:
    return _verify_brahma_chapter_reader(177, 30, 2)


def verify_brahma_chapter_one_hundred_seventy_eight() -> list[str]:
    return _verify_brahma_chapter_reader(178, 194, 29)


def verify_brahma_chapter_one_hundred_seventy_nine() -> list[str]:
    return _verify_brahma_chapter_reader(179, 75, 2)


def verify_brahma_chapter_one_hundred_eighty() -> list[str]:
    return _verify_brahma_chapter_reader(180, 42, 1)


def verify_brahma_chapter_one_hundred_eighty_one() -> list[str]:
    return _verify_brahma_chapter_reader(181, 53, 8)


def verify_brahma_chapter_one_hundred_eighty_two() -> list[str]:
    return _verify_brahma_chapter_reader(182, 32, 9)


def verify_brahma_chapter_one_hundred_eighty_three() -> list[str]:
    return _verify_brahma_chapter_reader(183, 11, 5)


def verify_brahma_chapter_one_hundred_eighty_four() -> list[str]:
    return _verify_brahma_chapter_reader(184, 60, 5)


def verify_brahma_chapter_one_hundred_eighty_five() -> list[str]:
    return _verify_brahma_chapter_reader(185, 56, 11)


def verify_brahma_chapter_one_hundred_eighty_six() -> list[str]:
    return _verify_brahma_chapter_reader(186, 13, 2)


def verify_brahma_chapter_one_hundred_eighty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(187, 61, 11)


def verify_brahma_chapter_one_hundred_eighty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(188, 49, 9)


def verify_brahma_chapter_one_hundred_eighty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(189, 58, 6)


def verify_brahma_chapter_one_hundred_ninety() -> list[str]:
    return _verify_brahma_chapter_reader(190, 48, 9)


def verify_brahma_chapter_one_hundred_ninety_one() -> list[str]:
    return _verify_brahma_chapter_reader(191, 33, 1)


def verify_brahma_chapter_one_hundred_ninety_two() -> list[str]:
    return _verify_brahma_chapter_reader(192, 86, 9)


def verify_brahma_chapter_one_hundred_ninety_three() -> list[str]:
    return _verify_brahma_chapter_reader(193, 90, 9)


def verify_brahma_chapter_one_hundred_ninety_four() -> list[str]:
    return _verify_brahma_chapter_reader(194, 32, 4)


def verify_brahma_chapter_one_hundred_ninety_five() -> list[str]:
    return _verify_brahma_chapter_reader(195, 18, 1)


def verify_brahma_chapter_one_hundred_ninety_six() -> list[str]:
    return _verify_brahma_chapter_reader(196, 45, 1)


def verify_brahma_chapter_one_hundred_ninety_seven() -> list[str]:
    return _verify_brahma_chapter_reader(197, 21, 4)


def verify_brahma_chapter_one_hundred_ninety_eight() -> list[str]:
    return _verify_brahma_chapter_reader(198, 19, 4)


def verify_brahma_chapter_one_hundred_ninety_nine() -> list[str]:
    return _verify_brahma_chapter_reader(199, 12, 1)


def verify_brahma_chapter_two_hundred() -> list[str]:
    return _verify_brahma_chapter_reader(200, 30, 11)


def verify_brahma_chapter_two_hundred_one() -> list[str]:
    return _verify_brahma_chapter_reader(201, 28, 7)


def verify_brahma_chapter_two_hundred_two() -> list[str]:
    return _verify_brahma_chapter_reader(202, 35, 4)


def verify_brahma_chapter_two_hundred_three() -> list[str]:
    return _verify_brahma_chapter_reader(203, 73, 16)


def verify_brahma_chapter_two_hundred_four() -> list[str]:
    return _verify_brahma_chapter_reader(204, 18, 4)


def verify_brahma_chapter_two_hundred_five() -> list[str]:
    return _verify_brahma_chapter_reader(205, 22, 9)


def verify_brahma_chapter_two_hundred_six() -> list[str]:
    return _verify_brahma_chapter_reader(206, 50, 7)


def verify_brahma_chapter_two_hundred_seven() -> list[str]:
    return _verify_brahma_chapter_reader(207, 44, 10)


def verify_brahma_chapter_two_hundred_eight() -> list[str]:
    return _verify_brahma_chapter_reader(208, 39, 10)


def verify_brahma_chapter_two_hundred_nine() -> list[str]:
    return _verify_brahma_chapter_reader(209, 22, 3)


def verify_brahma_chapter_two_hundred_ten() -> list[str]:
    return _verify_brahma_chapter_reader(210, 58, 13)


def verify_brahma_chapter_two_hundred_eleven() -> list[str]:
    return _verify_brahma_chapter_reader(211, 12, 3)


def verify_brahma_chapter_two_hundred_twelve() -> list[str]:
    return _verify_brahma_chapter_reader(212, 95, 15)


def verify_brahma_chapter_two_hundred_thirteen() -> list[str]:
    return _verify_brahma_chapter_reader(213, 171, 13)


def verify_brahma_chapter_two_hundred_fourteen() -> list[str]:
    return _verify_brahma_chapter_reader(214, 128, 2)


def verify_brahma_chapter_two_hundred_fifteen() -> list[str]:
    return _verify_brahma_chapter_reader(215, 142, 10)


def verify_brahma_chapter_two_hundred_sixteen() -> list[str]:
    return _verify_brahma_chapter_reader(216, 89, 2)


def verify_brahma_chapter_two_hundred_seventeen() -> list[str]:
    return _verify_brahma_chapter_reader(217, 118, 11)


def verify_brahma_chapter_two_hundred_eighteen() -> list[str]:
    return _verify_brahma_chapter_reader(218, 32, 2)


def verify_brahma_chapter_two_hundred_nineteen() -> list[str]:
    return _verify_brahma_chapter_reader(219, 116, 8)


def verify_brahma_chapter_two_hundred_twenty() -> list[str]:
    return _verify_brahma_chapter_reader(220, 212, 8)


def verify_brahma_chapter_two_hundred_twenty_one() -> list[str]:
    return _verify_brahma_chapter_reader(221, 170, 3)


def verify_brahma_chapter_two_hundred_twenty_two() -> list[str]:
    return _verify_brahma_chapter_reader(222, 56, 2)


def verify_brahma_chapter_two_hundred_twenty_three() -> list[str]:
    return _verify_brahma_chapter_reader(223, 65, 4)


def verify_brahma_chapter_two_hundred_twenty_four() -> list[str]:
    return _verify_brahma_chapter_reader(224, 56, 8)


def verify_brahma_chapter_two_hundred_twenty_five() -> list[str]:
    return _verify_brahma_chapter_reader(225, 63, 8)


def verify_brahma_chapter_two_hundred_twenty_six() -> list[str]:
    return _verify_brahma_chapter_reader(226, 67, 4)


def verify_brahma_chapter_two_hundred_twenty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(227, 50, 2)


def verify_brahma_chapter_two_hundred_twenty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(228, 152, 30)


def verify_brahma_chapter_two_hundred_twenty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(229, 88, 8)


def verify_brahma_chapter_two_hundred_thirty() -> list[str]:
    return _verify_brahma_chapter_reader(230, 82, 6)


def verify_brahma_chapter_two_hundred_thirty_one() -> list[str]:
    return _verify_brahma_chapter_reader(231, 93, 4)


def verify_brahma_chapter_two_hundred_thirty_two() -> list[str]:
    return _verify_brahma_chapter_reader(232, 40, 3)


def verify_brahma_chapter_two_hundred_thirty_three() -> list[str]:
    return _verify_brahma_chapter_reader(233, 49, 1)


def verify_brahma_chapter_two_hundred_thirty_four() -> list[str]:
    return _verify_brahma_chapter_reader(234, 75, 1)


def verify_brahma_chapter_two_hundred_thirty_five() -> list[str]:
    return _verify_brahma_chapter_reader(235, 30, 2)


def verify_brahma_chapter_two_hundred_thirty_six() -> list[str]:
    return _verify_brahma_chapter_reader(236, 69, 3)


def verify_brahma_chapter_two_hundred_thirty_seven() -> list[str]:
    return _verify_brahma_chapter_reader(237, 89, 7)


def verify_brahma_chapter_two_hundred_thirty_eight() -> list[str]:
    return _verify_brahma_chapter_reader(238, 57, 5)


def verify_brahma_chapter_two_hundred_thirty_nine() -> list[str]:
    return _verify_brahma_chapter_reader(239, 62, 6)


def verify_brahma_chapter_two_hundred_forty() -> list[str]:
    return _verify_brahma_chapter_reader(240, 112, 6)


def verify_brahma_chapter_two_hundred_forty_one() -> list[str]:
    return _verify_brahma_chapter_reader(241, 48, 4)


def verify_brahma_chapter_two_hundred_forty_two() -> list[str]:
    return _verify_brahma_chapter_reader(242, 58, 1)


def verify_brahma_chapter_two_hundred_forty_three() -> list[str]:
    return _verify_brahma_chapter_reader(243, 90, 4)


def verify_brahma_chapter_two_hundred_forty_four() -> list[str]:
    return _verify_brahma_chapter_reader(244, 49, 1)


def verify_brahma_chapter_two_hundred_forty_five() -> list[str]:
    return _verify_brahma_chapter_reader(245, 53, 1)


def verify_brahma_chapter_two_hundred_forty_six() -> list[str]:
    return _verify_brahma_chapter_reader(246, 40, 1)


def verify_upanishad_source_mappings() -> list[str]:
    """Check distinct, pinned Upaniṣad chapter files instead of repeated first units."""
    errors: list[str] = []
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    works = {work["id"]: work for work in catalog.get("works", [])}
    manifest = _wikisource_manifest().get("routes", {})

    aitareya = works.get("aitareya-upanisad", {})
    aitareya_commentary_ids = {item.get("id") for item in aitareya.get("commentaries", [])}
    if "shankara" not in aitareya_commentary_ids:
        errors.append("Aitareya Upaniṣad is missing its pinned Śaṅkara-bhāṣya edition")
    for edition_id in ("sanskrit-text", "sanskrit-with-shankara-bhashya"):
        route_id = f"aitareya-upanisad/{edition_id}"
        route = manifest.get(route_id, {})
        pages = route.get("pages", {})
        records = [pages.get(str(chapter), {}) for chapter in range(1, 4)]
        files = [str(record.get("file", "")) for record in records]
        if len(set(files)) != 3 or any(not file for file in files):
            errors.append(f"{route_id} must map its three adhyāyas to three distinct source files")
            continue
        for chapter, record in enumerate(records, 1):
            source_path = ROOT / "Scriptures/Data" / str(record.get("file", ""))
            if not source_path.is_file():
                errors.append(f"{route_id} chapter {chapter} source file is missing")
                continue
            if hashlib.sha256(source_path.read_bytes()).hexdigest() != record.get("sha256"):
                errors.append(f"{route_id} chapter {chapter} source hash does not match its pinned record")
        for chapter, expected_file in enumerate(files, 1):
            reader = route_file(
                f"/advaita/pages/library-work/aitareya-upanisad/{edition_id}/chapters/chapter-{chapter}/"
            )
            emitted = (
                re.findall(r'data-source-file="([^"]+)"', reader.read_text(encoding="utf-8"))
                if reader.is_file() else []
            )
            if emitted != [expected_file]:
                errors.append(f"{route_id} chapter {chapter} reader does not emit its exact pinned source file")

    for edition_id in ("sanskrit-text", "sanskrit-with-shankara-bhashya"):
        route_id = f"katha-upanisad/{edition_id}"
        route = manifest.get(route_id, {})
        pages = route.get("pages", {})
        for chapter in (1, 2):
            expected = [str((pages.get(f"{chapter}.{valli}") or {}).get("file", "")) for valli in (1, 2, 3)]
            reader = route_file(
                f"/advaita/pages/library-work/katha-upanisad/{edition_id}/chapters/chapter-{chapter}/"
            )
            if not reader.is_file():
                errors.append(f"{route_id} Adhyāya {chapter} reader is missing")
                continue
            emitted = re.findall(r'data-source-file="([^"]+)"', reader.read_text(encoding="utf-8"))
            if len(set(expected)) != 3 or emitted != expected:
                errors.append(
                    f"{route_id} Adhyāya {chapter} must map Vallīs 1–3 to their three distinct source files"
                )

    sveta_pages = manifest.get("svetasvatara-upanisad/sanskrit-text", {}).get("pages", {})
    for chapter in range(1, 7):
        reader = route_file(
            f"/advaita/pages/library-work/svetasvatara-upanisad/sanskrit-text/chapters/chapter-{chapter}/"
        )
        expected = str((sveta_pages.get(str(chapter)) or {}).get("file", ""))
        emitted = (
            re.findall(r'data-source-file="([^"]+)"', reader.read_text(encoding="utf-8"))
            if reader.is_file() else []
        )
        if not expected or emitted != [expected]:
            errors.append(f"Śvetāśvatara Upaniṣad chapter {chapter} does not map to its pinned source file")

    for edition_id in ("sanskrit-text", "sanskrit-with-shankara-bhashya"):
        route_id = f"mundaka-upanisad/{edition_id}"
        route = manifest.get(route_id, {})
        default = route.get("default", {})
        for chapter in (1, 2, 3):
            reader = route_file(
                f"/advaita/pages/library-work/mundaka-upanisad/{edition_id}/chapters/chapter-{chapter}/"
            )
            if not reader.is_file():
                errors.append(f"{route_id} Muṇḍaka {chapter} reader is missing")
                continue
            source = reader.read_text(encoding="utf-8")
            files = re.findall(r'data-source-file="([^"]+)"', source)
            keys = re.findall(r'data-source-section-key="([^"]+)"', source)
            expected_keys = [f"{chapter}.1", f"{chapter}.2"]
            if files != [str(default.get("file", ""))] * 2 or keys != expected_keys:
                errors.append(
                    f"{route_id} Muṇḍaka {chapter} must load Khaṇḍas 1 and 2 from the matching source sections"
                )

    prasna_mula = manifest.get("prasna-upanisad/sanskrit-text", {}).get("pages", {})
    prasna_bhashya = manifest.get("prasna-upanisad/sanskrit-with-shankara-bhashya", {})
    prasna_default = prasna_bhashya.get("default", {})
    for question in range(1, 7):
        root_reader = route_file(
            f"/advaita/pages/library-work/prasna-upanisad/sanskrit-text/chapters/chapter-{question}/"
        )
        bhashya_reader = route_file(
            f"/advaita/pages/library-work/prasna-upanisad/sanskrit-with-shankara-bhashya/chapters/chapter-{question}/"
        )
        if not root_reader.is_file() or not bhashya_reader.is_file():
            errors.append(f"Praśna Upaniṣad question {question} reader is missing")
            continue
        root_sources = re.findall(
            r'data-source-file="([^"]+)"', root_reader.read_text(encoding="utf-8")
        )
        bhashya = bhashya_reader.read_text(encoding="utf-8")
        bhashya_sources = re.findall(r'data-source-file="([^"]+)"', bhashya)
        bhashya_keys = re.findall(r'data-source-section-key="([^"]+)"', bhashya)
        expected_root = str((prasna_mula.get(str(question)) or {}).get("file", ""))
        if root_sources != [expected_root]:
            errors.append(f"Praśna Upaniṣad mūla question {question} does not map to its pinned source file")
        if (
            bhashya_sources != [str(prasna_default.get("file", ""))]
            or bhashya_keys != [str(question)]
        ):
            errors.append(f"Praśna Upaniṣad Śaṅkara question {question} does not map to its own source section")

    for work_id, chapter_count in (("brhadaranyaka-upanisad", 6), ("chandogya-upanisad", 8)):
        edition_id = "sanskrit-with-shankara-bhashya"
        route = manifest.get(f"{work_id}/{edition_id}", {})
        default_file = str((route.get("default") or {}).get("file", ""))
        for chapter in range(1, chapter_count + 1):
            reader = route_file(
                f"/advaita/pages/library-work/{work_id}/{edition_id}/chapters/chapter-{chapter}/"
            )
            if not reader.is_file():
                errors.append(f"{work_id} Śaṅkara chapter {chapter} reader is missing")
                continue
            source = reader.read_text(encoding="utf-8")
            files = re.findall(r'data-source-file="([^"]+)"', source)
            keys = re.findall(r'data-source-section-key="([^"]*)"', source)
            if files != [default_file] or keys != [str(chapter)]:
                errors.append(
                    f"{work_id} Śaṅkara chapter {chapter} must load the complete chapter from its whole-work witness"
                )
    return errors


def verify_bhamati_source_mappings() -> list[str]:
    """Check all 16 Bhāmatī Pādas resolve to their isolated source files."""
    errors: list[str] = []
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    brahma = next(
        (work for work in catalog.get("works", []) if work.get("id") == "brahma-sutras"),
        {},
    )
    edition_id = "sanskrit-with-vachaspati-misra-bhashya"
    route = _wikisource_manifest().get("routes", {}).get(f"brahma-sutras/{edition_id}", {})
    pages = route.get("pages", {})
    pada_pages = {key: value for key, value in pages.items() if re.fullmatch(r"[1-4]\.[1-4]", key)}
    if len(pada_pages) != 16:
        errors.append(f"Bhāmatī route should contain 16 isolated Pāda sources; found {len(pada_pages)}")
    for chapter in range(1, 5):
        reader = route_file(
            f"/advaita/pages/library-work/brahma-sutras/{edition_id}/chapters/chapter-{chapter}/"
        )
        if not reader.is_file():
            errors.append(f"Bhāmatī chapter {chapter} reader is missing")
            continue
        html = reader.read_text(encoding="utf-8")
        emitted_files = re.findall(r'data-source-file="([^"]+)"', html)
        emitted_keys = re.findall(r'data-source-section-key="([^"]*)"', html)
        expected_files: list[str] = []
        for pada in range(1, 5):
            key = f"{chapter}.{pada}"
            record = pada_pages.get(key) or {}
            source_file = str(record.get("file", ""))
            expected_files.append(source_file)
            resolved = _wikisource_record(
                brahma,
                {"id": edition_id, "kind": "sanskrit-bhashya"},
                f"Chapter {chapter} — Section {pada}",
                f"pada-{pada}",
            )
            if not source_file or not resolved or resolved.get("file") != source_file:
                errors.append(f"Bhāmatī Pāda {key} does not resolve to its isolated pinned source file")
                continue
            source_path = ROOT / "Scriptures/Data" / source_file
            if not source_path.is_file():
                errors.append(f"Bhāmatī Pāda {key} source file is missing")
            elif hashlib.sha256(source_path.read_bytes()).hexdigest() != record.get("sha256"):
                errors.append(f"Bhāmatī Pāda {key} source hash does not match its pinned record")
            source_text = source_path.read_text(encoding="utf-8") if source_path.is_file() else ""
            if source_text.count("ब्रसू-") != int(record.get("explicitLocatorOccurrences", -1)):
                errors.append(f"Bhāmatī Pāda {key} root-sūtra markers differ from the pinned locator count")
            if "sourceSectionKey" in resolved:
                errors.append(f"Bhāmatī Pāda {key} must not be re-sliced with the generic numeric section extractor")
        if emitted_files != expected_files or len(set(emitted_files)) != 4:
            errors.append(f"Bhāmatī chapter {chapter} does not emit four distinct Pāda source files in order")
        if emitted_keys != [""] * 4:
            errors.append(f"Bhāmatī chapter {chapter} unexpectedly applies numeric source-section slicing")
    return errors

def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    works = catalog.get("works", [])
    if len(works) != 143 or len({work.get("id") for work in works}) != len(works):
        fail(f"Expected 143 unique library works; found {len(works)}.")

    errors: list[str] = []
    skanda_sources = _wikisource_manifest().get("routes", {}).get("skanda-purana/sanskrit-text", {})
    for division in skanda_sources.get("contents", []):
        for unit in division.get("units", []):
            if not str(unit.get("id", "")).startswith("ambika-range-"):
                continue
            expected = skanda_sources.get("pages", {}).get(str(unit.get("page", "")))
            resolved = _wikisource_record(
                {"id": "skanda-purana"},
                {"id": "sanskrit-text", "kind": "sanskrit"},
                str(unit.get("label", "")),
                "-".join(("skanda-purana", str(division.get("id", "")), str(unit.get("id", "")))),
            )
            if not expected or not resolved or resolved.get("file") != expected.get("file"):
                errors.append(f"Skanda Ambikā source range does not map to its pinned page: {unit.get('id')}")

    skanda_work = next((work for work in works if work.get("id") == "skanda-purana"), {})
    skanda_sections = {
        section.get("id"): section
        for book in skanda_work.get("outline", {}).get("divisions", [])
        for section in book.get("children", [])
    }
    skanda_section_pages = {
        "doc423735": "15.",  # Kāśī-khaṇḍa, Pūrvārdha
        "doc423789": "15.",  # Kāśī-khaṇḍa, Uttarārdha
        "doc425571": "16.",  # Avantīkṣetra-māhātmya
        "doc425729": "18.",  # Revā-khaṇḍa
    }
    expected_skanda_pages: dict[str, str] = {}
    skanda_page_units: dict[str, tuple[str, str, str]] = {}
    for section_id, source_prefix in skanda_section_pages.items():
        section = skanda_sections.get(section_id, {})
        for unit in section.get("units", []):
            match = re.match(r"^Chapter\s+(\d+)([a-z]?)\b", str(unit.get("label", "")))
            if not match or match.group(2):
                # Kāśī 100a–100i and Avantī 53a/53b are translated subdivisions;
                # the pinned Wikisource witness has no separate chapter pages for them.
                continue
            chapter = int(match.group(1))
            if source_prefix == "15." and not 1 <= chapter <= 100:
                continue
            if source_prefix == "16." and not 1 <= chapter <= 71:
                continue
            if source_prefix == "18." and not 1 <= chapter <= 232:
                continue
            source_key = f"{source_prefix}{chapter}"
            outline_id = str(unit.get("id", ""))
            expected_skanda_pages[outline_id] = source_key
            skanda_page_units[outline_id] = (
                str(unit.get("label", "")),
                section_id,
                source_prefix,
            )

    actual_skanda_pages = skanda_sources.get("sourcePageByOutlineId", {})
    if actual_skanda_pages != expected_skanda_pages:
        errors.append(
            "Skanda Kāśī/Avantī/Revā chapter page crosswalk differs from the exact numbered-unit map "
            f"(expected {len(expected_skanda_pages)}, found {len(actual_skanda_pages)})"
        )
    deva_digits = str.maketrans("०१२३४५६७८९", "0123456789")
    section_markers = {
        "15.": "काशीखण्डः",
        "16.": "अवन्तीक्षेत्रमाहात्म्यम्",
        "18.": "रेवा खण्डम्",
    }
    for outline_id, source_key in actual_skanda_pages.items():
        record = skanda_sources.get("pages", {}).get(str(source_key))
        unit_info = skanda_page_units.get(str(outline_id))
        if not record or not unit_info:
            errors.append(f"Skanda source page crosswalk has an unknown unit/page: {outline_id} -> {source_key}")
            continue
        label, section_id, source_prefix = unit_info
        chapter_match = re.match(r"^Chapter\s+(\d+)", label)
        title_match = re.search(r"अध्याय[:ः ]*([०-९]+)$", str(record.get("title", "")))
        if not chapter_match or not title_match:
            errors.append(f"Skanda source page lacks a chapter-number witness: {outline_id} -> {source_key}")
            continue
        if int(chapter_match.group(1)) != int(title_match.group(1).translate(deva_digits)):
            errors.append(f"Skanda English/Sanskrit chapter numbers disagree: {outline_id} -> {source_key}")
        if not str(record.get("title", "")).startswith("स्कन्दपुराणम्/") or section_markers[source_prefix] not in str(record.get("title", "")):
            errors.append(f"Skanda source page is from the wrong Sanskrit division: {outline_id} -> {source_key}")
        resolved = _wikisource_record(
            {"id": "skanda-purana"},
            {"id": "sanskrit-text", "kind": "sanskrit"},
            label,
            "-".join(("skanda-purana", section_id, str(outline_id))),
        )
        if not resolved or resolved.get("file") != record.get("file"):
            errors.append(f"Skanda source page crosswalk does not resolve to its pinned file: {outline_id} -> {source_key}")

    source_loader = (ROOT / "Code/JS/library-sanskrit-source.js").read_text(encoding="utf-8")
    if "LOCAL_SOURCE_BASE" not in source_loader or "new URL(host.dataset.sourceFile, LOCAL_SOURCE_BASE)" not in source_loader:
        errors.append("local Sanskrit source loader must resolve pinned text files from the active site root")
    decode_call = source_loader.find("text = decodeHtmlEntities(text)")
    line_filter = source_loader.find("return text.split(/\\r?\\n/)")
    if decode_call < 0 or line_filter < 0 or decode_call > line_filter:
        errors.append("local Sanskrit source loader must decode HTML entities before filtering Devanāgarī lines")
    entity_only_sources = (
        ("bhavisya-purana/sanskrit-text", "8.12"),
        ("skanda-purana/sanskrit-text", "19.164"),
    )
    source_routes = _wikisource_manifest().get("routes", {})
    for route_id, page_key in entity_only_sources:
        record = source_routes.get(route_id, {}).get("pages", {}).get(page_key)
        if not record or not record.get("file"):
            errors.append(f"numeric-entity Sanskrit source fixture is missing: {route_id}/{page_key}")
            continue
        source_text = (ROOT / "Scriptures/Data" / record["file"]).read_text(encoding="utf-8")
        if re.search(r"[\u0900-\u097f]", source_text) or not re.search(r"&#\d+;", source_text):
            errors.append(f"numeric-entity Sanskrit source fixture changed unexpectedly: {route_id}/{page_key}")
        elif not re.search(r"[\u0900-\u097f]", unescape(source_text)):
            errors.append(f"numeric-entity Sanskrit source does not decode to Devanāgarī: {route_id}/{page_key}")

    source_manifest_path = SITE / "assets/data/wikisource-sanskrit-sources.json"
    source_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8")) if source_manifest_path.is_file() else {"routes": {}}
    source_files: dict[str, str] = {}
    for route_id, route_data in source_manifest.get("routes", {}).items():
        for record in list((route_data.get("pages") or {}).values()) + ([route_data["default"]] if route_data.get("default") else []):
            if not record.get("file"):
                continue
            source_file = str(record["file"])
            source_path = SITE / "assets/data" / source_file
            if not source_path.is_file():
                errors.append(f"{route_id}: local Sanskrit source file is missing: {source_file}")
                continue
            if record.get("sha256"):
                digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
                if digest != record["sha256"]:
                    errors.append(f"{route_id}: local Sanskrit source hash does not match: {source_file}")
            source_files[source_file] = route_id
    for additions_path in sorted((ROOT / "Scriptures/Data").glob("*-source-additions.json")):
        additions = json.loads(additions_path.read_text(encoding="utf-8"))
        for route_id, route_data in additions.get("routes", {}).items():
            target = route_file(f"/advaita/pages/library-work/{route_id}/")
            if not target.is_file():
                errors.append(f"{additions_path.name}: source route has no generated edition page: {route_id}")
                continue
            html = target.read_text(encoding="utf-8")
            records = list((route_data.get("pages") or {}).values())
            if route_data.get("default"):
                records.append(route_data["default"])
            source_urls = {
                str(route_data.get(key, ""))
                for key in ("sourceHtmlUrl", "sourceUrl")
                if route_data.get(key)
            }
            source_urls.update(
                str(record.get(key, ""))
                for record in records
                for key in ("revisionUrl", "url")
                if record.get(key)
            )
            uses_route_source = any(record.get("file") in html for record in records if record.get("file"))
            uses_route_source = uses_route_source or any(source_url in html for source_url in source_urls)
            if uses_route_source and (route_data.get("license") or route_data.get("licenseUrl")):
                license_url = route_data.get("licenseUrl", "")
                attribution = route_data.get("attribution", "")
                if 'class="library-source-attribution library-source-license"' not in html:
                    errors.append(f"{route_id}: licensed source has no visible source credit")
                if license_url and license_url not in html:
                    errors.append(f"{route_id}: explicit license URL is not visible")
                license_name = str(route_data.get("license", ""))
                if "CC BY-SA 4.0" in license_name and "https://creativecommons.org/licenses/by-sa/4.0/deed.en" not in html and not license_url:
                    errors.append(f"{route_id}: CC BY-SA 4.0 source credit has no license link")
                if "GFDL" in license_name.upper() and "https://www.gnu.org/licenses/fdl-1.3.html" not in html:
                    errors.append(f"{route_id}: GFDL source credit has no license link")
                if attribution and unescape(attribution) not in unescape(html):
                    errors.append(f"{route_id}: licensed source attribution is not visible on its edition page")
                if route_id == "vasistha/sanskrit-text" and "GRETIL" in str(route_data.get("source", "")):
                    required_credits = (
                        "Sanskrit Wikisource (chapters 1–21)",
                        "GRETIL (chapters 22–30)",
                        "CC BY-SA 4.0",
                        "https://creativecommons.org/licenses/by-nc-sa/4.0/",
                        "https://www.gnu.org/licenses/fdl-1.3.html",
                    )
                    if any(value not in html for value in required_credits):
                        errors.append("Vāsiṣṭha edition page does not show each source's correct attribution and license")
            if route_id == "ramayana/sanskrit-text":
                verse_ids = re.compile(r"^\s*[०-९0-9]+(?:\.[०-९0-9]+){2}\s*$", re.MULTILINE)
                verse_markers = re.compile(r"॥\s*[०-९]+\.[०-९]+\.[०-९]+\s*॥")
                marker_count = 0
                for record in records:
                    source_file = record.get("file")
                    if not source_file:
                        continue
                    text = (SITE / "assets/data" / source_file).read_text(encoding="utf-8")
                    if verse_ids.search(text):
                        errors.append("Rāmāyaṇa TEI verse identifiers must appear after the verse text")
                    marker_count += len(verse_markers.findall(text))
                if len(route_data.get("pages", {})) != 606 or marker_count != 18761:
                    errors.append(f"Rāmāyaṇa stanza formatting expected 606 sargas and 18,761 numbered double-daṇḍa verses, found {len(route_data.get('pages', {}))} sargas and {marker_count} verses")
    for route_id, route_data in _wikisource_manifest().get("routes", {}).items():
        if not (route_data.get("license") or route_data.get("licenseUrl")):
            continue
        if route_id.startswith("bhagavad-gita/sanskrit-"):
            continue
        route_work_id, _, route_edition_id = route_id.partition("/")
        if route_work_id in _SANSKRIT_CONTENTS_READER_WORKS and route_edition_id.startswith("sanskrit-"):
            continue
        if route_work_id in _PURANA_WORK_IDS:
            target = route_file(f"/advaita/pages/library-work/{route_id}/")
            if target.is_file():
                html = target.read_text(encoding="utf-8")
                if "library-source-attribution" in html or re.search(
                    r"wikisource|gretil|wikipedia|wisdomlib", html, re.IGNORECASE
                ):
                    errors.append(f"{route_id}: Purāṇa page exposes an external source credit or link")
            continue
        target = route_file(f"/advaita/pages/library-work/{route_id}/")
        if not target.is_file():
            continue
        html = target.read_text(encoding="utf-8")
        if 'class="library-source-attribution library-source-license"' not in html:
            errors.append(f"{route_id}: source license credit is not visible on the generated edition page")
    smriti_ids = {work["id"] for work in works if work.get("group") == "smritis"}
    expected_smriti_ids = {
        "manu", "naradiya-manusmriti", "atri", "atri-samhita", "prathama-visnu-smriti",
        "visnu", "samvarta", "daksa", "angiras", "satatapa", "parasara",
        "brihat-parasara-smriti", "laghu-harita-smriti", "vriddha-harita-smriti",
        "yajnavalkya", "katyayana", "apastamba", "laghu-sankha-smriti", "sankha",
        "likhita", "sanka-likhita-smriti", "vasistha", "ausanasa-samhita",
        "ausanasa-smriti", "brhaspati", "laghu-vyasa-smriti", "vyasa",
        "devala-smriti", "prajapati-smriti", "laghu-asvalayana-smriti",
        "baudhayana", "gautama", "vriddha-gautama-smriti", "yama",
        "laghu-yama-smriti", "brihad-yama-smriti", "aruna-smriti", "pulasya-smriti",
        "budha-smriti", "vasistha-2-smriti", "brihad-yoga-yajnavalkya-smriti",
        "brahmokta-yajnavalkya-samhita", "kasyapa", "vyaghrapada-smriti",
        "kapila-smriti", "vadhula-smriti", "visvamitra-smriti", "lohita-smriti",
        "narayana-smriti", "sandilya-smriti", "kanva-smriti", "dalbhya-smriti",
        "aangirasa-smriti", "bharadvaja", "markandeya-smriti", "laugaksi",
    }
    legacy_smriti_ids = {
        "usanas", "harita", "guru", "pracetas", "narada", "yogi", "pitamaha",
        "sumantu", "bhrgu", "paithina", "vyaghra", "satyavrata", "gargya",
        "karsnajini", "jabali", "jamadagni", "brahmasambhava", "taittira",
        "sankhya-smriti",
    }
    if smriti_ids != expected_smriti_ids | legacy_smriti_ids or len(expected_smriti_ids) != 56:
        errors.append("Smṛti titles do not match the Smṛti Sandarbha 56-text list plus retained legacy works")
    if _outline_chapter_count({"divisions": [{"label": "Canto 1", "unitLabel": "Chapter", "count": 19}]}) != 19:
        errors.append("Canto containers with chapter counts are not counted as chapters")
    if _sanskrit_outline_label({"id": "narada"}, "Chapter 15–16 — vāgdaṇḍapāruṣye") != "अध्यायः १५–१६ — वाग्दण्डपारुष्ये":
        errors.append("Sanskrit chapter labels do not preserve the source title in Devanāgarī")
    if _sanskrit_outline_label({"id": "bhagavata-purana"}, "Canto 1") != "स्कन्धः १":
        errors.append("Bhāgavata canto headings do not render their Sanskrit unit name")
    if _sanskrit_outline_label({"id": "advaita-siddhi"}, "2. Examination of disagreement · विप्रतिपत्तिविचारः — श्लोकः 1.1.2") != "विप्रतिपत्तिविचारः — श्लोकः १.१.२":
        errors.append("Sanskrit labels retain only their Devanāgarī titles")
    if _sanskrit_outline_label({"id": "ramayana"}, "Sarga 1") != "सर्गः १":
        errors.append("Rāmāyaṇa Sanskrit contents do not use Devanāgarī sarga labels")
    if _sanskrit_outline_label({"id": "naradiya-purana"}, "Chapter 56.41 - Description of Utpāta") != "अध्यायः ५६.४१":
        errors.append("Nāradiya Sanskrit contents must preserve decimal chapter subdivisions in Devanāgarī")
    work_by_id = {work["id"]: work for work in works}
    purana_title_work_ids = {
        "vayu-purana", "bhavisya-purana", "brahmavaivarta-purana", "varaha-purana",
        "vamana-purana", "kurma-purana", "matsya-purana",
    }
    purana_chapter_index = {
        work["id"]: work for work in json.loads(
            (ROOT / "Scriptures/Data/purana-chapter-index.json").read_text(encoding="utf-8")
        ).get("works", {}).values()
    }
    for title_work_id in purana_title_work_ids:
        title_work = work_by_id.get(title_work_id)
        if title_work is None:
            errors.append(f"{title_work_id}: missing catalog work for English chapter titles")
            continue
        title_units = [
            unit
            for division in (title_work.get("outline") or {}).get("divisions", [])
            for unit in division.get("units", [])
        ]
        expected_title_count = int(
            (purana_chapter_index.get(title_work_id) or {}).get("chapter_count", 0)
        )
        if len(title_units) != expected_title_count:
            errors.append(
                f"{title_work_id}: English outline has {len(title_units)} named chapter units; "
                f"expected {expected_title_count}"
            )
        bad_title_labels = [
            str(unit.get("label", ""))
            for unit in title_units
            if not re.match(r"^Chapter \d+ - \S", str(unit.get("label", "")))
        ]
        if bad_title_labels:
            errors.append(
                f"{title_work_id}: English outline contains unnamed chapter labels: "
                f"{bad_title_labels[:3]}"
            )
    brahma = work_by_id["brahma-sutras"]
    brahma_chapters = brahma["outline"].get("divisions", [])
    brahma_sections = [section for chapter in brahma_chapters for section in chapter.get("children", [])]
    brahma_leaves = [unit for section in brahma_sections for unit in section.get("units", [])]
    brahma_adhikaranas = sum(
        str(unit.get("label", "")).startswith("Adhikaraṇa ") for unit in brahma_leaves
    )
    brahma_introductions = sum(
        str(unit.get("label", "")).casefold() == "introduction" for unit in brahma_leaves
    )
    if (len(brahma_chapters), len(brahma_sections), brahma_adhikaranas, brahma_introductions) != (4, 16, 190, 15):
        errors.append(
            "Brahma Sūtra contents must contain 4 chapters, 16 sections, 190 Adhikaraṇas, and 15 Introduction entries"
        )
    brahma_editions = [("english-translation", "english"), ("sanskrit-text", "sanskrit")]
    for commentary in brahma.get("commentaries", []):
        slug = re.sub(r"[^a-z0-9-]+", "-", str(commentary.get("id", "")).lower()).strip("-")
        brahma_editions.extend([
            (f"with-{slug}-bhashya", "bhashya"),
            (f"sanskrit-with-{slug}-bhashya", "sanskrit-bhashya"),
        ])
    for edition_id, kind in brahma_editions:
        if _outline_for_edition(brahma, {"id": edition_id, "kind": kind}) != brahma["outline"]:
            errors.append(f"Brahma Sūtras {edition_id} does not use the shared full contents outline")
    # Guard the parent-aware chapter crosswalks against repeated Chapter 1
    # collisions and known edition numbering offsets. Every expected file is
    # a pinned source record; this checks routing, not textual fidelity.
    crosswalk_probes = [
        ("padma-purana", "Section 2 — Chapter 1", "padma-purana-division-2-chapter-1", "2.1"),
        ("padma-purana", "Section 3 — Chapter 1", "padma-purana-division-3-chapter-1", "3.1"),
        ("varaha-purana", "Part I — Chapter 2", "varaha-purana-part-1-chapter-2", "2"),
        ("naradiya-purana", "Part 5 — Chapter 1", "naradiya-purana-doc1857991-doc1857992", "2.1"),
        ("kurma-purana", "Part II — Chapter 1", "kurma-purana-part-2-chapter-1", "2.1"),
        ("linga-purana", "Section 1 — Chapter 1", "linga-purana-doc1195214-doc1195213", "1.1"),
        ("linga-purana", "Section 2 — Chapter 1", "linga-purana-doc1196089-doc1196090", "2.1"),
        ("brahmanda-purana", "Section 1 — Chapter 1", "brahmanda-purana-doc243150-doc243151", "2.1"),
        # English Anuṣaṅga chapters are numbered 6–38; source page keys are 3.1–3.33.
        ("brahmanda-purana", "Section 2 — Chapter 6", "brahmanda-purana-doc243205-doc243206", "3.1"),
        ("brahmanda-purana", "Section 3 — Chapter 1", "brahmanda-purana-doc362857-doc362858", "1.1"),
        ("brahmanda-purana", "Section 4a — Chapter 1", "brahmanda-purana-doc362933-doc362934", "4.1"),
        ("siva-purana", "Section 2.1 — Chapter 1", "siva-purana-doc225966-doc225544", "rudra-srsti.1"),
        ("siva-purana", "Section 3 — Chapter 1", "siva-purana-doc226396-doc226397", "satarudra.1"),
        ("skanda-purana", "Book 1 — Kedāra-khaṇḍa — Chapter 1", "skanda-purana-doc365947-doc365948", "20.1"),
    ]
    for work_id, label, unit_id, source_key in crosswalk_probes:
        route = _wikisource_manifest().get("routes", {}).get(work_id + "/sanskrit-text", {})
        expected = (route.get("pages") or {}).get(source_key)
        resolved = _wikisource_record(work_by_id[work_id], {"id": "sanskrit-text"}, label, unit_id)
        if not expected or not resolved or resolved.get("file") != expected.get("file"):
            errors.append(f"{work_id}: parent-aware source crosswalk failed for {label} → {source_key}")
    taittiriya_source_keys = {"shiksha-valli": "1", "brahmavalli": "2", "bhrguvalli": "3"}
    for edition_id in ("sanskrit-text", "sanskrit-with-shankara-bhashya"):
        route = _wikisource_manifest().get("routes", {}).get(f"taittiriya-upanisad/{edition_id}", {})
        for unit_id, source_key in taittiriya_source_keys.items():
            expected = (route.get("pages") or {}).get(source_key)
            resolved = _wikisource_record(
                work_by_id["taittiriya-upanisad"],
                {"id": edition_id, "kind": "sanskrit-bhashya" if "bhashya" in edition_id else "sanskrit-text"},
                unit_id,
                f"taittiriya-upanisad-vallis-{unit_id}",
            )
            if not expected or not resolved or resolved.get("file") != expected.get("file"):
                errors.append(f"Taittirīya {edition_id} {unit_id} does not resolve to its pinned source page")
    yajnavalkya_commentary_route = _wikisource_manifest().get("routes", {}).get("yajnavalkya/sanskrit-with-vijnanesvara-bhashya", {})
    for unit, source_key in (("acara", "1"), ("vyavahara", "2"), ("prayascitta", "3")):
        resolved = _wikisource_record(
            work_by_id["yajnavalkya"],
            {"id": "sanskrit-with-vijnanesvara-bhashya", "kind": "sanskrit-bhashya"},
            unit,
            f"yajnavalkya-adhyayas-{unit}",
        )
        expected = yajnavalkya_commentary_route.get("pages", {}).get(source_key)
        if not expected or not resolved or resolved.get("file") != expected.get("file"):
            errors.append(f"Yājñavalkya Mitākṣarā {unit} does not resolve to its pinned source chapter")
    grouped_source_routes = {
        "angiras": {
            "purva-angirasam": "purva",
            "uttara-angirasam": "uttara",
        },
        "yajnavalkya": {
            "acara": "acara",
            "vyavahara": "vyavahara",
            "prayascitta": "prayascitta",
        },
    }
    for work_id, outline_to_source in grouped_source_routes.items():
        route = _wikisource_manifest().get("routes", {}).get(f"{work_id}/sanskrit-text", {})
        pages = route.get("pages", {})
        for outline_id, source_division_id in outline_to_source.items():
            records = _wikisource_records_for_unit(
                work_by_id[work_id],
                {"id": "sanskrit-text"},
                outline_id,
                f"{work_id}-parts-{outline_id}" if work_id == "angiras" else f"{work_id}-adhyayas-{outline_id}",
            )
            source_division = next(
                (division for division in route.get("contents", []) if division.get("id") == source_division_id),
                {},
            )
            expected_files = [pages[str(unit.get("page", ""))]["file"] for unit in source_division.get("units", []) if str(unit.get("page", "")) in pages]
            if [record.get("file") for record in records] != expected_files:
                errors.append(f"{work_id}: {outline_id} must load only its explicitly grouped Sanskrit source division")

    narada_route = _wikisource_manifest().get("routes", {}).get("narada/sanskrit-text", {})
    narada_pages = narada_route.get("pages", {})
    for unit_id, source_key in (
        ("narada-introduction-chapter-1", "matrika.1"),
        ("narada-introduction-chapter-2", "matrika.2"),
        ("narada-introduction-chapter-3", "matrika.3"),
        ("narada-other-titles-title-2", "vyavaharapadani.2"),
        ("narada-other-titles-title-17", "vyavaharapadani.17"),
        ("narada-appendix-theft", "vyavaharapadani.18"),
    ):
        record = _wikisource_record(work_by_id["narada"], {"id": "sanskrit-text"}, unit_id, unit_id)
        expected = narada_pages.get(source_key)
        if not record or not expected or record.get("file") != expected.get("file"):
            errors.append(f"Nārada outline unit {unit_id} does not resolve to its exact named Sanskrit witness")
    for work_id, edition_id, unit_id in (
        ("narada", "sanskrit-text", "narada-first-title-law-of-debt-debt-chapter-1"),
        ("apastamba", "sanskrit-text", "apastamba-prasnas-prasna-1"),
        ("apastamba", "sanskrit-text", "apastamba-prasnas-prasna-2"),
        ("apastamba", "sanskrit-text", "apastamba-prasnas-prasna-3"),
    ):
        records = _wikisource_records_for_unit(work_by_id[work_id], {"id": edition_id}, unit_id, unit_id)
        if records:
            errors.append(f"{work_id}: unresolved {unit_id} must not expand to unrelated source pages")
    lalita_records = _wikisource_records_for_unit(
        work_by_id["brahmanda-purana"],
        {"id": "sanskrit-text"},
        "Section 4b — Lalitā-māhātmya",
        "brahmanda-purana-doc362938-entry",
    )
    lalita_pages = _wikisource_manifest().get("routes", {}).get("brahmanda-purana/sanskrit-text", {}).get("pages", {})
    expected_lalita_files = [lalita_pages.get(f"4.{chapter}", {}).get("file") for chapter in range(5, 45)]
    if len(lalita_records) != 40 or [record.get("file") for record in lalita_records] != expected_lalita_files:
        errors.append("Brahmāṇḍa Lalitā-māhātmya must use its 40 pinned Sanskrit chapters under one contents entry")
    bhavisya_route = _wikisource_manifest().get("routes", {}).get("bhavisya-purana/sanskrit-text", {})
    for parvan, prefixes, expected_count in (
        ("madhyamaparvan", ("2.", "3.", "4."), 61),
        ("uttaraparvan", ("9.",), 208),
    ):
        records = _wikisource_records_for_unit(
            work_by_id["bhavisya-purana"],
            {"id": "sanskrit-text"},
            parvan,
            f"bhavisya-purana-{parvan}-entry",
        )
        expected_files = [
            record.get("file")
            for key, record in sorted(
                ((str(key), value) for key, value in bhavisya_route.get("pages", {}).items() if str(key).startswith(prefixes)),
                key=lambda pair: tuple(int(part) for part in re.findall(r"\d+", pair[0])),
            )
        ]
        if len(records) != expected_count or [record.get("file") for record in records] != expected_files:
            errors.append(f"Bhaviṣya {parvan} must use all {expected_count} pinned Sanskrit chapters under one contents entry")
    if _sanskrit_outline_label(work_by_id["bhavisya-purana"], "Madhyamaparvan") != "मध्यमपर्व" or _sanskrit_outline_label(work_by_id["bhavisya-purana"], "Uttaraparvan") != "उत्तरपर्व":
        errors.append("Bhaviṣya parvan names must use their Devanāgarī titles")
    naradiya_route = _wikisource_manifest().get("routes", {}).get("naradiya-purana/sanskrit-text", {})
    for subsection in (1, 2, 41):
        resolved = _wikisource_record(
            work_by_id["naradiya-purana"],
            {"id": "sanskrit-text"},
            f"Part 2 — Chapter 56.{subsection}",
            f"naradiya-purana-doc1502006-doc15978{subsection:02d}",
        )
        expected_range = _wikisource_manifest().get("routes", {}).get("naradiya-purana/sanskrit-text", {}).get("naradiyaVerseRanges", {}).get(str(subsection), {})
        if (
            not resolved
            or resolved.get("file") != naradiya_route.get("pages", {}).get("1.56", {}).get("file")
            or resolved.get("sourceSectionKey") != "1.56"
            or (resolved.get("sourceVerseStart"), resolved.get("sourceVerseEnd"))
                != (expected_range.get("start"), expected_range.get("end"))
        ):
            errors.append(f"Nāradiya Chapter 56.{subsection} must use its pinned 1.56 verse range")
    naradiya_ranges = naradiya_route.get("naradiyaVerseRanges", {})
    ordered_ranges = [naradiya_ranges.get(str(number), {}) for number in range(1, 42)]
    if len(naradiya_ranges) != 41 or not all(
        ordered_ranges[index].get("end", 0) + 1 == ordered_ranges[index + 1].get("start")
        for index in range(len(ordered_ranges) - 1)
    ) or not ordered_ranges or ordered_ranges[0].get("start") != 1 or ordered_ranges[-1].get("end") != 758:
        errors.append("Nāradiya chapter 56 subsection ranges must cover Sanskrit verses 1–758 once, without gaps or overlaps")
    linga_chapter_32 = _wikisource_record(
        work_by_id["linga-purana"],
        {"id": "sanskrit-text"},
        "Section 1 — Chapter 32",
        "linga-purana-doc1195214-doc1195245",
    )
    if linga_chapter_32:
        errors.append("Liṅga Purāṇa chapter 32 must remain unresolved because the pinned Wikisource page duplicates chapter 31")
    for route_id, route in _wikisource_manifest().get("routes", {}).items():
        work_id, separator, edition_id = route_id.partition("/")
        default_record = (route.get("pages") or {}).get("default") or route.get("default")
        if not separator or not default_record or work_id not in work_by_id:
            continue
        resolved = _wikisource_record(
            work_by_id[work_id], {"id": edition_id}, "पूर्णपाठः", f"{work_id}-complete-text"
        )
        if not resolved or resolved.get("sha256") != default_record.get("sha256"):
            errors.append(f"{route_id}: default full-text source is not selected for its continuous Sanskrit page")
    source_checks = [
        ("brahma-sutras", "अध्यायः १ — विभागः १ — अधिकरणम् १"),
        ("katha-upanisad", "अध्यायः १ — वल्ली १"),
        ("brhadaranyaka-upanisad", "अध्यायः ६ — विभागः १"),
        ("bhagavata-purana", "स्कन्धः १ — अध्यायः १"),
        ("visnu-purana", "अंशः १ — अध्यायः १"),
        ("markandeya-purana", "अध्यायः १३४"),
        ("manu", "अध्यायः १२"),
    ]
    for work_id, label in source_checks:
        record = _wikisource_record(
            work_by_id[work_id], {"id": "sanskrit-text"}, label, "chapter-1"
        )
        if not record or not record.get("file"):
            errors.append(f"{work_id}: expected a pinned Sanskrit source for {label}")
    garuda_route = _wikisource_manifest().get("routes", {}).get("garuda-purana/sanskrit-text", {})
    garuda_pages = garuda_route.get("pages", {})
    dutt_map = garuda_route.get("duttChapterMap", {})
    if len(dutt_map) < 223:
        errors.append(f"Garuḍa Dutt crosswalk contains only {len(dutt_map)} of the 223 single-source mappings")
    for english_chapter, source_key in sorted(dutt_map.items(), key=lambda item: int(item[0])):
        english_chapter = int(english_chapter)
        number = str(english_chapter).translate(str.maketrans("0123456789", "०१२३४५६७८९"))
        record = _wikisource_record(
            work_by_id["garuda-purana"],
            {"id": "sanskrit-text"},
            f"अध्यायः {number}",
            f"garuda-purana-chapters-chapter-{english_chapter}",
        )
        expected = garuda_pages.get(source_key)
        if not record or not expected or record.get("file") != expected.get("file"):
            errors.append(f"Garuḍa Dutt chapter {english_chapter} does not resolve to verified Sanskrit source {source_key}")
        if english_chapter == 239 and record and (record.get("sourceVerseStart"), record.get("sourceVerseEnd")) != (1, 36):
            errors.append("Garuḍa Dutt chapter 239 must show Sanskrit 1.230 verses 1–36")
        if english_chapter == 240 and record and (record.get("sourceVerseStart"), record.get("sourceVerseEnd")) != (37, None):
            errors.append("Garuḍa Dutt chapter 240 must show Sanskrit 1.230 from verse 37 onward")
    for english_chapter in [168, *range(169, 192)]:
        number = str(english_chapter).translate(str.maketrans("0123456789", "०१२३४५६७८९"))
        record = _wikisource_record(
            work_by_id["garuda-purana"],
            {"id": "sanskrit-text"},
            f"अध्यायः {number}",
            f"garuda-purana-chapters-chapter-{english_chapter}",
        )
        if record:
            errors.append(f"Garuḍa Dutt chapter {english_chapter} must not use an unverified Sanskrit source")
    grouped = _wikisource_records_for_unit(
        work_by_id["garuda-purana"],
        {"id": "sanskrit-text"},
        "अध्यायः १९२",
        "garuda-purana-chapters-chapter-192",
    )
    if [item.get("file") for item in grouped] != [
        garuda_pages.get("1.168", {}).get("file"),
        garuda_pages.get("1.169", {}).get("file"),
    ]:
        errors.append("Garuḍa Dutt chapter 192 must group Sanskrit chapters 1.168 and 1.169")
    if [(item.get("sourceVerseStart"), item.get("sourceVerseEnd")) for item in grouped] != [(1, 54), (1, 65)]:
        errors.append("Garuḍa Dutt chapter 192 must show verses 1–54 and 1–65 from both source chapters")
    edition_count = 0
    unit_count = 0
    for work in works:
        work_id = work["id"]
        base = f"/advaita/pages/library-work/{work_id}/"
        work_file = route_file(base)
        if not work_file.is_file():
            errors.append(f"{work_id}: missing work page")
            continue
        work_page_html = work_file.read_text(encoding="utf-8")
        work_page = Page(work_page_html)
        paired_group = work.get("group")
        if paired_group in {"smritis", "upanishads"}:
            kind_label = "smṛti" if paired_group == "smritis" else "Upaniṣad"
            marker_class = (
                "library-smriti-work-page"
                if paired_group == "smritis"
                else "library-upanishad-work-page"
            )
            if "library-paired-work-page" not in work_page.body_classes:
                errors.append(
                    f"{work_id}: {kind_label} work page is not in the paired English | Sanskrit layout"
                )
            if marker_class not in work_page.body_classes:
                errors.append(
                    f"{work_id}: {kind_label} work page is missing its {marker_class} marker"
                )
            pair_rows = re.findall(
                r'<li class="library-bhashya-pair">(.*?)</li>',
                work_page_html,
                flags=re.DOTALL,
            )
            expected_pair_count = 1 + len(work.get("commentaries", []))
            if len(pair_rows) != expected_pair_count:
                errors.append(
                    f"{work_id}: {kind_label} work page should pair the root text and "
                    f"{len(work.get('commentaries', []))} commentaries "
                    f"({expected_pair_count} pair rows); found {len(pair_rows)}"
                )

            def pair_targets(row: str) -> list[str]:
                return [project_local_path(href) for href in re.findall(r'href="([^"]+)"', row)]

            if pair_rows:
                expected_root_targets = [
                    project_local_path(base + "english-translation/"),
                    project_local_path(base + "sanskrit-text/"),
                ]
                root_row = pair_rows[0]
                if pair_targets(root_row) != expected_root_targets:
                    errors.append(
                        f"{work_id}: {kind_label} root pair row must stack English translation above Sanskrit text"
                    )
                if root_row.find("library-bhashya-pair-en") > root_row.find("library-bhashya-pair-sanskrit"):
                    errors.append(
                        f"{work_id}: {kind_label} root pair row order is not English above Sanskrit"
                    )
            for commentary in work.get("commentaries", []):
                expected_commentary_targets = [
                    project_local_path(base + f"with-{commentary['id']}-bhashya/"),
                    project_local_path(base + f"sanskrit-with-{commentary['id']}-bhashya/"),
                ]
                matched_row = next(
                    (row for row in pair_rows[1:] if pair_targets(row) == expected_commentary_targets),
                    None,
                )
                if matched_row is None:
                    errors.append(
                        f"{work_id}: {kind_label} bhāṣya {commentary['id']} is not paired English above Sanskrit"
                    )
                elif matched_row.find("library-bhashya-pair-en") > matched_row.find("library-bhashya-pair-sanskrit"):
                    errors.append(
                        f"{work_id}: {kind_label} bhāṣya {commentary['id']} pair row order is not English above Sanskrit"
                    )
            actual_sections = re.findall(
                r'<h3 class="hp-subsection-title">(.*?)</h3>',
                work_page_html,
            )
            if paired_group == "upanishads":
                upanishad_groups = (
                    ("Advaita", ("shankara", "ramatirtha", "brahmayogin")),
                    ("Viśiṣṭādvaita", ("rangaramanuja", "kuranarayana", "gopalananda")),
                    ("Dvaita", ("madhva",)),
                )
                commentary_ids = {
                    str(commentary.get("id", ""))
                    for commentary in work.get("commentaries", [])
                }
                expected_sections = [
                    section
                    for section, ids in upanishad_groups
                    if any(commentary_id in ids for commentary_id in commentary_ids)
                ]
                known_ids = {commentary_id for _section, ids in upanishad_groups for commentary_id in ids}
                if commentary_ids - known_ids:
                    expected_sections.append("Other")
                if actual_sections != expected_sections:
                    errors.append(
                        f"{work_id}: Upaniṣad bhāṣya school sections should be {expected_sections}; found {actual_sections}"
                    )
            elif actual_sections:
                errors.append(f"{work_id}: smṛti work page should not add unnamed bhāṣya section groups")
            if any(text in work_page_html for text in ("English editions", "संस्कृतपाठाः")):
                errors.append(f"{work_id}: {kind_label} work page retains old unpaired edition sections")
            if not work.get("commentaries") and "Bhāṣyas" in work_page_html:
                errors.append(f"{work_id}: {kind_label} work page shows an empty Bhāṣyas section")
        expected_options = {
            base + "english-translation/",
            base + "sanskrit-text/",
        }
        expected_options.update(
            base + f"with-{commentary['id']}-bhashya/"
            for commentary in work.get("commentaries", [])
        )
        expected_options.update(
            base + f"sanskrit-with-{commentary['id']}-bhashya/"
            for commentary in work.get("commentaries", [])
        )
        work_page_paths = {project_local_path(href) for href in work_page.links}
        expected_paths = {project_local_path(href) for href in expected_options}
        missing_options = sorted(expected_paths - work_page_paths)
        if missing_options:
            errors.append(f"{work_id}: work page missing edition links {missing_options}")
        english_edition_links = [
            href for href in work_page.links
            if project_local_path(href) == project_local_path(base + "english-translation/")
            or project_local_path(href).startswith(project_local_path(base + "with-"))
        ]
        sanskrit_edition_links = [href for href in work_page.links if project_local_path(href).startswith(project_local_path(base + "sanskrit-"))]
        if len(english_edition_links) != len(sanskrit_edition_links):
            errors.append(
                f"{work_id}: English/Sanskrit edition counts differ "
                f"({len(english_edition_links)} vs {len(sanskrit_edition_links)})"
            )
        expected_sanskrit_titles = {
            _sanskrit_edition_title(work, {"kind": "sanskrit"}),
            *(
                work["sanskritTitleDeva"] + " — " + commentary.get("sanskritTitleDeva", "")
                for commentary in work.get("commentaries", [])
            ),
        }
        missing_sanskrit_titles = sorted(expected_sanskrit_titles - set(work_page.anchor_texts))
        if missing_sanskrit_titles:
            errors.append(f"{work_id}: missing Devanāgarī edition titles {missing_sanskrit_titles}")

        for edition_id, kind, expected_fields in [
            ("english-translation", "english", {"translation"}),
            ("sanskrit-text", "sanskrit", set()),
        ]:
            route = base + edition_id + "/"
            page_file = route_file(route)
            if not page_file.is_file():
                errors.append(f"{work_id}: missing {kind} template")
                continue
            page_html = page_file.read_text(encoding="utf-8")
            page = Page(page_html)
            if work_id in _PURANA_WORK_IDS and kind == "sanskrit":
                verify_purana_sanskrit_contents(
                    work,
                    {"id": edition_id, "kind": "sanskrit"},
                    page,
                    base,
                    errors,
                )
                unit_count += len(page.unit_links)
                edition_count += 1
                continue
            smriti_reading_records = _smriti_chapter_records(work_id) if kind == "english" else []
            if smriti_reading_records:
                expected_title = work["title"] + " — English translation"
                if "".join(page.h1_text).strip() != expected_title:
                    errors.append(
                        f"{work_id}/{kind}: expected one clean translated h1 {expected_title!r}, "
                        f"found {''.join(page.h1_text).strip()!r}"
                    )
                if "Combined reader" in work_page_html:
                    errors.append(f"{work_id}: work page still exposes a separate combined reader link")
                single_chapter = len(smriti_reading_records) == 1
                if single_chapter:
                    if page.unit_links:
                        errors.append(f"{work_id}/{kind}: single-chapter translation must open directly without a contents list")
                    if "library-brahma-chapter-page" not in page.body_classes:
                        errors.append(f"{work_id}/{kind}: single-chapter translation is not rendered as a reading page")
                    chapter = smriti_reading_records[0][1]
                    verse_count = len(chapter.get("verses") or [])
                    if page_html.count('class="library-brahma-verse"') != verse_count:
                        errors.append(f"{work_id}/{kind}: single chapter should render {verse_count} translated verses")
                    if "Word for word" not in page_html:
                        errors.append(f"{work_id}/{kind}: single chapter is missing word-for-word glosses")
                else:
                    expected_links = [
                        project_local_path(base + f"english-translation/chapter-{number}/")
                        for number, _, _ in smriti_reading_records
                    ]
                    actual_links = [project_local_path(href) for href in page.unit_links]
                    if actual_links != expected_links:
                        errors.append(
                            f"{work_id}/{kind}: translated chapter links do not match the reading chapters"
                        )
                    for number, chapter, reading in smriti_reading_records:
                        chapter_route = base + f"english-translation/chapter-{number}/"
                        chapter_file = route_file(chapter_route)
                        if not chapter_file.is_file():
                            errors.append(f"{work_id}/{kind}: missing translated chapter page {chapter_route}")
                            continue
                        chapter_html = chapter_file.read_text(encoding="utf-8")
                        chapter_page = Page(chapter_html)
                        if "library-brahma-chapter-page" not in chapter_page.body_classes:
                            errors.append(f"{work_id}/{kind}: chapter {number} is not rendered as a reading page")
                        verse_count = len(chapter.get("verses") or [])
                        if chapter_html.count('class="library-brahma-verse"') != verse_count:
                            errors.append(
                                f"{work_id}/{kind}: chapter {number} should render {verse_count} translated verses"
                            )
                        if "Word for word" not in chapter_html:
                            errors.append(f"{work_id}/{kind}: chapter {number} is missing word-for-word glosses")
                unit_count += len(smriti_reading_records)
                edition_count += 1
                continue
            contents_position = page_html.find('id="contents"')
            text_position = page_html.find('class="library-template-targets"')
            contents_only = kind == "sanskrit" and (
                work_id == "bhagavad-gita" or work_id in _SANSKRIT_CONTENTS_READER_WORKS
            )
            if contents_position < 0 or (
                contents_only and text_position >= 0
            ) or (
                not contents_only
                and (text_position < 0 or contents_position > text_position)
            ):
                errors.append(f"{work_id}/{kind}: contents-only routes must not render text below the contents")
            outline = _outline_for_edition(work, {"id": edition_id, "kind": kind})
            expected_units = 0 if contents_only else outline_unit_count(outline)
            if work_id == "brahma-purana":
                expected_template_units = 0
                expected_links = len(_BRAHMA_PURANA_TRANSLATED_CHAPTERS)
            else:
                expected_template_units = expected_units
                expected_links = outline_unit_count(outline)
            if kind == "english" and len(page.templates) != expected_template_units:
                errors.append(f"{work_id}/{kind}: expected {expected_template_units} unit templates, found {len(page.templates)}")
            if kind == "sanskrit" and len(page.templates) != expected_template_units:
                errors.append(f"{work_id}/{kind}: expected {expected_template_units} text targets on this page, found {len(page.templates)}")
            if len(set(page.templates)) != len(page.templates):
                errors.append(f"{work_id}/{kind}: duplicate unit IDs")
            if any("hp-panel" in classes for classes in page.template_classes):
                errors.append(f"{work_id}/{kind}: template panels inherit shared visible-panel styling")
            if len(page.unit_links) != expected_links:
                errors.append(f"{work_id}/{kind}: expected {expected_links} blue unit links, found {len(page.unit_links)}")
            linked_targets = {href[1:] for href in page.unit_links if href.startswith("#")}
            if linked_targets != set(page.templates):
                errors.append(f"{work_id}/{kind}: unit links do not exactly match template targets")
            if work_id != "brahma-purana" and set(page.slots) != expected_fields:
                errors.append(f"{work_id}/{kind}: text slots differ from {sorted(expected_fields)}")
            if len(page.slots) != expected_template_units * len(expected_fields):
                errors.append(f"{work_id}/{kind}: expected {expected_template_units * len(expected_fields)} template slots, found {len(page.slots)}")
            if kind == "sanskrit" and "sa-Deva" not in page.languages:
                errors.append(f"{work_id}: Sanskrit route is missing its Devanāgarī language marker")
            if kind == "sanskrit" and page.sanskrit_content + page.source_loaders + page.local_sources + page.api_sources + page.critical_sources + page.critical_edition_loaders < len(page.templates):
                errors.append(f"{work_id}: Sanskrit units do not have text or a source loader")
            if kind == "sanskrit" and any(source_file not in source_files for source_file in page.local_source_files):
                errors.append(f"{work_id}: generated Sanskrit reader refers to an unmanifested local source")
            expected_title = (
                "भगवद्गीता — विषयसूची"
                if work_id == "bhagavad-gita" and kind == "sanskrit"
                else _sanskrit_edition_title(work, {"kind": "sanskrit"})
                if kind == "sanskrit"
                else work["title"] + " — English translation"
            )
            if "".join(page.h1_text).strip() != expected_title:
                errors.append(f"{work_id}/{kind}: expected one clean h1 {expected_title!r}, found {''.join(page.h1_text).strip()!r}")
            if page.has_back_link or page.has_script_name:
                errors.append(f"{work_id}/{kind}: edition page has extra title lines above the contents")
            chapter_count = _outline_chapter_count(outline)
            has_two_columns = "library-edition-wide-toc" in page.body_classes
            if page.body_chapter_count != str(chapter_count):
                errors.append(f"{work_id}/{kind}: page chapter count {page.body_chapter_count!r} differs from outline count {chapter_count}")
            if has_two_columns != (chapter_count > 100):
                errors.append(f"{work_id}/{kind}: two-column threshold does not match {chapter_count} source chapters")
            if work_id == "markandeya-purana" and kind == "sanskrit":
                if (
                    chapter_count != 137
                    or len(set(page.local_source_files)) != 26
                    or page.local_sources + page.source_loaders + page.critical_sources != 137
                    or page.critical_sources != 3
                ):
                    errors.append(
                        "Mārkaṇḍeya Sanskrit route must keep 137 chapter targets: 134 pinned text chapters and 3 pinned scan citations"
                    )
            if kind == "sanskrit" and any(re.search(r"[A-Za-z]", label) for label in page.unit_link_texts + page.template_title_texts + page.heading_texts):
                errors.append(f"{work_id}: Sanskrit chapter navigation contains Latin-script text")
            if kind == "sanskrit" and any("विषयसूची —" in label for label in page.template_title_texts):
                errors.append(f"{work_id}: Sanskrit text heading includes the contents label")
            if kind == "sanskrit" and any(not label.strip() for label in page.unit_link_texts):
                errors.append(f"{work_id}: Sanskrit contents contain a blank blue link")
            if work_id == "bhagavad-gita" and kind == "sanskrit":
                expected_gita_contents = [
                    f"अध्यायः {_deva_number(number)} — {_gita_sanskrit_chapter_title(number)}"
                    for number in range(1, 19)
                ]
                raw_labels = re.findall(r"<li>(.*?)</li>", page_html, flags=re.DOTALL)
                labels = [unescape(re.sub(r"<[^>]+>", "", label)).strip() for label in raw_labels]
                if labels != expected_gita_contents:
                    errors.append("Gītā Sanskrit contents do not match the pinned Wikisource chapter names")
            if work_id == "manu" and kind == "sanskrit" and page.unit_link_texts and page.unit_link_texts[0] != "प्रथमोध्यायः":
                errors.append("Manu Sanskrit contents must use the pinned Devanāgarī chapter heading")
            if work_id == "mahabharata" and kind == "sanskrit" and page.critical_edition_loaders != expected_units:
                errors.append("Mahābhārata Sanskrit route must load one critical-edition chapter for every contents entry")
            if contents_only and work_id in _SANSKRIT_CONTENTS_READER_WORKS:
                verify_contents_and_reader_routes(work_id, edition_id, outline, page, base, errors)
            if kind == "english" and any(re.search(r"\b(?:Chapter|Canto|Section|Book|Part|Adhyāya|Adhyaya|Sarga)\s+[IVXLCDM]+\b", label) for label in page.unit_link_texts + page.template_title_texts):
                errors.append(f"{work_id}: English chapter navigation contains a Roman-numeral label")
            if work_id == "manu" and kind == "english":
                expected_manu_chapters = [
                    "Chapter 1 — Origin of the Work—Creation of the World—Summary of Contents of the Book",
                    "Chapter 2 — Sources of Knowledge of Dharma",
                    "Chapter 3 — Duties of the Householder",
                    "Chapter 4 — Duties of the Householder: Means of Livelihood",
                    "Chapter 5 — Sources of Evil",
                    "Chapter 6 — Duties of the Hermit and the Renunciate",
                    "Chapter 7 — Duties of the King",
                    "Chapter 8 — Law (Civil and Criminal)",
                    "Chapter 9 — Duties of the King (concluded)",
                    "Chapter 10 — Abnormal Social Conditions",
                    "Chapter 11 — Expiation of Sins",
                    "Chapter 12 — Philosophy",
                ]
                if page.unit_link_texts != expected_manu_chapters:
                    errors.append("Manu English chapter links do not match the Wisdomlib Medhātithi contents")
            if work_id == "brhaspati" and kind == "english":
                expected_brhaspati_chapters = [f"Chapter {number}" for number in range(1, 30)]
                if page.unit_link_texts != expected_brhaspati_chapters:
                    errors.append("Bṛhaspati English contents must match the reconstructed 29-chapter Vyavahāra-kāṇḍa")
            unit_count += expected_units
            edition_count += 1

        for commentary in work.get("commentaries", []):
            if not commentary.get("sanskritTitleDeva") or re.search(r"[A-Za-z]", commentary["sanskritTitleDeva"]):
                errors.append(f"{work_id}/{commentary['id']}: Sanskrit commentary title is missing or contains Latin script")
            edition_id = f"with-{commentary['id']}-bhashya"
            sanskrit_title = (
                "गीतार्थसंग्रहः — विषयसूची"
                if work_id == "bhagavad-gita" and str(commentary.get("id")) == "yamuna"
                else "गीतार्थसङ्ग्रहरक्षा — विषयसूची"
                if work_id == "bhagavad-gita" and str(commentary.get("id")) == "desika-raksha"
                else "भगवद्गीता — विषयसूची"
                if work_id == "bhagavad-gita"
                else work["sanskritTitleDeva"] + " — " + commentary["sanskritTitleDeva"]
            )
            route_definitions = [
                (edition_id, {"sanskrit-deva", "sanskrit-iast", "translation", "bhashya-deva", "bhashya-iast", "bhashya-translation"}, None),
                ("sanskrit-" + edition_id, set(), sanskrit_title),
            ]
            for route_id, expected_fields, expected_sanskrit_title in route_definitions:
                page_file = route_file(base + route_id + "/")
                if not page_file.is_file():
                    errors.append(f"{work_id}: missing {route_id} commentary template")
                    continue
                page = Page(page_file.read_text(encoding="utf-8"))
                if work_id in _PURANA_WORK_IDS and route_id.startswith("sanskrit-"):
                    verify_purana_sanskrit_contents(
                        work,
                        {
                            "id": route_id,
                            "kind": "sanskrit-bhashya",
                            "commentary": commentary,
                        },
                        page,
                        base,
                        errors,
                    )
                    unit_count += len(page.unit_links)
                    edition_count += 1
                    continue
                outline = _outline_for_edition(
                    work,
                    {"id": route_id, "kind": "sanskrit-bhashya" if route_id.startswith("sanskrit-") else "bhashya"},
                )
                is_sanskrit_route = route_id.startswith("sanskrit-")
                separate_reader_route = is_sanskrit_route and work_id in _SANSKRIT_CONTENTS_READER_WORKS
                is_gita_digest = work_id == "bhagavad-gita" and route_id in {
                    "sanskrit-with-yamuna-bhashya",
                    "sanskrit-with-desika-raksha-bhashya",
                }
                expected_units = (
                    0 if separate_reader_route
                    else 32 if is_gita_digest
                    else outline_unit_count(outline)
                )
                expected_links = 32 if is_gita_digest else outline_unit_count(outline)
                if not is_sanskrit_route and len(page.templates) != expected_units:
                    errors.append(f"{work_id}/{route_id}: expected {expected_units} unit templates, found {len(page.templates)}")
                if is_sanskrit_route and len(page.templates) > expected_units:
                    errors.append(f"{work_id}/{route_id}: more content blocks than English contents entries")
                if any("hp-panel" in classes for classes in page.template_classes):
                    errors.append(f"{work_id}/{route_id}: template panels inherit shared visible-panel styling")
                if len(page.unit_links) != expected_links:
                    errors.append(f"{work_id}/{route_id}: expected {expected_links} blue unit links, found {len(page.unit_links)}")
                if work_id == "bhagavad-gita" and is_sanskrit_route:
                    expected_gita_contents = (
                        [f"श्लोकः {_deva_number(number)}" for number in range(1, 33)]
                        if is_gita_digest else [
                            f"अध्यायः {_deva_number(number)} — {_gita_sanskrit_chapter_title(number)}"
                            for number in range(1, 19)
                        ]
                    )
                    route_html = page_file.read_text(encoding="utf-8")
                    raw_labels = re.findall(r"<li>(.*?)</li>", route_html, flags=re.DOTALL)
                    labels = [unescape(re.sub(r"<[^>]+>", "", label)).strip() for label in raw_labels]
                    if labels != expected_gita_contents:
                        description = "pinned Gītārthasaṅgraha stanza list" if is_gita_digest else "pinned Gītā chapter names"
                        errors.append(f"{work_id}/{route_id}: Sanskrit contents do not match the {description}")
                linked_targets = {href[1:] for href in page.unit_links if href.startswith("#")}
                if linked_targets != set(page.templates):
                    errors.append(f"{work_id}/{route_id}: unit links do not exactly match template targets")
                if set(page.slots) != expected_fields:
                    errors.append(f"{work_id}/{route_id}: commentary slots differ from {sorted(expected_fields)}")
                if len(page.slots) != expected_units * len(expected_fields):
                    errors.append(f"{work_id}/{route_id}: expected {expected_units * len(expected_fields)} template slots, found {len(page.slots)}")
                if ("library-edition-wide-toc" in page.body_classes) != (_outline_chapter_count(outline) > 100):
                    errors.append(f"{work_id}/{route_id}: wide TOC threshold does not match its source units")
                if expected_sanskrit_title:
                    if page.sanskrit_content + page.source_loaders + page.local_sources + page.api_sources + page.critical_sources < len(page.templates):
                        errors.append(f"{work_id}/{route_id}: Sanskrit units do not have text or a source loader")
                    if "sa-Deva" not in page.languages:
                        errors.append(f"{work_id}/{route_id}: Devanāgarī language marker missing")
                    labels = page.unit_link_texts + page.template_title_texts + page.heading_texts + page.h1_text
                    if any(re.search(r"[A-Za-z]", label) for label in labels):
                        errors.append(f"{work_id}/{route_id}: Sanskrit route contains Latin-script text")
                    if "".join(page.h1_text).strip() != expected_sanskrit_title:
                        errors.append(f"{work_id}/{route_id}: unexpected Sanskrit heading {''.join(page.h1_text).strip()!r}")
                    if separate_reader_route:
                        verify_contents_and_reader_routes(work_id, route_id, outline, page, base, errors)
                elif not {"sa-Deva", "sa-Latn"}.issubset(page.languages):
                    errors.append(f"{work_id}/{route_id}: English commentary Sanskrit language markers missing")
                if page.has_back_link or page.has_script_name:
                    errors.append(f"{work_id}/{route_id}: edition page has extra title lines above the contents")
                unit_count += expected_units
                edition_count += 1

        for existing in work.get("existingEditions", []):
            target = route_file(existing["href"])
            if not target.is_file():
                errors.append(f"{work_id}: existing edition route is missing: {existing['href']}")

        if work_id in _SANSKRIT_CONTENTS_READER_WORKS:
            sanskrit_routes = ["sanskrit-text"] + [
                "sanskrit-with-" + str(commentary.get("id", "")) + "-bhashya"
                for commentary in work.get("commentaries", [])
            ]
            shared_contents: list[str] | None = None
            for edition_id in sanskrit_routes:
                contents_file = route_file(base + edition_id + "/")
                if not contents_file.is_file():
                    continue
                contents_page = Page(contents_file.read_text(encoding="utf-8"))
                if shared_contents is None:
                    shared_contents = contents_page.unit_link_texts
                elif contents_page.unit_link_texts != shared_contents:
                    errors.append(f"{work_id}/{edition_id}: Sanskrit contents differ from the shared root-text contents")
                external_links = [href for href in contents_page.links if urlparse(href).scheme]
                if edition_id == "sanskrit-with-nimbarka-bhashya":
                    expected_credit = "https://grantha.jiva.org/index.php?e_no=837&show=entry"
                    if external_links != [expected_credit]:
                        errors.append(f"{work_id}/{edition_id}: contents page should expose only the required source-credit link")
                    html = contents_file.read_text(encoding="utf-8")
                    if '<details class="library-source-credit-details">' not in html:
                        errors.append(f"{work_id}/{edition_id}: required source credit is not tucked into the contents page")
                elif external_links:
                    errors.append(f"{work_id}/{edition_id}: Sanskrit contents page contains an external link")

    errors.extend(verify_gita_verse_inventory())
    errors.extend(verify_gita_reader_rendering())
    errors.extend(verify_brahma_sutra_rendering())
    errors.extend(verify_brahma_contents())
    errors.extend(verify_brahma_chapter_one())
    errors.extend(verify_brahma_chapter_two())
    errors.extend(verify_brahma_chapter_three())
    errors.extend(verify_brahma_chapter_four())
    errors.extend(verify_brahma_chapter_five())
    errors.extend(verify_brahma_chapter_six())
    errors.extend(verify_brahma_chapter_seven())
    errors.extend(verify_brahma_chapter_eight())
    errors.extend(verify_brahma_chapter_nine())
    errors.extend(verify_brahma_chapter_ten())
    errors.extend(verify_brahma_chapter_eleven())
    errors.extend(verify_brahma_chapter_twelve())
    errors.extend(verify_brahma_chapter_thirteen())
    errors.extend(verify_brahma_chapter_fourteen())
    errors.extend(verify_brahma_chapter_fifteen())
    errors.extend(verify_brahma_chapter_sixteen())
    errors.extend(verify_brahma_chapter_seventeen())
    errors.extend(verify_brahma_chapter_eighteen())
    errors.extend(verify_brahma_chapter_nineteen())
    errors.extend(verify_brahma_chapter_twenty())
    errors.extend(verify_brahma_chapter_twenty_one())
    errors.extend(verify_brahma_chapter_twenty_two())
    errors.extend(verify_brahma_chapter_twenty_three())
    errors.extend(verify_brahma_chapter_twenty_four())
    errors.extend(verify_brahma_chapter_twenty_five())
    errors.extend(verify_brahma_chapter_twenty_six())
    errors.extend(verify_brahma_chapter_twenty_seven())
    errors.extend(verify_brahma_chapter_twenty_eight())
    errors.extend(verify_brahma_chapter_twenty_nine())
    errors.extend(verify_brahma_chapter_thirty())
    errors.extend(verify_brahma_chapter_thirty_one())
    errors.extend(verify_brahma_chapter_thirty_two())
    errors.extend(verify_brahma_chapter_thirty_three())
    errors.extend(verify_brahma_chapter_thirty_five())
    errors.extend(verify_brahma_chapter_thirty_six())
    errors.extend(verify_brahma_chapter_thirty_seven())
    errors.extend(verify_brahma_chapter_thirty_eight())
    errors.extend(verify_brahma_chapter_forty())
    errors.extend(verify_brahma_chapter_forty_one())
    errors.extend(verify_brahma_chapter_forty_two())
    errors.extend(verify_brahma_chapter_forty_three())
    errors.extend(verify_brahma_chapter_forty_four())
    errors.extend(verify_brahma_chapter_forty_five())
    errors.extend(verify_brahma_chapter_forty_six())
    errors.extend(verify_brahma_chapter_forty_seven())
    errors.extend(verify_brahma_chapter_forty_eight())
    errors.extend(verify_brahma_chapter_forty_nine())
    errors.extend(verify_brahma_chapter_fifty())
    errors.extend(verify_brahma_chapter_fifty_one())
    errors.extend(verify_brahma_chapter_fifty_two())
    errors.extend(verify_brahma_chapter_fifty_three())
    errors.extend(verify_brahma_chapter_fifty_four())
    errors.extend(verify_brahma_chapter_fifty_five())
    errors.extend(verify_brahma_chapter_fifty_six())
    errors.extend(verify_brahma_chapter_fifty_seven())
    errors.extend(verify_brahma_chapter_fifty_eight())
    errors.extend(verify_brahma_chapter_fifty_nine())
    errors.extend(verify_brahma_chapter_sixty())
    errors.extend(verify_brahma_chapter_sixty_one())
    errors.extend(verify_brahma_chapter_sixty_two())
    errors.extend(verify_brahma_chapter_sixty_three())
    errors.extend(verify_brahma_chapter_sixty_four())
    errors.extend(verify_brahma_chapter_sixty_five())
    errors.extend(verify_brahma_chapter_sixty_six())
    errors.extend(verify_brahma_chapter_sixty_seven())
    errors.extend(verify_brahma_chapter_sixty_eight())
    errors.extend(verify_brahma_chapter_sixty_nine())
    errors.extend(verify_brahma_chapter_seventy())
    errors.extend(verify_brahma_chapter_seventy_one())
    errors.extend(verify_brahma_chapter_seventy_two())
    errors.extend(verify_brahma_chapter_seventy_three())
    errors.extend(verify_brahma_chapter_seventy_four())
    errors.extend(verify_brahma_chapter_seventy_five())
    errors.extend(verify_brahma_chapter_seventy_six())
    errors.extend(verify_brahma_chapter_seventy_seven())
    errors.extend(verify_brahma_chapter_seventy_eight())
    errors.extend(verify_brahma_chapter_seventy_nine())
    errors.extend(verify_brahma_chapter_eighty())
    errors.extend(verify_brahma_chapter_eighty_one())
    errors.extend(verify_brahma_chapter_eighty_two())
    errors.extend(verify_brahma_chapter_eighty_three())
    errors.extend(verify_brahma_chapter_eighty_four())
    errors.extend(verify_brahma_chapter_eighty_five())
    errors.extend(verify_brahma_chapter_eighty_six())
    errors.extend(verify_brahma_chapter_eighty_seven())
    errors.extend(verify_brahma_chapter_eighty_eight())
    errors.extend(verify_brahma_chapter_eighty_nine())
    errors.extend(verify_brahma_chapter_ninety())
    errors.extend(verify_brahma_chapter_ninety_one())
    errors.extend(verify_brahma_chapter_ninety_two())
    errors.extend(verify_brahma_chapter_ninety_three())
    errors.extend(verify_brahma_chapter_ninety_four())
    errors.extend(verify_brahma_chapter_ninety_five())
    errors.extend(verify_brahma_chapter_ninety_six())
    errors.extend(verify_brahma_chapter_ninety_seven())
    errors.extend(verify_brahma_chapter_ninety_eight())
    errors.extend(verify_brahma_chapter_ninety_nine())
    errors.extend(verify_brahma_chapter_one_hundred())
    errors.extend(verify_brahma_chapter_one_hundred_one())
    errors.extend(verify_brahma_chapter_one_hundred_two())
    errors.extend(verify_brahma_chapter_one_hundred_three())
    errors.extend(verify_brahma_chapter_one_hundred_four())
    errors.extend(verify_brahma_chapter_one_hundred_five())
    errors.extend(verify_brahma_chapter_one_hundred_six())
    errors.extend(verify_brahma_chapter_one_hundred_seven())
    errors.extend(verify_brahma_chapter_one_hundred_eight())
    errors.extend(verify_brahma_chapter_one_hundred_nine())
    errors.extend(verify_brahma_chapter_one_hundred_ten())
    errors.extend(verify_brahma_chapter_one_hundred_eleven())
    errors.extend(verify_brahma_chapter_one_hundred_twelve())
    errors.extend(verify_brahma_chapter_one_hundred_thirteen())
    errors.extend(verify_brahma_chapter_one_hundred_fourteen())
    errors.extend(verify_brahma_chapter_one_hundred_fifteen())
    errors.extend(verify_brahma_chapter_one_hundred_sixteen())
    errors.extend(verify_brahma_chapter_one_hundred_seventeen())
    errors.extend(verify_brahma_chapter_one_hundred_eighteen())
    errors.extend(verify_brahma_chapter_thirty_four())
    errors.extend(verify_brahma_chapter_thirty_nine())
    errors.extend(verify_brahma_chapter_one_hundred_nineteen())
    errors.extend(verify_brahma_chapter_one_hundred_twenty())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_one())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_two())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_three())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_four())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_five())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_six())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_seven())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_eight())
    errors.extend(verify_brahma_chapter_one_hundred_twenty_nine())
    errors.extend(verify_brahma_chapter_one_hundred_thirty())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_one())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_two())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_three())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_four())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_five())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_six())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_seven())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_eight())
    errors.extend(verify_brahma_chapter_one_hundred_thirty_nine())
    errors.extend(verify_brahma_chapter_one_hundred_forty())
    errors.extend(verify_brahma_chapter_one_hundred_forty_one())
    errors.extend(verify_brahma_chapter_one_hundred_forty_two())
    errors.extend(verify_brahma_chapter_one_hundred_forty_three())
    errors.extend(verify_brahma_chapter_one_hundred_forty_four())
    errors.extend(verify_brahma_chapter_one_hundred_forty_five())
    errors.extend(verify_brahma_chapter_one_hundred_forty_six())
    errors.extend(verify_brahma_chapter_one_hundred_forty_seven())
    errors.extend(verify_brahma_chapter_one_hundred_forty_eight())
    errors.extend(verify_brahma_chapter_one_hundred_forty_nine())
    errors.extend(verify_brahma_chapter_one_hundred_fifty())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_one())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_two())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_three())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_four())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_five())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_six())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_seven())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_eight())
    errors.extend(verify_brahma_chapter_one_hundred_fifty_nine())
    errors.extend(verify_brahma_chapter_one_hundred_sixty())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_one())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_two())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_three())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_four())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_five())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_six())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_seven())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_eight())
    errors.extend(verify_brahma_chapter_one_hundred_sixty_nine())
    errors.extend(verify_brahma_chapter_one_hundred_seventy())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_one())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_two())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_three())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_four())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_five())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_six())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_seven())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_eight())
    errors.extend(verify_brahma_chapter_one_hundred_seventy_nine())
    errors.extend(verify_brahma_chapter_one_hundred_eighty())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_one())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_two())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_three())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_four())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_five())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_six())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_seven())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_eight())
    errors.extend(verify_brahma_chapter_one_hundred_eighty_nine())
    errors.extend(verify_brahma_chapter_one_hundred_ninety())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_one())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_two())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_three())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_four())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_five())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_six())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_seven())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_eight())
    errors.extend(verify_brahma_chapter_one_hundred_ninety_nine())
    errors.extend(verify_brahma_chapter_two_hundred())
    errors.extend(verify_brahma_chapter_two_hundred_one())
    errors.extend(verify_brahma_chapter_two_hundred_two())
    errors.extend(verify_brahma_chapter_two_hundred_three())
    errors.extend(verify_brahma_chapter_two_hundred_four())
    errors.extend(verify_brahma_chapter_two_hundred_five())
    errors.extend(verify_brahma_chapter_two_hundred_six())
    errors.extend(verify_brahma_chapter_two_hundred_seven())
    errors.extend(verify_brahma_chapter_two_hundred_eight())
    errors.extend(verify_brahma_chapter_two_hundred_nine())
    errors.extend(verify_brahma_chapter_two_hundred_ten())
    errors.extend(verify_brahma_chapter_two_hundred_eleven())
    errors.extend(verify_brahma_chapter_two_hundred_twelve())
    errors.extend(verify_brahma_chapter_two_hundred_thirteen())
    errors.extend(verify_brahma_chapter_two_hundred_fourteen())
    errors.extend(verify_brahma_chapter_two_hundred_fifteen())
    errors.extend(verify_brahma_chapter_two_hundred_sixteen())
    errors.extend(verify_brahma_chapter_two_hundred_seventeen())
    errors.extend(verify_brahma_chapter_two_hundred_eighteen())
    errors.extend(verify_brahma_chapter_two_hundred_nineteen())
    errors.extend(verify_brahma_chapter_two_hundred_twenty())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_one())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_two())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_three())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_four())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_five())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_six())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_seven())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_eight())
    errors.extend(verify_brahma_chapter_two_hundred_twenty_nine())
    errors.extend(verify_brahma_chapter_two_hundred_thirty())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_one())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_two())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_three())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_four())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_five())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_six())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_seven())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_eight())
    errors.extend(verify_brahma_chapter_two_hundred_thirty_nine())
    errors.extend(verify_brahma_chapter_two_hundred_forty())
    errors.extend(verify_brahma_chapter_two_hundred_forty_one())
    errors.extend(verify_brahma_chapter_two_hundred_forty_two())
    errors.extend(verify_brahma_chapter_two_hundred_forty_three())
    errors.extend(verify_brahma_chapter_two_hundred_forty_four())
    errors.extend(verify_brahma_chapter_two_hundred_forty_five())
    errors.extend(verify_brahma_chapter_two_hundred_forty_six())
    errors.extend(verify_upanishad_source_mappings())
    errors.extend(verify_bhamati_source_mappings())

    if errors:
        fail("Library work template validation failed:\n" + "\n".join(f" - {item}" for item in errors))
    print(f"Validated {len(works)} work pages, {edition_count} edition templates, and {unit_count} unit-template instances.")


if __name__ == "__main__":
    main()
