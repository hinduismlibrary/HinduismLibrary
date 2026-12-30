const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const sourcePath = "Code/JS/library-sanskrit-source.js";
const source = fs.readFileSync(sourcePath, "utf8");
const instrumented = source.replace(
  /\}\)\(\);\s*$/,
  "window.__sanskritSourceTest = { extractSourceSection, extractGitaShankaraChapter, cleanWikitext };\n})();"
);
assert.notEqual(instrumented, source, "could not expose section extractor to the regression fixture");

const windowStub = {
  location: { pathname: "/advaita/pages/test/", origin: "https://example.test", hash: "" },
  addEventListener() {}
};
const documentStub = {
  currentScript: null,
  body: { classList: { contains: () => false } },
  createElement: () => ({
    value: "",
    set innerHTML(value) { this.value = String(value || ""); }
  })
};
vm.runInNewContext(instrumented, { window: windowStub, document: documentStub, URL, URLSearchParams });

const extractSourceSection = windowStub.__sanskritSourceTest.extractSourceSection;
const extractGitaShankaraChapter = windowStub.__sanskritSourceTest.extractGitaShankaraChapter;
const cleanWikitext = windowStub.__sanskritSourceTest.cleanWikitext;
const markerOnlySource = [
  "पूर्वपीठिका",
  "एकादशोऽध्यायः",
  "प्रथमः श्लोकः ॥११.१॥",
  "अध्यायैकादशस्य पाठः।",
  "द्वितीयः श्लोकः ॥११.२॥",
  "अध्यायैकादशस्य द्वितीयः पाठः।",
  "द्वादशोऽध्यायः",
  "प्रथमः श्लोकः ॥१२.१॥",
  "अध्यायद्वादशस्य पाठः।"
].join("\n");

const firstVerse = extractSourceSection(markerOnlySource, "११.१");
assert.match(firstVerse, /प्रथमः श्लोकः/u);
assert.match(firstVerse, /अध्यायैकादशस्य पाठः/u);
assert.doesNotMatch(firstVerse, /द्वितीयः श्लोकः|अध्यायद्वादशस्य पाठः/u);

const eleventhChapter = extractSourceSection(markerOnlySource, "11");
assert.match(eleventhChapter, /प्रथमः श्लोकः/u);
assert.match(eleventhChapter, /द्वितीयः श्लोकः/u);
assert.doesNotMatch(eleventhChapter, /अध्यायद्वादशस्य पाठः/u);

const shankaraGita = [
  "त्रयोदशोऽध्यायः",
  "इदं शरीरं कौन्तेय क्षेत्रमित्यभिधीयते ॥१३.१॥",
  "शाङ्करभाष्यं क्षेत्रं शरीरम् इति।",
  "किमेतावन्मात्रेण ज्ञानं ज्ञातव्यं ॥२.९॥ इत्यादि cross-reference।",
  "क्षेत्रज्ञं चापि मां विद्धि सर्वक्षेत्रेषु भारत ॥१३.२॥",
  "अन्तिमः पाठः ॥१३.३५॥",
  "चतुर्दशोऽध्यायः",
  "गुणत्रयविभागयोगः ॥१४.१॥"
].join("\n");
const thirteenthChapter = extractGitaShankaraChapter(shankaraGita, 13);
assert.match(thirteenthChapter, /इदं शरीरं कौन्तेय/u);
assert.match(thirteenthChapter, /क्षेत्रज्ञं चापि मां विद्धि/u);
assert.match(thirteenthChapter, /अन्तिमः पाठः ॥१३\.३५॥/u);
assert.doesNotMatch(thirteenthChapter, /चतुर्दशोऽध्यायः|गुणत्रयविभागयोगः/u);
assert.equal(extractGitaShankaraChapter(shankaraGita, 18), "", "a missing source chapter must not fall back to all prior chapters");

const monograph = fs.readFileSync("Scriptures/Data/WikisourceSanskrit/90c798eee9d11bb6.txt", "utf8");
const actualThirteenthChapter = extractGitaShankaraChapter(cleanWikitext(monograph), 13);
assert.ok(actualThirteenthChapter.length > 20000, "the real Shankara chapter 13 must not stop at a commentary cross-reference");
assert.match(actualThirteenthChapter, /॥१३\.३५॥/u);
assert.equal(extractGitaShankaraChapter(cleanWikitext(monograph), 18), "", "the 17-chapter monograph must not repeat as chapter 18");

console.log("Sanskrit source chapter sections pass.");
