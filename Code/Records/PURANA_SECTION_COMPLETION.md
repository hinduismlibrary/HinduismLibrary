# Purāṇa section completion record

## Scope delivered

All twenty home-page Purāṇas now have:

- a source-pinned Sanskrit chapter index (`Scriptures/Data/purana-chapter-index.json`) built from the existing Wikisource manifests and source additions;
- static, crawlable chapter pages at `/pages/library-work/<work>/chapter-<n>/`, including division and native chapter labels;
- visible source-gap pages wherever the pinned witness lacks a chapter;
- complete source-based division coverage, including the four Parvans of Bhaviṣya Purāṇa (Brāhma, Madhyama, Pratisarga and Uttara), the three Khaṇḍas of Garuḍa Purāṇa (Ācāra, Preta and Brahma), the twelve Skandhas of Bhāgavata and Devībhāgavata, and the 26 divisions and 1920 chapters (1919 available + 1 disclosed gap) of Skanda Purāṇa;
- imported Sanskrit commentaries where a Devanāgarī witness exists locally, displayed as complete work-level editions with chapter-level coverage notes rather than invented text.

No English translation was invented for the Purāṇas that do not yet have a reviewed translation. Brahma Purāṇa retains its full Sanskrit/IAST/English/word-for-word chapter reader; the remaining Purāṇas currently expose the full Sanskrit root text and their commentaries.

## Chapter and commentary inventory

| Purāṇa | Sanskrit chapters | Divisions | Source gaps | Imported commentary witnesses | Catalogued commentary leads |
|---|---:|---:|---:|---:|---:|
| Brahma Purāṇa | 246/246 | 1 | 0 | 0 | 2 |
| Padma Purāṇa | 693/693 | 7 | 0 | 0 | 5 |
| Viṣṇu Purāṇa | 126/126 | 6 | 0 | 3 | 16 |
| Vāyu Purāṇa | 111/111 | 2 | 0 | 0 | 4 |
| Bhāgavata Purāṇa | 335/335 | 12 | 0 | 37 | 264 |
| Nāradīya Purāṇa | 207/207 | 2 | 0 | 0 | 0 |
| Mārkaṇḍeya Purāṇa | 134/137 | 1 | 3 | 0 | 5 |
| Agni Purāṇa | 382/383 | 1 | 1 | 0 | 2 |
| Bhaviṣya Purāṇa | 585/585 | 9 | 0 | 0 | 2 |
| Brahmavaivarta Purāṇa | 275/276 | 4 | 1 | 0 | 2 |
| Liṅga Purāṇa | 162/163 | 2 | 1 | 1 | 5 |
| Varāha Purāṇa | 218/218 | 1 | 0 | 0 | 1 |
| Skanda Purāṇa | 1919/1920 | 26 | 1 | 1 | 6 |
| Vāmana Purāṇa | 96/96 | 1 | 0 | 0 | 3 |
| Kūrma Purāṇa | 99/99 | 2 | 0 | 0 | 0 |
| Matsya Purāṇa | 290/291 | 1 | 1 | 0 | 6 |
| Garuḍa Purāṇa | 318/318 | 3 | 0 | 0 | 2 |
| Brahmāṇḍa Purāṇa | 156/156 | 4 | 0 | 0 | 9 |
| Śiva Purāṇa | 457/457 | 12 | 0 | 0 | 8 |
| Devībhāgavata Purāṇa | 318/318 | 12 | 0 | 0 | 4 |

The catalogued commentary leads come from the Pramāṇa catalogue pages and are recorded in `Scriptures/Data/purana-commentary-inventory.json`. They are shown on each work page as inventory leads, explicitly marked as not published/digitised here; they are not rendered as empty commentary editions and no text is reconstructed for them.

## Imported Sanskrit commentary witnesses

Data files are under `Scriptures/Data/PuranaCommentaries/<work>/<id>.json.gz`.

- **Bhāgavata Purāṇa — 37 witnesses**: Śrīdhara (Bhāvārthadīpikā), Vīrarāghava (Bhāgavatacandracandrikā), Vijayadhvaja (Padaratnāvalī), Viśvanātha Cakravartin (Sārārthadarśinī), Madhva (Bhāgavatatātparyanirṇaya), Vallabha (Subodhinī), Jīva Gosvāmī (Kramasandarbha, Bṛhatkramasandarbha, Laghuvaiṣṇavatoṣaṇī), Sanātana Gosvāmī (Bṛhadvaiṣṇavatoṣaṇī, Digdarśinī), Gaṅgāsahāya (Anvitārthaprakāśikā), Satyadharmatīrtha (Bhāgavataṭippanī), Vaṃśīdhara (Bhāvārthadīpikāprakāśa), Yādavārya (Bhāgavataprakāśikā), Śukadeva (Siddhāntapradīpa), Giridhara (Bālaprabodhinī), Tāmraparṇī-Ānandatīrtha (Prameyacandrikā), Sumanorañjinī, Vaṃśapallī-Śrīnivāsatīrtha, Baladeva Vidyābhūṣaṇa (Vaiṣṇavānandinī), Satyābhinavatīrtha (Durghaṭabhāvadīpikā), Chalārīśeṣa, Śrīnātha Cakravartin (Caitanyamatamañjuṣā), Nārāyaṇabhaṭṭa (Śrīrasikāhlādinī), Liṅgerī-Śrīnivāsa, Śrīsudarśanasūri, Vyāsatattvajña (Mandanandinī), Caṭṭījanārdana, Hemādri (Kaivalyadīpikā), Nīlakaṇṭha (Nīlakaṇṭhī), Pāṅgharī-Śrīnivāsa (Virodhoddhāra), Prabodhānanda Sarasvatī (Śrutistutivyākhyā), Śrīdharānuyāyinī, Madhusūdana Sarasvatī (Paramahaṃsapriyā), Śrīnivāsa (Catuḥślokībhāṣya), and Vāmanapaṇḍita (Śrutikalpalatā). Each preserves its available chapter coverage; partial witnesses leave explicit coverage notes on uncovered chapters.
- **Viṣṇu Purāṇa — 3 witnesses**: Śrīdhara (Ātmaprakāśa), Viṣṇucitta (Viṣṇucittīyavyākhyā), Ratnagarbha (Vaiṣṇavakūṭacandrikā; partial OCR witness, 92 mapped chapters with remaining coverage gaps disclosed).
- **Liṅga Purāṇa — 1 witness**: Gaṇeśa Ballāla Nāṭu (Śivatoṣiṇī; 149 chapters covered).
- **Skanda Purāṇa — 1 witness**: Rāmānanda (Kāśīkhaṇḍaṭīkā; Kāśī-khaṇḍa chapters 76–100).
- Existing `radhakrishna` (Sudhīsudhā) catalog route remains a source-search route pending a clean typed separation of the TTD OCR scan; its text was not substituted with OCR.

