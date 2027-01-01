"""Import Sanskrit Purāṇa commentaries from the checked-out VishvAsa corpus.

The importer extracts only explicitly identified Sanskrit commentary blocks
from the source Markdown (Devanāgarī text), preserving the source labels and
recording chapter coverage.  It writes self-contained JSON under
``Scriptures/Data/PuranaCommentaries`` so site builds do not depend on an
external checkout.
"""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import argparse
import gzip
import json
import re

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "Scriptures/Data/PuranaCommentaries"
CHAPTER_INDEX = ROOT / "Scriptures/Data/purana-chapter-index.json"


BHAGAVATA_COMMENTARIES = [
    {
        "id": "sridhara", "title": "भावार्थदीपिका", "author": "श्रीधरस्वामी",
        "work": "भावार्थदीपिका", "labels": ["श्रीधर-स्वामी (भावार्थ-दीपिका)"],
    },
    {
        "id": "viraraghava", "title": "भागवतचन्द्रचन्द्रिका", "author": "वीरराघवाचार्य",
        "work": "भागवतचन्द्रचन्द्रिका",
        "labels": ["वीरराघवः", "वीरराघवः [यान्त्रिकम्]"],
    },
    {
        "id": "vijayadhvaja", "title": "पादरत्नावली", "author": "विजयध्वजतीर्थ",
        "work": "पादरत्नावली", "labels": ["विजयध्वजः (पद-रत्नावली)"],
    },
    {
        "id": "visvanatha-cakravartin", "title": "सारार्थदर्शिनी", "author": "विश्वनाथचक्रवर्ती",
        "work": "सारार्थदर्शिनी", "labels": ["विश्वनाथ-चक्रवर्ती (सारार्थ-दर्शिनी)"],
    },
    {
        "id": "madhva", "title": "भागवततात्पर्यनिर्णय", "author": "मध्वाचार्य",
        "work": "भागवततात्पर्यनिर्णय", "labels": ["मध्वाचार्यः (भागवत-तात्पर्यम्)"],
    },
    {
        "id": "vallabha", "title": "सुबोधिनी", "author": "वल्लभाचार्य",
        "work": "सुबोधिनी", "labels": ["वल्लभाचार्यः (सुबोधिनी)"],
    },
    {
        "id": "jiva-krama", "title": "क्रमसन्दर्भ", "author": "जीवगोस्वामी",
        "work": "क्रमसन्दर्भ",
        "labels": ["जीव-गोस्वामी (क्रम-सन्दर्भः)"],
    },
    {
        "id": "jiva-brhat-krama", "title": "बृहत्क्रमसन्दर्भ", "author": "जीवगोस्वामी",
        "work": "बृहत्क्रमसन्दर्भ", "labels": ["जीव-गोस्वामी (बृहत्-क्रम-सन्दर्भः)"],
    },
    {
        "id": "jiva-laghu-vaisnava-tosani", "title": "लघुवैष्णवतोषणी", "author": "जीवगोस्वामी",
        "work": "लघुवैष्णवतोषणी", "labels": ["जीव-गोस्वामी (लघु-वैष्णव-तोषणी)"],
    },
    {
        "id": "sanatana-brhad-vaisnava-tosani", "title": "बृहद्वैष्णवतोषणी",
        "author": "सनातनगोस्वामी", "work": "बृहद्वैष्णवतोषणी",
        "labels": ["सनातन-गोस्वामी (बृहद्-वैष्णव-तोषणी)"],
    },
    {
        "id": "ganga-sahaya", "title": "अन्वितार्थप्रकाशिका", "author": "गङ्गासहायशर्मा",
        "work": "अन्वितार्थप्रकाशिका", "labels": ["गङ्गासहायः (अन्वितार्थ-प्रकाशिका)"],
    },
    {
        "id": "satyadharma-tirtha", "title": "भागवतटिप्पनी", "author": "सत्यधर्मतीर्थ",
        "work": "भागवतटिप्पनी", "labels": ["सत्यधर्मतीर्थः (भागवत-टिप्पनी)"],
    },
    {
        "id": "vamsidhara", "title": "भावार्थदीपिकाप्रकाश", "author": "वंशीधर",
        "work": "भावार्थदीपिकाप्रकाश",
        "labels": ["वंशीधरः (भावार्थ-दीपिका-प्रकाशः)"],
    },
    {
        "id": "yadavarya", "title": "भागवतप्रकाशिका", "author": "यादवार्य",
        "work": "भागवतप्रकाशिका", "labels": ["यादवार्यः (भागवत-प्रकाशिका)"],
    },
    {
        "id": "sukadeva", "title": "सिद्धान्तप्रदीप", "author": "शुकदेव",
        "work": "सिद्धान्तप्रदीप", "labels": ["शुकदेवः (सिद्धान्त-प्रदीपः)"],
    },
    {
        "id": "giridhara", "title": "बालप्रबोधिनी", "author": "गिरिधरगोस्वामी",
        "work": "बालप्रबोधिनी", "labels": ["गिरिधरः (बाल-प्रबोधिनी)"],
    },
    {
        "id": "tamraparni-anandatirtha", "title": "प्रमेयचन्द्रिका",
        "author": "ताम्रपर्णी-आनन्दतीर्थाचार्य", "work": "प्रमेयचन्द्रिका",
        "labels": ["ताम्रपर्णी-आनन्दतीर्थाचार्यः (प्रमेय-चन्द्रिका)"],
    },
    {
        "id": "sumanoranjini", "title": "सुमनोरञ्जिनी", "author": "गूढकर्ता",
        "work": "सुमनोरञ्जिनी", "labels": ["सुमनोरञ्जिनी (गूढकर्तृका)"],
    },
    {
        "id": "vamsapalli-srinivasa", "title": "भागवतटिप्पनी",
        "author": "वंशपल्ली-श्रीनिवासतीर्थ", "work": "भागवतटिप्पनी",
        "labels": ["वंशपल्ली-श्रीनिवासतीर्थः (भागवत-टिप्पनी)"],
    },
    {
        "id": "baladeva-vidyabhusana", "title": "वैष्णवानन्दिनी",
        "author": "बलदेवविद्याभूषण", "work": "वैष्णवानन्दिनी",
        "labels": ["बलदेव-विद्याभूषणः (वैष्णवानन्दिनी)"],
    },
    {
        "id": "satyabhinava-tirtha", "title": "दुर्घटभावदीपिका",
        "author": "सत्याभिनवतीर्थ", "work": "दुर्घटभावदीपिका",
        "labels": ["सत्याभिनवतीर्थः (दुर्घट-भाव-दीपिका)"],
    },
    {
        "id": "chalari-sesa", "title": "भागवतटिप्पनी", "author": "छलारीशेषाचार्य",
        "work": "भागवतटिप्पनी", "labels": ["छलारी-शेषाचार्यः (भागवत-टिप्पनी)"],
    },
    {
        "id": "srinatha-cakravartin", "title": "चैतन्यमतमञ्जुषा",
        "author": "श्रीनाथचक्रवर्ती", "work": "चैतन्यमतमञ्जुषा",
        "labels": ["श्रीनाथ-चक्रवर्ती (चैतन्य-मत-मञ्जुषा)"],
    },
    {
        "id": "narayana-bhatta", "title": "श्रीरसिकाह्लादिनी", "author": "नारायणभट्ट",
        "work": "श्रीरसिकाह्लादिनी", "labels": ["नारायण-भट्टः (श्री-रसिकाह्लादिनी)"],
    },
    {
        "id": "lingeri-srinivasa", "title": "भागवतटिप्पनी",
        "author": "लिङ्गेरीश्रीनिवासाचार्य", "work": "भागवतटिप्पनी",
        "labels": ["लिङ्गेरी-श्रीनिवासाचार्यः (भागवत-टिप्पनी)"],
    },
    {
        "id": "sudarsana-suri", "title": "भागवतव्याख्या", "author": "श्रीसुदर्शनसूरि",
        "work": "भागवतव्याख्या",
        "labels": ["श्रीसुदर्शनसूरिः", "श्रीसुदर्शनसूरिः [यान्त्रिकम्]"],
    },
    {
        "id": "vyasatattvajna", "title": "मन्दनन्दिनी", "author": "व्यासतत्त्वज्ञ",
        "work": "मन्दनन्दिनी", "labels": ["व्यासतत्त्वज्ञः (मन्दनन्दिनी)"],
    },
    {
        "id": "chatti-vyakhya", "title": "चट्टीव्याख्या", "author": "चट्टीजनार्दन",
        "work": "चट्टीव्याख्या", "labels": ["चट्टी-व्याख्या (भागवत-टिप्पनी)"],
    },
    {
        "id": "hemadri", "title": "कैवल्यदीपिका", "author": "हेमाद्रि",
        "work": "कैवल्यदीपिका", "labels": ["हेमाद्रिः (कैवल्य-दीपिका)"],
    },
    {
        "id": "sanatana-digdarsini", "title": "दिग्दर्शिनी", "author": "सनातनगोस्वामी",
        "work": "दिग्दर्शिनी", "labels": ["सनातन-गोस्वामी (दिग्-दर्शिनी)"],
    },
    {
        "id": "nilakantha", "title": "नीलकण्ठी", "author": "नीलकण्ठ",
        "work": "नीलकण्ठी", "labels": ["नीलकण्ठी"],
    },
    {
        "id": "panghri-srinivasa", "title": "विरोधोद्धार",
        "author": "पाङ्घरीश्रीनिवासाचार्य", "work": "विरोधोद्धार",
        "labels": ["पाङ्घरी-श्रीनिवासाचार्यः (विरोधोद्धारः)"],
    },
    {
        "id": "prabodhananda-sarasvati", "title": "श्रुतिस्तुतिव्याख्या",
        "author": "प्रबोधानन्दसरस्वती", "work": "श्रुतिस्तुतिव्याख्या",
        "labels": ["प्रबोधानन्द-सरस्वती (श्रुति-स्तुति-व्याख्या)"],
    },
    {
        "id": "sridharanuyayini", "title": "श्रीधरानुयायिनी", "author": "श्रीधरानुयायी",
        "work": "श्रीधरानुयायिनी", "labels": ["श्रीधरानुयायिनी"],
    },
    {
        "id": "madhusudana-sarasvati", "title": "परमहंसप्रिया",
        "author": "मधुसूदनसरस्वती", "work": "परमहंसप्रिया",
        "labels": ["मधुसूदन-सरस्वती (परमहंस-प्रिया)"],
    },
    {
        "id": "srinivasa-catuhsloki", "title": "चतुःश्लोकीभाष्य",
        "author": "श्रीनिवासाचार्य", "work": "चतुःश्लोकीभाष्य",
        "labels": ["श्रीनिवासाचार्य-कृत-चतुः-श्लोकी-भाष्यम्"],
    },
]


