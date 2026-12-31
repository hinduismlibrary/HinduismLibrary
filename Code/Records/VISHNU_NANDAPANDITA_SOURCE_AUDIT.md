# Viṣṇusmṛti–Nandapaṇḍita source audit

**Decision:** keep `visnu/sanskrit-with-nandapandita` unresolved. No route or reader data was changed in this audit.

## Pinned complete-source candidate

The `vishvAsa/kalpAntaram` repository at commit [`01f4f6bdd87be132e529299c0a6b4bd3be61205f`](https://github.com/vishvAsa/kalpAntaram/tree/01f4f6bdd87be132e529299c0a6b4bd3be61205f/dharmaH/smRtiH/viShNuH) contains files `001.md`–`100.md`. Its index credits V. Krishnamacharya’s *Viṣṇusmṛti with the commentary of Keśavavaijayantī of Nandapaṇḍita* (Adyar Library Series 93, 1964), and credits the typescript to I. Shima, collation to T. Hayashi under Y. Ikari, and Devanāgarī conversion to Vedapad software by Ralph Bunker. The files contain the Viṣṇusmṛti mūla, J. Jolly’s English translation, and explicitly labelled Nandapaṇḍita material.

The witness is **not complete for the commentary route**. A check of all 100 pinned chapter files found 2,854 root-text entries and 615 blocks labelled `नन्दपण्डितः (केशववैजयन्ती)`. Those blocks occur only in chapters 1–32; chapters 33–100 have none. Thus the 100-file chapter span must not be described as 100 chapters of Nandapaṇḍita commentary.

## Reuse status

The GitHub repository metadata reports no declared license, its `license` API endpoint returns 404, and the pinned tree has no `LICENSE`, `COPYING`, or license/readme file. The pinned [`_index.md`](https://github.com/vishvAsa/kalpAntaram/blob/01f4f6bdd87be132e529299c0a6b4bd3be61205f/dharmaH/smRtiH/viShNuH/_index.md) says the ancient text is public domain but the 1964 edition’s own matter, including notes, may be copyrighted; attribution is supplied. This is a rights caveat, not permission to redistribute the digital transcription. The Nandapaṇḍita commentary is old, but this particular transcription and its editorial choices do not have an explicit compatible reuse grant.

Internet Archive records for the two-volume 1964 edition—[`in.ernet.dli.2015.467669`](https://archive.org/details/in.ernet.dli.2015.467669) and [`in.ernet.dli.2015.495234`](https://archive.org/details/in.ernet.dli.2015.495234)—have no `rights` or `licenseurl` metadata. They are useful scan leads, not reuse clearance for the transcription. The first record’s generic title is *The Adyar Library Series*; the second is titled *Viṣṇusmṛti with the Commentary Keśavavaijayantī of Nandapaṇḍita*.

The pinned [GRETIL TEI witness](https://gretil.sub.uni-goettingen.de/gretil/corpustei/sa_viSNusmRti.xml), SHA-256 `3358f65cc7421572dc8f16eb52aa3885121ddc14d6ff6f26a617885d2694fd28` (2020-01-23), expressly declares CC BY-NC-SA 4.0. Its TEI body has 100 Viṣṇusmṛti adhyāyas but only mūla `<p>`/`<lg>` units and sandhi-analysis notes; it has no Nandapaṇḍita bhāṣya divisions. It therefore supports the existing mūla route only, not the commentary route.

Searches of the Sanskrit Wikisource API for `केशववैजयन्ती`, `नन्दपण्डित विष्णुस्मृतिः`, and related terms did not find a Viṣṇu–Nandapaṇḍita transcription; the `केशववैजयन्ती` result was an unrelated *Navarātrapradīpa*. Internet Archive title searches surfaced the 1964 scan rather than a separately licensed complete text.

## Revisit conditions

Reopen this route only if a rights-compatible witness is found that both (a) explicitly permits reuse of its transcription or provides a verifiably public-domain edition, and (b) supplies the commentary coverage and chapter mapping intended by the route. Until then, keep the current GRETIL mūla attribution and the 100-chapter mūla route separate from Nandapaṇḍita’s commentary.
