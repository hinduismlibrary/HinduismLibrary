#!/usr/bin/env python3
"""Check generated library routes, edition links, and Sanskrit source content."""
from __future__ import annotations

from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse


HERE = Path(__file__).resolve()
ROOT = HERE.parents[3] if HERE.parent.name == "site-checks" else HERE.parents[2]
SITE = ROOT / "site"
CATALOG = SITE / "assets/data/library-work-template-catalog.json"
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
from library_work_templates import _outline_chapter_count, _outline_for_edition, _sanskrit_outline_label, _wikisource_record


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
        self.languages: set[str] = set()
        self.ids: list[str] = []
        self.h1_text: list[str] = []
        self.unit_link_texts: list[str] = []
        self.template_title_texts: list[str] = []
        self.heading_texts: list[str] = []
        self.anchor_texts: list[str] = []
        self.body_classes: set[str] = set()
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
    if parsed.netloc or not parsed.path.startswith("/advaita/"):
        raise ValueError(f"non-local library route: {href}")
    target = SITE / parsed.path.removeprefix("/advaita/")
    return target / "index.html" if target.is_dir() or not target.suffix else target


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    works = catalog.get("works", [])
    if len(works) != 109 or len({work.get("id") for work in works}) != len(works):
        fail(f"Expected 109 unique library works; found {len(works)}.")

    errors: list[str] = []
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
    smriti_ids = {work["id"] for work in works if work.get("group") == "smritis"}
    if not {"guru", "taittira", "sankhya-smriti"}.issubset(smriti_ids) or "yogisvara" in smriti_ids:
        errors.append("Smṛti titles do not match the verified list update")
    if _outline_chapter_count({"divisions": [{"label": "Canto 1", "unitLabel": "Chapter", "count": 19}]}) != 19:
        errors.append("Canto containers with chapter counts are not counted as chapters")
    if _sanskrit_outline_label({"id": "narada"}, "Chapter 15–16 — vāgdaṇḍapāruṣye") != "अध्यायः १५–१६ — वाग्दण्डपारुष्ये":
        errors.append("Sanskrit chapter labels do not preserve the source title in Devanāgarī")
    if _sanskrit_outline_label({"id": "bhagavata-purana"}, "Canto 1") != "स्कन्धः १":
        errors.append("Bhāgavata canto headings do not render their Sanskrit unit name")
    if _sanskrit_outline_label({"id": "advaita-siddhi"}, "2. Examination of disagreement · विप्रतिपत्तिविचारः — श्लोकः 1.1.2") != "विप्रतिपत्तिविचारः — श्लोकः १.१.२":
        errors.append("Sanskrit labels retain only their Devanāgarī titles")
    work_by_id = {work["id"]: work for work in works}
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
    edition_count = 0
    unit_count = 0
    for work in works:
        work_id = work["id"]
        base = f"/advaita/pages/library-work/{work_id}/"
        work_file = route_file(base)
        if not work_file.is_file():
            errors.append(f"{work_id}: missing work page")
            continue
        work_page = Page(work_file.read_text(encoding="utf-8"))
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
        missing_options = sorted(expected_options - set(work_page.links))
        if missing_options:
            errors.append(f"{work_id}: work page missing edition links {missing_options}")
        english_edition_links = [
            href for href in work_page.links
            if href == base + "english-translation/" or href.startswith(base + "with-")
        ]
        sanskrit_edition_links = [href for href in work_page.links if href.startswith(base + "sanskrit-")]
        if len(english_edition_links) != len(sanskrit_edition_links):
            errors.append(
                f"{work_id}: English/Sanskrit edition counts differ "
                f"({len(english_edition_links)} vs {len(sanskrit_edition_links)})"
            )
        expected_sanskrit_titles = {
            work["sanskritTitleDeva"] + " — संस्कृतपाठः",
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
            page = Page(page_file.read_text(encoding="utf-8"))
            outline = _outline_for_edition(work, {"id": edition_id, "kind": kind})
            expected_units = outline_unit_count(outline)
            if len(page.templates) != expected_units:
                errors.append(f"{work_id}/{kind}: expected {expected_units} unit templates, found {len(page.templates)}")
            if len(set(page.templates)) != len(page.templates):
                errors.append(f"{work_id}/{kind}: duplicate unit IDs")
            if any("hp-panel" in classes for classes in page.template_classes):
                errors.append(f"{work_id}/{kind}: template panels inherit shared visible-panel styling")
            if len(page.unit_links) != expected_units:
                errors.append(f"{work_id}/{kind}: expected {expected_units} blue unit links, found {len(page.unit_links)}")
            linked_targets = {href[1:] for href in page.unit_links if href.startswith("#")}
            if linked_targets != set(page.templates):
                errors.append(f"{work_id}/{kind}: unit links do not exactly match template targets")
            if set(page.slots) != expected_fields:
                errors.append(f"{work_id}/{kind}: text slots differ from {sorted(expected_fields)}")
            if len(page.slots) != expected_units * len(expected_fields):
                errors.append(f"{work_id}/{kind}: expected {expected_units * len(expected_fields)} template slots, found {len(page.slots)}")
            if kind == "sanskrit" and "sa-Deva" not in page.languages:
                errors.append(f"{work_id}: Sanskrit route is missing its Devanāgarī language marker")
            if kind == "sanskrit" and page.sanskrit_content + page.source_loaders + page.local_sources + page.api_sources + page.critical_sources != expected_units:
                errors.append(f"{work_id}: Sanskrit units do not have text or a source loader")
            if kind == "sanskrit" and any(source_file not in source_files for source_file in page.local_source_files):
                errors.append(f"{work_id}: generated Sanskrit reader refers to an unmanifested local source")
            expected_title = work["sanskritTitleDeva"] + " — संस्कृतपाठः" if kind == "sanskrit" else work["title"] + " — English translation"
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
                if chapter_count != 134 or len(page.local_source_files) != 26 or len(set(page.local_source_files)) != 26:
                    errors.append("Mārkaṇḍeya Sanskrit route must expose 26 distinct sourced batches for 134 chapters")
            if kind == "sanskrit" and any(re.search(r"[A-Za-z]", label) for label in page.unit_link_texts + page.template_title_texts + page.heading_texts + page.anchor_texts):
                errors.append(f"{work_id}: Sanskrit chapter navigation contains Latin-script text")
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
            unit_count += expected_units
            edition_count += 1

        for commentary in work.get("commentaries", []):
            if not commentary.get("sanskritTitleDeva") or re.search(r"[A-Za-z]", commentary["sanskritTitleDeva"]):
                errors.append(f"{work_id}/{commentary['id']}: Sanskrit commentary title is missing or contains Latin script")
            edition_id = f"with-{commentary['id']}-bhashya"
            route_definitions = [
                (edition_id, {"sanskrit-deva", "sanskrit-iast", "translation", "bhashya-deva", "bhashya-iast", "bhashya-translation"}, None),
                ("sanskrit-" + edition_id, set(), work["sanskritTitleDeva"] + " — " + commentary["sanskritTitleDeva"]),
            ]
            for route_id, expected_fields, expected_sanskrit_title in route_definitions:
                page_file = route_file(base + route_id + "/")
                if not page_file.is_file():
                    errors.append(f"{work_id}: missing {route_id} commentary template")
                    continue
                page = Page(page_file.read_text(encoding="utf-8"))
                outline = _outline_for_edition(
                    work,
                    {"id": route_id, "kind": "sanskrit-bhashya" if route_id.startswith("sanskrit-") else "bhashya"},
                )
                expected_units = outline_unit_count(outline)
                if len(page.templates) != expected_units:
                    errors.append(f"{work_id}/{route_id}: expected {expected_units} unit templates, found {len(page.templates)}")
                if any("hp-panel" in classes for classes in page.template_classes):
                    errors.append(f"{work_id}/{route_id}: template panels inherit shared visible-panel styling")
                if len(page.unit_links) != expected_units:
                    errors.append(f"{work_id}/{route_id}: expected {expected_units} blue unit links, found {len(page.unit_links)}")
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
                    if page.sanskrit_content + page.source_loaders + page.local_sources + page.api_sources + page.critical_sources != expected_units:
                        errors.append(f"{work_id}/{route_id}: Sanskrit units do not have text or a source loader")
                    if "sa-Deva" not in page.languages:
                        errors.append(f"{work_id}/{route_id}: Devanāgarī language marker missing")
                    labels = page.unit_link_texts + page.template_title_texts + page.heading_texts + page.anchor_texts + page.h1_text
                    if any(re.search(r"[A-Za-z]", label) for label in labels):
                        errors.append(f"{work_id}/{route_id}: Sanskrit route contains Latin-script text")
                    if "".join(page.h1_text).strip() != expected_sanskrit_title:
                        errors.append(f"{work_id}/{route_id}: unexpected Sanskrit heading {''.join(page.h1_text).strip()!r}")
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

    if errors:
        fail("Library work template validation failed:\n" + "\n".join(f" - {item}" for item in errors))
    print(f"Validated {len(works)} work pages, {edition_count} edition templates, and {unit_count} unit-template instances.")


if __name__ == "__main__":
    main()
