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
