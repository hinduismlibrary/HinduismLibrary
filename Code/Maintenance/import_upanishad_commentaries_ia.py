#!/usr/bin/env python3
"""Import pinned CC0 Internet Archive OCR witnesses of Upaniṣad commentaries.

The script imports Upanishad Brahmayogin's Vivaraṇa on the ten principal
Upaniṣads (Ratna Publications 2003 reprint) and the Śvetāśvatara commentary
(Adyar 1925), Raṅgarāmānuja's Prakāśikā on the Muṇḍaka, Chāndogya and
Bṛhadāraṇyaka Upaniṣads (Anandāśrama editions), Kūranārāyaṇa's Prakāśikā on
the Īśa and Māṇḍūkya (Anandāśrama 62), and Gopālānanda Svāmin's Bhāṣya on nine
Upaniṣads (Iśādi-daśopaniṣad-vivṛtti witness).

Only page furniture (running headers, watermarks, blank lines and bare page
numbers) is removed.  OCR readings and source footnotes are otherwise left as
they appear in the pinned OCR; no Devanagari is silently corrected.  Each
chapter file is a contiguous line slice of the pinned OCR witness and manifest
records pin the source SHA-256, item URL and 1-based OCR line range.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import quote


ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "Scriptures/Data"
OUTDIR = DATA / "WikisourceSanskrit"

# ---------------------------------------------------------------------------
# Source metadata (all CC0 per Internet Archive item metadata)
# ---------------------------------------------------------------------------

SOURCES = {
    "ratna": {
        "item": "vlkb-upanishatsamgrahah-part-1-vivarana-upanishad-brahm",
        "file_name": "Upanishatsamgrahah Part 1 Vivarana Upanishad Brahmayogin Swami Kashikananda Giri Sanskrit Vedanta Varanasi 2003 - Ratna Publications_djvu.txt",
        "sha256": "7ba3e7f4ed8c2bba526d9848bae2a92da54bd25c93bf05246632b0289ee42fa2",
        "edition": "Upanishatsamgrahaḥ Part 1 with Upanishad Brahmayogin's Vivaraṇa (Ratna Publications, Varanasi, 2003 reprint)",
        "attribution": "Upanishad Brahmayogin's Vivaraṇa on the ten principal Upaniṣads in Upanishatsamgrahaḥ Part 1 (Ratna Publications, Varanasi, 2003); Internet Archive OCR.",
        "quality": "Unproofread Devanagari OCR of the 2003 Ratna Publications reprint. Chapter and unit boundaries follow the printed openings or the next root/mantra opening in this OCR; page headers, watermarks and bare page numbers were removed. OCR recognition errors and source footnotes are preserved without correction. For Aitareya, only the Aitareya Upaniṣad portion corresponding to source adhyāyas 4–6 is imported; source adhyāyas 1–3 and 7 are excluded. For Māṇḍūkya, the source prints Gauḍapāda Kārikās with the Vivaraṇa; all material after the twelfth Upaniṣad mantra is placed on the Mantra 12 page.",
    },
    "saiva": {
        "item": "ihua_the-shaiva-upanishads-sanskrit-with-commentary-of-sri-upanishad-brahma-yogin-edi",
        "file_name": "The Shaiva Upanishads (Sanskrit) With Commentary Of Sri Upanishad Brahma Yogin Edited By Pt. A. Mahadeva Shastri, 1925 - Adayar Library_djvu.txt",
        "sha256": "d5e8bf2d55abffe3b20455fb794d45ceac22ed26fd4d55e46fe5ed921172a2d8",
        "edition": "The Śaiva Upaniṣads with the Commentary of Śrī Upanishad Brahma Yogin, edited by A. Mahadeva Shastri (Adyar Library, 1925)",
        "attribution": "Upanishad Brahmayogin's Śvetāśvatara Vivaraṇa in The Śaiva Upaniṣads with the Commentary of Śrī Upanishad Brahma Yogin, edited by A. Mahadeva Shastri (Adyar Library, 1925); Internet Archive OCR via eGangotri.",
        "quality": "Unproofread Devanagari OCR of the 1925 Adyar Library edition. The complete six-adhyāya Śvetāśvatara commentary was split at its printed chapter openings; running titles, page headers, watermarks and bare page numbers were removed. OCR recognition errors and source footnotes are preserved without correction.",
    },
    "rr62": {
        "item": "isakenakathaprasnamundakamandukyarangaramanujaharinarayanapteanandashram62ramanuja_855_L",
        "file_name": "Isa Kena Katha Prasna Mundaka Mandukya Ranga Ramanuja Hari Narayan Apte Anand Ashram 62 (Ramanuja)_djvu.txt",
        "sha256": "49ee58219d9ca06914ff405346942ddd99bbf54a610b44a504e102ec683042aa",
        "edition": "Anandāśrama Saṃskṛta Granthāvali 62: Kūranārāyaṇa's Prakāśikā on the Īśa and Māṇḍūkya Upaniṣads, and Raṅgarāmānuja's commentary on the Muṇḍaka Upaniṣad",
        "attribution": "Anandāśrama Saṃskṛta Granthāvali 62 (Rāmānuja series): Kūranārāyaṇa's Prakāśikā on the Īśa and Māṇḍūkya Upaniṣads and Raṅgarāmānuja's Muṇḍaka commentary; Internet Archive OCR.",
        "quality": "Unproofread Devanagari OCR of the Anandāśrama volume. The running title of the Īśa and Māṇḍūkya commentaries attributes them to a Rāmānujamata-anuyāyin named Nārāyaṇa; the Kūranārāyaṇa identification is taken from the edition metadata/source tradition. The OCR has frequent recognition errors and page furniture; running headers, watermarks and bare page numbers were removed and source readings preserved without correction. For Kūranārāyaṇa's Māṇḍūkya, all text after the twelfth Upaniṣad mantra (including the concluding commentary and colophon) is placed on the Mantra 12 page.",
    },
    "rr63": {
        "item": "vEIS_chandogya-upanishad-by-ranga-ramanuja-1910-ananda-ashrama-press",
        "file_name": "Chandogya Upanishad By Ranga Ramanuja 1910 - Ananda Ashrama Press_djvu.txt",
        "sha256": "8b910d081b85cc11d46f08d25f457870245077a450783a0c513ff54d9468ca4f",
        "edition": "Raṅgarāmānuja's Chāndogya Upaniṣad Prakāśikā (Anandāśrama Press, 1910)",
        "attribution": "Raṅgarāmānuja's Chāndogya Upaniṣad Prakāśikā (Anandāśrama edition, 1910); Internet Archive OCR via eGangotri.",
        "quality": "Unproofread Devanagari OCR of the 1910 Anandāśrama edition. The complete eight-adhyāya commentary was split at the chapter commentary openings; running headers, watermarks and bare page numbers were removed. OCR recognition errors and source footnotes are preserved without correction.",
    },
    "rr64": {
        "item": "bruhidarnyakaupanisadprakasikaofrangaramanujashankarashastrivengavakaranandashram64_973_b",
        "file_name": "Bruhidarnyaka Upanisad Prakasika of Ranga Ramanuja Shankara Shastri Vengavakar Anand Ashram 64_djvu.txt",
        "sha256": "823bb866b2b9e3a257d59f27bb87bc939b003c20cf868e72565fe9bc9eae2693",
        "edition": "Raṅgarāmānuja's Bṛhadāraṇyaka Upaniṣad Prakāśikā, edited by Śaṅkara Śāstrī Veṅgavākar (Anandāśrama Saṃskṛta Granthāvali 64)",
        "attribution": "Raṅgarāmānuja's Bṛhadāraṇyaka Upaniṣad Prakāśikā (Anandāśrama Saṃskṛta Granthāvali 64); Internet Archive OCR.",
        "quality": "Unproofread Devanagari OCR of the Anandāśrama edition. The six-adhyāya commentary was split at its chapter commentary openings; running headers, watermarks and bare page numbers were removed. OCR recognition errors and source footnotes are preserved without correction. The scanned OCR witness has a gap at the start of Adhyāya 6: the opening of the first Brāhmaṇa (Bṛhadāraṇyaka 6.1.1–6.1.2) is absent and the OCR begins at 6.1.3; no text was invented.",
    },
    "gop": {
        "item": "tbVI_ishadi-dashopanishad-sanskrit-vivritti-on-isha-and-10-upanishads-missing-pages-ranga-ramanuja-y",
        "file_name": "Ishadi Dashopanishad Sanskrit Vivritti On Isha and 10 Upanishads Missing Pages - Ranga Ramanuja Yati_djvu.txt",
        "sha256": "980516cb599affbd9b79502230ca90687e455f527811238087a171ec375989ae",
        "edition": "Iśādi-daśopaniṣad Sanskrit Vivṛtti (Gopālānanda Svāmin's Bhāṣya on the Īśa and nine following Upaniṣads)",
        "attribution": "Gopālānanda Svāmin's Bhāṣya on the Īśa and nine Upaniṣads in the Iśādi-daśopaniṣad Sanskrit Vivṛtti witness; Internet Archive OCR.",
        "quality": "Unproofread Devanagari OCR of the Iśādi-daśopaniṣad witness. Running headers, watermarks and bare page numbers were removed; OCR recognition errors and source footnotes are preserved without correction. The scan's Bṛhadāraṇyaka commentary is truncated in the middle of 6.4 and is not imported; the nine complete commentaries (Īśa, Kena, Kaṭha, Praśna, Muṇḍaka, Māṇḍūkya, Taittirīya, Aitareya and Chāndogya) are imported. The source prints some groups of mantras together before their commentary; contiguous line slices preserve that order, so post-root commentary can appear on the final page of such a group.",
    },
}


def item_url(key: str) -> str:
    return "https://archive.org/details/" + SOURCES[key]["item"]


def file_url(key: str) -> str:
    src = SOURCES[key]
    return "https://archive.org/download/" + src["item"] + "/" + quote(src["file_name"])


# ---------------------------------------------------------------------------
# OCR page-furniture cleaner
# ---------------------------------------------------------------------------

ZERO = re.compile(r"[\u200c\u200d\ufeff]")
DEVA_LETTER = re.compile(r"[\u0904-\u0939\u0958-\u0961\u0972-\u097f]")
DIGIT = re.compile(r"[0-9०-९]")

WORK_STEMS = (
    r"ईशावास्योपनिष", r"ईशावास्योपांनिष", r"ईशोपनिष", r"ईशोपांनिष",
    r"केनोपनिष", r"कठोपनिष", r"कठवल्ल्युपनिष", r"कठवल्ली",
    r"प्रश्नोपनिष", r"मुण्डकोपनिष", r"मुण्ड", r"सुण्डकोपनिष", r"सुण्डक",
    r"माण्डूक्योपनिष", r"माण्डक्योपनिष", r"माण्ड्क्योपनिष", r"माण्डुक्योपनिष", r"माण्डूक्योप",
    r"तैत्तिरीयोपनिष", r"तैत्तिरीयोपनिप", r"तैतिरीयोपनिष",
    r"ऐतरेयोपनिष", r"ऐतरेयोपदिष", r"ऐतरेयोपचिप", r"ऐतरेयोपमिप",
    r"ऐतरेयोपगिइद", r"ऐतरेयोपनिप", r"ऐतरेयोप",
    r"छान्दोग्योपनिष", r"छान्दोग्योपानिष", r"छान्दाग्योपनिष", r"छान्दोग्योप",
    r"बृहदारण्यकोपनिष", r"बृहृदारण्यकोपनिष", r"बृहद्ारण्यकोपनिष", r"बृहदारण्यकोप", r"बृहद्ारण्यकोप",
    r"बृहदारण्यकोपनि", r"बृहद्ारण्यकोपनि", r"बृहदारण्यक", r"बृहृदारण्यक",
    r"श्वेताश्वतरोपनिष", r"कौषीतक्युपनिष", r"मैत्रायण्युपनिष",
    r"तैत्तिरीयोप", r"छान्दोग्योप", r"माण्डूक्योप", r"मुण्डकोप", r"केनोप", r"कठोप", r"प्रश्नोप", r"ईशावास्योप",
)
WORK_TITLE_RE = re.compile(r"^(?:" + "|".join(WORK_STEMS) + r")[\u0900-\u097f]{0,5}$")

HEAD_WORDS = [
    r"प्रथम[\u0900-\u097f]{0,14}", r"द्विती[यि][\u0900-\u097f]{0,14}",
    r"तृतीय[\u0900-\u097f]{0,14}", r"तृती[\u0900-\u097f]{0,14}",
    r"तृताय[\u0900-\u097f]{0,14}", r"चतुर्थ[\u0900-\u097f]{0,14}",
    r"चतुथ[\u0900-\u097f]{0,14}", r"चतु[\u0900-\u097f]{0,14}",
    r"चं[तत]ु[\u0900-\u097f]{0,14}", r"पञ्चम[\u0900-\u097f]{0,14}",
    r"पश्चम[\u0900-\u097f]{0,14}", r"पच्चम[\u0900-\u097f]{0,14}",
    r"पचम[\u0900-\u097f]{0,14}", r"पञ्च[\u0900-\u097f]{0,14}",
    r"षष्ठ[\u0900-\u097f]{0,14}", r"षष्ट[\u0900-\u097f]{0,14}",
    r"ष्ठ[\u0900-\u097f]{0,14}", r"पष्ठ[\u0900-\u097f]{0,14}",
    r"सप्तम[\u0900-\u097f]{0,14}", r"सप्त[\u0900-\u097f]{0,14}",
    r"सक्तम[\u0900-\u097f]{0,14}", r"ससम[\u0900-\u097f]{0,14}",
    r"अष्टम[\u0900-\u097f]{0,14}", r"अष्ट[\u0900-\u097f]{0,14}",
    r"अशम[\u0900-\u097f]{0,14}", r"अश्रम[\u0900-\u097f]{0,14}",
    r"नवम[\u0900-\u097f]{0,14}", r"दशम[\u0900-\u097f]{0,14}",
    r"एकादश[\u0900-\u097f]{0,14}", r"द्वादश[\u0900-\u097f]{0,14}",
    r"द्रादश[\u0900-\u097f]{0,14}", r"त्रयोदश[\u0900-\u097f]{0,14}",
    r"चतुर्दश[\u0900-\u097f]{0,14}", r"पञ्चदश[\u0900-\u097f]{0,14}",
    r"पत्रम[\u0900-\u097f]{0,14}", r"षोडश[\u0900-\u097f]{0,14}",
    r"प्रम[\u0900-\u097f]{0,14}",
    r"खण्ड[\u0900-\u097f]{0,8}", r"अध्याय[\u0900-\u097f]{0,14}",
    r"ब्राह्मण[\u0900-\u097f]{0,10}", r"ब्राह्मण[\u0900-\u097f]{0,10}",
    r"अनुवाक[\u0900-\u097f]{0,8}", r"वल्ली", r"वली", r"वही", r"वल्लि",
    r"वछ्ली", r"वह्ली", r"वल्ठी", r"वछी", r"वहीं",
    r"प्रश्न[\u0900-\u097f]{0,8}", r"पाद[\u0900-\u097f]{0,8}",
    r"प्रकरण[\u0900-\u097f]{0,8}", r"मण्डल[\u0900-\u097f]{0,8}",
    r"आगमप्रकरण[\u0900-\u097f]{0,8}",
    r"वैतथ्यप्रकरण[\u0900-\u097f]{0,8}",
    r"अलातशान्तिप्रकरण[\u0900-\u097f]{0,8}",
    r"संहिता", r"अरण्यक[\u0900-\u097f]{0,8}",
    r"काण्ड[\u0900-\u097f]{0,8}", r"विवरण[\u0900-\u097f]{0,8}",
    r"प्रकाशिक[\u0900-\u097f]{0,12}", r"भाष्य[\u0900-\u097f]{0,8}",
    r"भाष्यसमेता[\u0900-\u097f]{0,8}", r"भाष्यसमेत[\u0900-\u097f]{0,8}",
    r"आष्यसमेता[\u0900-\u097f]{0,8}", r"साष्यसमेता[\u0900-\u097f]{0,8}",
    r"समेता[\u0900-\u097f]{0,6}", r"समेताः",
    r"सहजानन्द[\u0900-\u097f]{0,8}", r"गोपालानन्द[\u0900-\u097f]{0,12}",
    r"स्वामि[\u0900-\u097f]{0,8}",
    r"रामानुज[\u0900-\u097f]{0,16}", r"रङ्गरामानुज[\u0900-\u097f]{0,12}",
    r"राङ्गरामानुज[\u0900-\u097f]{0,12}",
    r"रामानुजमतानुयायि[\u0900-\u097f]{0,8}",
    r"रामातुज[\u0900-\u097f]{0,12}",
    r"नारायण[\u0900-\u097f]{0,8}", r"कूरनारायण[\u0900-\u097f]{0,5}",
    r"प्रकाशिकोपेता", r"प्रकाशिकासमेता",
    r"विवरणम्", r"व्रत", r"सूत्र[\u0900-\u097f]{0,8}",
    r"टीका", r"विवृत्ति", r"समाप्त", r"सम्पूर्ण",
    r"शिक्षा[\u0900-\u097f]{0,6}", r"मुण्डक[\u0900-\u097f]{0,8}",
    r"माण्डूक्य[\u0900-\u097f]{0,8}", r"माण्डक्य[\u0900-\u097f]{0,8}",
    r"वैतथ्य[\u0900-\u097f]{0,6}", r"वेतथ्य[\u0900-\u097f]{0,6}",
    r"आनं[\u0900-\u097f]{0,6}", r"आनन्द[\u0900-\u097f]{0,6}",
    r"भृगु[\u0900-\u097f]{0,6}", r"भृगू[\u0900-\u097f]{0,6}",
    r"बृगु[\u0900-\u097f]{0,6}",
    r"बृहदारण्यकोपनि[\u0900-\u097f]{0,6}", r"बृहद्ारण्यकोपनि[\u0900-\u097f]{0,6}",
    r"बृहृदारण्यकोपनि[\u0900-\u097f]{0,6}", r"बृहदारण्यक[\u0900-\u097f]{0,6}",
    r"बृहृदारण्यक[\u0900-\u097f]{0,6}",
    r"प्म", r"अचु", r"अडु", r"अबु", r"अजु", r"अड", r"सञ्च", r"सञ्ज",
    r"सञ", r"गर्क", r"पष्", r"निपत्", r"निपत", r"निषत्", r"निषद",
    r"पनिषत्", r"पनिषत", r"मिषत्", r"पनिपत्",
    r"एक्रादश[\u0900-\u097f]{0,6}", r"द्राददां", r"द्राद[\u0900-\u097f]{0,6}",
    r"[\u0900-\u097f]{0,8}दश[\u0900-\u097f]{0,5}",
    r"शग्रथ[\u0900-\u097f]{0,6}",
    r"अ", r"अनु", r"खं", r"मं", r"सं", r"प्र", r"म", r"मत्र",
    r"मन्त्र", r"सत्र", r"सन्न", r"मन्न", r"छा", r"बृ", r"तै", r"मु",
    r"मा", r"कौ", r"श्वे", r"अं", r"अ०", r"ख०", r"म०", r"सं०", r"प्र०",
    r"बृहद्", r"बृहृद्", r"दश", r"चतु", r"तृ", r"द्वि", r"पञ्च", r"षट्",
    r"सप्त", r"अष्ट", r"नव", r"दस",
    r"ईश", r"केन", r"कठ", r"प्रश्न", r"मुण्ड", r"माण्डूक्य", r"माण्डक्य",
    r"तैत्तिरीय", r"ऐतरेय", r"छान्दोग्य", r"बृहदारण्यक", r"श्वेताश्वतर",
    r"तिप्पणी", r"नामधेयपदसूची", r"पदसूची", r"विषयसूची",
    r"विषयसूचिका",
    r"[\u0900-\u097f]{0,15}प्रकरण[\u0900-\u097f]{0,6}",
    r"[\u0900-\u097f]{0,18}ाध्याय[\u0900-\u097f]{0,6}",
    r"[\u0900-\u097f]{0,18}ब्राह्मण[\u0900-\u097f]{0,6}",
]
HEAD_TOKEN_RE = re.compile(r"^(?:" + "|".join(HEAD_WORDS) + r")$")


def token_core(tok: str) -> str:
    return tok.strip("|:;.-–—~*'\"`_+/\\()[]{}।॥,0123456789०१२३४५६७८९°")


def is_work_title_token(tok: str) -> bool:
    core = token_core(tok)
    if "रण्य" in core:
        if any(x in core for x in ("निष", "निप", "पनिष", "मिष", "निथ", "षतर्")) and len(core) <= 32:
            if not re.search(r"(?:दि|दे|दः|ति|तिः|ते|तः|स्य|म्|ानि|ेन|ैः|े|ो)$", core):
                return True
    if not WORK_TITLE_RE.match(core):
        return False
    if re.search(r"(?:दि|दे|दः|ति|तिः|ते|तः|स्य|म्|ानि|ेन|ैः|े|ो)$", core):
        return False
    return True


def looks_like_sameta_header(s: str) -> bool:
    if not any(x in s for x in ("ष्य", "ध्य", "घ्य", "भ्य", "स्स")):
        return False
    return any(x in s for x in ("समेता", "समेत", "समें", "ससेत", "सभेत", "सर्मेत", "संमेत"))


def is_header_line(line: str, source: str) -> bool:
    s = line.strip()
    if not s or len(s) > 120:
        return False
    if re.search(r"(Digitized|Gangotri|Vasishtha|Prof\.|Collection|Kosha|eGang|CCO\.|CC-O|Siddhanta|Gyaan)", s, re.I):
        return True
    if "इति" in s:
        return False
    digits = list(DIGIT.finditer(s))
    has_bracket = bool(re.search(r"[\[\]]", s))
    has_title_token = any(is_work_title_token(t) for t in s.split())
    name_terms = ("प्रकाशिक", "पकाशिक", "प्रकाशकि", "प्रकारिक", "रामानुज",
                  "रामातुज", "रामाघुज", "रामाञ्ज", "राघुज", "गोपालानन्द", "विरचित")
    has_name_compound = looks_like_sameta_header(s) or any(x in s for x in name_terms)
    if source in ("gop", "gopalananda"):
        if not has_bracket and not has_title_token and any(x in s for x in ("गोपालानन्द", "सहजानन्द", "योगिराज")):
            return False
        if (digits or has_bracket) and len(s) <= 115 and looks_like_sameta_header(s):
            return True
        if (digits or has_bracket) and has_title_token and len(s) <= 115:
            return True
    if source in ("rr62", "rr63"):
        if (digits or has_bracket) and has_name_compound and len(s) <= 115:
            return True
        if (digits or has_bracket) and has_title_token and len(s) <= 100:
            return True
    if source == "rr64":
        if (digits or has_bracket) and has_name_compound and len(s) <= 115:
            return True
        if (digits or has_bracket) and has_title_token and len(s) <= 100:
            return True
        if (digits or has_bracket) and len(s) <= 90 and any(
            "ण्य" in w and any(x in w for x in ("निष", "निप", "मिष", "पनिष")) for w in s.split()
        ):
            return True
        if digits and len(s) <= 95 and "॥" not in s and any(w in s for w in ("ब्राह्मण", "अध्याय", "खण्ड")) and any(
            x in s for x in ("रण्य", "निष", "निप", "पनिष", "मिष", "निथ", "षतर्")
        ):
            return True
    if has_title_token and len(s) <= 60:
        others = [token_core(t) for t in s.split() if not is_work_title_token(t)]
        others = [t for t in others if t]
        if all(len(t) <= 2 for t in others):
            return True
    if has_title_token and digits and len(s) <= 60 and len(s.split()) <= 4:
        return True
    if not (digits or has_bracket or has_name_compound):
        return False
    tokens = s.split()
    has_title = False
    has_head = False
    unknown_long = 0
    for tok in tokens:
        if is_work_title_token(tok):
            has_title = True
            has_head = True
            continue
        core = token_core(tok)
        if not core:
            continue
        if DIGIT.search(core):
            core2 = re.sub(r"[0-9०-९]+", "", core)
            if not core2 or len(core2) <= 3:
                continue
            core = core2
        if HEAD_TOKEN_RE.match(core):
            has_head = True
            continue
        if any(k in core for k in (
            "रामानुज", "रामाघुज", "राघुज", "रामाटुज", "राङ्कराम", "रङ्गराम",
            "रङ्कराम", "रद्घराम", "रक्गराम", "प्रकाशिक", "प्रकाशक", "पकाशिक",
            "प्रकारिका", "प्रकाशकि", "प्रफाशिक", "प्रकाश्क", "प्रकाङ्",
            "प्रकाशिकोषेता", "प्रकारिकोपेता", "रामातुज", "रामातु",
            "रङ्गरामा", "समेता", "समेताः", "समेतां", "विरचित", "विरवित",
            "विरसित", "नारायण", "गोपालानन्द", "गोपालानंद", "सहजानन्द",
        )):
            has_head = True
            continue
        if len(core) <= 2:
            continue
        unknown_long += 1
    if not has_head or unknown_long:
        return False
    if "॥" in s and not (has_title or has_name_compound):
        return False
    edge_numbers = [int(n.translate(str.maketrans("०१२३४५६७८९", "0123456789")))
                    for n in re.findall(r"[0-9०-९]+", s) if n]
    if "।" in s and not (has_title or has_name_compound):
        if not (len(s) <= 55 and edge_numbers and max(edge_numbers) >= 20):
            return False
    return True


def is_standalone_title(line: str) -> bool:
    s = line.strip()
    tokens = [t for t in s.split() if token_core(t)]
    if not tokens or len(tokens) > 2:
        return False
    for tok in s.split():
        if DIGIT.search(tok):
            return False
        core = token_core(tok)
        if not core:
            continue
        if not WORK_TITLE_RE.match(core):
            return False
    return bool(re.search(r"[\u0900-\u097f]", s))


def is_title_only_line(line: str) -> bool:
    if re.search(r"[\[\]]", line):
        return False
    cores = []
    for tok in line.split():
        core = token_core(tok)
        if not core:
            continue
        if DIGIT.search(core):
            return False
        cores.append(core)
    return len(cores) == 1 and is_work_title_token(cores[0])


def clean_lines(text: str, source: str) -> tuple[list[str], list[tuple[str, str]]]:
    kept: list[str] = []
    dropped: list[tuple[str, str]] = []
    title_seen = False
    for raw in text.replace("\r", "").splitlines():
        line = ZERO.sub("", raw)
        line = re.sub(r"[ \t]+", " ", line).strip()
        if not line:
            dropped.append((line, "blank"))
            continue
        if not DEVA_LETTER.search(line):
            dropped.append((line, "nondeva"))
            continue
        if len(line) == 1 and line not in {"ॐ", "३", "१", "२", "४"}:
            dropped.append((line, "len1"))
            continue
        if (len(DEVA_LETTER.findall(line)) <= 2 and not re.search(r"[।॥]", line)
                and (DIGIT.search(line) or len(re.sub(r"[\s\u0900-\u097f]", "", line)) >= 3)):
            dropped.append((line, "noise"))
            continue
        if not kept and is_title_only_line(line):
            kept.append(line)
            continue
        if is_standalone_title(line):
            if title_seen:
                dropped.append((line, "header"))
                continue
            title_seen = True
        elif is_header_line(line, source):
            dropped.append((line, "header"))
            continue
        kept.append(line)
    return kept, dropped


# ---------------------------------------------------------------------------
# Route specifications: 0-based OCR line boundaries, end exclusive
# ---------------------------------------------------------------------------

ISA_LABELS = {str(n): f"मन्त्रः {str(n).translate(str.maketrans('0123456789','०१२३४५६७८९'))}" for n in range(1, 19)}
KENA_LABELS = {
    "1": "अध्यायः १ — प्रथमः खण्डः",
    "2": "अध्यायः २ — द्वितीयः खण्डः",
    "3": "अध्यायः ३ — तृतीयः खण्डः",
    "4": "अध्यायः ४ — चतुर्थः खण्डः",
}
KATHA_KEYS = ["1.1", "1.2", "1.3", "2.1", "2.2", "2.3"]
KATHA_LABELS = {
    "1.1": "प्रथमाध्यायः — प्रथमा वल्ली",
    "1.2": "प्रथमाध्यायः — द्वितीया वल्ली",
    "1.3": "प्रथमाध्यायः — तृतीया वल्ली",
    "2.1": "द्वितीयाध्यायः — चतुर्थी वल्ली",
    "2.2": "द्वितीयाध्यायः — पञ्चमी वल्ली",
    "2.3": "द्वितीयाध्यायः — षष्ठी वल्ली",
}
PRASNA_LABELS = {
    "1": "प्रथमः प्रश्नः", "2": "द्वितीयः प्रश्नः", "3": "तृतीयः प्रश्नः",
    "4": "चतुर्थः प्रश्नः", "5": "पञ्चमः प्रश्नः", "6": "षष्ठः प्रश्नः",
}
MUNDAKA_KEYS = ["1.1", "1.2", "2.1", "2.2", "3.1", "3.2"]
MUNDAKA_LABELS = {
    "1.1": "प्रथममुण्डके प्रथमः खण्डः",
    "1.2": "प्रथममुण्डके द्वितीयः खण्डः",
    "2.1": "द्वितीयमुण्डके प्रथमः खण्डः",
    "2.2": "द्वितीयमुण्डके द्वितीयः खण्डः",
    "3.1": "तृतीयमुण्डके प्रथमः खण्डः",
    "3.2": "तृतीयमुण्डके द्वितीयः खण्डः",
}
MUNDAKA_OUTLINE_MAP = {
    "mundaka-1-khand-1": "1.1",
    "mundaka-1-khand-2": "1.2",
    "mundaka-2-khand-1": "2.1",
    "mundaka-2-khand-2": "2.2",
    "mundaka-3-khand-1": "3.1",
    "mundaka-3-khand-2": "3.2",
}
MANDUKYA_LABELS = {str(n): f"मन्त्रः {str(n).translate(str.maketrans('0123456789','०१२३४५६७८९'))}" for n in range(1, 13)}
MANDUKYA_OUTLINE_MAP = {f"mantra-{n:03d}": str(n) for n in range(1, 13)}
TAITTIRIYA_LABELS = {"1": "शिक्षावल्ली", "2": "ब्रह्मानन्दवल्ली", "3": "भृगुवल्ली"}
AITAREYA_LABELS = {"1": "अध्यायः १", "2": "अध्यायः २", "3": "अध्यायः ३"}
CHANDOGYA_LABELS = {str(n): f"अध्यायः {str(n).translate(str.maketrans('0123456789','०१२३४५६७८९'))}" for n in range(1, 9)}
BRH_LABELS = {str(n): f"अध्यायः {str(n).translate(str.maketrans('0123456789','०१२३४५६७८९'))}" for n in range(1, 7)}
SVETA_LABELS = {
    "1": "प्रथमोऽध्यायः", "2": "द्वितीयोऽध्यायः", "3": "तृतीयोऽध्यायः",
    "4": "चतुर्थोऽध्यायः", "5": "पञ्चमोऽध्यायः", "6": "षष्ठोऽध्यायः",
}


def chapter_entry_map(count: int) -> dict[str, str]:
    return {f"chapter-{n}-entry": str(n) for n in range(1, count + 1)}


ROUTES = [
    # ---------------- Upanishad Brahmayogin: Ratna 2003, part 1 ----------------
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "isa-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "isa-brahmayogin-mantra",
        "keys": [str(n) for n in range(1, 19)], "labels": ISA_LABELS,
        "starts": [6877, 7139, 7164, 7203, 7255, 7274, 7294, 7328, 7398, 7457,
                   7472, 7488, 7510, 7523, 7550, 7555, 7558, 7599],
        "end": 7659,
        "outline_map": {f"mantra-{n:03d}": str(n) for n in range(1, 19)},
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "kena-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "kena-brahmayogin-khanda",
        "keys": ["1", "2", "3", "4"], "labels": KENA_LABELS,
        "starts": [7659, 8048, 8419, 8563], "end": 8817,
        "outline_map": chapter_entry_map(4),
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "katha-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "katha-brahmayogin-valli",
        "keys": KATHA_KEYS, "labels": KATHA_LABELS,
        "starts": [8817, 9305, 9857, 10173, 10519, 10840], "end": 11325,
        "outline_map": {
            "adhyaya-1-valli-1": "1.1", "adhyaya-1-valli-2": "1.2",
            "adhyaya-1-valli-3": "1.3", "adhyaya-2-valli-1": "2.1",
            "adhyaya-2-valli-2": "2.2", "adhyaya-2-valli-3": "2.3",
        },
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "prasna-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "prasna-brahmayogin-prasna",
        "keys": ["1", "2", "3", "4", "5", "6"], "labels": PRASNA_LABELS,
        "starts": [11325, 11636, 11819, 11992, 12244, 12397], "end": 12626,
        "page_ends": {"4": 12243},
        "outline_map": {f"prasna-{n:03d}": str(n) for n in range(1, 7)},
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "mundaka-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "mundaka-brahmayogin-khanda",
        "keys": MUNDAKA_KEYS, "labels": MUNDAKA_LABELS,
        "starts": [12626, 12859, 13110, 13320, 13576, 13833], "end": 14084,
        "outline_map": MUNDAKA_OUTLINE_MAP,
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "mandukya-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "mandukya-brahmayogin-mantra",
        "keys": [str(n) for n in range(1, 13)], "labels": MANDUKYA_LABELS,
        "starts": [14084, 14097, 14203, 14256, 14283, 14319, 14470, 14756,
                   14782, 14817, 14834, 14918],
        "end": 18152,
        "outline_map": MANDUKYA_OUTLINE_MAP,
        "per_page_coverage": {
            "12": "मन्त्रः १२; OCR lines 14919–18152 (includes the remaining Gauḍapāda Kārikā/Vivaraṇa material and colophon)"
        },
        "route_extra_note": "Māṇḍūkya pages follow the twelve Upaniṣad mantras; the source's Gauḍapāda Kārikās and remaining Kārikā commentary after Mantra 12 are retained on the Mantra 12 page.",
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "taittiriya-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "taittiriya-brahmayogin-valli",
        "keys": ["1", "2", "3"], "labels": TAITTIRIYA_LABELS,
        "starts": [18152, 18804, 19785], "end": 20172,
        "outline_map": {"shiksha-valli": "1", "brahmavalli": "2", "bhrguvalli": "3"},
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "aitareya-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "aitareya-brahmayogin-adhyaya",
        "keys": ["1", "2", "3"], "labels": AITAREYA_LABELS,
        "starts": [21778, 22061, 22182], "end": 22328,
        "page_ends": {"1": 22060, "2": 22181},
        "outline_map": chapter_entry_map(3),
        "per_page_coverage": {
            "1": "अध्यायः १ (source adhyāya 4); OCR lines 21779–22061",
            "2": "अध्यायः २ (source adhyāya 5); OCR lines 22062–22182",
            "3": "अध्यायः ३ (source adhyāya 6); OCR lines 22183–22328",
        },
        "route_extra_note": "Only the Aitareya Upaniṣad portion corresponding to source adhyāyas 4–6 is imported and mapped to route adhyāyas 1–3. Source adhyāyas 1–3 and 7 (the remaining Aitareya Āraṇyaka material in this witness's seven-adhyāya numbering) are excluded.",
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "chandogya-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "chandogya-brahmayogin-adhyaya",
        "keys": [str(n) for n in range(1, 9)], "labels": CHANDOGYA_LABELS,
        "starts": [22384, 23351, 24036, 24955, 25815, 26043, 27788, 28670],
        "end": 29677,
        "outline_map": chapter_entry_map(8),
        "route_extra_note": "The OCR does not preserve a distinct printed heading for source adhyāya 6; its page starts at the opening topic passage for that adhyāya.",
    },
    {
        "manifest": "brahmayogin-principal-upanishads-source-additions.json",
        "route_id": "brhadaranyaka-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "ratna", "cleaner": "ratna", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "brhadaranyaka-brahmayogin-adhyaya",
        "keys": [str(n) for n in range(1, 7)], "labels": BRH_LABELS,
        "starts": [29677, 32145, 33743, 35639, 38020, 38875], "end": 40093,
        "page_ends": {"1": 32136},
        "outline_map": chapter_entry_map(6),
    },
    # ---------------- Upanishad Brahmayogin: Svetasvatara, Adyar 1925 ----------------
    {
        "manifest": "brahmayogin-svetasvatara-source-additions.json",
        "route_id": "svetasvatara-upanisad/sanskrit-with-brahmayogin-bhashya",
        "source": "saiva", "cleaner": "saiva", "author": "Upanishad Brahmayogin",
        "work": "Vivaraṇa", "file_stem": "svetasvatara-brahmayogin-adhyaya",
        "keys": ["1", "2", "3", "4", "5", "6"], "labels": SVETA_LABELS,
        "starts": [6462, 6853, 7079, 7433, 7796, 8047], "end": 8521,
        "outline_map": chapter_entry_map(6),
    },
    # ---------------- Anandashram 62: Kuranarayana Isa/Mandukya + RR Mundaka ----------------
    {
        "manifest": "anandashram62-upanishad-commentaries-source-additions.json",
        "route_id": "isa-upanisad/sanskrit-with-kuranarayana-bhashya",
        "source": "rr62", "cleaner": "rr62", "author": "Kūranārāyaṇa",
        "work": "Prakāśikā", "file_stem": "isa-kuranarayana-mantra",
        "keys": [str(n) for n in range(1, 19)], "labels": ISA_LABELS,
        "starts": [147, 268, 322, 340, 375, 418, 441, 504, 587, 621, 638,
                   665, 695, 701, 721, 754, 887, 966],
        "end": 1019,
        "page_ends": {"10": 637},
        "outline_map": {f"mantra-{n:03d}": str(n) for n in range(1, 19)},
    },
    {
        "manifest": "anandashram62-upanishad-commentaries-source-additions.json",
        "route_id": "mandukya-upanisad/sanskrit-with-kuranarayana-bhashya",
        "source": "rr62", "cleaner": "rr62", "author": "Kūranārāyaṇa",
        "work": "Prakāśikā", "file_stem": "mandukya-kuranarayana-mantra",
        "keys": [str(n) for n in range(1, 13)], "labels": MANDUKYA_LABELS,
        "starts": [8392, 8446, 8447, 8504, 8524, 8565, 8745, 8995, 8999,
                   9042, 9065, 9181],
        "end": 9314,
        "outline_map": MANDUKYA_OUTLINE_MAP,
        "per_page_coverage": {
            "12": "मन्त्रः १२; OCR lines 9182–9314 (includes the remaining commentary, concluding verses and colophon)"
        },
        "route_extra_note": "Māṇḍūkya pages follow the twelve Upaniṣad mantras; all source text after the start of the fourth section through the colophon is retained on the Mantra 12 page. The OCR source prints the second and third mantras together before commentary, and the eighth and ninth mantras together before commentary; contiguous slices preserve this source order.",
    },
    {
        "manifest": "anandashram62-upanishad-commentaries-source-additions.json",
        "route_id": "mundaka-upanisad/sanskrit-with-rangaramanuja-bhashya",
        "source": "rr62", "cleaner": "rr62", "author": "Raṅgarāmānuja",
        "work": "Prakāśikā", "file_stem": "mundaka-rangaramanuja-khanda",
        "keys": MUNDAKA_KEYS, "labels": MUNDAKA_LABELS,
        "starts": [6263, 6947, 7189, 7431, 7669, 7978], "end": 8392,
        "outline_map": MUNDAKA_OUTLINE_MAP,
    },
    # ---------------- Rangaramanuja Chandogya 1910 ----------------
    {
        "manifest": "rangaramanuja-chandogya-ocr-source-additions.json",
        "route_id": "chandogya-upanisad/sanskrit-with-rangaramanuja-bhashya",
        "source": "rr63", "cleaner": "rr63", "author": "Raṅgarāmānuja",
        "work": "Prakāśikā", "file_stem": "chandogya-rangaramanuja-adhyaya",
        "keys": [str(n) for n in range(1, 9)], "labels": CHANDOGYA_LABELS,
        "starts": [638, 3076, 4364, 6803, 8805, 9508, 14836, 16784],
        "end": 19355,
        "page_ends": {"3": 6798, "7": 16769},
        "outline_map": chapter_entry_map(8),
    },
    # ---------------- Rangaramanuja Brhadaranyaka Anandashram 64 ----------------
    {
        "manifest": "rangaramanuja-brhadaranyaka-ocr-source-additions.json",
        "route_id": "brhadaranyaka-upanisad/sanskrit-with-rangaramanuja-bhashya",
        "source": "rr64", "cleaner": "rr64", "author": "Raṅgarāmānuja",
        "work": "Prakāśikā", "file_stem": "brhadaranyaka-rangaramanuja-adhyaya",
        "keys": [str(n) for n in range(1, 7)], "labels": BRH_LABELS,
        "starts": [832, 4050, 6226, 8815, 11819, 12831], "end": 14128,
        "page_ends": {"1": 4042, "3": 8814},
        "outline_map": chapter_entry_map(6),
        "per_page_coverage": {
            "6": "अध्यायः ६; OCR lines 12831–14128; the scanned OCR witness lacks the opening of 6.1 (6.1.1–6.1.2) and begins at 6.1.3"
        },
        "route_extra_note": "The scanned OCR witness lacks the opening of the sixth adhyāya (Bṛhadāraṇyaka 6.1.1–6.1.2); adhyāya 6 starts at 6.1.3 and continues through the final colophon. No missing text was invented.",
    },
    # ---------------- Gopalananda Svamin, nine complete Upanishads ----------------
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "isa-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "isa-gopalananda-mantra",
        "keys": [str(n) for n in range(1, 19)], "labels": ISA_LABELS,
        "starts": [1451, 1559, 1623, 1654, 1732, 1754, 1772, 1798, 1856,
                   1866, 1883, 1889, 1891, 1893, 1963, 2036, 2097, 2135],
        "end": 2274,
        "outline_map": {f"mantra-{n:03d}": str(n) for n in range(1, 19)},
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "kena-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "kena-gopalananda-khanda",
        "keys": ["1", "2", "3", "4"], "labels": KENA_LABELS,
        "starts": [2274, 2547, 2659, 2761], "end": 2930,
        "page_ends": {"4": 2926},
        "outline_map": chapter_entry_map(4),
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "katha-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "katha-gopalananda-valli",
        "keys": KATHA_KEYS, "labels": KATHA_LABELS,
        "starts": [2930, 3641, 4407, 4837, 5193, 5631], "end": 6102,
        "outline_map": {
            "adhyaya-1-valli-1": "1.1", "adhyaya-1-valli-2": "1.2",
            "adhyaya-1-valli-3": "1.3", "adhyaya-2-valli-1": "2.1",
            "adhyaya-2-valli-2": "2.2", "adhyaya-2-valli-3": "2.3",
        },
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "prasna-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "prasna-gopalananda-prasna",
        "keys": ["1", "2", "3", "4", "5", "6"], "labels": PRASNA_LABELS,
        "starts": [6118, 6562, 6765, 7053, 7345, 7472], "end": 7673,
        "outline_map": {f"prasna-{n:03d}": str(n) for n in range(1, 7)},
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "mundaka-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "mundaka-gopalananda-khanda",
        "keys": MUNDAKA_KEYS, "labels": MUNDAKA_LABELS,
        "starts": [7673, 8247, 8573, 8801, 9211, 9573], "end": 9955,
        "page_ends": {"2.2": 9202},
        "outline_map": MUNDAKA_OUTLINE_MAP,
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "mandukya-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "mandukya-gopalananda-mantra",
        "keys": [str(n) for n in range(1, 13)], "labels": MANDUKYA_LABELS,
        "starts": [9955, 10015, 10031, 10062, 10074, 10119, 10127, 10181,
                   10204, 10233, 10263, 10279],
        "end": 10320,
        "page_ends": {"5": 10118},
        "outline_map": MANDUKYA_OUTLINE_MAP,
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "taittiriya-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "taittiriya-gopalananda-valli",
        "keys": ["1", "2", "3"], "labels": TAITTIRIYA_LABELS,
        "starts": [10320, 11325, 12278], "end": 12774,
        "outline_map": {"shiksha-valli": "1", "brahmavalli": "2", "bhrguvalli": "3"},
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "aitareya-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "aitareya-gopalananda-adhyaya",
        "keys": ["1", "2", "3"], "labels": AITAREYA_LABELS,
        "starts": [12783, 13347, 13525], "end": 13761,
        "outline_map": chapter_entry_map(3),
    },
    {
        "manifest": "gopalananda-upanishads-source-additions.json",
        "route_id": "chandogya-upanisad/sanskrit-with-gopalananda-bhashya",
        "source": "gop", "cleaner": "gop", "author": "Gopālānanda Svāmin",
        "work": "Bhāṣya", "file_stem": "chandogya-gopalananda-adhyaya",
        "keys": [str(n) for n in range(1, 9)], "labels": CHANDOGYA_LABELS,
        "starts": [13761, 15949, 17794, 20160, 21796, 23404, 25496, 26820],
        "end": 28552,
        "outline_map": chapter_entry_map(8),
    },
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_route(spec: dict, source_text: str) -> dict:
    lines = source_text.splitlines()
    source_key = spec["source"]
    src = SOURCES[source_key]
    keys = spec["keys"]
    starts = spec["starts"]
    if len(keys) != len(starts):
        raise RuntimeError(f"{spec['route_id']}: key/start mismatch")
    end = spec["end"]
    if any(not (0 <= start < end <= len(lines)) for start in starts):
        raise RuntimeError(f"{spec['route_id']}: boundary out of range")
    if starts != sorted(starts) or len(set(starts)) != len(starts):
        raise RuntimeError(f"{spec['route_id']}: starts not strictly increasing")
    item = item_url(source_key)
    sfile = file_url(source_key)
    pages = {}
    page_ends = spec.get("page_ends") or {}
    for index, (key, start) in enumerate(zip(keys, starts)):
        stop = page_ends.get(str(key), starts[index + 1] if index + 1 < len(starts) else end)
        if stop <= start or (index + 1 < len(starts) and stop > starts[index + 1]):
            raise RuntimeError(f"{spec['route_id']}/{key}: invalid page end {stop}")
        raw = "\n".join(lines[start:stop])
        kept, dropped = clean_lines(raw, spec["cleaner"])
        text = "\n".join(kept).strip() + "\n"
        if not text.strip():
            raise RuntimeError(f"{spec['route_id']}/{key}: cleaned to empty text")
        if index == 0:
            # sanity: first cleaned page must not begin with a bare running-header residue
            if len(kept) == 0:
                raise RuntimeError(f"{spec['route_id']}/{key}: no kept lines")
        filename = f"WikisourceSanskrit/{spec['file_stem']}-{key}.txt"
        target = DATA / filename
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        coverage = spec.get("per_page_coverage", {}).get(str(key)) or f"{spec['labels'][key]}; OCR lines {start + 1}–{stop} (1-based)"
        pages[str(key)] = {
            "file": filename,
            "title": f"{spec['labels'][key]} — {spec['author']}’s {spec['work']} (OCR)",
            "url": item,
            "sourceFileUrl": sfile,
            "sourceSha256": src["sha256"],
            "sha256": sha256_bytes(target.read_bytes()),
            "coverage": coverage,
        }
    quality_note = src["quality"]
    if spec.get("route_extra_note"):
        quality_note = quality_note + " " + spec["route_extra_note"]
    route = {
        "source": f"Internet Archive OCR of {src['edition']}",
        "sourceUrl": item,
        "sourceFileUrl": sfile,
        "sourceSha256": src["sha256"],
        "license": "CC0 1.0 / public domain",
        "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
        "attribution": src["attribution"],
        "sourceQualityNote": quality_note,
        "routeStatus": "source-not-proofread",
        "chapterLabels": spec["labels"],
        "pages": pages,
    }
    if spec.get("outline_map"):
        route["sourcePageByOutlineId"] = spec["outline_map"]
    return route


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("ratna", "saiva", "rr62", "rr63", "rr64", "gop"):
        parser.add_argument(f"--{key}-file", type=Path, required=True, help=f"Pinned OCR text for source {key}")
    args = parser.parse_args()
    source_texts: dict[str, str] = {}
    for key in SOURCES:
        path = getattr(args, f"{key}_file")
        raw = path.read_bytes()
        digest = sha256_bytes(raw)
        expected = SOURCES[key]["sha256"]
        if digest != expected:
            raise SystemExit(f"Unexpected SHA-256 for {key}: {digest} (expected {expected})")
        source_texts[key] = raw.decode("utf-8")

    manifests: dict[str, list[dict]] = {}
    for spec in ROUTES:
        manifests.setdefault(spec["manifest"], []).append(spec)

    for manifest_name, specs in manifests.items():
        routes = {}
        source_keys = {spec["source"] for spec in specs}
        for spec in specs:
            if spec["route_id"] in routes:
                raise RuntimeError(f"Duplicate route {spec['route_id']}")
            routes[spec["route_id"]] = build_route(spec, source_texts[spec["source"]])
        first = SOURCES[specs[0]["source"]]
        payload = {
            "schemaVersion": 1,
            "source": f"Internet Archive DjVu OCR of {first['edition']}",
            "sourceUrl": item_url(specs[0]["source"]),
            "sourceFileUrl": file_url(specs[0]["source"]),
            "sourceSha256": first["sha256"],
            "license": "CC0 1.0 / public domain",
            "licenseUrl": "https://creativecommons.org/publicdomain/zero/1.0/",
            "note": "Pinned OCR witnesses split by contiguous line ranges; page furniture removed, OCR readings and source footnotes preserved. Not independently proofread.",
            "routes": routes,
        }
        if len(source_keys) > 1:
            payload["sources"] = [
                {
                    "source": SOURCES[k]["edition"],
                    "item": SOURCES[k]["item"],
                    "sourceUrl": item_url(k),
                    "sourceFileUrl": file_url(k),
                    "sourceSha256": SOURCES[k]["sha256"],
                }
                for k in sorted(source_keys)
            ]
        (DATA / manifest_name).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"{manifest_name}: {len(routes)} routes")


if __name__ == "__main__":
    main()