def clean_commentary(text: str) -> str:
    text = str(text or "")
    text = text.replace("\r", "").replace("\u00a0", " ")
    text = re.sub(r"\[\^[^\]]+\]", "", text)
    text = re.sub(r"^\s*\[\^[^\]]+\]:.*$", "", text, flags=re.MULTILINE)
    text = re.sub(r"\+{3}\([^)]*\)\+{3}", "", text)
    text = re.sub(r"\+{3}.*?\+{3}", "", text)
    text = text.replace("**", "").replace("__", "")
    text = text.replace("*", "")
    lines = []
    for line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            if lines and lines[-1] != "":
                lines.append("")
            continue
        if not re.search(r"[\u0900-\u097f]", line):
            continue
        lines.append(line)
    cleaned = "\n".join(lines).strip()
    return re.sub(r"\n{3,}", "\n\n", cleaned)


def extract_label_blocks(path: Path, labels: set[str]) -> list[tuple[str, str]]:
    if not path.is_file():
        return []
    source = path.read_text(encoding="utf-8", errors="ignore")
    if "<details" not in source:
        return []
    soup = BeautifulSoup(source, "html.parser")
    blocks: list[tuple[str, str]] = []
    for details in soup.find_all("details"):
        if details.find("details"):
            continue
        summary = details.find("summary", recursive=False)
        if not summary:
            continue
        label = summary.get_text(" ", strip=True)
        if label not in labels:
            continue
        for nested_summary in details.find_all("summary"):
            nested_summary.decompose()
        text = clean_commentary(details.get_text("\n", strip=True))
        if text:
            blocks.append((label, text))
    return blocks


