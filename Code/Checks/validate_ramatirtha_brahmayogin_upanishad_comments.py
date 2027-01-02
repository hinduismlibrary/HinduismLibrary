#!/usr/bin/env python3
"""Validate imported Wikisource and OCR Upaniṣad commentary routes."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
SITE = ROOT / "site"
MANIFESTS = {
    "rangaramanuja-wikisource": DATA / "rangaramanuja-upanishad-source-additions.json",
    "ramatirtha": DATA / "ramatirtha-maitrayaniya-source-additions.json",
    "brahmayogin-kausitaki": DATA / "brahmayogin-kausitaki-source-additions.json",
    "brahmayogin-principal": DATA / "brahmayogin-principal-upanishads-source-additions.json",
    "brahmayogin-svetasvatara": DATA / "brahmayogin-svetasvatara-source-additions.json",
    "anandashram62": DATA / "anandashram62-upanishad-commentaries-source-additions.json",
    "rangaramanuja-chandogya": DATA / "rangaramanuja-chandogya-ocr-source-additions.json",
    "rangaramanuja-brhadaranyaka": DATA / "rangaramanuja-brhadaranyaka-ocr-source-additions.json",
    "gopalananda": DATA / "gopalananda-upanishads-source-additions.json",
}
KATHA = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3"]
MUNDAKA = ["1.1", "1.2", "2.1", "2.2", "3.1", "3.2"]
ISA = [str(n) for n in range(1, 19)]
MANDUKYA = [str(n) for n in range(1, 13)]
EXPECTED_KEYS = {
    "kena-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4"],
    "katha-upanisad/sanskrit-with-rangaramanuja-bhashya": KATHA,
    "prasna-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4", "5", "6"],
    "svetasvatara-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4", "5", "6"],
    "kausitaki-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4"],
    "maitrayaniya-upanisad/sanskrit-with-ramatirtha-bhashya": ["1", "2", "3", "4", "5", "6", "7"],
    "kausitaki-upanisad/sanskrit-with-brahmayogin-bhashya": ["1", "2", "3", "4"],
    # Upanishad Brahmayogin: Ratna 2003, part 1
    "isa-upanisad/sanskrit-with-brahmayogin-bhashya": ISA,
    "kena-upanisad/sanskrit-with-brahmayogin-bhashya": ["1", "2", "3", "4"],
    "katha-upanisad/sanskrit-with-brahmayogin-bhashya": KATHA,
    "prasna-upanisad/sanskrit-with-brahmayogin-bhashya": ["1", "2", "3", "4", "5", "6"],
    "mundaka-upanisad/sanskrit-with-brahmayogin-bhashya": MUNDAKA,
    "mandukya-upanisad/sanskrit-with-brahmayogin-bhashya": MANDUKYA,
    "taittiriya-upanisad/sanskrit-with-brahmayogin-bhashya": ["1", "2", "3"],
    "aitareya-upanisad/sanskrit-with-brahmayogin-bhashya": ["1", "2", "3"],
    "chandogya-upanisad/sanskrit-with-brahmayogin-bhashya": [str(n) for n in range(1, 9)],
    "brhadaranyaka-upanisad/sanskrit-with-brahmayogin-bhashya": [str(n) for n in range(1, 7)],
    # Upanishad Brahmayogin: Adyar 1925
    "svetasvatara-upanisad/sanskrit-with-brahmayogin-bhashya": ["1", "2", "3", "4", "5", "6"],
    # Anandashram 62: Kuranarayana + Rangaramanuja Mundaka
    "isa-upanisad/sanskrit-with-kuranarayana-bhashya": ISA,
    "mandukya-upanisad/sanskrit-with-kuranarayana-bhashya": MANDUKYA,
    "mundaka-upanisad/sanskrit-with-rangaramanuja-bhashya": MUNDAKA,
    # Rangaramanuja Chandogya and Brhadaranyaka
    "chandogya-upanisad/sanskrit-with-rangaramanuja-bhashya": [str(n) for n in range(1, 9)],
    "brhadaranyaka-upanisad/sanskrit-with-rangaramanuja-bhashya": [str(n) for n in range(1, 7)],
    # Gopalananda Svamin: nine complete commentaries
    "isa-upanisad/sanskrit-with-gopalananda-bhashya": ISA,
    "kena-upanisad/sanskrit-with-gopalananda-bhashya": ["1", "2", "3", "4"],
    "katha-upanisad/sanskrit-with-gopalananda-bhashya": KATHA,
    "prasna-upanisad/sanskrit-with-gopalananda-bhashya": ["1", "2", "3", "4", "5", "6"],
    "mundaka-upanisad/sanskrit-with-gopalananda-bhashya": MUNDAKA,
    "mandukya-upanisad/sanskrit-with-gopalananda-bhashya": MANDUKYA,
    "taittiriya-upanisad/sanskrit-with-gopalananda-bhashya": ["1", "2", "3"],
    "aitareya-upanisad/sanskrit-with-gopalananda-bhashya": ["1", "2", "3"],
    "chandogya-upanisad/sanskrit-with-gopalananda-bhashya": [str(n) for n in range(1, 9)],
}
THREE_GROUPS = ["Advaita", "Viśiṣṭādvaita", "Dvaita"]
EXPECTED_GROUPS = {
    "isa-upanisad": THREE_GROUPS,
    "kena-upanisad": THREE_GROUPS,
    "katha-upanisad": THREE_GROUPS,
    "prasna-upanisad": THREE_GROUPS,
    "mundaka-upanisad": THREE_GROUPS,
    "mandukya-upanisad": THREE_GROUPS,
    "taittiriya-upanisad": THREE_GROUPS,
    "aitareya-upanisad": THREE_GROUPS,
    "chandogya-upanisad": THREE_GROUPS,
    "brhadaranyaka-upanisad": THREE_GROUPS,
    "svetasvatara-upanisad": ["Advaita", "Viśiṣṭādvaita"],
    "kausitaki-upanisad": ["Advaita", "Viśiṣṭādvaita"],
    "maitrayaniya-upanisad": ["Advaita"],
}
FORBIDDEN_VISIBLE = (
    "library-source-provenance",
    "library-source-quality-note",
    "स्रोतः तथा गुणवत्ता",
    "Unproofread Devanagari OCR",
    "sourceQualityNote",
)


def main() -> None:
    errors: list[str] = []
    seen_routes: set[str] = set()
    page_count = 0
    new_ocr_manifests = {
        "brahmayogin-principal", "brahmayogin-svetasvatara", "anandashram62",
        "rangaramanuja-chandogya", "rangaramanuja-brhadaranyaka", "gopalananda",
    }
    for label, path in MANIFESTS.items():
        payload = json.loads(path.read_text(encoding="utf-8"))
        if label in new_ocr_manifests and (not payload.get("license") or not payload.get("sourceUrl")):
            errors.append(f"{label}: missing manifest license/sourceUrl")
        for route_id, route in payload.get("routes", {}).items():
            seen_routes.add(route_id)
            expected = EXPECTED_KEYS.get(route_id)
            if expected is None:
                errors.append(f"{label}: unexpected route {route_id}")
                continue
            pages = route.get("pages") or {}
            actual_keys = sorted(
                pages, key=lambda key: [int(part) for part in re.findall(r"\d+", key)]
            )
            if actual_keys != expected:
                errors.append(f"{route_id}: chapter keys {actual_keys} do not match {expected}")
            for field in ("license", "sourceQualityNote", "routeStatus", "attribution"):
                if not route.get(field):
                    errors.append(f"{route_id}: missing route {field}")
            if route.get("routeStatus") != "source-not-proofread":
                errors.append(f"{route_id}: unexpected routeStatus {route.get('routeStatus')!r}")
            work_id, _, edition_id = route_id.partition("/")
            expected_section_map = route.get("sourcePageByOutlineId") or {}
            for key, record in pages.items():
                page_count += 1
                relative = str(record.get("file", ""))
                source_file = DATA / relative
                if not source_file.is_file():
                    errors.append(f"{route_id}/{key}: missing source file {relative}")
                    continue
                digest = hashlib.sha256(source_file.read_bytes()).hexdigest()
                if digest != str(record.get("sha256")):
                    errors.append(f"{route_id}/{key}: split file SHA-256 mismatch")
                text = source_file.read_text(encoding="utf-8")
                if not re.search(r"[\u0900-\u097f]", text):
                    errors.append(f"{route_id}/{key}: split file has no Devanāgarī")
                if "{{" in text or "}}" in text or "<noinclude" in text:
                    errors.append(f"{route_id}/{key}: raw wiki markup leaked into split file")
                if not record.get("coverage"):
                    errors.append(f"{route_id}/{key}: missing coverage record")
                if label in new_ocr_manifests and (not record.get("url") or not record.get("sourceSha256")):
                    errors.append(f"{route_id}/{key}: missing source provenance")
                readers_dir = SITE / "pages/library-work" / work_id / edition_id / "chapters"
                reader_files = sorted(readers_dir.glob("chapter-*/index.html"))
                matched = False
                for reader in reader_files:
                    reader_text = reader.read_text(encoding="utf-8")
                    if f'data-source-file="{relative}"' in reader_text:
                        matched = True
                        if any(marker in reader_text for marker in FORBIDDEN_VISIBLE):
                            errors.append(f"{route_id}/{key}: reader {reader} exposes a quality note")
                if not matched:
                    errors.append(f"{route_id}/{key}: no generated reader routes to {relative}")
            if expected_section_map:
                for outline_id, source_key in expected_section_map.items():
                    if str(source_key) not in pages:
                        errors.append(f"{route_id}: outline map {outline_id} points to missing page {source_key}")
            contents = SITE / "pages/library-work" / work_id / edition_id / "index.html"
            if not contents.is_file():
                errors.append(f"{route_id}: missing generated contents page")
                continue
            contents_text = contents.read_text(encoding="utf-8")
            if any(marker in contents_text for marker in FORBIDDEN_VISIBLE):
                errors.append(f"{route_id}: contents page exposes a source-quality/provenance note")
    missing_routes = sorted(set(EXPECTED_KEYS) - seen_routes)
    if missing_routes:
        errors.append(f"Missing expected routes: {missing_routes}")

    # Specific source-scope guards for the OCR imports.
    brah_ait = json.loads(
        (DATA / "brahmayogin-principal-upanishads-source-additions.json").read_text(encoding="utf-8")
    )["routes"]["aitareya-upanisad/sanskrit-with-brahmayogin-bhashya"]
    if "adhyāyas 4–6" not in brah_ait["sourceQualityNote"]:
        errors.append("Brahmayogin Aitareya route no longer documents its adhyāya 4–6 scope")
    rr_brh = json.loads(
        (DATA / "rangaramanuja-brhadaranyaka-ocr-source-additions.json").read_text(encoding="utf-8")
    )["routes"]["brhadaranyaka-upanisad/sanskrit-with-rangaramanuja-bhashya"]
    if "6.1.1–6.1.2" not in rr_brh["sourceQualityNote"]:
        errors.append("Rangaramanuja Brhadaranyaka route no longer documents its 6.1.1–6.1.2 source gap")
    if "6.1.1–6.1.2" not in rr_brh["pages"]["6"]["coverage"]:
        errors.append("Rangaramanuja Brhadaranyaka page 6 no longer documents its OCR gap")
    if "Maitrāyaṇīya" not in (DATA / "brahmayogin-kausitaki-source-additions.json").read_text(encoding="utf-8"):
        errors.append("Brahmayogin Kausitaki manifest should continue to exclude partial Maitrāyaṇīya")
    if any(
        "maitrayaniya-upanisad" in route_id and "brahmayogin" in route_id
        for route_id in seen_routes
    ):
        errors.append("Incomplete Brahmayogin Maitrayaniya commentary must not be published")

    for work_id, expected_groups in EXPECTED_GROUPS.items():
        page = SITE / "pages/library-work" / work_id / "index.html"
        if not page.is_file():
            errors.append(f"{work_id}: missing work page")
            continue
        text = page.read_text(encoding="utf-8")
        if any(marker in text for marker in FORBIDDEN_VISIBLE):
            errors.append(f"{work_id}: work page exposes a source-quality/provenance note")
        groups = re.findall(r'<h3 class="hp-subsection-title">(.*?)</h3>', text)
        if groups != expected_groups:
            errors.append(f"{work_id}: school groups {groups} do not match {expected_groups}")

    # Guard against cross-work chapter contamination in combined OCR volumes.
    svetasvatara = (DATA / "WikisourceSanskrit/rangaramanuja-svetasvatara-adhyaya-6.txt").read_text(encoding="utf-8")
    if "कौषीतकि" in svetasvatara:
        errors.append("Svetasvatara chapter 6 contains Kausitaki text")
    # Catalog Madhva indexing must cover all ten principal Upanishads without claims of local text.
    catalog = json.loads((DATA / "library-work-template-catalog.json").read_text(encoding="utf-8"))
    madhva_works = {
        work["id"]
        for work in catalog["works"]
        if work.get("group") == "upanishads"
        and any(commentary.get("id") == "madhva" for commentary in work.get("commentaries", []))
    }
    expected_madhva = {
        "isa-upanisad", "kena-upanisad", "katha-upanisad", "prasna-upanisad",
        "mundaka-upanisad", "mandukya-upanisad", "taittiriya-upanisad",
        "aitareya-upanisad", "chandogya-upanisad", "brhadaranyaka-upanisad",
    }
    if madhva_works != expected_madhva:
        errors.append(f"Madhva catalog index mismatch: {sorted(madhva_works)}")
    for route_id in seen_routes:
        if "madhva" in route_id:
            errors.append(f"Madhva commentary must not claim a local route: {route_id}")

    if errors:
        raise SystemExit("Upanishad commentary import validation failed:\n - " + "\n - ".join(errors))
    print(
        f"Validated {len(EXPECTED_KEYS)} Upaniṣad commentary routes, "
        f"{page_count} chapter files, and {len(EXPECTED_GROUPS)} work-page group sets."
    )


if __name__ == "__main__":
    main()
