# Purāṇa section completion record

## Scope delivered

All twenty home-page Purāṇas now have:

- a source-pinned Sanskrit chapter index (`Scriptures/Data/purana-chapter-index.json`) built from the existing Wikisource manifests and source additions;
- static, crawlable chapter pages at `/pages/library-work/<work>/chapter-<n>/`, including division and native chapter labels;
- visible source-gap pages wherever the pinned witness lacks a chapter;
- complete source-based division coverage, including the four Parvans of Bhaviṣya Purāṇa (Brāhma, Madhyama, Pratisarga and Uttara), the three Khaṇḍas of Garuḍa Purāṇa (Ācāra, Preta and Brahma), the twelve Skandhas of Bhāgavata and Devībhāgavata, and the 26 divisions and 1920 chapters (1919 available + 1 disclosed gap) of Skanda Purāṇa;
- imported Sanskrit commentaries only where the local Devanāgarī witness covers a complete work or complete named division, with incomplete witnesses omitted rather than padded out or invented.

No English translation was invented for the Purāṇas that do not yet have a reviewed translation. Brahma Purāṇa retains its full Sanskrit/IAST/English/word-for-word chapter reader; the remaining Purāṇas currently expose the full Sanskrit root text and their commentaries.

## Chapter and commentary inventory

| Purāṇa | Sanskrit chapters | Divisions | Source gaps | Published Sanskrit commentary witnesses |
|---|---:|---:|---:|---:|
| Brahma Purāṇa | 246/246 | 1 | 0 | 0 |
| Padma Purāṇa | 693/693 | 7 | 0 | 0 |
| Viṣṇu Purāṇa | 126/126 | 6 | 0 | 2 |
| Vāyu Purāṇa | 111/111 | 2 | 0 | 0 |
| Bhāgavata Purāṇa | 335/335 | 12 | 0 | 23 |
| Nāradīya Purāṇa | 207/207 | 2 | 0 | 0 |
| Mārkaṇḍeya Purāṇa | 134/137 | 1 | 3 | 0 |
| Agni Purāṇa | 382/383 | 1 | 1 | 0 |
| Bhaviṣya Purāṇa | 585/585 | 9 | 0 | 0 |
| Brahmavaivarta Purāṇa | 275/276 | 4 | 1 | 0 |
| Liṅga Purāṇa | 162/163 | 2 | 1 | 1 |
| Varāha Purāṇa | 218/218 | 1 | 0 | 0 |
| Skanda Purāṇa | 1919/1920 | 26 | 1 | 0 |
| Vāmana Purāṇa | 96/96 | 1 | 0 | 0 |
| Kūrma Purāṇa | 99/99 | 2 | 0 | 0 |
| Matsya Purāṇa | 290/291 | 1 | 1 | 0 |
| Garuḍa Purāṇa | 318/318 | 3 | 0 | 0 |
| Brahmāṇḍa Purāṇa | 156/156 | 4 | 0 | 0 |
| Śiva Purāṇa | 457/457 | 12 | 0 | 0 |
| Devībhāgavata Purāṇa | 318/318 | 12 | 0 | 0 |

A Sanskrit commentary witness is published when it covers a complete named division or at least 40% of the work's available chapters. Highly partial fragments and undigitised commentary leads are omitted; no commentary is invented or padded out.

## Published Sanskrit commentary witnesses

Data files are under `Scriptures/Data/PuranaCommentaries/<work>/<id>.json.gz`; shared verse-level root texts are under `Scriptures/Data/PuranaCommentaryVerses/<work>.json.gz`. Commentary chapter pages render each root verse/block in a grey śloka panel with that unit's bhāṣya underneath; verses not covered by the witness are disclosed with a source gap.

- **Bhāgavata Purāṇa — 23 witnesses**: complete-book or near-complete witnesses Śrīdhara (Bhāvārthadīpikā), Vīrarāghava (Bhāgavatacandracandrikā), Gaṅgāsahāya (Anvitārthaprakāśikā), Viśvanātha Cakravartin (Sārārthadarśinī), Vijayadhvaja Tīrtha (Padaratnāvalī, 331 chapters), Jīva Gosvāmī (Kramasandarbha, 330 chapters), Madhva (Bhāgavatatātparyanirṇaya, 213 chapters), Satyadharmatīrtha (Bhāgavataṭippanī, 177 chapters), Satyābhinavatīrtha (Durghaṭabhāvadīpikā, 147 chapters), Vaṃśīdhara (Bhāvārthadīpikāprakāśa, 147 chapters), Śrīnātha Cakravartin (Caitanyamatamañjuṣā, 139 chapters), Śrīsudarśanasūri (Bhāgavatavyākhyā, 132 chapters), and Yādavārya (Bhāgavataprakāśikā, 125 chapters); complete-division witnesses for Skandha 1 (Śukadeva, Siddhāntapradīpa; Baladeva Vidyābhūṣaṇa, Vaiṣṇavānandinī), Skandha 6 (Caṭṭījanārdana, Caṭṭīvyākhyā), Skandha 7 (Vyāsatattvajña, Mandanandinī), Skandha 8 (Liṅgerī-Śrīnivāsa, Bhāgavataṭippanī), Skandhas 8–9 (Chalārīśeṣa, Bhāgavataṭippanī), Skandha 10 (Jīva Gosvāmī, Laghuvaiṣṇavatoṣaṇī; Sanātana Gosvāmī, Bṛhadvaiṣṇavatoṣaṇī), Skandha 11 (Vaṃśapallī-Śrīnivāsatīrtha, Bhāgavataṭippanī), and Skandha 12 (Giridhara Gosvāmī, Bālaprabodhinī).
- **Viṣṇu Purāṇa — 2 witnesses**: Śrīdhara (Ātmaprakāśa) and Viṣṇucitta (Viṣṇucittīyavyākhyā), each covering the complete work.
- **Liṅga Purāṇa — 1 witness**: Gaṇeśa Ballāla Nāṭu (Śivatoṣiṇī, 149 chapters).
- No substantial structured Sanskrit commentary witness is currently published for the remaining sixteen Purāṇas. Their work pages show only the root text and no empty Bhāṣyas list.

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

