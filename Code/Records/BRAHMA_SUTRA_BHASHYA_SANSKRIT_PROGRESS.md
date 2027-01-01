# Brahma Sūtra Sanskrit Bhāṣya Progress Log

Live target: https://hinduismlibrary.github.io/HinduismLibrary/pages/library-work/brahma-sutras/

## Running log (UTC)

- **2027-01-01T15:50Z — Indike/Pramāṇa batch started:** Imported the Pramāṇa (indike.org) typed witnesses for **Bhāskara, Madhva, Śrīkaṇṭha (Śaiva-bhāṣya), and Śrīpati (Śrīkara-bhāṣya)**. Added `Code/Maintenance/import_indike_brahmasutra.py`, four Pāda-isolated source families under `Scriptures/Data/Pramana/`, and `indike-brahma-sutra-source-additions.json`. Reader JS now handles these four witnesses with the same canonical-root + commentary pairing as Śaṅkara/Rāmānuja/Nimbārka. Build and library template validation passed. Source limits retained in the manifest: Madhva's Pramāṇa entry currently exposes only 1.1–1.3; Bhāskara and Śrīkaṇṭha are marked partial by Pramāṇa; Śrīpati is marked available. No missing text was invented.

- **2027-01-01T16:05Z — Sringeri batch (Kalpataru + Parimala) pushed:** Imported **कल्पतरुः** (Amalānanda) and **परिमलः** (Appayya Dīkṣita) from Advaita Śāradā (Sringeri). Added `Code/Maintenance/import_sringeri_brahmasutra.py` and `sringeri-brahma-sutra-source-additions.json`. Kalpataru covers all 190 adhikaraṇa ranges; Parimala covers 186/190, with the 4 missing source ranges (`2.4.7`, `2.4.9–2.4.12`, `3.2.31–3.2.37`, `3.2.38–3.2.41`) left as visible gaps rather than invented text. Build and library template validation passed.

- **2027-01-01T16:35Z — Full Madhva + remaining commentaries pushed:** Replaced the partial Indike Madhva placeholder with the full 16-Pāda Madhva mUlam text from `vishvAsa/mAdhvam` (`import_madhva_bhashya.py`, 564 source recension locators aligned to the canonical 555 roots by root similarity; first sūtra supplemented from `sarva-prastutiH`). All 190 ranges render canonical root + prose for Madhva. Also imported **गोविन्दभाष्यम्** (Baladeva Vidyābhūṣaṇa) from the per-Pāda vishvAsa Markdown (`import_baladeva_bhashya.py`, 558 source locators; all 190 ranges covered, 553/555 canonical sūtras have prose; 2.3.52–2.3.53 absent from the typed witness). Added **अणुभाष्यम्** (Vallabha) and **विज्ञानामृतभाष्यम्** (Vijñānabhikṣu) from the vishvAsa `sarva-prastutiH` Markdown with Pramāṇa fallback for unlisted sections (`import_vishvasa_brahmasutra.py`); source gaps remain visible (Vallabha: 6 ranges lacking prose in the available typed witnesses; Vijñānabhikṣu: 15 ranges lacking prose, mostly 3.2–3.3). All four editions now use the shared aligned canonical-root + commentary range reader, and template/range checks pass. No missing Sanskrit was invented.

- **2027-01-01T17:05Z — Nyāyanirṇaya imported:** Imported **न्यायनिर्णयः** (Ānandagiri) from all 28 Advaita Śāradā (Sringeri) `nyayanirnaya` pages (11,685 source paragraphs) with `Code/Maintenance/import_sringeri_nyayanirnaya.py`. Sringeri exposes continuous Q-numbered paragraphs without adhikaraṇa IDs; the source stream is mapped sequentially across the canonical sūtra sequence in proportion to the corresponding Śaṅkara-bhāṣya segment lengths, and that provisional alignment is explicitly recorded in the manifest and progress log. All 190 ranges now carry source prose; exact adhikaraṇa boundary placement remains provisional pending an adhikaraṇa-marked witness. Build and template validation passed.

## Status by Sanskrit edition

| Edition | Source | Status |
|---|---|---|
| ब्रह्मसूत्राणि — संस्कृतपाठः | GRETIL canonical root witness in repo | Existing; root-only reader works |
| शाङ्करभाष्यम् | GRETIL | Existing; full paired reader works |
| श्रीभाष्यम् | Wikisource (two volumes) | Existing; all four Adhyāyas work |
| भास्करभाष्यम् | Pramāṇa / Indike | **Imported (partial source witness preserved)** |
| वेदान्तपारिजातसौरभम् | Pramāṇa / Gaudiya Grantha Mandira | Existing; full paired reader works |
| अणुभाष्यम् | vishvAsa `sarva-prastutiH` + Pramāṇa fallback | **Imported; available typed witnesses cover most ranges; 6 source-gap ranges preserved** |
| मध्वभाष्यम् | `vishvAsa/mAdhvam` full mUlam + sarva-prastutiH | **Imported; all 190 ranges covered with 564-sūtra source aligned to 555 roots** |
| गोविन्दभाष्यम् | vishvAsa per-Pāda Govindabhāṣya Markdown | **Imported; all 190 ranges covered; 2 sūtras absent from source** |
| शैवभाष्यम् | Pramāṇa / Indike | **Imported (partial source witness preserved)** |
| श्रीकरभाष्यम् | Pramāṇa / Indike | **Imported** |
| विज्ञानामृतभाष्यम् | vishvAsa `sarva-prastutiH` + Pramāṇa fallback | **Imported; available typed witness covers 502/555 sūtras; 15 source-gap ranges preserved** |
| भामती | Wikisource | Existing; full paired reader works |
| रत्नप्रभा | GRETIL | Existing; full paired reader works |
| न्यायनिर्णयः | Advaita Śāradā (Sringeri) | **Imported; all 190 ranges carry source prose; provisional proportional sūtra alignment because source exposes no adhikaraṇa markers** |
| कल्पतरुः | Advaita Śāradā (Sringeri) | **Imported; all 190 adhikaraṇa ranges have commentary** |
| परिमलः | Advaita Śāradā (Sringeri) | **Imported; 186/190 ranges covered; 4 source gaps preserved** |