def bhagavata_chapter_key(path: Path, base: Path) -> str:
    relative = path.relative_to(base)
    folder = relative.parts[0]
    if folder == "0":
        return ""
    canto_match = re.match(r"^(\d+)", folder)
    if not canto_match:
        return ""
    canto = int(canto_match.group(1))
    chapter_match = re.match(r"^(\d+)", path.stem)
    if not chapter_match:
        return ""
    return f"{canto}.{int(chapter_match.group(1))}"


def import_bhagavata(vaishnava: Path) -> dict[str, dict]:
    base = vaishnava / "bhAgavatam/sarva-prastutiH"
    results = {}
    label_to_meta = {label: meta for meta in BHAGAVATA_COMMENTARIES for label in meta["labels"]}
    chapter_keys = {
        chapter["source_key"]
        for chapter in json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"]["bhagavata-purana"]["chapters"]
    }
    for meta in BHAGAVATA_COMMENTARIES:
        results[meta["id"]] = {
            "schemaVersion": 1,
            "work": "bhagavata-purana",
            "id": meta["id"],
            "title": meta["work"],
            "sanskritTitleDeva": meta["title"],
            "author": meta["author"],
            "source": "vishvAsa/purANam_vaiShNavam — brought to you by the Sri Vaishnava community",
            "sourcePath": "bhAgavatam/sarva-prastutiH",
            "sourceLabels": meta["labels"],
            "coverageNote": "Sanskrit commentary blocks present in the local VishvAsa Bhāgavata compilation; coverage varies by chapter.",
            "chapters": {},
        }
    for path in sorted(base.rglob("*.md")):
        if path.name == "_index.md":
            continue
        chapter_key = bhagavata_chapter_key(path, base)
        if not chapter_key or chapter_key not in chapter_keys:
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        if "<details" not in source:
            continue
        soup = BeautifulSoup(source, "html.parser")
        for details in soup.find_all("details"):
            if details.find("details"):
                continue
            summary = details.find("summary", recursive=False)
            if not summary:
                continue
            label = summary.get_text(" ", strip=True)
            if label not in label_to_meta:
                continue
            meta = label_to_meta[label]
            for nested_summary in details.find_all("summary"):
                nested_summary.decompose()
            text = clean_commentary(details.get_text("\n", strip=True))
            if not text:
                continue
            entry = results[meta["id"]]["chapters"].setdefault(chapter_key, {"text": "", "sourceLabels": []})
            if text in entry["text"]:
                continue
            entry["text"] = (entry["text"] + "\n\n" + text).strip() if entry["text"] else text
            if label not in entry["sourceLabels"]:
                entry["sourceLabels"].append(label)

    # Śrutikalpalatā is a focused commentary on Bhāgavata 10.87 that is
    # available as a separate VishvAsa file rather than inside the main
    # sarva-prastutiH chapter pages.
    vamana_files = [
        vaishnava / "bhAgavatam/TIkA/vamana-pandita/01.md",
        vaishnava / "bhAgavatam/TIkA/vamana-pandita/02.md",
    ]
    combined = []
    for path in vamana_files:
        if not path.is_file():
            continue
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
        for summary in soup.find_all("summary"):
            summary.decompose()
        text = clean_commentary(soup.get_text("\n", strip=True))
        if text:
            combined.append(text)
    if combined and "10.87" in chapter_keys:
        results["vamana-pandita"] = {
            "schemaVersion": 1,
            "work": "bhagavata-purana",
            "id": "vamana-pandita",
            "title": "श्रुतिकल्पलता",
            "sanskritTitleDeva": "श्रुतिकल्पलता",
            "author": "वामनपण्डित",
            "source": "vishvAsa/purANam_vaiShNavam — bhAgavatam/TIkA/vamana-pandita",
            "sourcePath": "bhAgavatam/TIkA/vamana-pandita",
            "sourceLabels": ["श्रुतिकल्पलता"],
            "coverageNote": "Commentary on Bhāgavata 10.87 (Śrutistuti); the available witness is chapter-specific.",
            "chapters": {"10.87": {"text": "\n\n".join(combined), "sourceLabels": ["श्रुतिकल्पलता"]}},
        }
    return results