- The home-page Purāṇa list uses the traditional order without category labels and runs across rows in a three-column grid, so the first row is Bhāgavata, Viṣṇu, Garuḍa: Bhāgavata, Viṣṇu, Garuḍa, Padma, Nāradīya, Varāha; Brahma, Vāyu, Brahmāṇḍa, Brahmavaivarta, Mārkaṇḍeya, Bhaviṣya, Vāmana; Matsya, Kūrma, Liṅga, Śiva, Skanda, Agni; Devībhāgavata. Every entry links to its page on this site.
- Every Purāṇa work page uses the Brahma Sūtra-style paired list: root `English | Sanskrit` and, where complete commentaries are published, bhāṣya rows paired `English | Sanskrit` grouped by school. Bhāgavata groups are Advaita, Viśiṣṭādvaita, Dvaita, and Gauḍīya Vaiṣṇava; Viṣṇu uses Advaita / Smārta and Viśiṣṭādvaita. Works without a complete published commentary have no Bhāṣyas section.
- Work pages no longer show commentary-inventory or undigitised-lead panels, and public Purāṇa pages carry no Wikisource or other external source-site links or credits.
- Sanskrit root and bhāṣya links open **contents-only** pages. Clicking a chapter opens only that one chapter: root chapter pages show only the Sanskrit root as formatted śloka blocks with line breaks and spaced daṇḍas; bhāṣya chapter pages under `sanskrit-with-<id>-bhashya/chapter-<n>/` show each root verse/block in a grey panel with its bhāṣya underneath. Brahma Purāṇa also has dedicated Sanskrit-only chapter routes under `brahma-purana/sanskrit-text/chapter-<n>/`, separate from its aligned English reader.
- Build-time pruning removes unreferenced local Sanskrit snapshots and omits build-only source data from the public asset tree; the generated site is kept below the GitHub Pages 1 GB limit.

## Build-time and source tooling

- `Code/Maintenance/build_purana_chapter_index.py` rebuilds `Scriptures/Data/purana-chapter-index.json`.
- `Code/Maintenance/purana_chapter_sources.py` cleans pinned Wikisource source files and extracts chapter sections/range chapters for static pages.
- `Code/Maintenance/import_purana_commentaries.py` imports Devanagari commentary blocks into compressed JSON witnesses with verse-level root+bhāṣya units; only substantial witnesses (complete division or at least 40% chapter coverage) are catalogued and published.
- `Code/Maintenance/update_purana_commentary_catalog.py` updates the catalog entries.
- `Code/Checks/verify-purana-chapter-readers.py` validates chapter routes, source-gap pages, and commentary renderers.

## Validation

- `python3 Code/Checks/verify-library-work-templates.py` — passed for all work pages and edition templates after the Purāṇa additions.
- `python3 Code/Checks/verify-purana-chapter-readers.py` — validates all 20 chapter readers and every generated chapter route.
- `python3 Code/build_site.py` — produces the static chapter routes and commentary edition pages from the committed source data.

## English chapter names for the seven titled-outline gaps (2027-01-02)

- Filled the English chapter outlines for the seven Purāṇas whose catalog outlines had no Wisdomlib-style chapter names: Vāyu (111), Bhaviṣya (585), Brahmavaivarta (276), Varāha (218), Vāmana (96), Kūrma (99), and Matsya (291) — 1,676 named chapters total.
- Titles for Vāyu, Varāha, Vāmana, Kūrma, and Matsya were checked against the published AITM/Parimal English chapter headings where available and against the Sanskrit chapter colophons; titles for Brahmavaivarta were checked against the Nagar translation headings and Sanskrit colophons. Bhaviṣya's 585 titles were derived from the Sanskrit chapter topics/colophons, with narrative chapters (especially Pratisargaparvan) titled from their Sanskrit contents.
- Bhaviṣya's English outline now exposes all nine source divisions — Brāhmaparvan; Madhyamaparvan Bhāgas 1–3; Pratisargaparvan Khaṇḍas 1–4; and Uttaraparvan — instead of two count-only divisions and two empty placeholders.
- The curated titles live in `Scriptures/Data/purana-english-chapter-titles.json` and are installed into the catalog by `Code/Maintenance/sync_purana_english_chapter_titles.py`. No English translation text was invented; the English edition pages remain template/contents pages alongside the source-backed Sanskrit chapter readers.
- `Code/Checks/verify-library-work-templates.py` now checks that these seven works expose the expected number of named `Chapter N - Title` units with no generic `Chapter N` labels remaining.
