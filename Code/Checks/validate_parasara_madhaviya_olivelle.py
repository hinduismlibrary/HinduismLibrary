"""Validate the pinned 12-chapter Parāśara-Mādhavīya reader source."""

from __future__ import annotations

import hashlib
import json
import re
import sys

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "Code/Maintenance"))
import import_parasara_madhaviya_olivelle as importer  # noqa: E402


def main() -> None:
    expected = importer.build()
    manifest = json.loads(importer.MANIFEST_PATH.read_text(encoding="utf-8"))
    if manifest != expected:
        raise AssertionError("The committed manifest differs from a fresh pinned-source import.")
    if manifest["sourceCommit"] != importer.COMMIT:
        raise AssertionError("Manifest does not pin the verified kalpAntaram commit.")
    if manifest["licenseUrl"] != "https://creativecommons.org/licenses/by-sa/4.0/":
        raise AssertionError("The stricter linked CC BY-SA license URL was not recorded.")
    if "stricter linked BY-SA" not in manifest["licenseNote"]:
        raise AssertionError("The upstream CC BY / linked BY-SA discrepancy is not documented.")

    route_id = "parasara/sanskrit-with-sayanamadhava-bhashya"
    route = manifest.get("routes", {}).get(route_id, {})
    pages = route.get("pages", {})
    ordered_chapters = [str(number) for number in range(1, 13)]
    if list(pages) != ordered_chapters:
        raise AssertionError(f"Expected all 12 ordered chapter routes for {route_id}.")
    if route.get("licenseUrl") != manifest["licenseUrl"] or not route.get("attribution"):
        raise AssertionError("Route-level attribution/license information is incomplete.")

    records = manifest["coverage"]["chapters"]
    if list(records) != ordered_chapters:
        raise AssertionError("Coverage does not list all 12 source chapters in order.")
    for chapter in range(1, 13):
        key = str(chapter)
        source_path = importer.SOURCE_DIR / f"chapter-{chapter:02d}.md"
        reader_path = importer.READER_DIR / f"chapter-{chapter:02d}.txt"
        source_bytes = source_path.read_bytes()
        reader_bytes = reader_path.read_bytes()
        source_hash = hashlib.sha256(source_bytes).hexdigest()
        reader_hash = hashlib.sha256(reader_bytes).hexdigest()
        record = records[key]
        route_page = pages[key]
        if source_hash != importer.SOURCE_SHA256[chapter] or source_hash != record["sourceSha256"]:
            raise AssertionError(f"Chapter {chapter}: pinned source hash mismatch.")
        if reader_hash != record["readerSha256"] or route_page["sha256"] != reader_hash:
            raise AssertionError(f"Chapter {chapter}: reader/route hash mismatch.")
        if route_page["file"] != reader_path.relative_to(ROOT / "Scriptures/Data").as_posix():
            raise AssertionError(f"Chapter {chapter}: route does not point to its local reader file.")
        if "टीका" not in route_page["title"]:
            raise AssertionError(f"Chapter {chapter}: source title does not identify a commentary edition.")

        source = source_bytes.decode("utf-8-sig")
        frontmatter = re.match(r"\A\+\+\+\s*\n.*?\n\+\+\+\s*\n", source, flags=re.DOTALL)
        title = re.search(r'^title\s*=\s*"([०-९0-9]+)"', frontmatter.group(0), re.MULTILINE) if frontmatter else None
        if not title or int(title.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789"))) != chapter:
            raise AssertionError(f"Chapter {chapter}: source frontmatter chapter number mismatch.")

        reader = reader_bytes.decode("utf-8")
        root_blocks = re.findall(r"\[\[ROOT\]\]([\s\S]*?)\[\[/ROOT\]\]", reader)
        root_labels = importer._root_verse_labels(reader)
        if not root_blocks or len(root_blocks) != record["mulaBlockCount"]:
            raise AssertionError(f"Chapter {chapter}: explicit root-block coverage changed.")
        if root_labels != record["mulaVerseLabels"]:
            raise AssertionError(f"Chapter {chapter}: source verse-label coverage changed.")
        if reader.count("[[ROOT]]") != reader.count("[[/ROOT]]"):
            raise AssertionError(f"Chapter {chapter}: root markers are unbalanced.")
        if any(not block.strip() for block in root_blocks):
            raise AssertionError(f"Chapter {chapter}: empty root block was generated.")
        # The source chapter boundary is kept: chapters 1–3 are Ācāra, 4–12
        # are Prāyaścitta. No chapter is copied into another route page.
        expected_division = "acara-kanda" if chapter <= 3 else "prayascitta-kanda"
        if record["editionDivision"] != expected_division:
            raise AssertionError(f"Chapter {chapter}: source kāṇḍa assignment mismatch.")

    print(
        "Parāśara–Mādhavīya validation passed: 12 source hashes, 12 chapter boundaries, "
        "12 reader routes, and explicit mūla markers/verse labels match the pinned source."
    )


if __name__ == "__main__":
    main()
