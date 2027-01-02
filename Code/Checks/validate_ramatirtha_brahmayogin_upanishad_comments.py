#!/usr/bin/env python3
"""Validate the Raṅgarāmānuja, Rāmatīrtha, and Brahmayogin Upaniṣad imports."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
SITE = ROOT / "site"
MANIFESTS = {
    "rangaramanuja": DATA / "rangaramanuja-upanishad-source-additions.json",
    "ramatirtha": DATA / "ramatirtha-maitrayaniya-source-additions.json",
    "brahmayogin": DATA / "brahmayogin-kausitaki-source-additions.json",
}
EXPECTED_KEYS = {
    "kena-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4"],
    "katha-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3"],
    "prasna-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4", "5", "6"],
    "svetasvatara-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4", "5", "6"],
    "kausitaki-upanisad/sanskrit-with-rangaramanuja-bhashya": ["1", "2", "3", "4"],
    "maitrayaniya-upanisad/sanskrit-with-ramatirtha-bhashya": ["1", "2", "3", "4", "5", "6", "7"],
    "kausitaki-upanisad/sanskrit-with-brahmayogin-bhashya": ["1", "2", "3", "4"],
}
EXPECTED_GROUPS = {
    "kena-upanisad": ["Advaita", "Viśiṣṭādvaita", "Dvaita"],
    "katha-upanisad": ["Advaita", "Viśiṣṭādvaita"],
    "prasna-upanisad": ["Advaita", "Viśiṣṭādvaita", "Dvaita"],
    "svetasvatara-upanisad": ["Viśiṣṭādvaita"],
    "kausitaki-upanisad": ["Advaita", "Viśiṣṭādvaita"],
    "maitrayaniya-upanisad": ["Advaita"],
}


def main() -> None:
    errors: list[str] = []
    for label, path in MANIFESTS.items():
        payload = json.loads(path.read_text(encoding="utf-8"))
        for route_id, route in payload.get("routes", {}).items():
            expected = EXPECTED_KEYS.get(route_id)
            if expected is None:
                errors.append(f"{label}: unexpected route {route_id}")
                continue
            pages = route.get("pages") or {}
            if sorted(pages, key=lambda key: [int(part) for part in re.findall(r"\d+", key)]) != expected:
                errors.append(f"{route_id}: chapter keys {sorted(pages)} do not match {expected}")
            if not route.get("sourceQualityNote"):
                errors.append(f"{route_id}: missing source quality note")
            if not route.get("license"):
                errors.append(f"{route_id}: missing license")
            for key, record in pages.items():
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
                work_id, _, edition_id = route_id.partition("/")
                readers_dir = SITE / "pages/library-work" / work_id / edition_id / "chapters"
                reader_files = sorted(readers_dir.glob("chapter-*/index.html"))
                if not any(
                    f'data-source-file="{relative}"' in reader.read_text(encoding="utf-8")
                    for reader in reader_files
                ):
                    errors.append(f"{route_id}/{key}: no generated reader routes to {relative}")
            contents = SITE / "pages/library-work" / work_id / edition_id / "index.html"
            if not contents.is_file():
                errors.append(f"{route_id}: missing generated contents page")
                continue
            contents_text = contents.read_text(encoding="utf-8")
            if any(marker in contents_text for marker in (
                "library-source-provenance",
                "library-source-quality-note",
                "स्रोतः तथा गुणवत्ता",
                "Unproofread Devanagari OCR",
            )):
                errors.append(f"{route_id}: contents page exposes a source-quality/provenance note")
    for work_id, expected_groups in EXPECTED_GROUPS.items():
        page = SITE / "pages/library-work" / work_id / "index.html"
        if not page.is_file():
            errors.append(f"{work_id}: missing work page")
            continue
        text = page.read_text(encoding="utf-8")
        groups = re.findall(r'<h3 class="hp-subsection-title">(.*?)</h3>', text)
        if groups != expected_groups:
            errors.append(f"{work_id}: school groups {groups} do not match {expected_groups}")
    # Guard against cross-work chapter contamination in the combined 1955 volume.
    svetasvatara = (DATA / "WikisourceSanskrit/rangaramanuja-svetasvatara-adhyaya-6.txt").read_text(encoding="utf-8")
    if "कौषीतकि" in svetasvatara:
        errors.append("Svetasvatara chapter 6 contains Kausitaki text")
    if errors:
        raise SystemExit("Upanishad commentary import validation failed:\n - " + "\n - ".join(errors))
    print(
        f"Validated {len(EXPECTED_KEYS)} Upaniṣad commentary routes, "
        f"{sum(len(keys) for keys in EXPECTED_KEYS.values())} chapter files, and "
        f"{len(EXPECTED_GROUPS)} work-page group sets."
    )


if __name__ == "__main__":
    main()
