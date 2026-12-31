# Hinduism Library

**A digital library of Hindu scriptures, Sanskrit texts, English translations, philosophy, and Indological research.**

[Browse the library](https://hinduismlibrary.github.io/HinduismLibrary/) · [Purana library](https://hinduismlibrary.github.io/HinduismLibrary/pages/purana-library/) · [Site map (XML)](https://hinduismlibrary.github.io/HinduismLibrary/sitemap.xml)

Hinduism Library brings primary texts and research together for readers exploring the Vedas, Upanishads, Itihasas, Puranas, Smritis, Agamas, Vedanta, and Sanskrit commentaries (bhashyas). Depending on the work, a reading page may include the Sanskrit source, an English translation, IAST transliteration, word-for-word glosses, and commentary. This material supports close reading and makes translation choices easier to check against the source.

## Site map

The collection spans Hindu scriptures, Vedanta philosophy, Sanskrit commentaries, and related historical and Indological research.

```mermaid
flowchart LR
    A[Hinduism Library]
    A --> B[Scripture and text collections]
    A --> C[Philosophy and commentary]
    A --> D[Articles and research]

    B --> B1[Vedas and Upanishads]
    B --> B2[Itihasas]
    B --> B3[Puranas]
    B --> B4[Smritis]
    B --> B5[Agamas]

    C --> C1[Vedanta and Bhashyas]
    C --> C2[Advaita Vedanta]
    C --> C3[Buddhist philosophy]

    D --> D1[Hindu traditions]
    D --> D2[Indology and history]
    D --> D3[Textual studies]
```

| Collection | Browse |
| --- | --- |
| Vedas, Vedanta, and Upanishads | [Prasthanatrayi and Upanishads](https://hinduismlibrary.github.io/HinduismLibrary/#prasthanatrayi) |
| Itihasas | [Ramayana and Mahabharata](https://hinduismlibrary.github.io/HinduismLibrary/#itihasa) |
| Puranas | [Purana collection and study resources](https://hinduismlibrary.github.io/HinduismLibrary/pages/purana-library/) |
| Smritis | [Smriti catalogue](https://hinduismlibrary.github.io/HinduismLibrary/#smritis) |
| Agamas | [Article on the scriptural status of the Agamas](https://hinduismlibrary.github.io/HinduismLibrary/articles/a-case-for-the-scriptural-validity-of-the-agamas/) |
| Bhashyas and Advaita Vedanta | [Advaita treatises and stotrams](https://hinduismlibrary.github.io/HinduismLibrary/pages/advaita-treatises-and-stotrams/) |
| Indology and history | [Indology collection](https://hinduismlibrary.github.io/HinduismLibrary/pages/indology/) |

Some entries are full reading pages, while others are catalogue records or links to outside references. The scope and format vary by text.

## Texts and translations

Paid AI language models have assisted with complete English translations for many works for which the project did not find a complete translation in the sources it reviewed. This describes the project's source review; it is not a claim that no other translation exists. Where Sanskrit source material and references are available, readers can compare them with the English. AI-assisted translations may contain errors and should be checked against source editions and other scholarship.

## Repository map

- [`Scriptures/`](Scriptures/) — Sanskrit works, reading pages, indexes, and text data
- [`Articles/`](Articles/) — essays on Hindu traditions, philosophy, history, and textual studies
- [`Other/`](Other/) — reference and Indology pages
- [`Website/`](Website/) — site home page and media
- [`Code/`](Code/) — site builder, templates, source records, and maintenance tools

## Build the site

Generate the site from the source folders with:

```sh
python3 Code/build_site.py
```