def import_vishnu(vaishnava: Path) -> dict[str, dict]:
    base = vaishnava / "viShNu-purANam/sarva-prastutiH"
    definitions = [
        {
            "id": "sridhara", "title": "आत्मप्रकाश", "author": "श्रीधरस्वामी",
            "label": "श्रीधरः", "sourcePath": "viShNu-purANam/sarva-prastutiH",
        },
        {
            "id": "vishnucitta", "title": "विष्णुचित्तीयव्याख्या", "author": "विष्णुचित्त",
            "label": "विष्णुचित्तः", "sourcePath": "viShNu-purANam/sarva-prastutiH",
        },
    ]
    chapter_keys = {
        chapter["source_key"]
        for chapter in json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"]["visnu-purana"]["chapters"]
    }
    results = {}
    for item in definitions:
        results[item["id"]] = {
            "schemaVersion": 1,
            "work": "visnu-purana",
            "id": item["id"],
            "title": item["title"],
            "sanskritTitleDeva": item["title"],
            "author": item["author"],
            "source": "vishvAsa/purANam_vaiShNavam — brought to you by the Sri Vaishnava community",
            "sourcePath": item["sourcePath"],
            "sourceLabels": [item["label"]],
            "coverageNote": "Sanskrit commentary blocks present in the local VishvAsa Viṣṇu Purāṇa compilation.",
            "chapters": {},
        }
    for path in sorted(base.rglob("*.md")):
        if path.name == "_index.md":
            continue
        relative = path.relative_to(base)
        if not re.fullmatch(r"\d+", relative.parts[0]):
            continue
        match = re.match(r"^(\d+)", relative.parts[0])
        chapter_match = re.match(r"^(\d+)", path.stem)
        if not match or not chapter_match:
            continue
        chapter_key = f"{int(match.group(1))}.{int(chapter_match.group(1))}"
        if chapter_key not in chapter_keys:
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(source, "html.parser")
        for item in definitions:
            for details in soup.find_all("details"):
                if details.find("details"):
                    continue
                summary = details.find("summary", recursive=False)
                if not summary or summary.get_text(" ", strip=True) != item["label"]:
                    continue
                for nested_summary in details.find_all("summary"):
                    nested_summary.decompose()
                text = clean_commentary(details.get_text("\n", strip=True))
                if not text:
                    continue
                entry = results[item["id"]]["chapters"].setdefault(chapter_key, {"text": "", "sourceLabels": [item["label"]]})
                if text in entry["text"]:
                    continue
                entry["text"] = (entry["text"] + "\n\n" + text).strip() if entry["text"] else text
    return results


