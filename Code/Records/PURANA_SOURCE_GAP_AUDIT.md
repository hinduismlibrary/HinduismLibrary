# Purāṇa source-gap audit

This pass checked the unresolved Sanskrit edition routes in the current template catalog and source manifests. No source text was added and no shared catalog, resolver, or reader code was changed. Internet Archive OCR was treated as a discovery aid only; it was not treated as verified Sanskrit.

## Findings

| Route / gap | Current evidence | Reuse and mapping status | Decision |
|---|---|---|---|
| Garuḍa Purāṇa, English chapters 168–191 | The current Dutt-to-Sanskrit additions map 223 of 248 English chapters directly; chapter 192 has a separate two-record verse-range mapping. The remaining 24 are exactly 168–191. Existing Sanskrit Wikisource pages are usable under the route’s CC BY-SA 4.0 source terms, but the Dutt edition’s medical material is grouped/ordered differently, so no exact unit-to-unit mapping has been established. A Jībānanda Vidyāsāgara 1890 scan is available at [Internet Archive](https://archive.org/details/kakp_garuda-purana-jibananda-vidyasagara-1890-jivananda-vidyasagar-calcutta); its item metadata says CC0. | The scan and its OCR are a candidate witness, not a verified 24-chapter crosswalk. | Keep the 24 English entries source-only; do not bind them by ordinal or publish OCR as text. |
| Mārkaṇḍeya Purāṇa, chapters 135–137 | The route has local Sanskrit Wikisource text through 134. Existing source citations point to the 1879 Jībānanda edition: [ch. 135, viewer n601](https://archive.org/details/tzeo_markandeya-purana-jibananda-vidyasagara-1879-jivananda-vidyasagar-calcutta/page/n601/mode/1up), [ch. 136, viewer n603](https://archive.org/details/tzeo_markandeya-purana-jibananda-vidyasagara-1879-jivananda-vidyasagar-calcutta/page/n603/mode/1up), and [ch. 137 and conclusion, viewer n605–n606](https://archive.org/details/tzeo_markandeya-purana-jibananda-vidyasagara-1879-jivananda-vidyasagar-calcutta/page/n605/mode/1up). Internet Archive item metadata says CC0. | Printed scan witness exists; no full transcription has been manually checked against it. | Keep the three source citations only. |
| Agni Purāṇa, chapter 369 | Pinned Wikisource revisions 48041 (368) and 48042 (369) are byte-identical, and the body/colophon identify chapter 368. The existing gap record points to the public-domain 1879 Mitra vol. 3 scan, chapter 368 at [viewer n360](https://archive.org/details/in.ernet.dli.2015.486796/page/n360/mode/1up). This is the likely counterpart to the English/Wisdomlib chapter 369, but no transcription or exact mapping has been verified. | A scan lead exists; OCR/number correspondence alone is insufficient. | Leave chapter 369 unresolved. |
| Brahmavaivarta Purāṇa, Kṛṣṇajanmakhaṇḍa chapter 7 | The pinned Wikisource revision 122498 is a 591-byte header with an empty poem element. The 1888 Jībānanda vol. 2 scan is available at [Internet Archive](https://archive.org/details/gxts_brahmavaivarta-purana-volume-2-jivananda-vidyasagara-1888-jivananda-vidyasagar-calcutta); the item metadata says CC0. Its OCR places the chapter-6 colophon immediately before “सप्तमोऽध्यायः” and then verse 7.1; the heading occurs on the scan’s [leaf 94 / printed page 75](https://archive.org/details/gxts_brahmavaivarta-purana-volume-2-jivananda-vidyasagara-1888-jivananda-vidyasagar-calcutta/page/n94/mode/1up). | The printed chapter is present in a public-domain scan. Its OCR is not a verified transcription. | Do not substitute OCR for the blank reader unit. |
| Liṅga Purāṇa, Pūrvabhāga chapter 32 | Wikisource revision 45735 (“32”) is byte-identical to revision 45734 (“31”); both body and colophon identify 31. A public-domain 1885 Jībānanda scan is available at [Internet Archive](https://archive.org/details/doox_linga-purana-jivananda-vidyasagara-1885-jivananda-vidyasagar-calcutta). Prior scan inspection located the chapter-32 boundary across printed pages 144–145 (viewer pages approximately n146–n147), but the complete chapter text has not been verified. | Alternate printed witness exists; no complete checked transcription. | Leave chapter 32 unresolved. |
| Skanda Purāṇa, remaining English units | The catalog has 1,741 English chapter units. Existing exact division mappings cover 1,328 units. Added chapter-level mappings cover Kāśī 100/109 units, Avantī-kṣetra 70/72, and Revā 232/232, for 1,730/1,741 mapped overall. Each of the 402 new page mappings uses the English chapter number and a pinned Wikisource page whose native page title contains the corresponding Sanskrit division and Devanāgarī chapter number; the resolver check confirms the resulting local file. Kāśī’s residual nine units are English subdivisions 100a–100i; Wikisource supplies only one page for native chapter 100, with no separate verse boundaries for those subsections. Avantī’s residual units are English subdivisions 53a and 53b; Wikisource chapter 53 combines Sundara Kuṇḍa and Piśācamocana Tīrtha, without a verified split. Revā’s English chapters 1–232 match the pinned Sanskrit page titles 1–232, and chapter 232’s colophon closes the khaṇḍa. Source-index pages 233–237 are after that colophon and contain Hindi Satyanārāyaṇa-vrata material, so they are not mapped to English Revā chapters. | The native chapter title/number is the evidence for each direct mapping; the unmatched subdivisions have no independent native chapter page or verified textual boundary. | Keep only Kāśī 100a–100i and Avantī 53a/53b unmapped; do not duplicate a full source chapter into English subsections. |

## Additional gaps found while building full chapter readers

| Gap | Evidence | Treatment |
|---|---|---|
| Matsya Purāṇa chapter 277 | Pinned Wikisource revision 45641 (`WikisourceSanskrit/bb4bf3a6223ebcc8.txt`) contains only `{{मत्स्यपुराणम्}}`, an empty `<poem>`, and `[[वर्गः:मत्स्यपुराणम्]]`; no chapter text is present. | Marked as a visible source-gap chapter (`chapter-277`); no text was reconstructed. |
| Skanda Purāṇa Ambikā-khaṇḍa chapter 184 | The source range page title lists chapters 181–184, but the pinned file (`rp_75063749b8f0278b.txt`) contains only chapters 181–183 and ends at verse 183.70. | Chapters 181–183 are split and published; chapter 184 is a visible source-gap page. |

## Reproducible checks

Run from the repository root:

```sh
python - <<'PY'
import glob, json, re

catalog = json.load(open('Scriptures/Data/library-work-template-catalog.json'))['works']
work = next(w for w in catalog if w['id'] == 'garuda-purana')
maps = {}
records = {}
for path in glob.glob('Scriptures/Data/garuda-dutt-crosswalk-*-source-additions.json'):
    route = json.load(open(path))['routes']['garuda-purana/sanskrit-text']
    maps.update(route.get('duttChapterMap', {}))
    records.update(route.get('duttChapterRecords', {}))
garuda_units = work['outline']['divisions'][0]['units']

def roman(s):
    values = {'I':1,'V':5,'X':10,'L':50,'C':100,'D':500,'M':1000}
    total = previous = 0
    for char in reversed(s):
        value = values[char]
        total += -value if value < previous else value
        previous = max(previous, value)
    return total

nums = [roman(re.match(r'Chapter ([IVXLCDM]+)', u['label']).group(1)) for u in garuda_units]
covered = {int(n) for n in maps} | {int(n) for n in records}
assert len(nums) == 248
assert [n for n in nums if n not in covered] == list(range(168, 192))

skanda = next(w for w in catalog if w['id'] == 'skanda-purana')
crosswalk = json.load(open('Scriptures/Data/skanda-source-crosswalk-source-additions.json'))['routes']['skanda-purana/sanskrit-text']
cross = crosswalk['sourceDivisionByOutlineId']
page_cross = crosswalk['sourcePageByOutlineId']
def count_units(node):
    return len(node.get('units', [])) + sum(count_units(child) for child in node.get('children', []))
unmatched = []
mapped_count = 0
for book in skanda['outline']['divisions']:
    for section in book.get('children', []):
        if section.get('id') in cross:
            mapped_count += count_units(section)
            continue
        for unit in section.get('units', []):
            if unit.get('id') in page_cross:
                mapped_count += 1
            else:
                unmatched.append((book['label'], section['label'], unit['id'], unit['label']))
assert mapped_count == 1730
assert len(unmatched) == 11
assert [row[2] for row in unmatched] == [
    'doc423840', 'doc423841', 'doc423842', 'doc423843', 'doc423844',
    'doc423845', 'doc423846', 'doc423847', 'doc423848', 'doc425623', 'doc425624',
]
print('Garuḍa: 248 English units; 224 covered; unresolved 168–191 (24).')
print('Skanda: 1,741 English units; 1,730 covered by division and page crosswalks; 11 unresolved:', unmatched)

remaining = json.load(open('Scriptures/Data/remaining-purana-source-additions.json'))
gaps = {g['route']: g for g in remaining['gaps']}
assert gaps['brahmavaivarta-purana/sanskrit-text']['sourceGaps'][0]['id'] == 'brahmavaivarta-purana-3-7'
assert gaps['linga-purana/sanskrit-text']['sourceGaps'][0]['id'] == 'linga-purana-1-32'
agni = json.load(open('Scriptures/Data/brahma-agni-purana-source-additions.json'))['routes']['agni-purana/sanskrit-text']['sourceGaps'][0]
assert agni['chapter'] == 369 and agni['duplicateOfRevisionId'] == 48041 and agni['sourceRevisionId'] == 48042
print('Single-unit gaps confirmed: Agni 369, Brahmavaivarta 3.7, Liṅga 1.32.')
PY
```

The Skanda crosswalk adds only page routing to already pinned Wikisource text; it does not add or alter source text. The dedicated validator checks all 402 chapter-level routes and their number/division titles. The site build passed (10,467 public files, 109 library work pages, 342 edition templates). The full template validator reported no Skanda errors; its only failure is the separate in-progress Gītā Madhusūdana route, which has no generated edition page yet.
