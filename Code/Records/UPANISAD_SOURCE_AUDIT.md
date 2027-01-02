# Upaniṣad Sanskrit route audit

This record covers the source-bounded Sanskrit routes added in `upanishad-native-source-additions.json`. It does not claim that every Upaniṣad or every commentary in the site catalog has a Sanskrit witness.

## Verified routes

- **Kena mūla:** four native Khaṇḍas from Sanskrit Wikisource revision 407400. The printed mantra counts are 9, 5, 12, and 9.
- **Kena with Śaṅkara Bhāṣya:** four native Khaṇḍas from revision 334086, split only at the witness's printed Khaṇḍa headings.
- **Kauṣītaki mūla:** four native Adhyāyas from revision 417915, split at the printed Adhyāya headings and bounded by the Upaniṣad's title and colophon in the source witness.
- **Maitrāyaṇīya mūla:** seven native Prapāṭhakas from revision 398073, split at the printed Prapāṭhaka colophons. The complete text instance is used; a preceding partial summary in the source page is excluded.

The source revision IDs and source-page SHA-256 values are stored with the route records. Split-file hashes are also checked by the validator.

## Kena catalog discrepancy

The existing Kena English-derived outline has 34 verse labels: Part One 8, Part Two 5, Part Three 12, and Part Four 9. The pinned Sanskrit mūla witness has 35 numbered mantras: 9, 5, 12, and 9, respectively. This audit leaves the English outline unchanged. The Sanskrit contents route follows the four source Khaṇḍas and keeps all 35 source mantras; it neither adds a synthetic English label nor drops or renumbers a Sanskrit mantra.

The 34/35 difference is retained as an explicit catalog/source discrepancy pending an editorial decision about whether the Kena English-derived first-part outline should be reconciled.

## Scope limits

Only the four routes listed above were split and checked here. This does not add unverified commentaries (including Kena Madhva) or claim complete Upaniṣad bhāṣya coverage. Other Upaniṣad routes remain governed by their existing source records and coverage.

## Check

Run:

```sh
python Code/Checks/validate-upanishad-native-source-splits.py
```

The check verifies pinned-source and split-file hashes, native division counts and markers, the 34-item English Kena catalog count, and that every generated reader page routes to exactly its intended single local source file.

## Commentary source additions (2027-01-02)

The following additional complete commentary witnesses are now pinned in dedicated `*-source-additions.json` manifests:

- **Raṅgarāmānuja** on Kena (4 Khaṇḍas), Kaṭha (6 Vallīs), Praśna (6 Praśnas), Śvetāśvatara (6 Adhyāyas), and Kauṣītaki (4 Adhyāyas): Sanskrit Wikisource Page-namespace revisions pinned per page in `Code/Maintenance/rangaramanuja-upanishad-source-pages.json`. Kena and Kaṭha pages are page-quality-level-1 (unproofread OCR). The Śvetāśvatara and Kauṣītaki sections come from a combined printed volume that also carries Vīrarāghava's Pariṣkāra; Prasna's edition carries a Tippani of unstated authorship. Those layers are disclosed in the route quality note rather than silently attributed. Prasna printed page 1 is absent from the Wikisource scan and is transcribed from PDF page 5 of the CC0 Internet Archive scan of the same 1951 edition (`rangaramanujaprasnopanishadbhasyadrkcvaradacharidttatacharya1951ocr`); footnotes on that page are omitted and noted in the manifest.
- **Rāmatīrtha**, *Dīpikā* on Maitrāyaṇīya: seven Prapāṭhakas extracted from the Internet Archive OCR of E. B. Cowell's printed edition (`maitryupaniatmai00cowe`). OCR is unproofread; the separate `Anubhūtiprakāśa` appendix is excluded.
- **Upanishad Brahmayogin**, *Vivaraṇa* on Kauṣītaki: four Adhyāyas from the 1921 Adyar *Samanya Vedanta Upanishads* OCR (`qDRG_the-samanya-vedanta-upanishads-with-the-commentary-of-shri-upanishad-brahma-yogi`, CC0 metadata). The partial Maitrāyaṇīya commentary in the same volume is not imported.

Chapter files are split only at printed chapter openings/colophons; OCR readings are retained without correction. Source-quality and license metadata are retained in the route manifests and are not displayed on the generated commentary contents pages. `python3 Code/Checks/validate_ramatirtha_brahmayogin_upanishad_comments.py` checks the route keys, hashes, reader file routing, school groups, and cross-work contamination.

The five Madhva commentary routes remain unresolved for the reasons documented in `MADHVA_UPANISAD_SOURCE_AUDIT.md`; no new source was found that resolves them.
