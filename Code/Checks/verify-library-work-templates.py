#!/usr/bin/env python3
"""Check generated library work routes, edition links, and empty text slots."""
from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.parse import urlparse


HERE = Path(__file__).resolve()
ROOT = HERE.parents[3] if HERE.parent.name == "site-checks" else HERE.parents[2]
SITE = ROOT / "site"
CATALOG = SITE / "assets/data/library-work-template-catalog.json"


class Page(HTMLParser):
    def __init__(self, source: str):
        super().__init__(convert_charrefs=True)
        self.links: list[str] = []
        self.templates: list[str] = []
        self.template_classes: list[set[str]] = []
        self.unit_links: list[str] = []
        self.slots: list[str] = []
        self.languages: set[str] = set()
        self.ids: list[str] = []
        self.h1_text: list[str] = []
        self._in_h1 = False
        self.feed(source)

    def handle_starttag(self, tag: str, attrs):
        values = {key: value or "" for key, value in attrs}
        if tag == "a" and values.get("href"):
            self.links.append(values["href"])
            if "library-unit-link" in values.get("class", "").split():
                self.unit_links.append(values["href"])
        if values.get("id"):
            self.ids.append(values["id"])
        classes = set(values.get("class", "").split())
        if "library-template-unit" in classes:
            self.templates.append(values.get("id", ""))
            self.template_classes.append(classes)
        if tag == "h1":
            self._in_h1 = True
        if values.get("data-template-slot"):
            self.slots.append(values["data-template-slot"])
        if values.get("lang"):
            self.languages.add(values["lang"])

    def handle_endtag(self, tag: str):
        if tag == "h1":
            self._in_h1 = False

    def handle_data(self, data: str):
        if self._in_h1:
            self.h1_text.append(data)


def is_chapter_template_unit(division: dict) -> bool:
    return bool(re.match(r"^(?:Chapter|Adhyāya|Adhyaya)\b", str(division.get("label", ""))))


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
    if len(works) != 107 or len({work.get("id") for work in works}) != len(works):
        fail(f"Expected 107 unique library works; found {len(works)}.")

    errors: list[str] = []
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
        missing_options = sorted(expected_options - set(work_page.links))
        if missing_options:
            errors.append(f"{work_id}: work page missing edition links {missing_options}")

        for edition_id, kind, expected_fields in [
            ("english-translation", "english", {"translation"}),
            ("sanskrit-text", "sanskrit", {"sanskrit-deva", "sanskrit-iast"}),
        ]:
            route = base + edition_id + "/"
            page_file = route_file(route)
            if not page_file.is_file():
                errors.append(f"{work_id}: missing {kind} template")
                continue
            page = Page(page_file.read_text(encoding="utf-8"))
            outline = (work.get("editionOutlines") or {}).get(edition_id) or work.get("outline") or {}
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
                errors.append(f"{work_id}/{kind}: expected {expected_units * len(expected_fields)} empty text slots, found {len(page.slots)}")
            if kind == "sanskrit" and not {"sa-Deva", "sa-Latn"}.issubset(page.languages):
                errors.append(f"{work_id}: Sanskrit route is missing Devanāgarī or IAST language markers")
            expected_title = work["title"] + (" — English translation" if kind == "english" else " — Sanskrit text")
            if "".join(page.h1_text).strip() != expected_title:
                errors.append(f"{work_id}/{kind}: expected one clean h1 {expected_title!r}, found {''.join(page.h1_text).strip()!r}")
            unit_count += expected_units
            edition_count += 1

        for commentary in work.get("commentaries", []):
            edition_id = f"with-{commentary['id']}-bhashya"
            page_file = route_file(base + edition_id + "/")
            if not page_file.is_file():
                errors.append(f"{work_id}: missing {commentary['author']} commentary template")
                continue
            page = Page(page_file.read_text(encoding="utf-8"))
            outline = (work.get("editionOutlines") or {}).get(edition_id) or work.get("outline") or {}
            expected_units = outline_unit_count(outline)
            if len(page.templates) != expected_units:
                errors.append(f"{work_id}/{edition_id}: expected {expected_units} unit templates, found {len(page.templates)}")
            if any("hp-panel" in classes for classes in page.template_classes):
                errors.append(f"{work_id}/{edition_id}: template panels inherit shared visible-panel styling")
            if len(page.unit_links) != expected_units:
                errors.append(f"{work_id}/{edition_id}: expected {expected_units} blue unit links, found {len(page.unit_links)}")
            linked_targets = {href[1:] for href in page.unit_links if href.startswith("#")}
            if linked_targets != set(page.templates):
                errors.append(f"{work_id}/{edition_id}: unit links do not exactly match template targets")
            if set(page.slots) != {
                "sanskrit-deva", "sanskrit-iast", "translation", "bhashya-deva", "bhashya-iast", "bhashya-translation"
            }:
                errors.append(f"{work_id}/{edition_id}: incomplete commentary language slots")
            if len(page.slots) != expected_units * 6:
                errors.append(f"{work_id}/{edition_id}: expected {expected_units * 6} empty text slots, found {len(page.slots)}")
            if not {"sa-Deva", "sa-Latn"}.issubset(page.languages):
                errors.append(f"{work_id}/{edition_id}: commentary Sanskrit language markers missing")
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
