#!/usr/bin/env python3
"""Install curated English chapter titles into catalog outline entries."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data/purana-english-chapter-titles.json"
CATALOG = ROOT / "Scriptures/Data/library-work-template-catalog.json"


def main() -> int:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    works = {work["id"]: work for work in catalog["works"]}
    for work_id, work_data in (data.get("works") or {}).items():
        work = works.get(work_id)
        if work is None:
            raise SystemExit(f"Title data references an unknown catalog work: {work_id}")
        divisions = []
        for division in work_data.get("divisions") or []:
            first = int(division.get("firstChapter", 1))
            units = []
            for offset, title in enumerate(division.get("chapters") or []):
                number = first + offset
                units.append({
                    "id": f"chapter-{number}",
                    "label": f"Chapter {number} - {str(title).strip()}",
                })
            divisions.append({
                "id": division["id"],
                "label": division["label"],
                "unitLabel": "Chapter",
                "units": units,
            })
        work["outline"] = {
            "status": work_data["status"],
            "divisions": divisions,
            "sources": work_data.get("sources", []),
        }
    CATALOG.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Updated {len(data.get('works') or {})} Purāṇa outlines from {DATA.relative_to(ROOT)}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
