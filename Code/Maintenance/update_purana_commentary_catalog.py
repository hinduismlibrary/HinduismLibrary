"""Attach imported Purāṇa commentary witnesses to the library catalog."""
from __future__ import annotations

from pathlib import Path
import gzip
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
from library_work_templates import _devanagari_to_iast  # noqa: E402

CATALOG = ROOT / "Scriptures/Data/library-work-template-catalog.json"
COMMENTARIES = ROOT / "Scriptures/Data/PuranaCommentaries"
INVENTORY = ROOT / "Scriptures/Data/purana-commentary-inventory.json"

PRESERVE_FIELDS = {
    "author",
    "work",
    "source",
    "status",
    "sanskritTitleDeva",
}


def load_data(path: Path) -> dict:
    return json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8")).get("works", {})
    changed = 0
    for work in catalog.get("works", []):
        work_id = work.get("id", "")
        if work_id in inventory:
            work["commentaryInventory"] = inventory[work_id]
        directory = COMMENTARIES / work_id
        if not directory.is_dir():
            continue
        data_files = {path.name[:-8]: path for path in sorted(directory.glob("*.json.gz"))}
        existing = {entry.get("id"): entry for entry in work.get("commentaries", [])}
        entries = list(work.get("commentaries", []))
        for commentary_id, path in data_files.items():
            data = load_data(path)
            title_deva = str(data.get("sanskritTitleDeva") or data.get("title") or "")
            author_deva = str(data.get("author") or "")
            author_iast = _devanagari_to_iast(author_deva) if author_deva else ""
            work_iast = _devanagari_to_iast(str(data.get("title") or "")) if data.get("title") else title_deva
            if commentary_id in existing:
                entry = existing[commentary_id]
                # Preserve the existing bibliographic fields but record the
                # newly available local witness for transparency.
                entry.setdefault("sourceWitness", str(data.get("source", "")))
                entry.setdefault("coverageNote", str(data.get("coverageNote", "")))
                continue
            entry = {
                "id": commentary_id,
                "author": author_iast or author_deva,
                "work": work_iast or title_deva,
                "source": str(data.get("source", "")),
                "status": "local-sanskrit-witness",
                "sanskritTitleDeva": title_deva,
                "coverageNote": str(data.get("coverageNote", "")),
            }
            entries.append(entry)
            existing[commentary_id] = entry
            changed += 1
        if entries != work.get("commentaries", []):
            work["commentaries"] = entries
    CATALOG.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Added {changed} commentary entries to the catalog.")


if __name__ == "__main__":
    main()
