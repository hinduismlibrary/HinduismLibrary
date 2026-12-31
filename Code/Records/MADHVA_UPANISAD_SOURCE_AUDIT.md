# Madhva Upaniṣad Bhāṣya source audit

Audit date: 2026-12-31

## Result

No fully verified Sanskrit transcription with a compatible reuse basis was found for the five unresolved Madhva-bhāṣya routes. No Sanskrit commentary files or route additions were created. The pinned Sanskrit text pages for the base Upaniṣads remain separate from the commentary routes.

The current progress ledger counts 220 unresolved edition units:

| Route | Units | Finding |
| --- | ---: | --- |
| Kena Upaniṣad, Madhva bhāṣya | 34 | Modern Sanskrit editions found; no compatible license. |
| Praśna Upaniṣad, Madhva bhāṣya | 6 | Modern Sanskrit editions found; no compatible license. |
| Muṇḍaka Upaniṣad, Madhva bhāṣya | 6 | Included in the 1969 collected edition; no compatible license. No standalone older Sanskrit transcript located. |
| Māṇḍūkya Upaniṣad, Madhva bhāṣya | 12 | Modern Sanskrit editions found; no compatible license. |
| Chāndogya Upaniṣad, Madhva bhāṣya | 162 | Modern Sanskrit editions found; no compatible license. |
| **Total** | **220** | No source text imported. |

The counts are the figures in `LIBRARY_EDITION_TEMPLATE_PROGRESS.md`; they describe the existing loader units, not a claim that each route has been transcribed.

## Sources checked

### Collected Sanskrit edition

Internet Archive item [Sarvamula-Granthah: Prasthanathrayi — Upanishath Prashthana](https://archive.org/details/Prasthanathrayi-UpanishathPrashthana) is described as Madhva’s commentary on the ten principal Upaniṣads, with readings from an old manuscript, edited by Bannanje Govindacharya and published in 1969. Its metadata names Akhila Bharatha Madhva Maha Mandala as rights holder and declares [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/). The no-derivatives condition does not permit making the site’s normalized, navigable text transcription, so this witness was not imported.

### Modern edited Sanskrit editions

Internet Archive metadata identifies these complete modern editions:

- [Talavakara (Kena) Upaniṣad, Madhvacharya Bhāṣya with eight subcommentaries](https://archive.org/details/talavakara-kena-upanishad-madhvacharya-bhashya-with-8-sub-commentaries), Vishva Madhwa Maha Parishat, first edition November 2007, critically edited by B. R. Venkateshacharya.
- [Praśna Upaniṣad, Madhvacharya bhāṣya with thirteen subcommentaries](https://archive.org/details/prashna-upanishad-madhvacharya-bhasya-with-13-sub-commentaries), Vishva Madhwa Maha Parishat, 2005, critically edited by Vadirajacharya Karanam.
- [Māṇḍūkya Upaniṣad, Madhvacharya bhāṣya with seven commentaries](https://archive.org/details/mandukya-upanishad-madhvacharya-bhashya-with-7-sub-commentaries), Vishva Madhwa Maha Parishat, 1998, edited by Krishnacharya Upadhyaya.
- [Chāndogya Upaniṣad Bhāṣya with Padārtha Kaumudī](https://archive.org/details/chandogya-upanishad-bhashaya-of-madhvacharya-with-padartha-koumudi-commentary-of-sri-vedesatirtha), Poornaprajna Samshodhana Mandiram, 2004, edited by Ranganatha Katti and Shanakaranarayana Adiga.
- [Chāndogya Upaniṣad Bhāṣya with Vyāsatīrtha’s Ṭippaṇī](https://archive.org/details/chandogyopanishadbhashyam-vyasateerthara-tippani-umchandogya-upanishad-bhashaya-), Vidyadhisha Post-Graduate Sanskrit Research Centre, edited by Krishnacharya Upadhyaya; the Archive record gives no publication year.

These records expose PDFs and OCR derivatives but do not provide a reuse license for the modern editions. Their exact text was not copied. Archive metadata searches for standalone “Mundaka/Muṇḍaka Madhvacharya bhāṣya” editions did not return a comparable Sanskrit edition; the 1969 collected work above is the direct witness located for that route.

### Public-domain Vasu editions are English translations

The older [Sacred Books of the Hindus collection](https://archive.org/details/Sacred_Books_of_the_Hindus) includes S. C. Vasu’s public-domain English translations: *Mundaka to Katha with Madhwa Bhashya* (1909), *Isa to Mandukya with Madhwa Bhashya* (1911), and *Chandogya Upanisad* (1910). The 1924 edition of the first volume is catalogued as containing Sanskrit Upaniṣad text, English translation, and Madhvacharya commentaries. The inspected Vasu text has English prose under “Madhva’s Commentary”; it is not a Sanskrit transcription of the bhāṣya. OCR for the 1909/1911/1910 items has no Devanāgarī characters. These witnesses can support English-edition provenance but cannot fill the requested Sanskrit commentary routes.

### Online indexes and text repositories

- [Sanskrit Wikisource](https://sa.wikisource.org/) and the local `wikisource-sanskrit-sources.json` provide base-text pages for the five Upaniṣads, but no Madhva-bhāṣya route or pinned commentary witness. Searches for the relevant Sanskrit title/commentary combinations returned no Madhva text pages.
- [Wisdom Library’s Kena Madhva commentary index](https://www.wisdomlib.org/hinduism/book/kena-upanishad-madhva-commentary) and corresponding Praśna, Muṇḍaka, Māṇḍūkya, and Chāndogya pages are English commentary pages, not Sanskrit bhāṣya transcriptions. They were not treated as source text.
- The public [`vishvAsa/mAdhvam`](https://github.com/vishvAsa/mAdhvam) repository was checked. Its `content` branch has 5,831 tree entries and no source paths for the five Upaniṣads or their bhāṣyas. GitHub reports no repository license, so it would not provide an affirmative reuse grant even if a matching text were present.
- GRETIL’s [corpus index](https://gretil.sub.uni-goettingen.de/gretil.html) lists Madhva works and the Brahmasūtra with Madhva’s bhāṣya, but no Kena, Praśna, Muṇḍaka, Māṇḍūkya, or Chāndogya Madhva-bhāṣya transcription.

## Scope of the next pass

Reopen only if a scan/edition with the complete Sanskrit commentary and a clear permission to transcribe, normalize, and publish its text is supplied or identified. The 1969 CC BY-NC-ND edition is a strong witness for checking readings, but it cannot be converted into the site’s HTML reader under the stated license. No text has been guessed or synthesized from translations.
