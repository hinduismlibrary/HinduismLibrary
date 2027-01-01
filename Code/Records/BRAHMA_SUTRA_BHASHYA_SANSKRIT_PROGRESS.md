# Brahma Sūtra Sanskrit Bhāṣya Progress Log

Live target: https://hinduismlibrary.github.io/HinduismLibrary/pages/library-work/brahma-sutras/

## Running log (UTC)

- **2027-01-01T15:50Z — Indike/Pramāṇa batch started:** Imported the Pramāṇa (indike.org) typed witnesses for **Bhāskara, Madhva, Śrīkaṇṭha (Śaiva-bhāṣya), and Śrīpati (Śrīkara-bhāṣya)**. Added `Code/Maintenance/import_indike_brahmasutra.py`, four Pāda-isolated source families under `Scriptures/Data/Pramana/`, and `indike-brahma-sutra-source-additions.json`. Reader JS now handles these four witnesses with the same canonical-root + commentary pairing as Śaṅkara/Rāmānuja/Nimbārka. Build and library template validation passed. Source limits retained in the manifest: Madhva's Pramāṇa entry currently exposes only 1.1–1.3; Bhāskara and Śrīkaṇṭha are marked partial by Pramāṇa; Śrīpati is marked available. No missing text was invented.

## Status by Sanskrit edition

| Edition | Source | Status |
|---|---|---|
| ब्रह्मसूत्राणि — संस्कृतपाठः | GRETIL canonical root witness in repo | Existing; root-only reader works |
| शाङ्करभाष्यम् | GRETIL | Existing; full paired reader works |
| श्रीभाष्यम् | Wikisource (two volumes) | Existing; all four Adhyāyas work |
| भास्करभाष्यम् | Pramāṇa / Indike | **Imported (partial source witness preserved)** |
| वेदान्तपारिजातसौरभम् | Pramāṇa / Gaudiya Grantha Mandira | Existing; full paired reader works |
| अणुभाष्यम् | Archive.org scan | Pending |
| मध्वभाष्यम् | Pramāṇa / Indike | **Imported; source exposes 1.1–1.3 only** |
| गोविन्दभाष्यम् | Archive.org scan | Pending |
| शैवभाष्यम् | Pramāṇa / Indike | **Imported (partial source witness preserved)** |
| श्रीकरभाष्यम् | Pramāṇa / Indike | **Imported** |
| विज्ञानामृतभाष्यम् | Archive.org scan | Pending |
| भामती | Wikisource | Existing; full paired reader works |
| रत्नप्रभा | GRETIL | Existing; full paired reader works |
| न्यायनिर्णयः | Advaita Śāradā (Sringeri) | Pending |
| कल्पतरुः | Advaita Śāradā (Sringeri) | Pending |
| परिमलः | Advaita Śāradā (Sringeri) | Pending |
