# Kullūka Manusmṛti source audit

Status: **not ready to import as finished reader text**. No site route or shared resolver/catalog file was changed.

## Existing Sanskrit Wikisource snapshot

The isolated snapshot at `Scriptures/Data/KullukaWikisource/source/all-pages.json` contains all 545 page revisions from the Nirṇaya Sāgar Press fourth edition (Mumbai, 1909), including pages 35–522, which contain the twelve chapters. Its validator passes:

```text
Kullūka source snapshot validated: 545 pinned pages, 12 chapters, 1909 print pagination, CC BY-SA 4.0.
```

All page IDs, revision IDs, wikitext hashes, and page numbers are pinned. The transcribed material is not uniformly proofread: 157 pages are level 1 (unproofread), 387 are level 3 (proofread), and one is level 4 (validated). The 157 unproofread pages are:

| Coverage | Unproofread scan pages |
| --- | --- |
| Front matter | 4–5, 7–30 |
| Chapter 1 (35–61) | none |
| Chapter 2 (62–109) | none |
| Chapter 3 (110–164) | none |
| Chapter 4 (165–211) | none |
| Chapter 5 (212–244) | none |
| Chapter 6 (245–263) | none |
| Chapter 7 (264–301) | none |
| Chapter 8 (302–373) | none |
| Chapter 9 (374–428) | 406, 414–428 |
| Chapter 10 (429–452) | 429–434, 436–452 |
| Chapter 11 (453–498) | 453–498 |
| Chapter 12 (499–522) | 499–522 |
| Index matter | 523–534, 536–545 |

These are page-quality gaps, not absent pages: all 545 pages are present in the snapshot. The snapshot records exact source revisions and hashes, but the 157 level-1 pages have not been checked against the scans. It must not be presented as a fully proofread text.

## Other public source witnesses checked

### UT Austin / DharmaNexus Kullūka e-text

The pinned TEI source is:

`https://raw.githubusercontent.com/con-jo-ry/ilx_skt/895fc555503a37bd8dd40cfeeeb1c20d67218251/corpus/dharmanexus/SA_GSD36_utaustin_kulluka_manvarthamuktavali.xml`

SHA-256: `edced129ca2289e3ee4fb9cfb3e5cc77febb245f17e8c924f261b8a217c4ed00` (1,868,083 bytes). Its header identifies the work as *Mānavadharmaśāstra with Manvarthamuktāvalī*, attributes the legacy source to UT Austin’s South Asia Institute Sanskrit OER, and declares CC BY-SA 4.0. The source contains all twelve chapters and the Kullūka commentary. Its own legacy header says the transcriptions are “largely unproofread”; it also says the source edition identifications were LLM-assisted and should be checked. So it is a stronger licensed coverage lead, but not verified enough to attach as finished reader text.

UT Austin’s public Kullūka resource page points to the commentary document and an Acharya edition scan: <https://sites.utexas.edu/sanskrit/resources/dharmasastra/kulluka/>. The DharmaNexus metadata’s 1946 edition identification is explicitly marked as needing verification, so this audit does not treat that date as established evidence.

### GRETIL

GRETIL’s `sa_manusmRti.xml` identifies printed Kullūka editions as its source basis and provides Manu’s Sanskrit root verses with variant/analysis markup. The file body does not include the Kullūka commentary; it therefore cannot fill the commentary gap. GRETIL declares CC BY-NC-SA 4.0, which is also not a suitable unrestricted redistribution source for the library.

## Decision

Do not create or connect a Kullūka route from the current witnesses as a completed text. A future import needs the full commentary checked against a page-quality witness, with every unproofread Wikisource page reviewed or replaced by a proofread equivalent. The existing snapshot remains isolated and its validation evidence is reproducible with `Code/Checks/validate_kulluka_wikisource_snapshot.py`.
