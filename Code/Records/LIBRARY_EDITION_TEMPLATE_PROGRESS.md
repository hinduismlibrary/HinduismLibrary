# Library edition-template progress

## Upaniṣad commentary expansion (2027-01-02, second batch)

Twenty-five additional source-bounded Upaniṣad commentary routes (194 chapter files) were added from six pinned CC0 Internet Archive OCR witnesses:

- **Upanishad Brahmayogin, Vivaraṇa:** ten principal-Upaniṣad routes (Īśa, Kena, Kaṭha, Praśna, Muṇḍaka, Māṇḍūkya, Taittirīya, Aitareya, Chāndogya, Bṛhadāraṇyaka) from *Upanishatsamgrahaḥ Part 1* (Ratna Publications, 2003 reprint), plus Śvetāśvatara (6 adhyāyas) from the 1925 Adyar *Śaiva Upaniṣads*.
- **Raṅgarāmānuja, Prakāśikā:** Muṇḍaka (6 Khaṇḍas, Anandāśrama 62), Chāndogya (8 adhyāyas, Anandāśrama Press 1910), and Bṛhadāraṇyaka (6 adhyāyas, Anandāśrama 64).
- **Kūranārāyaṇa, Prakāśikā:** Īśa (18 mantras) and Māṇḍūkya (12 mantras), Anandāśrama 62.
- **Gopālānanda Svāmin, Bhāṣya:** nine complete routes (Īśa, Kena, Kaṭha, Praśna, Muṇḍaka, Māṇḍūkya, Taittirīya, Aitareya, Chāndogya) from the Iśādi-daśopaniṣad OCR witness.

The six new manifest families pin item URLs and source SHA-256 values; `Code/Maintenance/import_upanishad_commentaries_ia.py` reproduces the contiguous line splits and page-furniture cleaning. Source-quality notes remain in manifests only; no visible quality/provenance blocks were added. Scope disclosures are explicit: Brahmayogin's Aitareya covers source adhyāyas 4–6 only (mapped to adhyāyas 1–3); Raṅgarāmānuja's Bṛhadāraṇyaka OCR lacks 6.1.1–6.1.2; Brahmayogin's Māṇḍūkya and Kūranārāyaṇa's Māṇḍūkya retain post-Mantra-12 material on the Mantra 12 page. Raṅgarāmānuja's Taittirīya (missing Śikṣāvallī), Gopālānanda's truncated Bṛhadāraṇyaka, and Brahmayogin's partial Maitrāyaṇīya were not published as complete.

All 13 Upaniṣad work pages share the school grouping **Advaita**, **Viśiṣṭādvaita**, and **Dvaita** where present, now with `kuranarayana` and `gopalananda` added to Viśiṣṭādvaita. The five previously missing principal Madhva catalog entries (Īśa, Kaṭha, Taittirīya, Aitareya, Bṛhadāraṇyaka) were added as index-listed search-only entries only; no Madhva route claims local text. The build generates 143 work pages, 524 edition templates, and 58,401 linked unit-template instances; `verify-library-work-templates.py` passes with 50,553 validated unit-template instances, and `validate_ramatirtha_brahmayogin_upanishad_comments.py` validates all 32 imported commentary routes, 231 chapter files, 13 group sets, and scope/gap records. Under the current shared Sanskrit outlines, 392 of 464 Upaniṣad Sanskrit edition units have pinned local text; the remaining 72 units are the ten Madhva index-listed routes.

## Upaniṣad commentary update (2027-01-02)

Seven complete source-bounded Sanskrit commentary routes were added across six Upaniṣads:

- **Kena:** Raṅgarāmānuja's Bhāṣya (4 Khaṇḍas), Sanskrit Wikisource unproofread OCR.
- **Kaṭha:** Raṅgarāmānuja's Bhāṣya (6 Vallīs), Sanskrit Wikisource unproofread OCR.
- **Praśna:** Raṅgarāmānuja's Prakāśikā (6 Praśnas), Sanskrit Wikisource plus the missing printed page 1 transcribed from a CC0 Internet Archive scan of the same 1951 edition; the edition's Tippani is retained and noted.
- **Śvetāśvatara:** Raṅgarāmānuja's Prakāśikā with Vīrarāghava's Pariṣkāra (6 Adhyāyas), Sanskrit Wikisource pp. 96–170; the combined layers are identified in the source note.
- **Kauṣītaki:** Raṅgarāmānuja's Prakāśikā with Vīrarāghava's Pariṣkāra (4 Adhyāyas), Sanskrit Wikisource pp. 194–270, and Upanishad Brahmayogin's Vivaraṇa (4 Adhyāyas), 1921 Adyar OCR.
- **Maitrāyaṇīya:** Rāmatīrtha's Dīpikā (7 Prapāṭhakas), OCR of Cowell's printed edition; the appended Anubhūtiprakāśa is excluded.

The Upaniṣad work pages now group commentaries by **Advaita**, **Viśiṣṭādvaita**, and **Dvaita** where present; Kena, Kaṭha, Praśna, Śvetāśvatara, Kauṣītaki, and Maitrāyaṇīya all have paired commentary rows. Source-quality and license metadata remain in the route manifests but are not displayed on the commentary contents pages. Source files, revision IDs, per-chapter SHA-256 values, chapter mappings, and generated reader targets are checked by `python3 Code/Checks/validate_ramatirtha_brahmayogin_upanishad_comments.py`, and the shared template check passes with 143 work pages, 464 edition templates, and 49,108 unit-template instances.

All seven new witnesses are explicitly marked unproofread OCR/transcriptions; source readings are not silently corrected. The five Madhva Upaniṣad commentary routes (Kena, Praśna, Muṇḍaka, Māṇḍūkya, Chāndogya) remain source gaps under `MADHVA_UPANISAD_SOURCE_AUDIT.md` because no compatible complete Sanskrit transcription was found; no text was invented from translations.

## Purāṇa section update (2027-01-01)

All twenty Purāṇas now have source-backed full chapter indexes and static chapter readers. The index preserves divisions, native chapter labels, and explicit source gaps; Skanda's Ambikā range pages are split into chapter routes, and Bhaviṣya/Garuḍa retain all four/two-plus-one Parvan/Khaṇḍa recensions. Twenty-six substantial Sanskrit commentary witnesses are published: twenty-three for Bhāgavata, two for Viṣṇu, and one for Liṅga; highly partial fragments and commentary-inventory leads are omitted, and other Purāṇas show no Bhāṣyas section. See `PURANA_SECTION_COMPLETION.md` for counts, gaps, and validation results.

The Purāṇa catalog appears on the homepage in traditional order (Bhāgavata, Viṣṇu, Garuḍa, Padma, Nāradīya, Varāha, Brahma, Vāyu, Brahmāṇḍa, Brahmavaivarta, Mārkaṇḍeya, Bhaviṣya, Vāmana, Matsya, Kūrma, Liṅga, Śiva, Skanda, Agni, Devībhāgavata) with no category labels, and every entry links to its own page on this site. Purāṇa work pages use the paired `English | Sanskrit` vertical-bar format for root texts and school-grouped substantial bhāṣyas. Sanskrit root and bhāṣya routes are contents-only, with one chapter per page; root chapter pages format Sanskrit as śloka blocks with line breaks and spaced daṇḍas, bhāṣya chapter pages pair each root verse/block in grey with its bhāṣya underneath, and Brahma Purāṇa has separate Sanskrit-only chapter routes. The homepage uses a row-major three-column Purāṇa grid whose first row is Bhāgavata, Viṣṇu, Garuḍa. Public Purāṇa pages contain no external source-site links.

All Smṛti work pages now use the same paired `English | Sanskrit` vertical-bar format: each root row stacks the English translation above the Sanskrit text, and every catalogued bhāṣya row stacks its English edition above its Sanskrit edition. Works without a catalogued bhāṣya show only the paired root section. The Smṛti English-translation chapter readers keep the stacked Devanāgarī, IAST, English, and word-for-word layout. Devala Smṛti's completed reader files now use the catalogue id `devala-smriti`, so its translation is reachable from the paired work page.

All 13 Upaniṣad work pages now use the same paired `English | Sanskrit` vertical-bar format: each root row stacks the English translation above the Sanskrit text, and every catalogued bhāṣya row stacks its English edition above its Sanskrit edition. Upaniṣad bhāṣya rows are grouped by school (Advaita, Viśiṣṭādvaita, and Dvaita where present); all 13 works now have at least one catalogued commentary route.

Scope: add a work page, English translation template, Devanāgarī-only Sanskrit reader, named commentary choices where a text witness was identified, and an expandable contents map for every text from Prasthānatrayī downward.

## Sanskrit reader update

Sanskrit edition chapter links now open sourced text rather than blank slots. The local reader includes the 30 Advaita source records, Gītā base text and Śrīdhara commentary, the available Upaniṣad text and Śaṅkara-bhāṣya witnesses, Śrīdhara material for the Bhāgavata and Viṣṇu Purāṇas, the Mārkaṇḍeya Purāṇa chapter witnesses, Manu chapters, and Brahma-sūtra pāda witnesses. Sanskrit Wikisource snapshots are pinned by revision ID and local SHA-256 with source links. Other edition units use a live Sanskrit Wikisource search when opened; if it cannot identify a matching edition, the page shows source/search links instead of inventing text. This lookup needs an internet connection, and source coverage is not complete for every work or commentary. The Mahābhārata and Rāmāyaṇa retain their specified critical-edition sources and do not load an alternate recension.

