const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const sourcePath = "Code/JS/library-sanskrit-source.js";
const source = fs.readFileSync(sourcePath, "utf8");
const instrumented = source.replace(
  /\}\)\(\);\s*$/,
  "window.__sanskritSourceTest = { extractSourceSection, extractGitaShankaraChapter, cleanWikitext, commentaryBlocks, hasAttachedCommentary, displayRootText, rootOnlyBlocks };\n})();"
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
const commentaryBlocks = windowStub.__sanskritSourceTest.commentaryBlocks;
const hasAttachedCommentary = windowStub.__sanskritSourceTest.hasAttachedCommentary;
const displayRootText = windowStub.__sanskritSourceTest.displayRootText;
const rootOnlyBlocks = windowStub.__sanskritSourceTest.rootOnlyBlocks;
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

const brahmaSutraText = cleanWikitext(fs.readFileSync("Scriptures/Data/WikisourceSanskrit/08f2f78e0ca9b5df.txt", "utf8"));
const brahmaSutraTextBlocks = commentaryBlocks(brahmaSutraText, "ब्रह्मसूत्रम्/प्रथमः अध्यायः/प्रथमः पादः");
const firstBrahmaSutra = brahmaSutraTextBlocks.find(block => block.type === "root");
assert.match(firstBrahmaSutra.lines.join(" "), /अथातो ब्रह्मजिज्ञासा/u);
assert.doesNotMatch(displayRootText(firstBrahmaSutra.lines), /ब्रसू-/u, "source locator is not part of the visible sūtra");
assert.ok(brahmaSutraTextBlocks.some(block => block.type === "prose" && /शाङ्करभाष्यम्/u.test(block.lines.join(" "))));
const pureBrahmaSutras = rootOnlyBlocks(brahmaSutraText, "ब्रह्मसूत्रम्/प्रथमः अध्यायः/प्रथमः पादः");
assert.ok(pureBrahmaSutras.length > 0, "the pure Brahma Sūtra route must retain root sūtras");
assert.ok(pureBrahmaSutras.every(block => block.type === "root"), "the pure Brahma Sūtra route must discard bhāṣya prose");
assert.doesNotMatch(pureBrahmaSutras.flatMap(block => block.lines).join(" "), /शाङ्करभाष्यम्|अत्र अथशब्दः/u, "the pure Brahma Sūtra route must not include Śaṅkara's commentary");

const brahmaShankara = cleanWikitext(fs.readFileSync("Scriptures/Data/GRETILSanskrit/261b5e73c1fa4618.txt", "utf8"));
const brahmaShankaraBlocks = commentaryBlocks(brahmaShankara, "ब्रह्मसूत्राणि — शाङ्करभाष्यम् — प्रथमाध्यायः");
const brahmaShankaraRootIndex = brahmaShankaraBlocks.findIndex(block => block.type === "root" && /अथातो ब्रह्मजिज्ञासा/u.test(block.lines.join(" ")));
assert.ok(brahmaShankaraRootIndex >= 0);
assert.ok(brahmaShankaraBlocks.some(block => block.type === "prose" && /तत्राथाब्द/u.test(block.lines.join(" "))));
assert.equal(hasAttachedCommentary(brahmaShankaraBlocks, brahmaShankaraRootIndex), true, "a Brahma Sūtra with following bhāṣya is paired");
const unpairedBrahmaBlocks = commentaryBlocks(
  "अथातो ब्रह्मजिज्ञासा ( ब्रसू-१,१.१ । )",
  "ब्रह्मसूत्राणि — शाङ्करभाष्यम्"
);
const unpairedBrahmaRootIndex = unpairedBrahmaBlocks.findIndex(block => block.type === "root");
assert.equal(hasAttachedCommentary(unpairedBrahmaBlocks, unpairedBrahmaRootIndex), false, "a root sūtra without attached bhāṣya stays normal-colored");

const mundakaText = cleanWikitext(fs.readFileSync("Scriptures/Data/WikisourceSanskrit/6005bc44a0825e25.txt", "utf8"));
const mundakaTextBlocks = commentaryBlocks(extractSourceSection(mundakaText, "1.1"), "मुण्डकोपनिषद्");
assert.ok(mundakaTextBlocks.some(block => block.type === "root" && /ॐ ब्रह्मा देवानां/u.test(block.lines.join(" "))));

const mundakaShankara = cleanWikitext(fs.readFileSync("Scriptures/Data/WikisourceSanskrit/0a133a02ad803d5f.txt", "utf8"));
const mundakaShankaraBlocks = commentaryBlocks(extractSourceSection(mundakaShankara, "1.1"), "मुण्डकोपनिषद्भाष्यम्");
assert.ok(mundakaShankaraBlocks.some(block => block.type === "root" && /ॐ ब्रह्मा देवानां/u.test(block.lines.join(" "))));
assert.ok(mundakaShankaraBlocks.some(block => block.type === "prose" && /ब्रह्मा परिवृढो/u.test(block.lines.join(" "))));

const chandogyaShankara = cleanWikitext(fs.readFileSync("Scriptures/Data/WikisourceSanskrit/0bd2d1498d218f04.txt", "utf8"));
const chandogyaShankaraBlocks = commentaryBlocks(extractSourceSection(chandogyaShankara, "1.1"), "छान्दोग्योपनिषद्भाष्यम्");
assert.ok(chandogyaShankaraBlocks.some(block => block.type === "root" && /ओमित्येतदक्षरमुद्गीथमुपासीत/u.test(block.lines.join(" "))));
assert.ok(chandogyaShankaraBlocks.some(block => block.type === "prose" && /परमात्मनोऽभिधानं/u.test(block.lines.join(" "))));
assert.doesNotMatch(displayRootText(["अथातो ब्रह्मजिज्ञासा ( ब्रसू-१,१.१ । )"]), /ब्रसू-/u);

console.log("Sanskrit source sections and root/commentary pairs pass.");
