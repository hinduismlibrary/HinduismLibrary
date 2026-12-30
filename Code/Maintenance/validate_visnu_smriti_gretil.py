"""Validate the pinned GRETIL Viṣṇusmṛti mūla import and route crosswalk."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
ADDITIONS = DATA / "visnu-smriti-gretil-source-additions.json"
SOURCE_SHA256 = "3358f65cc7421572dc8f16eb52aa3885121ddc14d6ff6f26a617885d2694fd28"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"


def fail(message: str) -> None:
    raise SystemExit(f"Viṣṇusmṛti GRETIL validation failed: {message}")


def main() -> None:
    additions = json.loads(ADDITIONS.read_text(encoding="utf-8"))
    if additions.get("sourceSnapshot", {}).get("sha256") != SOURCE_SHA256:
        fail("pinned TEI SHA-256 changed")
    if additions.get("licenseUrl") != LICENSE_URL or "CC BY-NC-SA 4.0" not in additions.get("license", ""):
        fail("source license/attribution metadata is missing")
    if "mūla text only" not in additions.get("source", "") or "no bhāṣya divisions" not in additions.get("commentaryStatus", ""):
        fail("source scope must state that this is mūla only and has no imported commentary")
    if "visnu/sanskrit-with-nandapandita" in additions.get("routes", {}):
        fail("a Nandapaṇḍita commentary route was generated although TEI has no commentary body")

    route = additions.get("routes", {}).get("visnu/sanskrit-text", {})
    if route.get("sourceDivisionByOutlineId") != {"adhyayas": "gretText"}:
        fail("the Adhyāya outline is not mapped to the GRETIL crosswalk")
    divisions = route.get("contents", [])
    if len(divisions) != 1 or divisions[0].get("id") != "gretText":
        fail("expected one GRETIL source division")
    units = divisions[0].get("units", [])
    pages = route.get("pages", {})
    expected_keys = {f"gretText.{number}" for number in range(1, 101)}
    if len(units) != 100 or set(pages) != expected_keys:
        fail(f"expected 100 chapter units/pages; found {len(units)} units and {len(pages)} pages")

    for number, unit in enumerate(units, 1):
        key = f"gretText.{number}"
        if unit.get("page") != key or unit.get("label") != f"अध्यायः {str(number).translate(str.maketrans('0123456789', '०१२३४५६७८९'))}":
            fail(f"chapter {number} has an incorrect contents label or page key")
        record = pages[key]
        if record.get("sourceSha256") != SOURCE_SHA256 or record.get("licenseUrl") != LICENSE_URL:
            fail(f"chapter {number} is missing the pinned source/license")
        if not str(record.get("file", "")).startswith("GRETILSanskrit/visnu-smriti-chapter-"):
            fail(f"chapter {number} does not use a unique visnu-smriti source file")
        path = DATA / record["file"]
        if not path.is_file():
            fail(f"chapter {number} source file is missing: {record['file']}")
        content = path.read_text(encoding="utf-8")
        if not content.strip() or re.search(r"[A-Za-z]", content):
            fail(f"chapter {number} is empty or contains Latin characters")
        if not re.search(r"[\u0900-\u097f]", content):
            fail(f"chapter {number} has no Devanāgarī content")
        if hashlib.sha256(path.read_bytes()).hexdigest() != record.get("sha256"):
            fail(f"chapter {number} file SHA-256 does not match the manifest")

    # Exercise the production resolver without changing shared generator or
    # checks: every English outline unit must select this exact GRETIL page.
    sys.path.insert(0, str(ROOT / "Code/Maintenance"))
    from library_work_templates import _cached_wikisource_records, _read_json

    catalog = _read_json(str(DATA / "library-work-template-catalog.json"))
    work = next((entry for entry in catalog["works"] if entry["id"] == "visnu"), None)
    if work is None:
        fail("Viṣṇu work entry is missing from the catalog")
    for number in range(1, 101):
        records = _cached_wikisource_records(
            "visnu",
            "sanskrit-text",
            f"Adhyāya {number}",
            f"visnu-adhyayas-adhy-ya-{number}",
        )
        expected = pages[f"gretText.{number}"]
        if len(records) != 1 or records[0].get("file") != expected["file"]:
            fail(f"production resolver does not map chapter {number} to its exact GRETIL file")

    print("PASS: 100 Viṣṇusmṛti chapters, source/license pins, Devanāgarī-only files, and exact production route mapping.")


if __name__ == "__main__":
    main()
