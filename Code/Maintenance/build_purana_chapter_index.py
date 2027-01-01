"""Build the source-backed chapter index for every Purāṇa.

The index flattens each work's canonical division order into reading chapters
while preserving the source page, division, native chapter label, and any
explicitly documented source gap.  It does not alter or reconstruct source
text.
"""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
from library_work_templates import _wikisource_manifest  # noqa: E402

CATALOG = ROOT / "Scriptures/Data/library-work-template-catalog.json"
OUTPUT = ROOT / "Scriptures/Data/purana-chapter-index.json"
DEVA_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def deva_number(number: int) -> str:
    return str(number).translate(str.maketrans("0123456789", "०१२३४५६७८९"))


def ascii_number(value: str) -> str:
    return str(value).translate(DEVA_DIGITS)


def integers(value: str) -> list[int]:
    return [int(part) for part in re.findall(r"\d+", ascii_number(str(value)))]


def source_record(record: dict, *, section_key: str = "", **extra) -> dict:
    return {
        "status": "available",
        "source_key": extra.pop("source_key", ""),
        "source_file": str(record.get("file", "")),
        "source_title": str(record.get("title", "")),
        "source_url": str(record.get("revisionUrl") or record.get("url") or ""),
        "source_revision_id": record.get("revisionId"),
        "source_sha256": str(record.get("sha256", "")),
        "section_key": str(section_key or ""),
        **extra,
    }


def gap_record(*, source_key: str = "", label: str = "", reason: str = "", **extra) -> dict:
    reason = reason.replace("Wikisource", "source site").replace("Wikitext", "source markup")
    return {
        "status": "source-gap",
        "source_key": source_key,
        "source_file": "",
        "source_title": extra.pop("source_title", ""),
        "source_url": extra.pop("source_url", ""),
        "source_revision_id": None,
        "source_sha256": "",
        "section_key": "",
        "label": label,
        "gap_reason": reason,
        **extra,
    }


def division_label_from_title(title: str, fallback: str) -> str:
    parts = str(title).split("/")
    if len(parts) >= 3:
        label = parts[1].strip()
        if label:
            return label
    return fallback