Thirteen source-backed commentary choices were added: five Brahma-sūtra subcommentaries (Bhāmatī, Ratnaprabhā, Nyāya-nirṇaya, Kalpataru, Parimala); three Gītā commentaries (Abhinavagupta, Baladeva Vidyābhūṣaṇa, Viśvanātha Cakravartin); three Bhāgavata commentaries (Vīrarāghava, Vijayadhvaja Tīrtha, Rādhākṛṣṇa); and two Viṣṇu Purāṇa commentaries (Śrīdhara Svāmī, Viṣṇucitta). These are source-backed additions, not a claim that every commentary has been catalogued.

Coverage is source-based and varies by work. The newly wired lookup does not establish that every listed work or commentary has a full digital Sanskrit witness. The English translation and English-bhāṣya unit templates remain separate from this Sanskrit reader change.

## Reader parity and local loading

All 168 Sanskrit edition routes use the same contents outline as their English counterpart, and all 19,717 Sanskrit contents links resolve to an on-page source block. Identical pinned source files share one block, so 80 routes have fewer blocks than contents entries; those entries can lead to the same full-work or grouped source. The local-text loader resolves assets relative to its script URL, so project paths such as `/HinduismLibrary/` work after deployment. A later shared `docs-design.css` code-sample rule was tinting Sanskrit `<pre>` blocks; the Sanskrit exception now restores the reader background, and the responsive release check verifies it.

Coverage limits remain visible here: 74 routes use a live Wikisource loader, which depends on the source page being available; the Mahābhārata and Rāmāyaṇa currently show their critical-edition source links without embedding the full text. Bṛhaspati is scoped to the reconstructed Vyavahāra-kāṇḍa and its 29 chapter divisions. Some English editions remain templates and some listed works lack a complete digital Sanskrit witness; this parity update does not claim that every bhāṣya or full text is present.

**Validation:** `python Code/Checks/verify-library-work-templates.py` passes with 109 work pages, 336 edition routes (168 English and 168 Sanskrit), and 39,434 linked contents entries.

**Catalog:** 109 texts across seven groups. The homepage routes to 79 non-Advaita works; the 30 Advaita treatises and stotrams route from their existing index. Each work landing page has one Sanskrit counterpart for its English translation and each catalogued commentary. Sanskrit edition titles and navigation labels are fully in Devanāgarī. The generated build contains 168 English edition routes, 168 Sanskrit edition routes, and 39,434 linked contents entries. Sanskrit units now contain local text, a direct source loader, a source-search fallback, or a critical-edition source link.

