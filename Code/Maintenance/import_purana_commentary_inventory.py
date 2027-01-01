"""Build the Purāṇa commentary inventory from the Pramāṇa catalogue pages."""
from __future__ import annotations

import argparse
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "Scriptures/Data/purana-commentary-inventory.json"
WORK_BY_FILE = {
    "agni": "agni-purana",
    "bhagavata": "bhagavata-purana",
    "bhavisya": "bhavisya-purana",
    "brahma": "brahma-purana",
    "brahmanda": "brahmanda-purana",
    "brahmavaivarta": "brahmavaivarta-purana",
    "devibhagavata": "devibhagavata-purana",
    "garuda": "garuda-purana",
    "kurma": "kurma-purana",
    "linga": "linga-purana",
    "markandeya": "markandeya-purana",
    "matsya": "matsya-purana",
    "naradiya": "naradiya-purana",
    "padma": "padma-purana",
    "siva": "siva-purana",
    "skanda": "skanda-purana",
    "vamana": "vamana-purana",
    "varaha": "varaha-purana",
    "vayu": "vayu-purana",
    "visnu": "visnu-purana",
}


def parse_page(path: Path, work_id: str) -> list[dict]:
    text = path.read_text(encoding="utf-8")
    match = re.search(r"## Commentaries \((\d+)\)\n(.*?)(?=\n## |\Z)", text, re.S)
    if not match:
        return []
    entries = []
    for line in match.group(2).splitlines():
        if not line.startswith("- "):
            continue
        item = re.match(r"\[([^\]]+)\]\(([^)]+)\)(.*)", line[2:])
        if not item:
            continue
        name, url, rest = item.groups()
        rest = rest.strip(" —-")
        status = "digitized"
        lowered = rest.casefold()
        if "not yet digitised" in lowered or "not yet digitized" in lowered:
            status = "not-digitized"
        language = "Sanskrit"
        if "Marathi" in rest:
            language = "Marathi"
        elif "Hindi" in rest:
            language = "Hindi"
        elif "English" in rest:
            language = "English"
        entries.append({
            "name": name,
            "author": re.split(r",\s*(?:Sanskrit|Marathi|Hindi|English)", rest, maxsplit=1)[0].strip(" —-") or "",
            "language": language,
            "status": status,
            "source": url.split("/pramana/")[-1],
            "sourceUrl": url,
            "note": rest,
        })
    return entries


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pramana-dir", default="/tmp/opencode/pramana_purana")
    args = parser.parse_args()
    directory = Path(args.pramana_dir)
    works = {}
    for filename, work_id in sorted(WORK_BY_FILE.items(), key=lambda item: item[1]):
        path = directory / f"{filename}.md"
        if path.is_file():
            works[work_id] = parse_page(path, work_id)
        else:
            works[work_id] = []
    OUTPUT.write_text(
        json.dumps({"schemaVersion": 1, "source": "Pramāṇa commentary catalogue", "works": works}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for work_id, entries in works.items():
        digitized = sum(1 for entry in entries if entry["status"] == "digitized")
        print(f"{work_id}: {len(entries)} listed, {digitized} marked digitized")


if __name__ == "__main__":
    main()