def import_ratnagarbha(vaishnava: Path) -> dict[str, dict]:
    """Import the Devanagari Ratnagarbha Vishnu Purana commentary witness.

    The VishvAsa source preserves the printed Devanagari text but its OCR
    colophons are irregular.  Chapters with a readable colophon are mapped;
    chunks without a readable colophon are assigned to the next sequential
    chapter in the same Aṃśa, and all remaining chapters are left as explicit
    coverage gaps by the reader.
    """
    base = vaishnava / "viShNu-purANam/TIkAH/ratnagarbha"
    result = {
        "schemaVersion": 1,
        "work": "visnu-purana",
        "id": "ratnagarbha",
        "title": "वैष्णवकूटचन्द्रिका",
        "sanskritTitleDeva": "वैष्णवकूटचन्द्रिका",
        "author": "रत्नगर्भभट्टाचार्य",
        "source": "vishvAsa/purANam_vaiShNavam — viShNu-purANam/TIkAH/ratnagarbha",
        "sourcePath": "viShNu-purANam/TIkAH/ratnagarbha",
        "sourceLabels": ["वैष्णवकूटचन्द्रिका विष्णुपुराणटीका"],
        "coverageNote": (
            "Partially digitised OCR witness of Ratnagarbha's Vaiṣṇavakūṭacandrikā; "
            "chapter attribution follows the printed colophons where legible and "
            "keeps unreadable attribution gaps visible."
        ),
        "chapters": {},
    }
    chapter_keys = {
        chapter["source_key"]
        for chapter in json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"]["visnu-purana"]["chapters"]
    }
    amsha_map = {"प्रथम": 1, "द्वितीय": 2, "तृतीय": 3, "चतुर्थ": 4, "पंचम": 5, "पञ्चम": 5, "षष्ठ": 6}
    amsha_re = re.compile(r"(प्रथम|द्वितीय|तृतीय|चतुर्थ|पंचम|पञ्चम|षष्ठ)[ेाऽ\s]*अ?ं?श")
    digit_re = re.compile(r"(?:अ)?ध्या\s*य?ः?\s*([०-९0-9]+)")
    chunks = []
    for path in sorted(base.glob("*.md")):
        if path.name == "_index.md":
            continue
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
        details = soup.find("details")
        if not details:
            continue
        for summary in details.find_all("summary"):
            summary.decompose()
        text = details.get_text("", strip=False)
        starts = [match.start() for match in re.finditer(r"इतिश्री", text)]
        ends = []
        for start in starts:
            sub = text[start:start + 800]
            digit = digit_re.search(sub)
            ends.append(start + digit.end() if digit else start + 120)
        previous_end = 0
        for index, (start, end) in enumerate(zip(starts, ends)):
            colophon = text[start:end]
            body = text[previous_end:start]
            previous_end = end
            amsha_match = amsha_re.search(colophon)
            amsha = amsha_map.get(amsha_match.group(1)) if amsha_match else None
            chapter_match = digit_re.search(colophon)
            chapter = (
                int(chapter_match.group(1).translate(str.maketrans("०१२३४५६७८९", "0123456789")))
                if chapter_match else None
            )
            chunks.append((amsha, chapter, body))
    current_amsha = 1
    previous_chapter = 0
    for amsha, chapter, body in chunks:
        if amsha:
            current_amsha = amsha
            previous_chapter = 0
        if chapter is None:
            chapter = previous_chapter + 1
        previous_chapter = max(previous_chapter, chapter)
        key = f"{current_amsha}.{chapter}"
        if key not in chapter_keys:
            continue
        cleaned = clean_commentary(body)
        if not cleaned:
            continue
        entry = result["chapters"].setdefault(key, {"text": "", "sourceLabels": ["वैष्णवकूटचन्द्रिका विष्णुपुराणटीका"]})
        entry["text"] = (entry["text"] + "\n\n" + cleaned).strip() if entry["text"] else cleaned
    return {"ratnagarbha": result}