| # | Group | Text | Work page | Contents map status | Unit templates | Edition choices |
|---:|---|---|---|---|---:|---|
| 1 | Prasthānatrayī — Vedānta | Brahma Sūtras | [`brahma-sutras`](/advaita/pages/library-work/brahma-sutras/) | edition-sourced | 16 | English + Sanskrit; 10 identified Bhāṣya/commentary template(s) |
| 2 | Prasthānatrayī — Vedānta | Bhagavad Gītā | [`bhagavad-gita`](/advaita/pages/library-work/bhagavad-gita/) | local-edition-sourced | 18 | English + Sanskrit; 14 identified Bhāṣya/commentary template(s) |
| 3 | Upaniṣads | Īśa Upaniṣad | [`isa-upanisad`](/advaita/pages/library-work/isa-upanisad/) | edition-sourced | 18 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 4 | Upaniṣads | Kena Upaniṣad | [`kena-upanisad`](/advaita/pages/library-work/kena-upanisad/) | edition-sourced | 34 | English + Sanskrit; 3 identified Bhāṣya/commentary template(s) |
| 5 | Upaniṣads | Kaṭha Upaniṣad | [`katha-upanisad`](/advaita/pages/library-work/katha-upanisad/) | edition-sourced | 6 | English + Sanskrit; 2 identified Bhāṣya/commentary template(s) |
| 6 | Upaniṣads | Praśna Upaniṣad | [`prasna-upanisad`](/advaita/pages/library-work/prasna-upanisad/) | edition-outline-needs-review | 6 | English + Sanskrit; 3 identified Bhāṣya/commentary template(s) |
| 7 | Upaniṣads | Muṇḍaka Upaniṣad | [`mundaka-upanisad`](/advaita/pages/library-work/mundaka-upanisad/) | edition-sourced | 6 | English + Sanskrit; 2 identified Bhāṣya/commentary template(s) |
| 8 | Upaniṣads | Māṇḍūkya Upaniṣad | [`mandukya-upanisad`](/advaita/pages/library-work/mandukya-upanisad/) | edition-sourced | 12 | English + Sanskrit; 2 identified Bhāṣya/commentary template(s) |
| 9 | Upaniṣads | Taittirīya Upaniṣad | [`taittiriya-upanisad`](/advaita/pages/library-work/taittiriya-upanisad/) | edition-sourced | 3 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 10 | Upaniṣads | Aitareya Upaniṣad | [`aitareya-upanisad`](/advaita/pages/library-work/aitareya-upanisad/) | edition-outline-needs-review | 3 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 11 | Upaniṣads | Chāndogya Upaniṣad | [`chandogya-upanisad`](/advaita/pages/library-work/chandogya-upanisad/) | edition-sourced | 154 | English + Sanskrit; 2 identified Bhāṣya/commentary template(s) |
| 12 | Upaniṣads | Bṛhadāraṇyaka Upaniṣad | [`brhadaranyaka-upanisad`](/advaita/pages/library-work/brhadaranyaka-upanisad/) | edition-sourced | 47 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 13 | Upaniṣads | Śvetāśvatara Upaniṣad | [`svetasvatara-upanisad`](/advaita/pages/library-work/svetasvatara-upanisad/) | edition-outline-needs-review | 6 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 14 | Upaniṣads | Kauṣītaki Upaniṣad | [`kausitaki-upanisad`](/advaita/pages/library-work/kausitaki-upanisad/) | edition-outline-needs-review | 4 | English + Sanskrit; 2 identified Bhāṣya/commentary template(s) |
| 15 | Upaniṣads | Maitrāyaṇīya Upaniṣad | [`maitrayaniya-upanisad`](/advaita/pages/library-work/maitrayaniya-upanisad/) | edition-outline-needs-review | 7 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 16 | Itihāsas | Mahābhārata | [`mahabharata`](/advaita/pages/library-work/mahabharata/) | critical-edition-sourced | 1995 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 17 | Itihāsas | Rāmāyaṇa | [`ramayana`](/advaita/pages/library-work/ramayana/) | critical-edition-sourced | 606 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 18 | Purāṇas | Brahma Purāṇa | [`brahma-purana`](/advaita/pages/library-work/brahma-purana/) | abridged-source | 37 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 19 | Purāṇas | Padma Purāṇa | [`padma-purana`](/advaita/pages/library-work/padma-purana/) | source-range-needs-audit | 676 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 20 | Purāṇas | Viṣṇu Purāṇa | [`visnu-purana`](/advaita/pages/library-work/visnu-purana/) | local-edition-sourced | 126 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 21 | Purāṇas | Vāyu Purāṇa | [`vayu-purana`](/advaita/pages/library-work/vayu-purana/) | edition-sourced | 111 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 22 | Purāṇas | Bhāgavata Purāṇa | [`bhagavata-purana`](/advaita/pages/library-work/bhagavata-purana/) | local-edition-sourced | 335 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 23 | Purāṇas | Nāradīya Purāṇa | [`naradiya-purana`](/advaita/pages/library-work/naradiya-purana/) | abridged-source | 28 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 24 | Purāṇas | Mārkaṇḍeya Purāṇa | [`markandeya-purana`](/advaita/pages/library-work/markandeya-purana/) | edition-sourced | 137 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 25 | Purāṇas | Agni Purāṇa | [`agni-purana`](/advaita/pages/library-work/agni-purana/) | source-range-needs-audit | 382 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 26 | Purāṇas | Bhaviṣya Purāṇa | [`bhavisya-purana`](/advaita/pages/library-work/bhavisya-purana/) | partial-local-edition | 311 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 27 | Purāṇas | Brahmavaivarta Purāṇa | [`brahmavaivarta-purana`](/advaita/pages/library-work/brahmavaivarta-purana/) | partial-source | 4 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 28 | Purāṇas | Liṅga Purāṇa | [`linga-purana`](/advaita/pages/library-work/linga-purana/) | source-range-needs-audit | 163 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 29 | Purāṇas | Varāha Purāṇa | [`varaha-purana`](/advaita/pages/library-work/varaha-purana/) | edition-sourced | 218 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 30 | Purāṇas | Skanda Purāṇa | [`skanda-purana`](/advaita/pages/library-work/skanda-purana/) | partial-source | 7 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 31 | Purāṇas | Vāmana Purāṇa | [`vamana-purana`](/advaita/pages/library-work/vamana-purana/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 32 | Purāṇas | Kūrma Purāṇa | [`kurma-purana`](/advaita/pages/library-work/kurma-purana/) | edition-sourced | 99 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 33 | Purāṇas | Matsya Purāṇa | [`matsya-purana`](/advaita/pages/library-work/matsya-purana/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 34 | Purāṇas | Garuḍa Purāṇa | [`garuda-purana`](/advaita/pages/library-work/garuda-purana/) | abridged-source | 40 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 35 | Purāṇas | Brahmāṇḍa Purāṇa | [`brahmanda-purana`](/advaita/pages/library-work/brahmanda-purana/) | source-range-needs-audit | 121 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 36 | Purāṇas | Śiva Purāṇa | [`siva-purana`](/advaita/pages/library-work/siva-purana/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 37 | Purāṇas | Devībhāgavata Purāṇa | [`devibhagavata-purana`](/advaita/pages/library-work/devibhagavata-purana/) | partial-source | 12 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 38 | Smṛtis | Manu | [`manu`](/advaita/pages/library-work/manu/) | edition-sourced | 12 | English + Sanskrit; 2 identified Bhāṣya/commentary template(s) |
| 39 | Smṛtis | Aṅgiras | [`angiras`](/advaita/pages/library-work/angiras/) | edition-sourced | 14 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 40 | Smṛtis | Vyāsa | [`vyasa`](/advaita/pages/library-work/vyasa/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 41 | Smṛtis | Gautama | [`gautama`](/advaita/pages/library-work/gautama/) | edition-sourced | 28 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 42 | Smṛtis | Atri | [`atri`](/advaita/pages/library-work/atri/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 43 | Smṛtis | Uśanas | [`usanas`](/advaita/pages/library-work/usanas/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 44 | Smṛtis | Yama | [`yama`](/advaita/pages/library-work/yama/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 45 | Smṛtis | Vasiṣṭha | [`vasistha`](/advaita/pages/library-work/vasistha/) | edition-sourced | 30 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 46 | Smṛtis | Dakṣa | [`daksa`](/advaita/pages/library-work/daksa/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 47 | Smṛtis | Saṃvarta | [`samvarta`](/advaita/pages/library-work/samvarta/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 48 | Smṛtis | Śātātapa | [`satatapa`](/advaita/pages/library-work/satatapa/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 49 | Smṛtis | Parāśara | [`parasara`](/advaita/pages/library-work/parasara/) | edition-sourced | 12 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 50 | Smṛtis | Viṣṇu | [`visnu`](/advaita/pages/library-work/visnu/) | edition-sourced | 100 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 51 | Smṛtis | Āpastamba | [`apastamba`](/advaita/pages/library-work/apastamba/) | edition-outline-needs-review | 3 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 52 | Smṛtis | Hārīta | [`harita`](/advaita/pages/library-work/harita/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 53 | Smṛtis | Śaṅkha | [`sankha`](/advaita/pages/library-work/sankha/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 54 | Smṛtis | Kātyāyana | [`katyayana`](/advaita/pages/library-work/katyayana/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 55 | Smṛtis | Bṛhaspati | [`brhaspati`](/advaita/pages/library-work/brhaspati/) | reconstructed Vyavahāra-kāṇḍa | 29 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 56 | Smṛtis | Pracetas | [`pracetas`](/advaita/pages/library-work/pracetas/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 57 | Smṛtis | Nārada | [`narada`](/advaita/pages/library-work/narada/) | edition-sourced | 23 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 58 | Smṛtis | Yogī | [`yogi`](/advaita/pages/library-work/yogi/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 59 | Smṛtis | Baudhāyana | [`baudhayana`](/advaita/pages/library-work/baudhayana/) | edition-outline-needs-review | 4 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 60 | Smṛtis | Pitāmaha | [`pitamaha`](/advaita/pages/library-work/pitamaha/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 61 | Smṛtis | Sumantu | [`sumantu`](/advaita/pages/library-work/sumantu/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 62 | Smṛtis | Kāśyapa | [`kasyapa`](/advaita/pages/library-work/kasyapa/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 63 | Smṛtis | Babhru | [`babhru`](/advaita/pages/library-work/babhru/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 64 | Smṛtis | Paiṭhīna | [`paithina`](/advaita/pages/library-work/paithina/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 65 | Smṛtis | Vyāghra | [`vyaghra`](/advaita/pages/library-work/vyaghra/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 66 | Smṛtis | Satyavrata | [`satyavrata`](/advaita/pages/library-work/satyavrata/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 67 | Smṛtis | Bharadvāja | [`bharadvaja`](/advaita/pages/library-work/bharadvaja/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 68 | Smṛtis | Gārgya | [`gargya`](/advaita/pages/library-work/gargya/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 69 | Smṛtis | Kārṣṇājini | [`karsnajini`](/advaita/pages/library-work/karsnajini/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 70 | Smṛtis | Jābāli | [`jabali`](/advaita/pages/library-work/jabali/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 71 | Smṛtis | Jamadagni | [`jamadagni`](/advaita/pages/library-work/jamadagni/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 72 | Smṛtis | Laugākṣi | [`laugaksi`](/advaita/pages/library-work/laugaksi/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 73 | Smṛtis | Brahmasaṃbhava | [`brahmasambhava`](/advaita/pages/library-work/brahmasambhava/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 74 | Smṛtis | Yājñavalkya | [`yajnavalkya`](/advaita/pages/library-work/yajnavalkya/) | edition-sourced | 3 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |
| 75 | Smṛtis | Likhita | [`likhita`](/advaita/pages/library-work/likhita/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 76 | Smṛtis | Yogīśvara | [`yogisvara`](/advaita/pages/library-work/yogisvara/) | scaffold | 1 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 77 | Advaita Darśana | Advaitamakaranda | [`advaita-makaranda`](/advaita/pages/library-work/advaita-makaranda/) | existing-reader-sourced | 28 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 78 | Advaita Darśana | Advaita Siddhi | [`advaita-siddhi`](/advaita/pages/library-work/advaita-siddhi/) | existing-reader-sourced | 6 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 79 | Advaita Darśana | Aparokṣānubhūti | [`aparokshanubhuti`](/advaita/pages/library-work/aparokshanubhuti/) | existing-reader-sourced | 145 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 80 | Advaita Darśana | Ātmabodha | [`atma-bodha`](/advaita/pages/library-work/atma-bodha/) | existing-reader-sourced | 69 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 81 | Advaita Darśana | Ātmavidyāvilāsa | [`atmavidya-vilasa`](/advaita/pages/library-work/atmavidya-vilasa/) | existing-reader-sourced | 66 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 82 | Advaita Darśana | Upadeśapañcakam (Sādhanapañcakam) | [`upadesha-panchakam`](/advaita/pages/library-work/upadesha-panchakam/) | existing-reader-sourced | 5 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 83 | Advaita Darśana | Upadeśasāhasrī | [`upadesha-sahasri`](/advaita/pages/library-work/upadesha-sahasri/) | existing-reader-sourced | 787 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 84 | Advaita Darśana | Ekaślokī | [`ekashloki`](/advaita/pages/library-work/ekashloki/) | existing-reader-sourced | 2 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 85 | Advaita Darśana | Tattvabodha | [`tattvabodha`](/advaita/pages/library-work/tattvabodha/) | existing-reader-sourced | 44 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 86 | Advaita Darśana | Daśaślokī | [`dashashloki`](/advaita/pages/library-work/dashashloki/) | existing-reader-sourced | 11 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 87 | Advaita Darśana | Dṛg-dṛśya-viveka | [`drg-drsya-viveka`](/advaita/pages/library-work/drg-drsya-viveka/) | existing-reader-sourced | 46 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 88 | Advaita Darśana | Naiṣkarmyasiddhi | [`naishkarmya-siddhi`](/advaita/pages/library-work/naishkarmya-siddhi/) | existing-reader-sourced | 880 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 89 | Advaita Darśana | Pañcadaśī | [`panchadasi`](/advaita/pages/library-work/panchadasi/) | existing-reader-sourced | 1570 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 90 | Advaita Darśana | Pañcīkaraṇa-prakaraṇa | [`panchikarana-prakarana`](/advaita/pages/library-work/panchikarana-prakarana/) | existing-reader-sourced | 7 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 91 | Advaita Darśana | Brahmajñānāvalīmālā | [`brahmajnanavali-mala`](/advaita/pages/library-work/brahmajnanavali-mala/) | existing-reader-sourced | 21 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 92 | Advaita Darśana | Brahmasiddhi | [`brahma-siddhi`](/advaita/pages/library-work/brahma-siddhi/) | existing-reader-sourced | 231 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 93 | Advaita Darśana | Māṇḍūkyakārikā | [`mandukya-karika`](/advaita/pages/library-work/mandukya-karika/) | existing-reader-sourced | 215 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 94 | Advaita Darśana | Vedāntasāra | [`vedantasara`](/advaita/pages/library-work/vedantasara/) | existing-reader-sourced | 72 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 95 | Advaita Darśana | Vivekacūḍāmaṇi | [`vivekachudamani`](/advaita/pages/library-work/vivekachudamani/) | existing-reader-sourced | 580 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 96 | Advaita Darśana | Sarvavedāntasiddhāntasārasaṅgraha | [`svsss`](/advaita/pages/library-work/svsss/) | existing-reader-sourced | 1006 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 97 | Advaita Darśana | Advaitapañcaratnam | [`advaita-pancharatnam`](/advaita/pages/library-work/advaita-pancharatnam/) | existing-reader-sourced | 6 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 98 | Advaita Darśana | Kāśīpañcakam | [`kashi-panchakam`](/advaita/pages/library-work/kashi-panchakam/) | existing-reader-sourced | 6 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 99 | Advaita Darśana | Nirvāṇaṣaṭkam | [`nirvana-shatkam`](/advaita/pages/library-work/nirvana-shatkam/) | existing-reader-sourced | 7 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 100 | Advaita Darśana | Bhajagovindam (Mohamudgara) | [`bhaja-govindam`](/advaita/pages/library-work/bhaja-govindam/) | existing-reader-sourced | 31 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 101 | Advaita Darśana | Manīṣāpañcakam | [`manisha-panchakam`](/advaita/pages/library-work/manisha-panchakam/) | existing-reader-sourced | 6 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 102 | Advaita Darśana | Māyāpañcakam | [`maya-panchakam`](/advaita/pages/library-work/maya-panchakam/) | existing-reader-sourced | 6 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 103 | Advaita Darśana | Viṣṇu Ṣaṭpadī Stotram | [`shatpadi-stotram`](/advaita/pages/library-work/shatpadi-stotram/) | existing-reader-sourced | 8 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 104 | Advaita Darśana | Yatipañcakam | [`yati-panchakam`](/advaita/pages/library-work/yati-panchakam/) | existing-reader-sourced | 6 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 105 | Advaita Darśana | Śrī Dakṣiṇāmūrtyaṣṭakam | [`dakshinamurti-ashtakam`](/advaita/pages/library-work/dakshinamurti-ashtakam/) | existing-reader-sourced | 11 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 106 | Advaita Darśana | Hastāmalaka-stotram | [`hastamalaka-stotram`](/advaita/pages/library-work/hastamalaka-stotram/) | existing-reader-sourced | 12 | English + Sanskrit; 0 identified Bhāṣya/commentary template(s) |
| 107 | Buddhism | Mūlamadhyamakakārikā | [`mulamadhyamakakarika`](/advaita/pages/library-work/mulamadhyamakakarika/) | local-edition-sourced | 27 | English + Sanskrit; 1 identified Bhāṣya/commentary template(s) |

## Build log

- **Catalog and routes:** complete for all 109 listed work titles.
- **Edition templates:** 168 English and 168 Sanskrit routes are generated. English translation and commentary slots remain templates; Sanskrit text is Devanāgarī only, with source-backed content or a source loader where available. Named commentary templates are generated from recorded edition witnesses.
- **Contents navigation:** generated from source-specific outlines where contents data was verified; the 30 Advaita outlines use existing reader index metadata for unit numbering and section labels. Unresolved texts keep a blank contents scaffold rather than an invented chapter count. Mahābhārata and Rāmāyaṇa outlines use Critical Edition navigation only.
- **Existing readers:** remain linked for Bhagavad Gītā with Śrīdhara, Bhāgavata Purāṇa with Śrīdhara, Viṣṇu Purāṇa with Śrīdhara, Bhaviṣya Purāṇa, 30 Advaita works, and Mūlamadhyamakakārikā with Candrakīrti.
- **Coverage by contents status:** recorded in the catalog per work; statuses identify partial and scaffold entries instead of implying a complete digital witness.

## Source and structure findings

- **Brahma Sūtras:** Wisdomlib’s Śaṅkara-bhāṣya sitemap supports four Adhyāyas and sixteen Pādas. Sacred Books of the East 34/38 is Thibaut’s Śaṅkara commentary translation; SBE 48 is his Rāmānuja translation. Bhāskara, Nimbārka, Vallabha, and Madhva editions were identified in Archive records. Baladeva Vidyābhūṣaṇa, Śrīkaṇṭha, Śrīpati, and Vijñānabhikṣu are retained as secondary-source commentary leads. This is not an exhaustive commentary bibliography.
- **Bhagavad Gītā:** the local Śrīdhara edition has 18 chapter links and 700 commentary blocks; another pinned source has 701 verses because chapter 13 differs. Counts therefore remain edition-specific. The scanned 1938 Sadhale title page verifies eleven commentaries (Śaṅkara, Ānandagiri, Rāmānuja, Vedānta Deśika, Madhva, Jayatīrtha, Hanumat, Veṅkaṭanātha, Vallabha, Puruṣottama, Nīlakaṇṭha) and separately names Yamuna Muni’s Artha-saṅgraha with Deśika’s Rakṣā. The anthology is selected, not exhaustive.
- **Advaita Darśana:** all 30 work outlines now reuse existing local reader index metadata (`Scriptures/Data/shankara/*.json`) for unit identifiers, numbering, and section labels. No Sanskrit or English text from those reader files was copied into the new template pages. The set contains 5,890 numbered or named units.
- **Mahābhārata:** BORI identifies its Critical Edition. GRETIL’s BORI-derived electronic text lists 18 Parvans and Adhyāya counts 225, 72, 299, 67, 197, 117, 173, 69, 64, 18, 27, 353, 154, 96, 47, 9, 3, and 5 (1,995 total). Sources: https://bori.ac.in/department/mahabharata/ and https://gretil.sub.uni-goettingen.de/gretil/1_sanskr/2_epic/mbh/sas/mahabharata.htm .
- **Rāmāyaṇa:** Bombay Indology’s Baroda Critical Edition electronic text gives 76, 111, 71, 66, 66, 116, and 100 Sargas across seven Kāṇḍas (606 total). Its portal warns that the electronic text is imperfect; chapter identifiers are used for navigation only. Source: https://bombay.indology.info/ramayana/welcome.html .
- **Upaniṣads:** Wisdomlib structures were recorded for Īśā (18 mantras), Kena (34 verses, four parts), Kaṭha (two Adhyāyas and six Vallīs), Muṇḍaka (three Muṇḍakas and six Khaṇḍas), Māṇḍūkya (12 Upaniṣad mantras kept separate from Kārikā chapters), Taittirīya (three Vallīs), Chāndogya (eight Adhyāyas, 154 sections), and Bṛhadāraṇyaka (six Adhyāyas, 47 sections). Hume’s 1921 selection records the 13-text list and broad divisions for Aitareya, Śvetāśvatara, Kauṣītaki, and Maitrāyaṇīya; those four remain marked for edition-specific TOC review.
- **Purāṇas:** local contents include Bhāgavata (12 Cantos, 335 chapters), Viṣṇu (six Books, 126 chapters), and Bhaviṣya (216 Brāhmaparvan and 93 Pratisargaparvan chapters; the other two Parvans are unavailable locally). Archive/AITM sources provide Vāyu Parts I–II (61 and 50 entries), Varāha Parts I–II (chapters 1–136 and 137–218), and Kūrma Parts I–II (53 and 46 entries, numbering reset per part). Mārkaṇḍeya’s index gives 137 chapters. Padma, Agni, Liṅga, Brahmāṇḍa, and several Wisdomlib topic lists need mapping/count audits; Brahmavaivarta, Skanda, and Devībhāgavata have partial edition structures only. Vāmana, Matsya, and Śiva still need full TOC audits.
- **Smṛtis:** GRETIL TEI witnesses provide Aṅgiras (two parts, 12 Adhyāyas), Manu (12 Adhyāyas), Viṣṇu (100 Adhyāyas; the TEI body is mūla, not Nandapaṇḍita’s Keśavavaijayantī), Nārada (three parts, 20 divisions), Parāśara (two Kāṇḍas, Adhyāyas 1–12; the TEI body is mūla and analysis notes, not Sāyaṇa Mādhava’s commentary), and Yājñavalkya (three named Adhyāyas, with Vijñāneśvara’s Mitākṣarā). A scan of the 1894 Parāśara edition with Sāyaṇa Mādhava’s commentary has been identified, but its commentary has not been transcribed or mapped into the reader. Sacred Texts supplies Vasiṣṭha I–XXX and fragment headings for Bṛhaspati. Āpastamba and Baudhāyana retain named traditional division scaffolds pending full edition-level hierarchy checks. Yama has distinct witnesses (78-, 99-, 182-verse and South Indian recensions); it is not assigned a single merged count. Most of the remaining homepage Smṛti names are attested as authority labels or fragments, without a verified complete TOC.
- **Commentary coverage:** the catalog includes only identified commentary witnesses and anthology entries. No text is represented as having no bhāṣya merely because an exhaustive list was not found. The UI does not claim that the current named list is exhaustive.

## Release check results

- Fresh build: passed; generated 107 work pages, 259 edition templates, and 11,953 source units/divisions.
- Template validator: passed for all 109 works, 334 edition routes, and 38,508 linked unit-template instances.
- Advaita reader data and standardization: passed for 30 source works and 5,890 units; the collection now opens each new work page and retains the existing reader link.
- Browser reader pass: passed for 29 Advaita works, including selected-unit/full-text navigation and mobile layout. The remaining Advaita Siddhi path is covered by static reader validation.
- Shared chrome: passed on 1,783 full pages. Site integrity: passed for 1,783 HTML documents, 44,592 local references, and 1,737 sitemap URLs.
- MMK, quotation alignment, analytics consent, Pagefind, and docs release checks: passed.
- The advisory visual smoke check passed its Mahābhārata Critical Edition path and Devanāgarī/IAST slots, then stopped on an existing hidden Contents link in the unrelated Manusmṛti article. The workflow marks that legacy visual smoke step as non-blocking.

## Follow-up: homepage-style edition navigation and named contents

This follow-up corrects the edition pages after the first review. It supersedes earlier contents counts where the new per-edition source outline differs.

- Every contents entry is a blue link using the homepage link styling. Selecting it opens the matching blank template on the edition page. Chapter-level parents in nested outlines are links too.
- Chāndogya now shows eight linked chapters with the source’s exact section labels (for example, “Section 1.1”) below them. Bṛhadāraṇyaka shows six linked chapters with the 47 source-titled sections underneath. The word “section” remains only where it is the source’s actual division name.
- Source-based English maps now cover Brahma Purāṇa (131 pages), Nāradīya Purāṇa (247), Garuḍa Purāṇa (248), Viṣṇu Purāṇa / Wilson (125), Śiva Purāṇa (457), Skanda Purāṇa (1,741), Devībhāgavata Purāṇa (318), Brahma Sūtras (190 Adhikaraṇas plus source Introduction pages), Chāndogya (154 sections), Bṛhadāraṇyaka (47 sections), Liṅga Purāṇa (163), Mārkaṇḍeya Purāṇa (137 cantos), Agni Purāṇa (382), Padma Purāṇa (676), Brahmāṇḍa Purāṇa (116 chapters plus the direct Lalitā-māhātmya page), and Bhāgavata Purāṇa (347 Wisdomlib pages including lettered subdivisions).
- Source labels are retained where available. The current interface does not invent topical chapter titles. Thirty previously fake one-item “Section 1” scaffolds now use a single “Complete text” link until an edition-specific contents list is verified.
- Viṣṇu, Bhāgavata, and Liṅga Sanskrit outlines remain distinct from the newly sourced English edition maps where the local source’s counts or order differ. Brahma Sūtra Sanskrit and bhāṣya editions use the same full chapter/section/Adhikaraṇa contents hierarchy as the catalog outline; the root Sanskrit reader still draws its text from the pāda source files. Plain Sanskrit verses use the normal text color; muted root text is reserved for paired bhāṣya passages.

## Latest correction: homepage styling on generated text pages

- Generated work and edition pages now receive the same homepage stylesheet rules after deployment normalizes the generated `<body>` element. The stylesheet cache key was bumped so browsers request the corrected rules.
- Edition contents remain plain blue links. Clicking a chapter or division reveals only its own text template, shown as a homepage-style heading and language slots above the contents list; it no longer appears as a native accordion.

## Current layout and source-list correction

- English edition pages now show only the work and “English translation” in the page heading. Contents use “Chapters” and Arabic numerals. A two-column contents list is enabled only when the source outline contains more than 100 chapter-like units; smaller works remain one column, and narrow screens use one column.
- Sanskrit edition headings and navigation use Devanāgarī labels. The Mārkaṇḍeya Purāṇa Sanskrit outline follows the linked Sanskrit Wikisource chapter batches through Adhyāya 134; the English edition retains its 137-canto source outline. The Bhāgavata Sanskrit route follows the local Śrīdhara reader’s 335 chapter counts across 12 skandhas.
- Smṛti names were checked against three separate attestations: the Paithināsi 36-name verse quoted by Kane (*History of Dharmaśāstra* I, 1930, p. 80 n. 260; https://archive.org/details/in.ernet.dli.2015.37698/page/n187/mode/1up), Yājñavalkya Smṛti 1.4–5 (https://gretil.sub.uni-goettingen.de/gretil/corpustei/transformations/html/sa_yAjJavalkyasmRti.htm#Yaj%C3%B1S_1.4), and Padma Purāṇa, Uttarakhaṇḍa 236.22b–27 (Motilal Banarsidass 1956, p. 3195; https://archive.org/details/dli.bengal.10689.12954/page/n263/mode/1up). The distinct list readings Guru, Taittira, and Śāṅkhya are represented; Yogīśvara was removed as a separate entry because Kane records it as an epithet of Yājñavalkya. Bṛhaspati remains separately attested by the Padma/Yājñavalkya lists and the surviving fragment edition. No chapter outlines were invented for scaffold-only Smṛtis.
- The analytics consent choice and tracking remain active; the persistent “Analytics preferences” footer button is removed.
- Nārada now has distinct edition maps: Jolly’s 1889 SBE 33 contents for the English route (including its 26 named debt divisions and the separate legal-title list), and the GRETIL TEI’s three-part Sanskrit hierarchy with its named headings. The uploaded *Smṛti Sandarbha* gives generic or selected `Chapter n` lists, so it does not fill gaps or supply invented topical titles.
- Final resolver review removed an unsafe all-pages fallback. Nārada’s Mātṛkā pages, separately numbered legal-title pages, and theft appendix use only verified source matches; its 26 debt subchapters remain unmapped pending verse-boundary crosswalks. Aṅgiras and Yājñavalkya source pages are grouped only under their matching parent divisions. Āpastamba’s 22 pinned paṭala pages are retained, but not assigned to its three unverified Praśna placeholders.
- Final clean build: 2,164 public files, 107 work pages, 259 edition pages, and 32,074 linked unit templates.
- Final checks: template validator passed (107 work pages / 259 editions / 32,074 templates); shared chrome passed on 1,783 full HTML pages; site integrity passed on 1,783 HTML documents, 108,740 local references, and 1,737 sitemap URLs.
- Shared-browser inspection confirmed the Chāndogya English route’s blue three-column contents links and that selecting Section 1.1 displays one plain text template above the contents list. Automated Playwright visual smoke remains unavailable in this environment because its Chromium binary is missing.

## Final release validation for the current layout and catalog update

- Fresh build passed: 2,163 public files, 109 work pages, 263 edition routes, and 32,097 linked unit templates.
- Template validation passed for all 109 work pages, 263 edition routes, and 32,097 templates. Advaita reader validation passed for 30 works, 5,890 units, and 105,714 gloss rows. The MMK check passed for 448 verse pages; quotation alignment passed for 8 documents and 716 blocks.
- Deployment preparation and shared chrome passed across 1,789 full HTML pages. Integrity passed for 1,789 HTML documents, 108,595 local references, and 1,743 canonical sitemap URLs.
- Analytics consent checks passed for opt-in, rejection, persistence, and absence of the footer preferences button. The edition release check passed for the responsive layout and reader routes at desktop and mobile widths.
- The repository’s broader advisory visual smoke still has unrelated legacy assertions and a slow Bhaviṣya reader-page timeout; the workflow marks that step non-blocking.

## Sanskrit source display correction

- Selecting a Sanskrit contents link now loads the linked source into the reader as Devanāgarī text. Static Wikisource snapshots are cleaned before display; live Wikisource pages are reduced to Devanāgarī text as well, with a source link retained.
- The source-backed Sanskrit contents now follow the available witness granularity: Brahma Sūtras (four Adhyāyas and sixteen Pādas), Kaṭha (six Vallīs), Chāndogya (eight Adhyāyas), Bṛhadāraṇyaka (six Adhyāyas), Gītā (eighteen chapters), Manu (twelve chapters), Bhāgavata (335 chapters in twelve Skandhas), Viṣṇu Purāṇa (126 chapters in six Aṃśas), and Mārkaṇḍeya (26 linked source batches covering the 134 numbered chapters). The batches avoid repeating the same grouped Wikisource page for each chapter.
- Full-work Wikisource witnesses use one पूर्णपाठः link instead of repeating the same text under each subdivision. Sanskrit route headings and labels stay in Devanāgarī. Each local snapshot is pinned to a Wikisource revision and SHA-256; its source link remains on the reader.
- This does not establish complete source coverage for every catalogued work or every bhāṣya. Where no pinned local witness is available, the page searches Wikisource when opened and shows source links if it cannot load a matching Sanskrit text. The Mahābhārata and Rāmāyaṇa continue to point only to their requested Critical Edition witnesses.
- Final local build: 2,787 public files, 109 work pages, 334 edition routes, and 37,630 linked unit templates. The source manifest validates all file paths and pinned hashes.
- Checks passed: the 109-work template validator; Advaita reader data and standardization; MMK and quotation checks; prepared shared chrome on 1,860 full pages; site integrity on 1,860 HTML documents, 120,776 local references, and 1,814 sitemap URLs; analytics consent; responsive docs release checks; and Pagefind indexing.
- Browser smoke verified the Sanskrit source links and chapter selection before stopping at an unrelated legacy Manusmṛti quote-font assertion (the live 16px Merriweather styling differs from the advisory check’s 15px system-font expectation). The workflow treats that visual smoke step as non-blocking.

## Continuous Sanskrit edition pages (in progress)

- Sanskrit edition routes now open as a single continuous reading page. Available chapter sources are visible immediately and loaded automatically; the reader no longer requires a click for each chapter. The chapter contents list is hidden on these routes, while English edition navigation is unchanged.
- Sanskrit text preserves source line breaks and stanza gaps, converts ASCII numerals to Devanāgarī, and keeps the source link with the displayed text. The reader stylesheet uses a single readable column and is scoped to Sanskrit edition pages.
- The local Śrīdhara data can render complete Gītā, Bhāgavata, and Viṣṇu editions: 18 Gītā chapters / 700 commentary blocks, 335 Bhāgavata chapters / 11,230 commentary blocks, and 126 Viṣṇu chapters / 3,323 commentary blocks. These counts describe the repository records and are not an independent philological certification.
- Source routes now support explicit two-level keys (`keyDepth: 2`) for editions divided into parts and chapters. Source-family audits are adding only records with exact source title, locator, revision, URL, and hash; they must not replace an existing witness with a conflicting record.
- A fresh build and the 109-work template validator passed with 334 edition routes and 20,023 generated unit templates. Browser smoke exposed a CSS specificity conflict, which has been corrected; this environment lacks Chromium, so the browser check remains unverified locally and must pass in the PR workflow.
- Sanskrit source coverage remains incomplete for some listed editions. Mahābhārata and Rāmāyaṇa still have Critical Edition source links but no locally published complete Sanskrit transcription. Their route is one page and does not fabricate text.

## Verified full-page Sanskrit source additions

- The reader uses one continuous page per Sanskrit edition. All source-backed chapter pages load on that page, and the contents links scroll to their named locations. The source formatter preserves verse line breaks and blank stanza spacing.
- Added four complete Purāṇa source routes: Vāyu (111 chapters), Varāha (218), Matsya (291), and Devībhāgavata (318). Sanskrit source outlines remain separate from any English translation outline when chapter counts differ.
- Added Smṛti source routes for Vyāsa (4 chapters), Gautama (29), Yama (78-verse witness), Vasiṣṭha (21), Dakṣa (7), Śātātapa (6), Śaṅkha (18), Bṛhaspati (81-verse witness), Kāśyapa (16-verse witness), Viṣṇu (99 of 100 numbered chapters; no distinct chapter 74 witness found), Parāśara (12), Nārada (22 named source units), and Yājñavalkya (43 named prakaraṇas; the corrupt Dāna page is excluded). Three Mitākṣarā chapters are mapped to Yājñavalkya’s Vijñāneśvara commentary route.
- Added Kaṭha Śaṅkara-bhāṣya (six vallīs), Taittirīya Śaṅkara-bhāṣya (three vallīs), Gītā Rāmānuja-bhāṣya (18 chapters), and Brahma Sūtra Bhāmatī (four adhyāyas). The catalog now includes the Taittirīya Śaṅkara route.
- These additions comprise 22 source routes and 1,236 pinned page records. Each record includes its source page, revision, URL, and SHA-256; the generated-reader check confirms every staged page record appears in the corresponding one-page route.
- Full build and template validation passed for 109 work pages, 336 edition pages, and 21,241 linked content units. Python syntax, JavaScript syntax, and whitespace checks passed. The updated branch still needs its pull-request browser workflow before merge.
- Coverage remains incomplete for several catalogued commentaries and source witnesses. Viṣṇu Smṛti chapter 74 is absent; Yājñavalkya verses 1.198–1.216 are unavailable because the source page is corrupt. BORI’s Mahābhārata Critical Edition has an explicit copyright notice and no open reuse grant found, so its Sanskrit remains link-only. The Rāmāyaṇa GRETIL source’s CC BY-NC-SA terms and attribution are under review before any local copy is published.

## Current coverage snapshot — 2026-12-30

This snapshot supersedes earlier totals in this log. The prepared release build contains 109 library work pages, 336 edition routes, and 27,314 linked reading units. Across the merged source manifest, 73 Sanskrit edition routes contain 8,057 pinned source records (page files plus whole-text witnesses). The route table below records every source-backed edition currently in the build.

Release checks passed: the source/template validator (109 works / 336 editions / 27,314 units); Advaita reader validation (30 works / 5,890 units / 105,714 gloss rows); MMK validation (448 verse pages); quote alignment (8 documents / 716 blocks); shared chrome (1,862 full HTML pages); site integrity (1,862 documents / 92,127 local references / 1,816 sitemap URLs); analytics consent; responsive edition checks (6 routes); and Pagefind (44 pages / 100,639 words). The site build includes the entity-decoding fix and verified nested source mappings for all eight Purāṇa routes in that batch.

Known source limits: the home page’s requested “every bhāṣya” claim exceeds current verified coverage. The 41-name Smṛti catalog has 18 Sanskrit source routes, several of which are short or partial witnesses. The two newly indexed Gītā commentaries preserve only commentary blocks present in the GRETIL source. Agni chapter 369 is omitted because both available Wikisource revisions duplicate chapter 368; Brahmavaivarta chapter 7 has a blank source page (275/276 substantive chapters); Liṅga chapter 32 duplicates chapter 31 (162/163); the Mahābhārata Critical Edition remains link-only because no open reuse grant was verified. The Rāmāyaṇa route uses the Baroda Critical Edition transcription (606 sargas).

Gītā page update: the Śaṅkara Sanskrit Chapter 1 reader now displays the pinned source’s उपोद्घातः before its 47 root verses. The source witness has no verse-by-verse Śaṅkara bhāṣya in Chapter 1, so the page does not invent commentary there. Other Gītā commentary routes retain the same chapter contents and show the root verses in the muted style with only the commentary blocks present in their named witnesses.

| Sanskrit edition route | Pinned records | Recorded source coverage |
|---|---:|---|
| `agni-purana/sanskrit-text` | 382 | The source index revision 402899 lists chapters 1–383. Chapters 368 and 369 point to identical 7,671-byte Wikitext (SHA-256 3a88a17ef3592… |
| `aitareya-upanisad/sanskrit-text` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `aitareya-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `angiras/sanskrit-text` | 13 | Complete GRETIL TEI witness: pūrvāṅgirasam plus uttarāṅgirasam with 12 numbered adhyāyas and the terminal āṅgirasasmṛti colophon. Source… |
| `apastamba/sanskrit-text` | 22 | Devanāgarī transcription of the Āpastamba Dharmasūtra on the pinned Sanskrit Wikisource revision: two adhyāyas, each with eleven paṭalas… |
| `baudhayana/sanskrit-text` | 4 | Complete Devanāgarī base-text witness of the Baudhāyana Dharmasūtra on the pinned Wikisource revision. Source numbering runs through Praś… |
| `bhagavad-gita/sanskrit-text` | 18 | Pinned source mapping; no separate coverage note in the manifest. |
| `bhagavad-gita/sanskrit-with-baladeva-vidyabhusana-bhashya` | 18 | 18 chapter pages, 1–18. Only Baladeva Vidyābhūṣaṇa commentary blocks are present on this route. GRETIL source-marked absent commentary an… |
| `bhagavad-gita/sanskrit-with-ramanuja-bhashya` | 18 | All 18 chapter pages of the Bhagavad Gītā Rāmānuja-bhāṣya source family are mapped. Original source numbering is preserved, including com… |
| `bhagavad-gita/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `bhagavad-gita/sanskrit-with-visvanatha-cakravartin-bhashya` | 18 | 18 chapter pages, 1–18. Only Viśvanātha Cakravartin commentary blocks are present on this route. GRETIL source-marked absent commentary a… |
| `bhagavad-gita/sanskrit-with-yamuna-bhashya` | 1 | Complete 32-verse Gītārthasaṅgraha attributed on the page to Yāmuna; closes with verse 32 and the text colophon. |
| `bhagavata-purana/sanskrit-text` | 335 | Pinned source mapping; no separate coverage note in the manifest. |
| `bhavisya-purana/sanskrit-text` | 585 | Complete source-indexed Wikisource witness: 585 chapter text records are mapped from 9 division indexes. No chapter text was inferred or… |
| `brahma-purana/sanskrit-text` | 246 | Index revision 328612 lists 1–246; every linked chapter page revision was obtained, with no numbering gap, redirect, or empty Devanāgarī… |
| `brahma-sutras/sanskrit-text` | 20 | Pinned source mapping; no separate coverage note in the manifest. |
| `brahma-sutras/sanskrit-with-ramanuja-bhashya` | 2 | Complete source volumes 1 and 2, pinned separately and rendered together on one page. |
| `brahma-sutras/sanskrit-with-shankara-bhashya` | 4 | Pinned source mapping; no separate coverage note in the manifest. |
| `brahma-sutras/sanskrit-with-vachaspati-misra-bhashya` | 4 | Four complete Bhāmatī chapter source pages map to the four linked Adhyāya headings; no chapter file is mapped to an individual Pāda or ad… |
| `brahmanda-purana/sanskrit-text` | 156 | Complete source-indexed Wikisource witness: 156 chapter text records are mapped from 4 division indexes. No chapter text was inferred or… |
| `brahmavaivarta-purana/sanskrit-text` | 275 | Partial source-indexed witness: 275 substantive chapter pages are pinned; 1 source-indexed chapter is excluded because its page is blank… |
| `brhadaranyaka-upanisad/sanskrit-text` | 7 | Pinned source mapping; no separate coverage note in the manifest. |
| `brhadaranyaka-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `brhaspati/sanskrit-text` | 1 | 81-verse short witness with an explicit completion colophon; not the larger surviving Vyavahāra-kāṇḍa corpus. This route is one short ext… |
| `chandogya-upanisad/sanskrit-text` | 8 | Pinned source mapping; no separate coverage note in the manifest. |
| `chandogya-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `daksa/sanskrit-text` | 7 | 7 chapters; ends with an explicit Dākṣa-saṃhitā completion colophon. Reader mapping: 7 chapter sections extracted verbatim at the explici… |
| `devibhagavata-purana/sanskrit-text` | 318 | Complete Sanskrit text: 318 numbered chapters across 12 Skandhas; five Māhātmya pages are a separate text and excluded. |
| `garuda-purana/sanskrit-text` | 318 | Complete source-indexed Wikisource witness: 318 chapter text records are mapped from 3 division indexes. No chapter text was inferred or… |
| `gautama/sanskrit-text` | 29 | 29 chapters; source labels the work Gautama-saṃhitā / Gautamīya-dharmaśāstra and closes with a chapter-29 colophon. Classification as a S… |
| `isa-upanisad/sanskrit-text` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `isa-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `kasyapa/sanskrit-text` | 1 | 16-verse short witness with explicit completion colophon; not evidence of a larger complete Kāśyapa corpus. This route is one short extan… |
| `katha-upanisad/sanskrit-text` | 8 | Pinned source mapping; no separate coverage note in the manifest. |
| `katha-upanisad/sanskrit-with-shankara-bhashya` | 6 | Six vallī passages extracted verbatim by source headings from one complete Kaṭha Upaniṣad Śaṅkara-bhāṣya page; mapped to matching adhyāya… |
| `katyayana/sanskrit-text` | 1 | Pinned witness is the complete Wikisource page titled कात्यायनस्मृतिसारोद्धारः, with 80 topical headings and 970 numbered verse markers.… |
| `kausitaki-upanisad/sanskrit-text` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `kena-upanisad/sanskrit-text` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `kena-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `kurma-purana/sanskrit-text` | 99 | Complete source-indexed Wikisource witness: 99 chapter text records are mapped from 2 division indexes. No chapter text was inferred or r… |
| `linga-purana/sanskrit-text` | 162 | Partial source-indexed witness: 162 substantive chapter pages are pinned; 1 source-indexed chapter is excluded because its page is blank… |
| `maitrayaniya-upanisad/sanskrit-text` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `mandukya-upanisad/sanskrit-text` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `mandukya-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `manu/sanskrit-text` | 13 | Pinned source mapping; no separate coverage note in the manifest. |
| `markandeya-purana/sanskrit-text` | 135 | Pinned source mapping; no separate coverage note in the manifest. |
| `matsya-purana/sanskrit-text` | 291 | Complete Sanskrit text: numbered chapters 1–291. The Sanskrit reader derives its chapter links from the pinned source-page sequence; the… |
| `mundaka-upanisad/sanskrit-text` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `mundaka-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `narada/sanskrit-text` | 22 | 22 source text pages: three Mātṛkā texts and all 19 distinct titled units listed under the Wikisource व्यवहारपदानि index. Page labels and… |
| `naradiya-purana/sanskrit-text` | 207 | Complete source-indexed Wikisource witness: 207 chapter text records are mapped from 2 division indexes. No chapter text was inferred or… |
| `padma-purana/sanskrit-text` | 693 | All seven canonical khaṇḍa indexes and every numbered chapter revision were verified; counts 82, 125, 62, 26, 117, 255, 26 (693 total). R… |
| `parasara/sanskrit-text` | 12 | Devanāgarī source transcription of all 12 Parāśarasmṛti adhyāya pages on Sanskrit Wikisource. Each chapter begins with its corresponding… |
| `prasna-upanisad/sanskrit-text` | 6 | Pinned source mapping; no separate coverage note in the manifest. |
| `prasna-upanisad/sanskrit-with-shankara-bhashya` | 1 | Pinned source mapping; no separate coverage note in the manifest. |
| `ramayana/sanskrit-text` | 606 | All 7 kāṇḍas and 606 sargas verified from TEI identifiers; counts per kāṇḍa: 76, 111, 71, 66, 66, 116, 100. All numbered verse groups are… |
| `sankha/sanskrit-text` | 18 | 18 chapters; source itself equates Śaṅkha Smṛti and Śaṅkha Saṃhitā and closes at chapter 18. Reader mapping: 18 chapter sections extracte… |
| `satatapa/sanskrit-text` | 6 | 6 chapters; ends with a named Śātātapīya text colophon. Reader mapping: 6 chapter sections extracted verbatim at the explicit Devanāgarī… |
| `siva-purana/sanskrit-text` | 457 | 457 chapters mapped from the seven Saṃhitā indexes and the five Rudra-khaṇḍa and two Vāyavīya-bhāga child indexes. The index misspells th… |
| `skanda-purana/sanskrit-text` | 1755 | Complete source-indexed Wikisource witness: 1755 chapter text records are mapped from 25 division indexes plus 19 source-published Ambikā… |
| `svetasvatara-upanisad/sanskrit-text` | 6 | Pinned source mapping; no separate coverage note in the manifest. |
| `taittiriya-upanisad/sanskrit-text` | 3 | Pinned source mapping; no separate coverage note in the manifest. |
| `taittiriya-upanisad/sanskrit-with-shankara-bhashya` | 3 | All three Taittirīya vallī sections extracted verbatim by source headings from the Sanskrit Śaṅkara-bhāṣya page and mapped to the catalog… |
| `vamana-purana/sanskrit-text` | 96 | 96 sequential chapter pages listed by the Sanskrit Wikisource root index, through अध्यायः ९६. The root index has one typo in the chapter-… |
| `varaha-purana/sanskrit-text` | 218 | Sanskrit Wikisource chapter titles run continuously from अध्यायः १ through अध्यायः २१८; route keys are mapped 1–218 in source order. |
| `vasistha/sanskrit-text` | 21 | 21 chapters; ends with “Vasiṣṭha-saṃhitā complete”. Reader mapping: 21 chapter sections extracted verbatim at the explicit Devanāgarī cha… |
| `vayu-purana/sanskrit-text` | 111 | Pūrvārdha chapters 1–61 and Uttarārdha chapters 1–50; all 111 numbered chapters mapped. |
| `visnu-purana/sanskrit-text` | 126 | Pinned source mapping; no separate coverage note in the manifest. |
| `visnu/sanskrit-text` | 100 | Devanāgarī mūla from a pinned, licensed GRETIL TEI source; chapter 74 is included. This does not include Nandapaṇḍita's commentary. |
| `vyasa/sanskrit-text` | 4 | 4 chapters; chapter 4 ends at 4.71 with an explicit Vedavyāsa Dharmaśāstra colophon. Reader mapping: 4 chapter sections extracted verbati… |
| `yajnavalkya/sanskrit-text` | 43 | 43 verified text pages mapped under the three Adhyāyas in the order of their Wikisource contents indices. The Dāna page is excluded becau… |
| `yajnavalkya/sanskrit-with-vijnanesvara-bhashya` | 3 | Mitākṣarā commentary, Sadācāra/Ācāra chapter; source begins with invocation and ends with chapter colophon.; Mitākṣarā commentary, Vyavah… |
| `yama/sanskrit-text` | 1 | 78-verse short witness; ends with an explicit Yama-dharmaśāstra colophon. This is the 78-verse form, not a universal/complete Yama corpus. |

## Current Sanskrit page correction pass

- Reader surface and punctuation cleanup: Sanskrit text blocks now inherit the page background instead of painting a separate panel, on both documentation-style and home-library routes. The shared source cleaner also collapses duplicated spaced daṇḍas, and browser checks accept a transparent text surface while still rejecting a different opaque color.
- Sanskrit edition pages retain the same one-page contents and chapter anchors as their English edition. A local Chromium check found the Sanskrit `<pre>` and its parent page share the same background color; the reader wrappers are transparent, so no separate text panel is generated.
- Sanskrit edition pages load pinned local chapters on the same page. Books with up to 256 source units load them in bounded parallel batches; longer books load the active chapter and nearby chapters as the reader scrolls. A chapter-opening click is not required.
- Bhaviṣya Purāṇa routing now resolves the English Brāhmaparvan and Pratisargaparvan lists to the matching pinned Sanskrit parvan/khaṇḍa records. The repeated local labels `chapter-1` etc. are no longer allowed to select the first division's record for every division. The two parent-only Madhyamaparvan and Uttaraparvan entries now render all 61 and 208 pinned Sanskrit chapters on the same page, with the parvan names in Devanāgarī.
- Yājñavalkya’s three Mitākṣarā sections now map to their pinned Sadācāra, Vyavahāra, and Prāyaścitta Sanskrit witnesses instead of a generic search fallback.
- Garuḍa Purāṇa now has 224 verified Dutt-to-Sanskrit chapter mappings, including Dutt chapter 192 → Sanskrit 1.168 and the late chapters 230–248. English chapters 192, 239, and 240 use verified verse ranges; Dutt 239–240 divide Sanskrit Ācārakāṇḍa chapter 230 at source verse 37. The Sanskrit reader filters those ranges while preserving one page and the English list's chapter numbering. Dutt chapters 168–191 remain unresolved because the available Sanskrit witness groups and orders those medical passages differently; those 24 entries link to the source index rather than displaying a guessed chapter. Dutt chapter 217 maps to Sanskrit 1.192.
- Sanskrit labels for these two crosswalked editions are derived from the English contents structure and rendered in Devanāgarī. This avoids duplicate source-number labels when the witnesses use different numbering.
- Additional parent-aware Purāṇa mappings now keep repeated chapter numbers within their source division: Nāradiya (all five English parts), Kūrma (both parts), Brahmāṇḍa (Prakriyā, Anuṣaṅga, Upodghāta, and Upasaṃhāra), Liṅga, and all 12 Śiva Purāṇa sections. Brahmāṇḍa Anuṣaṅga's English chapter numbers 6–38 resolve to source keys 3.1–3.33. Liṅga's English section names are reversed relative to the pinned Sanskrit source section names; its chapter-count/order pairing keeps the Sanskrit source's own Devanāgarī names. Liṅga chapter 32 stays unavailable because the pinned Wikisource page duplicates chapter 31. The Brahmāṇḍa Lalitā-māhātmya remains one contents entry, with all 40 pinned Lalitopākhyāna chapters 5–44 rendered below it. Skanda section mappings with matching names and counts are candidates for ordinal alignment; only spot-checked chapter openings are confirmed individually.
- Nāradiya English chapters 56.1–56.41 retain their decimal numbering in Devanāgarī and now map to nonoverlapping verse ranges 1–758 from pinned Sanskrit chapter 1.56, using the numbered ranges cited by the corresponding Wisdomlib English pages. Shared half-verse boundaries are assigned once to the earlier subsection. Wisdomlib page 56.36 appears to contain a typo (`539b–400a`); the page is recorded as verses 540–619 after assigning verse 539 to the preceding subsection. This is a range-level crosswalk, not proof of full textual collation; the Sanskrit witness also has several printed-number defects. Skanda sections with chapter-count mismatches and Garuḍa Dutt chapters 168–191 remain unresolved pending passage-level crosswalks.
- A live Chromium comparison of Muṇḍaka Sanskrit and English pages found the same six chapter targets and matching page/text backgrounds in both light and dark themes. This confirms shared rendering for that route; it does not prove that every remote source loader succeeds or that every Sanskrit edition is complete.
- Mārkaṇḍeya Purāṇa chapters 135–137 now point to the public-domain 1879 scan, but those three chapters are source citations only; they are not transcribed in the reader yet. Chapters 1–134 remain the pinned Wikisource text.
- These fixes improve verified route mapping; they do not establish that every traditional commentary or every catalogued Smṛti has a complete surviving Sanskrit witness. Under the current shared outlines the Upaniṣad ledger counts 392 of 464 Sanskrit edition units with pinned local text; earlier figures in this historical pass were superseded by the commentary expansion section above. Smṛti coverage remains 346/485 as recorded here. Remaining search-only loaders are source gaps rather than generated transcriptions.

## Source coverage status (latest pass)

- Taittirīya Upaniṣad's three vallīs now resolve to the three pinned Sanskrit Wikisource pages for both the mūla and Śaṅkara-bhāṣya editions. The same one-page contents outline is preserved; only the Devanāgarī edition labels and text source differ.
- Viṣṇusmṛti now has 100 GRETIL chapters in Devanāgarī, with TEI SHA-256, chapter locators, license, and edition attribution pinned in `visnu-smriti-gretil-source-additions.json`. The source body contains mūla text and sandhi-analysis notes, not Nandapaṇḍita's commentary; only mūla was imported. GRETIL source IDs `ViS_37.35`, `ViS_66.15`, and `ViS_71.92` are absent, and the adjacent repeated `ViS_48.6` nodes are retained under one locator.
- Upaniṣads: current generation has pinned local Sanskrit text for 392 of 464 Sanskrit edition units; the 72 search-only units are the ten catalog-indexed Madhva-bhāṣya routes. Earlier 624/844 figures belong to the pre-expansion outline; current search-loader metadata cannot resolve Madhva automatically.
- Smṛtis: 346 of 485 edition units now have pinned local Sanskrit text. Parāśara/Sāyaṇa-Mādhava (12 units) and the nine Vāsiṣṭha chapters missing from the English outline have source-backed routes. Manu/Kullūka's 12-page Wikisource capture remains an unproofread audit snapshot and is not included in the public build. Viṣṇu/Nandapaṇḍita (100 units), Baudhāyana/Govinda Svāmin (4 units), and the 22 one-unit catalog placeholders remain source gaps; no unverified scan OCR was published.
- Purāṇas: pinned chapter text is available for most of the 20 catalogued routes. Skanda now maps 1,730 of 1,741 English units to exact division or native chapter pages; only Kāśī 100a–100i and Avantī 53a/53b remain without separate source boundaries. Garuḍa chapters 168–191 await passage-level transcription; Mārkaṇḍeya chapters 135–137 remain scan-only; Agni chapter 369, Liṅga chapter 32, and Brahmavaivarta chapter 7 remain unresolved. Agni’s Wikisource chapters 368 and 369 duplicate the chapter-368 text; the different-numbered 1870–79 Mitra edition has not been transcribed or mapped. No blank entry was filled from model-generated Sanskrit.
- The current prepared build passed the shared-chrome check across 2,385 full HTML pages. The template validator covers 109 works and 342 edition templates; route integrity, Pagefind, and browser checks are rerun for this publishing batch below.

## Bhagavad Gītā review pass

- The English contents and Sanskrit routes share the same 18 chapter anchors. Sanskrit edition headings use the chapter names in Devanāgarī.
- The raw Sanskrit route displays the complete one-page text with distinct verse blocks, standard danda marks, and visible spacing. Chapter 13 includes Arjuna's opening question and numbers the chapter verses through 13.35.
- Śrīdhara, Rāmānuja, Viśvanātha Cakravartin, and Baladeva Vidyābhūṣaṇa routes display the root Gītā verses in muted text followed by the pinned Sanskrit commentary. Source-grouped passages stay grouped beneath their verses.
- This review pass covers the locally pinned Gītā Sanskrit witnesses; the other catalogued commentary options remain in their current source/search routes and have not been treated as transcribed text.
- Gītā-specific checks confirm identical chapter anchors and 701 distinct root-verse markers on the raw text and the four locally pinned commentary routes.
- All 36 Gītā edition pages now use the same 18 internal chapter anchors. Clickable source links have been removed from the Gītā contents and Sanskrit chapter bodies; plain-text source/license details sit collapsed after the contents.
- Sanskrit Gītā contents now render as one अध्यायाः heading with numbered Devanāgarī titles (अध्यायः १ — अर्जुनविषादयोगः through अध्यायः १८ — मोक्षसंन्यासयोगः); every link resolves to the matching chapter heading.

## Verified additions in the current publishing batch

- Brahma Sūtras: replaced the incomplete mūla mapping with all 555 TEI-located sūtras across the four adhyāyas and explicitly paired each root with the Śaṅkara source stream. Browser checks passed for all eight chapter readers (mūla: 134/157/186/78; Śaṅkara roots: 134/157/186/78), with no loading placeholders or page errors. This confirms root-text rendering and pairing; it does not establish complete witnesses for every other Brahma Sūtra commentary.
- Pure Brahma Sūtra pages now show a bold `1.1.1` locator above each mūla line (555/555 across all four adhyāyas); the bhāṣya page remains unnumbered in that style. Browser checks confirmed the locators and no leaked internal source markers.
- Corrected Sanskrit source selection for Kaṭha Vallīs, Muṇḍaka Khaṇḍas, Praśna questions, and the complete chapter sections of Bṛhadāraṇyaka and Chāndogya Śaṅkara-bhāṣyas. Aitareya now has three pinned mūla chapters and three matching Śaṅkara chapters; Śvetāśvatara has six pinned mūla chapters.
- The Brahma Sūtra Bhāmatī route now selects 16 separate, pinned Pāda files. It preserves the source's 550 locator occurrences and 548 distinct locator tuples; this witness is not asserted to cover a canonical 555-sūtra sequence.
- Manu–Medhātithi now has all 12 chapter texts as Devanāgarī mechanical transliterations of the pinned CC BY 4.0 IAST edition. The four chapter-8 source parts were checked for exact, nonoverlapping coverage of 8.1–8.420. Editorial source notes remain in metadata and are not presented as Sanskrit.
- All 12 Medhātithi files are now connected to their matching Manu Sanskrit-bhāṣya chapter routes with per-file hashes and the edition attribution retained.
- Added Gītā source matching for Dhanapati and Madhusūdana chapter-wise commentaries. This expands the locally available commentary routes but does not claim that every named Gītā commentary is transcribed.
- Fixed final virāma handling in the IAST converter and regenerated Viṣṇusmṛti (100 chapters) and Bṛhaspati (29 chapters) Sanskrit files from their pinned GRETIL source data.
- Added Parāśara–Mādhavīya Sanskrit chapter text from the pinned Vishvasa witness, mapped to all 12 English chapter units with explicit mūla/commentary boundaries. Added Vāsiṣṭha chapters 22–30 from the pinned GRETIL TEI witness, retaining separate Wikisource and GRETIL license credits for the combined route.
- Split the Kena mūla, Kena Śaṅkara-bhāṣya, Kauṣītaki, and Maitrāyaṇīya sources at their native divisions; each edition keeps its shared contents targets while its Sanskrit text resolves to the correct source units. Added the 16-Pāda Ratnaprabhā GRETIL source mapping.
- Expanded the Skanda exact chapter-page crosswalk by 402 verified native-page mappings, leaving 11 English subdivisions without separately attested boundaries. The clean build generated 109 work pages and 342 edition templates; focused source validators and the template/reader checks passed.
- Still unresolved: all ten Madhva Upaniṣad commentary index routes; Viṣṇu/Nandapaṇḍita and Baudhāyana/Govinda Svāmin; Kullūka's unproofread capture; Skanda's 11 unsplit English subdivisions; Garuḍa's 24 pending chapter transcriptions; Mārkaṇḍeya chapters 135–137; Agni chapter 369; Liṅga chapter 32; and Brahmavaivarta chapter 7. These remain source gaps and are not labeled complete.

## Brahma Sūtra section reader pass

- All Sanskrit Brahma Sūtra editions retain the shared 190-entry contents list and muted root-sūtra / normal commentary styling. Selecting an adhikaraṇa filters the reader to that section's root sūtras and attached commentary, excluding unnumbered opening material.
- Printed source locators now take precedence over positional counting. This prevents Rāmānuja's opening verse from shifting the first sūtra and preserves the source numbering in Bhāmatī and Ratnaprabhā. A missing locator is inferred only when two adjacent printed locators establish an uninterrupted sequence. Śaṅkara's explicitly paired roots keep their verified sequence fallback.
- Root-only routes now tag every canonical root with its locator, so their section links filter the selected Pāda directly. The reader resolves the Pāda from the URL if a fragment is absent.
- This pass changes section isolation and presentation only. Pinned Brahma Sūtra bhāṣya sources remain Śaṅkara, Rāmānuja, Bhāmatī, and Ratnaprabhā; the other listed commentary options still lack pinned commentary text and are not described as complete editions.

## Purāṇa English chapter titles (2027-01-02)

- All seven Purāṇa catalog outlines that lacked Wisdomlib chapter naming now carry named chapter units: Vāyu (111), Bhaviṣya (585), Brahmavaivarta (276), Varāha (218), Vāmana (96), Kūrma (99), and Matsya (291).
- `Scriptures/Data/purana-english-chapter-titles.json` stores the curated title inventory by source division; `Code/Maintenance/sync_purana_english_chapter_titles.py` installs it into the catalog. The build treats this file as build-only source data and omits it from the public asset tree.
- Clean build validation: 11,628 public files, 143 work pages, 450 edition templates, and 57,166 linked unit templates; site size 986 MB. `verify-library-work-templates.py` validates 143 work pages, 450 edition templates, and 49,585 unit-template instances; `verify-purana-chapter-readers.py` validates 20 Purāṇa chapter readers and 7,135 chapter routes.