def build_work(work: dict, route: dict) -> dict:
    work_id = work["id"]
    pages = route.get("pages") or {}
    route_contents = route.get("contents") or []
    gaps = route.get("sourceGaps") or []
    source_gaps = route.get("sourceLinkPages") or {}
    divisions: list[dict] = []
    chapters: list[dict] = []

    def append_entry(division: dict, entry: dict) -> None:
        number = len(chapters) + 1
        entry["chapter"] = number
        entry["route"] = f"chapter-{number}"
        entry["division_id"] = division["id"]
        entry["division_label"] = division["label"]
        chapters.append(entry)

    if route_contents:
        ordered_contents = list(route_contents)
        if work_id == "brahmavaivarta-purana":
            def khanda_order(division: dict) -> int:
                match = re.search(r"खण्डः\s*([०-९]+)", str(division.get("label", "")))
                return int(ascii_number(match.group(1))) if match else 999
            ordered_contents.sort(key=khanda_order)
        for division_index, content_division in enumerate(ordered_contents, 1):
            division = {
                "id": str(content_division.get("id") or f"division-{division_index}"),
                "label": str(content_division.get("label") or f"Division {division_index}"),
            }
            divisions.append(division)
            for unit in content_division.get("units", []):
                page_key = str(unit.get("page", ""))
                record = pages.get(page_key)
                label = str(unit.get("label") or "").strip()
                source_title = str(unit.get("sourceTitle") or (record or {}).get("title") or "")
                if record:
                    # Skanda Purāṇa's Ambikā-khaṇḍa groups ten chapters per
                    # Wikisource page.  Expose every chapter separately and
                    # remember the source range so the reader extracts the
                    # matching chapter from the pinned file.
                    range_match = re.fullmatch(
                        r"अध्यायाः\s*([०-९0-9]+)\s*[-–]\s*([०-९0-9]+)",
                        label,
                    )
                    if work_id == "skanda-purana" and range_match:
                        start = int(ascii_number(range_match.group(1)))
                        end = int(ascii_number(range_match.group(2)))
                        effective_end = end
                        if page_key == "ambika-range-19":
                            # The pinned range page actually ends in chapter
                            # 183 verse 70; chapter 184 is mentioned only in
                            # the page's range title and is absent locally.
                            effective_end = 183
                        for native in range(start, effective_end + 1):
                            append_entry(division, source_record(
                                record,
                                source_key=page_key,
                                native_number=str(native),
                                label=f"अध्यायः {deva_number(native)}",
                                split_mode="colophon-range",
                                range_start=start,
                                range_end=effective_end,
                            ))
                        for native in range(effective_end + 1, end + 1):
                            append_entry(division, gap_record(
                                source_key=page_key,
                                label=f"अध्यायः {deva_number(native)}",
                                reason=(
                                    "The Ambikā-khaṇḍa range title lists "
                                    "chapters 181–184, but the pinned source file ends "
                                    "at 183.70; no chapter 184 text is present."
                                ),
                                source_title=record.get("title", ""),
                                source_url=str(record.get("revisionUrl") or record.get("url") or ""),
                            ))
                        continue
                    append_entry(division, source_record(
                        record,
                        source_key=page_key,
                        native_number=str(unit.get("id", "")),
                        label=label or f"अध्यायः {len(chapters) + 1}",
                    ))
                else:
                    gap = next(
                        (
                            item for item in gaps
                            if str(item.get("sourceTitle", "")) == source_title
                            or str(item.get("chapterLabel", "")) == label
                        ),
                        {},
                    )
                    reason = str(
                        gap.get("reason")
                        or gap.get("finding")
                        or "The pinned source index has no substantive text record for this chapter."
                    )
                    append_entry(division, gap_record(
                        source_key=page_key,
                        label=label or f"अध्यायः {len(chapters) + 1}",
                        reason=reason,
                        source_title=source_title,
                        source_url=str((gap.get("sourcePage") or {}).get("revisionUrl", "")),
                    ))
    elif work_id == "markandeya-purana":
        division = {"id": "chapters", "label": "अध्यायाः"}
        divisions.append(division)
        for native in range(1, 138):
            record = pages.get(str(native))
            if record:
                title = str(record.get("title", ""))
                # The Wikisource witness has both complete grouped pages and a
                # few standalone chapters.  Grouped titles carry a chapter
                # range and need extraction by the native chapter number.
                grouped = bool(re.search(r"[०-९0-9]\s*[-–]\s*[०-९0-9]", title.rsplit("/", 1)[-1]))
                append_entry(division, source_record(
                    record,
                    source_key=str(native),
                    native_number=str(native),
                    label=f"अध्यायः {deva_number(native)}",
                    section_key=str(native) if grouped else "",
                ))
            else:
                link = source_gaps.get(str(native)) or {}
                append_entry(division, gap_record(
                    source_key=str(native),
                    label=f"अध्यायः {deva_number(native)}",
                    reason=(
                        "No verified Sanskrit chapter source is pinned; "
                        "a printed scan is recorded as a source lead only."
                    ),
                    source_title=str(link.get("sourceTitle", "")),
                    source_url=str(link.get("url", "")),
                ))
    elif route.get("keyDepth") == 2 or any("." in str(key) for key in pages):
        grouped: OrderedDict[int, list[tuple[int, str, dict]]] = OrderedDict()
        for page_key, record in pages.items():
            match = re.fullmatch(r"(\d+)\.(\d+)", str(page_key))
            if not match:
                continue
            division_number, chapter_number = (int(part) for part in match.groups())
            grouped.setdefault(division_number, []).append((chapter_number, str(page_key), record))
        division_labels = route.get("divisionLabels") or {}
        chapter_labels = route.get("chapterLabels") or {}
        for division_number in sorted(grouped):
            sample_title = str(grouped[division_number][0][2].get("title", ""))
            division_label = str(
                division_labels.get(str(division_number))
                or division_label_from_title(sample_title, f"विभागः {deva_number(division_number)}")
            )
            division = {"id": f"division-{division_number}", "label": division_label}
            divisions.append(division)
            for chapter_number, page_key, record in sorted(grouped[division_number]):
                append_entry(division, source_record(
                    record,
                    source_key=page_key,
                    native_number=str(chapter_number),
                    label=str(chapter_labels.get(page_key) or f"अध्यायः {deva_number(chapter_number)}"),
                ))
    else:
        numeric_keys = sorted(
            (int(ascii_number(str(key))), str(key), record)
            for key, record in pages.items()
            if re.fullmatch(r"[0-9०-९]+", str(key))
        )
        division = {"id": "chapters", "label": "अध्यायाः"}
        divisions.append(division)
        if work_id == "agni-purana":
            first, last = 1, 383
        elif work_id == "brahma-purana":
            first, last = 1, 246
        elif work_id == "varaha-purana":
            first, last = 1, 218
        elif work_id == "matsya-purana":
            first, last = 1, 291
        else:
            first, last = (numeric_keys[0][0], numeric_keys[-1][0]) if numeric_keys else (1, 0)
        by_number = {number: (key, record) for number, key, record in numeric_keys}
        gaps_by_chapter = {
            int(item.get("chapter")): item
            for item in gaps
            if str(item.get("chapter", "")).isdigit()
        }
        for native in range(first, last + 1):
            pair = by_number.get(native)
            if pair:
                page_key, record = pair
                append_entry(division, source_record(
                    record,
                    source_key=page_key,
                    native_number=str(native),
                    label=f"अध्यायः {deva_number(native)}",
                ))
            else:
                gap = gaps_by_chapter.get(native, {})
                append_entry(division, gap_record(
                    source_key=str(native),
                    label=f"अध्यायः {deva_number(native)}",
                    reason=str(gap.get("reason") or "No independent source chapter was found."),
                    source_title=str(gap.get("sourceTitle", "")),
                    source_url=str(gap.get("revisionUrl", "")),
                ))

    # Guard against source-index records that resolve to empty Wikisource
    # pages (for example Matsya 277, whose page contains only an empty poem
    # and a category link).  Mark those visibly as source gaps.
    for chapter in chapters:
        if chapter["status"] != "available":
            continue
        source_file = chapter.get("source_file", "")
        if not source_file or chapter.get("split_mode") == "colophon-range":
            continue
        path = ROOT / "Scriptures/Data" / source_file
        if not path.is_file() or path.stat().st_size > 1500:
            continue
        raw = path.read_text(encoding="utf-8", errors="ignore")
        body = re.sub(r"\{\{[^{}]*\}\}", "", raw)
        body = re.sub(r"\[\[[^\]]*\]\]", "", body)
        body = re.sub(r"<[^>]*>", "", body)
        body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
        if not re.search(r"[\u0900-\u097f]", body):
            chapter["status"] = "source-gap"
            chapter["gap_reason"] = (
                "The pinned source page contains only an empty template/poem "
                "and a category link; no chapter text is present."
            )

    available = sum(1 for chapter in chapters if chapter["status"] == "available")
    gap_count = len(chapters) - available
    return {
        "id": work_id,
        "title": work.get("title", ""),
        "sanskritTitleDeva": work.get("sanskritTitleDeva", ""),
        "sanskritTitleIast": work.get("sanskritTitleIast", ""),
        "source": str(route.get("source", "")),
        "license": str(route.get("license", "")),
        "licenseUrl": str(route.get("licenseUrl", "")),
        "sourceUrl": str(route.get("sourceUrl") or route.get("source", "")),
        "chapter_count": len(chapters),
        "available_chapter_count": available,
        "gap_count": gap_count,
        "divisions": divisions,
        "chapters": chapters,
        "source_gaps": gaps,
    }


def main() -> None:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    manifest = _wikisource_manifest()
    works = {}
    for work in catalog.get("works", []):
        if "purana" not in work.get("id", ""):
            continue
        route = (manifest.get("routes") or {}).get(work["id"] + "/sanskrit-text")
        if not route:
            raise RuntimeError(f"Missing Sanskrit root route for {work['id']}")
        entry = build_work(work, route)
        works[work["id"]] = entry
        print(
            f"{work['id']}: {entry['available_chapter_count']}/{entry['chapter_count']} "
            f"chapters, {entry['gap_count']} gaps, {len(entry['divisions'])} divisions"
        )
    OUTPUT.write_text(
        json.dumps({"schemaVersion": 1, "works": works}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