**Devībhāgavata specifically:** the requested Nīlakaṇṭha commentary is Bhaṭṭa Nīlakaṇṭha Śaiva's *Tilaka*. It is listed in the Pramāṇa inventory along with the other Devībhāgavata commentaries (Śrīdharācārya, Svāmin Miśra, Rāmeśvara Śāstrin), but Pramāṇa marks all four as **not yet digitised**. The Devībhāgavata work page therefore exposes the 318-chapter root Sanskrit reader and lists the four commentary leads as unavailable witnesses; no Sanskrit commentary has been invented for it.

## Disclosed source gaps

| Gap | Reason kept visible |
|---|---|
| Mārkaṇḍeya 135–137 | No verified local Sanskrit Wikisource chapter text; printed Jībānanda scan links are source leads only. |
| Agni 369 | Pinned Wikisource revision 48042 duplicates chapter 368 in both body and colophon. |
| Brahmavaivarta Kṛṣṇajanmakhaṇḍa 7 | Pinned Wikisource revision 122498 contains only a header/empty poem; no alternate canonical page was found. |
| Liṅga Pūrvabhāga 32 | Pinned Wikisource revision 45735 duplicates chapter 31 in body and colophon. |
| Skanda Ambikā-khaṇḍa 184 | The range title names chapters 181–184, but the pinned local file ends at 183.70; otherwise the range pages were split into 184 chapter routes (181–183 available). |
| Matsya 277 | The pinned Wikisource page contains only an empty poem/template and a category link, with no chapter text. |

## Purāṇa navigation and work-page improvements (2027-01-01)

- The home-page Purāṇa list is grouped in the traditional order: **Sāttvika (Vaiṣṇava)** — Bhāgavata, Viṣṇu, Garuḍa, Padma, Nāradīya, Varāha; **Rājasic** — Brahma, Vāyu, Brahmāṇḍa, Brahmavaivarta, Mārkaṇḍeya, Bhaviṣya, Vāmana; **Tāmasic** — Matsya, Kūrma, Liṅga, Śiva, Skanda, Agni; and **Śākta** — Devībhāgavata.
- Every Purāṇa work page now uses the Brahma Sūtra-style paired list: root `English | Sanskrit` and, where commentaries exist, bhāṣya rows paired `English | Sanskrit` with sakta-style grouping by school. Bhāgavata groups are Advaita, Viśiṣṭādvaita, Dvaita, Śuddhādvaita, Gauḍīya Vaiṣṇava, and Other; Viṣṇu uses Advaita/Smārta and Viśiṣṭādvaita; Liṅga and Skanda use Śaiva.
- Sanskrit root and bhāṣya links now open **contents-only** pages. Clicking a chapter opens only that one chapter: root chapter pages show only the Sanskrit root, while bhāṣya chapter pages under `sanskrit-with-<id>-bhashya/chapter-<n>/` show only that chapter's bhāṣya. Brahma Purāṇa also has dedicated Sanskrit-only chapter routes under `brahma-purana/sanskrit-text/chapter-<n>/`, separate from its aligned English reader.
- Build-time pruning removes Wikisource snapshots that no generated page loads and omits build-only source data from the public asset tree; the generated site is kept below the GitHub Pages 1 GB limit.

## Build-time and source tooling

- `Code/Maintenance/build_purana_chapter_index.py` rebuilds `Scriptures/Data/purana-chapter-index.json`.
- `Code/Maintenance/purana_chapter_sources.py` cleans pinned Wikisource source files and extracts chapter sections/range chapters for static pages.
- `Code/Maintenance/import_purana_commentaries.py` imports the Devanagari commentary blocks into compressed JSON witnesses.
- `Code/Maintenance/import_purana_commentary_inventory.py` records the Pramāṇa commentary inventory and un-digitised leads.
- `Code/Maintenance/update_purana_commentary_catalog.py` updates the catalog entries.
- `Code/Checks/verify-purana-chapter-readers.py` validates chapter routes, source-gap pages, and commentary renderers.

## Validation

- `python3 Code/Checks/verify-library-work-templates.py` — passed for all work pages and edition templates after the Purāṇa additions.
- `python3 Code/Checks/verify-purana-chapter-readers.py` — validates all 20 chapter readers and every generated chapter route.
- `python3 Code/build_site.py` — produces the static chapter routes and commentary edition pages from the committed source data.