def import_linga(vishvasa: Path) -> dict[str, dict]:
    base = vishvasa / "shaivam/linga-purANam"
    chapter_keys = {
        chapter["source_key"]
        for chapter in json.loads(CHAPTER_INDEX.read_text(encoding="utf-8"))["works"]["linga-purana"]["chapters"]
    }
    label = "गणेशबल्लालनाटुः (शिवतोषिणी)"
    result = {
        "schemaVersion": 1,
        "work": "linga-purana",
        "id": "shivatosini",
        "title": "शिवतोषिणी",
        "sanskritTitleDeva": "शिवतोषिणी",
        "author": "गणेशबल्लालनाटु",
        "source": "vishvAsa/purANam — shaivam/linga-purANam",
        "sourcePath": "shaivam/linga-purANam",
        "sourceLabels": [label],
        "coverageNote": "Sanskrit commentary blocks present in the local VishvAsa Liṅga Purāṇa compilation.",
        "chapters": {},
    }
    for path in sorted(base.rglob("*.md")):
        if path.name == "_index.md":
            continue
        relative = path.relative_to(base)
        if len(relative.parts) < 2 or not re.fullmatch(r"\d+", relative.parts[0]):
            continue
        chapter_match = re.match(r"^(\d+)", path.stem)
        if not chapter_match:
            continue
        chapter_key = f"{int(relative.parts[0])}.{int(chapter_match.group(1))}"
        if chapter_key not in chapter_keys:
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        if "<details" not in source:
            continue
        soup = BeautifulSoup(source, "html.parser")
        texts = []
        for details in soup.find_all("details"):
            if details.find("details"):
                continue
            summary = details.find("summary", recursive=False)
            if not summary or summary.get_text(" ", strip=True) != label:
                continue
            for nested_summary in details.find_all("summary"):
                nested_summary.decompose()
            text = clean_commentary(details.get_text("\n", strip=True))
            if text:
                texts.append(text)
        if texts:
            result["chapters"][chapter_key] = {"text": "\n\n".join(texts), "sourceLabels": [label]}
    return {"shivatosini": result}


def import_skanda(vishvasa: Path) -> dict[str, dict]:
    base = vishvasa / "skanda-purANam/sarva-prastutiH"
    label = "रामानन्दः"
    result = {
        "schemaVersion": 1,
        "work": "skanda-purana",
        "id": "ramananda",
        "title": "काशीखण्डटीका",
        "sanskritTitleDeva": "काशीखण्डटीका",
        "author": "रामानन्द",
        "source": "vishvAsa/purANam — skanda-purANam/sarva-prastutiH",
        "sourcePath": "skanda-purANam/sarva-prastutiH",
        "sourceLabels": [label],
        "coverageNote": "Available witness covers Kāśī-khaṇḍa chapters 76–100; chapters outside that range are left visibly uncommented.",
        "chapters": {},
    }
    # Kāśī-khaṇḍa is source division 15; chapters 76–100 are the files in
    # the local 04_kAshI-khaNDaH folder whose stems begin with 76–100.
    for path in sorted((base / "04_kAshI-khaNDaH").glob("*.md")):
        if path.name == "_index.md":
            continue
        prefix = re.match(r"^(\d+)", path.stem)
        if not prefix:
            continue
        chapter_number = int(prefix.group(1))
        if not 76 <= chapter_number <= 100:
            continue
        source = path.read_text(encoding="utf-8", errors="ignore")
        if label not in source:
            continue
        soup = BeautifulSoup(source, "html.parser")
        texts = []
        for details in soup.find_all("details"):
            if details.find("details"):
                continue
            summary = details.find("summary", recursive=False)
            if not summary or summary.get_text(" ", strip=True) != label:
                continue
            for nested_summary in details.find_all("summary"):
                nested_summary.decompose()
            text = clean_commentary(details.get_text("\n", strip=True))
            if text:
                texts.append(text)
        if texts:
            key = f"15.{chapter_number}"
            result["chapters"][key] = {"text": "\n\n".join(texts), "sourceLabels": [label]}
    return {"ramananda": result}


def write_results(work: str, commentaries: dict[str, dict]) -> None:
    directory = OUTPUT / work
    directory.mkdir(parents=True, exist_ok=True)
    for commentary_id, data in commentaries.items():
        path = directory / f"{commentary_id}.json.gz"
        payload = (json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")
        path.write_bytes(gzip.compress(payload, compresslevel=1, mtime=0))
        blocks = len(data.get("chapters", {}))
        chars = sum(len(entry.get("text", "")) for entry in data.get("chapters", {}).values())
        print(f"{work}/{commentary_id}: {blocks} chapters, {chars:,} chars")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--vishvasa", default="/tmp/opencode/purANam")
    parser.add_argument("--vishvasa-vaishnava", default="/tmp/opencode/purANam_vaiShNavam")
    args = parser.parse_args()
    vishvasa = Path(args.vishvasa)
    vaishnava = Path(args.vishvasa_vaishnava)
    write_results("bhagavata-purana", import_bhagavata(vaishnava))
    vishnu_commentaries = import_vishnu(vaishnava)
    vishnu_commentaries.update(import_ratnagarbha(vaishnava))
    write_results("visnu-purana", vishnu_commentaries)
    write_results("linga-purana", import_linga(vishvasa))
    write_results("skanda-purana", import_skanda(vishvasa))


if __name__ == "__main__":
    main()
