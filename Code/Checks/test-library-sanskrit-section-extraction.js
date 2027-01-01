const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const sourcePath = "Code/JS/library-sanskrit-source.js";
const source = fs.readFileSync(sourcePath, "utf8");
const instrumented = source.replace(
  /\}\)\(\);\s*$/,
  "window.__sanskritSourceTest = { extractSourceSection, extractGitaShankaraChapter, extractBrahmaSutraSourceChapter, brahmaSutraSourceRangeBlocks, brahmaSutraTaggedRangeBlocks, hideBrahmaSutraUnitOutsideRange, cleanWikitext, commentaryBlocks, hasAttachedCommentary, displayRootText, rootOnlyBlocks, renderCommentaryText, renderPlainText };\n})();"
);
assert.notEqual(instrumented, source, "could not expose section extractor to the regression fixture");

const windowStub = {
  location: { pathname: "/advaita/pages/test/", origin: "https://example.test", hash: "", search: "" },
  addEventListener() {}
};
function elementStub() {
  return {
    value: "",
    children: [],
    dataset: {},
    className: "",
    textContent: "",
    style: { setProperty() {} },
    set innerHTML(value) { this.value = String(value || ""); },
    append(child) { this.children.push(child); },
    replaceChildren(...children) { this.children = children; }
  };
}
const documentStub = {
  currentScript: null,
  body: { dataset: {}, classList: { contains: () => false, add() {} } },
  createElement: elementStub,
  createTextNode: text => ({ textContent: String(text) })
};
vm.runInNewContext(instrumented, { window: windowStub, document: documentStub, URL, URLSearchParams });

const extractSourceSection = windowStub.__sanskritSourceTest.extractSourceSection;
const extractGitaShankaraChapter = windowStub.__sanskritSourceTest.extractGitaShankaraChapter;
const extractBrahmaSutraSourceChapter = windowStub.__sanskritSourceTest.extractBrahmaSutraSourceChapter;
const brahmaSutraSourceRangeBlocks = windowStub.__sanskritSourceTest.brahmaSutraSourceRangeBlocks;
const brahmaSutraTaggedRangeBlocks = windowStub.__sanskritSourceTest.brahmaSutraTaggedRangeBlocks;
const hideBrahmaSutraUnitOutsideRange = windowStub.__sanskritSourceTest.hideBrahmaSutraUnitOutsideRange;
const cleanWikitext = windowStub.__sanskritSourceTest.cleanWikitext;
const commentaryBlocks = windowStub.__sanskritSourceTest.commentaryBlocks;
const hasAttachedCommentary = windowStub.__sanskritSourceTest.hasAttachedCommentary;
const displayRootText = windowStub.__sanskritSourceTest.displayRootText;
const rootOnlyBlocks = windowStub.__sanskritSourceTest.rootOnlyBlocks;
const renderCommentaryText = windowStub.__sanskritSourceTest.renderCommentaryText;
const renderPlainText = windowStub.__sanskritSourceTest.renderPlainText;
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

const ramanujaVolumeTwo = cleanWikitext(
  fs.readFileSync("Scriptures/Data/WikisourceSanskrit/1fbb607c6f755c56.txt", "utf8")
);
const ramanujaChapterThree = extractBrahmaSutraSourceChapter(ramanujaVolumeTwo, 3);
assert.ok(ramanujaChapterThree.length > 100000, "Rāmānuja Adhyāya 3 must span to the real Adhyāya 4 boundary");
assert.match(ramanujaChapterThree, /^३\.१\.१(?:\s|$)/u);
assert.doesNotMatch(ramanujaChapterThree, /^४\.१\.१(?:\s|$)/mu, "Rāmānuja Adhyāya 3 must exclude Adhyāya 4");
const ramanujaSourceSutra339 = brahmaSutraSourceRangeBlocks(ramanujaChapterThree, "3.3.39-3.3.39");
assert.equal(ramanujaSourceSutra339.filter(block => block.type === "root").length, 1);
assert.match(ramanujaSourceSutra339[0].lines.join(" "), /आदरालोपः/u, "the pinned witness's source-numbered sūtra 39 is parsed");
assert.ok(ramanujaSourceSutra339.some(block => block.type === "prose" && /अथ स्यात्/u.test(block.lines.join(" "))), "the source-numbered sūtra 39 commentary is available");
const ramanujaVolumeOne = cleanWikitext(
  fs.readFileSync("Scriptures/Data/WikisourceSanskrit/853b1c7d5157a1dd.txt", "utf8")
);
const ramanujaChapterCache = new Map([
  [1, extractBrahmaSutraSourceChapter(ramanujaVolumeOne, 1)],
  ...[2, 3, 4].map(chapter => [chapter, extractBrahmaSutraSourceChapter(ramanujaVolumeTwo, chapter)])
]);
const allRamanujaRanges = Object.values(
  JSON.parse(fs.readFileSync("Scriptures/Data/brahma-sutra-adhikarana-ranges.json", "utf8")).ranges
);
for (const rangeRecord of allRamanujaRanges) {
  const range = `${rangeRecord.start}-${rangeRecord.end}`;
  const [chapter, pada] = rangeRecord.start.split(".").map(Number);
  const canonicalRootText = fs.readFileSync(
    `Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-${chapter}-pada-${pada}.txt`,
    "utf8"
  );
  const blocks = brahmaSutraSourceRangeBlocks(ramanujaChapterCache.get(chapter), range, canonicalRootText);
  const [firstSutra, lastSutra] = [rangeRecord.start, rangeRecord.end].map(locator => Number(locator.split(".")[2]));
  const expectedLocators = Array.from({ length: lastSutra - firstSutra + 1 }, (_item, index) => `${chapter}.${pada}.${firstSutra + index}`);
  const actualLocators = blocks.filter(block => block.type === "root").map(block => block.locator);
  assert.equal(JSON.stringify(actualLocators), JSON.stringify(expectedLocators), `Rāmānuja contents range ${range} must contain only its exact sūtras`);
}
const ramanujaCanonicalSutra339 = brahmaSutraSourceRangeBlocks(
  ramanujaChapterThree,
  "3.3.39-3.3.39",
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-3.txt", "utf8")
);
assert.match(ramanujaCanonicalSutra339[0].lines.join(" "), /कामादीतरत्र/u, "canonical 3.3.39 uses the matching source sūtra 38");
assert.ok(ramanujaCanonicalSutra339.some(block => block.type === "prose" && /छान्दोग्ये श्रूयते/u.test(block.lines.join(" "))), "canonical 3.3.39 keeps its own Śrībhāṣya");
const ramanujaCanonicalSutra339Text = ramanujaCanonicalSutra339.map(block => block.lines.join(" ")).join(" ");
assert.match(ramanujaCanonicalSutra339Text, /पुण्डरीकं वेश्म/u, "the quoted Chāndogya passage has its Sanskrit reading restored");
assert.match(ramanujaCanonicalSutra339Text, /रूपेणाभिनिष्पद्यते/u, "the quoted Chāndogya passage has the complete verb restored");
assert.match(ramanujaCanonicalSutra339Text, /सर्वस्य वशी सर्वस्येशानः/u, "the quoted Bṛhadāraṇyaka passage has its Sanskrit reading restored");
assert.doesNotMatch(ramanujaCanonicalSutra339Text, /पुण्डी#ाकं|रूपेणाभिनि#ेष्पद्यते|सवर्स्य/u, "the selected Śrībhāṣya does not render known transcription artifacts");
assert.doesNotMatch(ramanujaCanonicalSutra339.map(block => block.lines.join(" ")).join(" "), /अथ स्यात्|आदरालोपः/u, "the next source-numbered sūtra and commentary are excluded");
const ramanujaCanonicalSutra340 = brahmaSutraSourceRangeBlocks(
  ramanujaChapterThree,
  "3.3.40-3.3.40",
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-3.txt", "utf8")
);
assert.match(ramanujaCanonicalSutra340[0].lines.join(" "), /आदरादलोपः/u, "canonical 3.3.40 displays its canonical root");
assert.ok(ramanujaCanonicalSutra340.some(block => block.type === "prose" && /अथ स्यात्/u.test(block.lines.join(" "))), "the source-numbered sūtra 39 commentary is attached to canonical 3.3.40");
const ramanujaCanonicalSutra348 = brahmaSutraSourceRangeBlocks(
  ramanujaChapterThree,
  "3.3.48-3.3.48",
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-3.txt", "utf8")
);
assert.match(ramanujaCanonicalSutra348[0].lines.join(" "), /दर्शनाच् च/u);
assert.ok(ramanujaCanonicalSutra348.some(block => block.type === "prose" && /एवं प्राप्ते प्रचक्ष्महे/u.test(block.lines.join(" "))), "the combined source root stays with its adjacent canonical sūtras");
assert.doesNotMatch(ramanujaCanonicalSutra348.map(block => block.lines.join(" ")).join(" "), /दर्शयति च श्रुतिरुपासनोपादानानियमम्/u, "a later duplicate source root cannot steal sūtra 3.3.48 commentary");
const ramanujaCanonicalSutra325 = brahmaSutraSourceRangeBlocks(
  ramanujaChapterThree,
  "3.2.25-3.2.25",
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-2.txt", "utf8")
);
assert.ok(ramanujaCanonicalSutra325.some(block => block.type === "prose" && /इतश्च प्रकृतैतावत्त्वमेव/u.test(block.lines.join(" "))), "a source locator with transposed chapter and pāda still maps to canonical 3.2.25");
const ramanujaCanonicalSutra336 = brahmaSutraSourceRangeBlocks(
  ramanujaChapterThree,
  "3.3.6-3.3.6",
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-3.txt", "utf8")
);
assert.ok(ramanujaCanonicalSutra336.some(block => block.type === "prose" && /एवं चोदनाद्यविशेषा/u.test(block.lines.join(" "))), "a source locator with the wrong pāda still maps to canonical 3.3.6");
const ramanujaCanonicalSutra3421 = brahmaSutraSourceRangeBlocks(
  ramanujaChapterThree,
  "3.4.21-3.4.21",
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-4.txt", "utf8")
);
assert.ok(ramanujaCanonicalSutra3421.some(block => block.type === "prose" && /इदमिदानीं चिन्त्यते/u.test(block.lines.join(" "))), "a malformed doubled-dot source locator still maps to canonical 3.4.21");
assert.doesNotMatch(ramanujaCanonicalSutra3421.map(block => block.lines.join(" ")).join(" "), /पुरुषार्थाधिकरणं समाप्तम्/u, "the preceding adhikaraṇa colophon is not included");
const ramanujaCanonicalSutra1428 = brahmaSutraSourceRangeBlocks(
  ramanujaChapterCache.get(1),
  "1.4.28-1.4.28",
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-1-pada-4.txt", "utf8")
);
assert.match(ramanujaCanonicalSutra1428[0].lines.join(" "), /एतेन सर्वे व्याख्याता/u, "canonical root text fills the Rāmānuja witness's omitted root formula");
assert.ok(ramanujaCanonicalSutra1428.some(block => block.type === "prose" && /पादचतुष्टयोक्तन्यायकलापेन/u.test(block.lines.join(" "))), "rootless Rāmānuja source 1.4.29 commentary maps to canonical sūtra 1.4.28");
documentStub.body.dataset = { workId: "brahma-sutras", edition: "sanskrit-with-ramanuja-bhashya" };
windowStub.location.search = "?sutra-range=3.3.39-3.3.39&adhikarana=25";
const renderedRamanujaSutra339 = elementStub();
renderedRamanujaSutra339.dataset.sourceTitle = "श्रीभाष्यम्/द्वितीयः भागः";
renderedRamanujaSutra339.closest = () => null;
renderCommentaryText(
  renderedRamanujaSutra339,
  ramanujaChapterThree,
  null,
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-3.txt", "utf8")
);
const renderedRamanujaBlocks = renderedRamanujaSutra339.children[0].children;
assert.equal(renderedRamanujaBlocks[0].className, "library-commentary-verse", "Rāmānuja mūla uses the grey root-sūtra style");
assert.match(renderedRamanujaBlocks[0].children[0].textContent, /कामादीतरत्र/u);
assert.equal(renderedRamanujaBlocks[1].className, "library-commentary-prose", "Rāmānuja bhāṣya follows the root in normal text");
assert.match(renderedRamanujaBlocks[1].textContent, /छान्दोग्ये श्रूयते/u);
assert.doesNotMatch(renderedRamanujaBlocks[1].textContent, /अथ स्यात्/u);
assert.equal(renderedRamanujaBlocks.filter(block => block.className === "library-commentary-verse").length, 1);

const nimbarkaRanges = Object.values(
  JSON.parse(fs.readFileSync("Scriptures/Data/brahma-sutra-adhikarana-ranges.json", "utf8")).ranges
);
documentStub.body.dataset = { workId: "brahma-sutras", edition: "sanskrit-with-nimbarka-bhashya" };
const nimbarkaPadaCache = new Map();
for (const rangeRecord of nimbarkaRanges) {
  const range = `${rangeRecord.start}-${rangeRecord.end}`;
  const [chapter, pada] = rangeRecord.start.split(".").map(Number);
  const padaKey = `${chapter}.${pada}`;
  if (!nimbarkaPadaCache.has(padaKey)) {
    nimbarkaPadaCache.set(padaKey, fs.readFileSync(
      `Scriptures/Data/Pramana/Nimbarka/adhyaya-${String(chapter).padStart(2, "0")}-pada-${String(pada).padStart(2, "0")}.txt`,
      "utf8"
    ));
  }
  const rootText = fs.readFileSync(
    `Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-${chapter}-pada-${pada}.txt`,
    "utf8"
  );
  const blocks = brahmaSutraSourceRangeBlocks(nimbarkaPadaCache.get(padaKey), range, rootText);
  const [firstSutra, lastSutra] = [rangeRecord.start, rangeRecord.end].map(locator => Number(locator.split(".")[2]));
  const expectedLocators = Array.from(
    { length: lastSutra - firstSutra + 1 },
    (_item, index) => `${chapter}.${pada}.${firstSutra + index}`
  );
  const actualLocators = blocks.filter(block => block.type === "root").map(block => block.locator);
  assert.equal(JSON.stringify(actualLocators), JSON.stringify(expectedLocators), `Nimbārka contents range ${range} must contain only its exact sūtras`);
  assert.ok(blocks.some(block => block.type === "prose"), `Nimbārka range ${range} must keep its commentary`);
}
documentStub.body.dataset = { workId: "brahma-sutras", edition: "sanskrit-with-nimbarka-bhashya" };
windowStub.location.search = "?sutra-range=1.1.1-1.1.1&adhikarana=1";
const renderedNimbarkaSutra111 = elementStub();
renderedNimbarkaSutra111.dataset.sourceTitle = "ब्रह्मसूत्राणि — वेदान्तपारिजातसौरभम्";
renderedNimbarkaSutra111.closest = () => null;
renderCommentaryText(
  renderedNimbarkaSutra111,
  nimbarkaPadaCache.get("1.1"),
  null,
  fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-1-pada-1.txt", "utf8")
);
const renderedNimbarkaBlocks = renderedNimbarkaSutra111.children[0].children;
assert.equal(renderedNimbarkaBlocks[0].className, "library-commentary-verse", "Nimbārka mūla uses the grey root-sūtra style");
assert.match(renderedNimbarkaBlocks[0].children[0].textContent, /अथातो ब्रह्मजिज्ञासा/u);
assert.doesNotMatch(renderedNimbarkaBlocks[0].children[0].textContent, /जिज्ष/u, "the recurring typed jṣ error is normalized to jñ");
assert.equal(renderedNimbarkaBlocks[1].className, "library-commentary-prose", "Nimbārka Saurabha follows the root in normal text");
assert.equal(renderedNimbarkaBlocks[2].children[0].className, "library-commentary-layer-label", "the available Kaustubha layer stays separately labeled");
assert.equal(renderedNimbarkaBlocks.filter(block => block.className === "library-commentary-verse").length, 1);

const shankaraBoundaryFixture = [
  "२५ कामाद्यधिकरणम् / सू. ३९",
  "[[ROOT]]",
  "कामादीतरत्र तत्र चायतनादिभ्यः",
  "[[/ROOT]]",
  "एवं गुणोपसंहारो द्रष्टव्यः ॥ ३९ ॥",
  "२६ आदराधिकरणम् / सू. ४०-४१",
  "[[ROOT]]",
  "आदरादलोपः",
  "[[/ROOT]]",
  "छान्दोग्ये वैश्वानरविद्याम् ॥ ४० ॥"
].join("\n\n");
const shankaraBoundaryBlocks = commentaryBlocks(shankaraBoundaryFixture, "शाङ्करभाष्यम्", true, true);
assert.ok(shankaraBoundaryBlocks.some(block => block.type === "prose" && /गुणोपसंहारो/u.test(block.lines.join(" "))), "the selected Śaṅkara prose remains present");
assert.doesNotMatch(shankaraBoundaryBlocks.map(block => block.lines.join(" ")).join(" "), /२६ आदराधिकरणम्/u, "the next adhikaraṇa heading is not attached to the selected sūtra");
documentStub.body.dataset = {};
windowStub.location.search = "";
const bhamatiFailingRanges = [
  ["1.1.12-1.1.19", 8],
  ["1.4.11-1.4.13", 3],
  ["2.1.30-2.1.31", 2],
  ["3.2.7-3.2.8", 2],
  ["3.3.1-3.3.4", 4],
  ["4.1.7-4.1.10", 4],
  ["4.2.18-4.2.19", 2],
  ["4.3.7-4.3.14", 8],
  ["4.4.10-4.4.14", 5]
];
for (const [range, expectedRoots] of bhamatiFailingRanges) {
  const [chapter, pada] = range.split("-")[0].split(".");
  const bhamati = fs.readFileSync(
    `Scriptures/Data/WikisourceSanskrit/Bhamati/chapter-${String(chapter).padStart(2, "0")}-pada-${String(pada).padStart(2, "0")}.txt`,
    "utf8"
  );
  const rootText = fs.readFileSync(
    `Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-${chapter}-pada-${pada}.txt`,
    "utf8"
  );
  const blocks = brahmaSutraTaggedRangeBlocks(bhamati, range, rootText);
  assert.equal(
    blocks.filter(block => block.type === "root").length,
    expectedRoots,
    `Bhāmatī range ${range} must contain exactly its tagged root sūtras`
  );
  if (range === "1.1.12-1.1.19") {
    const roots = blocks.filter(block => block.type === "root").flatMap(block => block.lines).join(" ");
    assert.match(roots, /कामाच् च नानुमानापेक्षा/u, "missing Bhāmatī root text is restored from the canonical Sanskrit witness");
    assert.match(roots, /अस्मिन्न् अस्य च तद्योगं शास्ति/u);
  }
}
const ratnaprabha = fs.readFileSync("Scriptures/Data/GRETILSanskrit/Ratnaprabha/chapter-03-pada-02.txt", "utf8");
const ratnaprabhaRootText = fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-2.txt", "utf8");
const ratnaprabhaRange = brahmaSutraTaggedRangeBlocks(ratnaprabha, "3.2.7-3.2.8", ratnaprabhaRootText);
assert.equal(ratnaprabhaRange.filter(block => block.type === "root").length, 2);
assert.match(ratnaprabhaRange[0].lines.join(" "), /तदभावो नाडीषु/u);
assert.ok(ratnaprabhaRange.some(block => block.type === "prose" && /तदेतत्स्वपन/u.test(block.lines.join(" "))));
const allAdhikaranaRanges = Object.values(
  JSON.parse(fs.readFileSync("Scriptures/Data/brahma-sutra-adhikarana-ranges.json", "utf8")).ranges
);
const taggedSourceCache = new Map();
const canonicalRootCache = new Map();
for (const rangeRecord of allAdhikaranaRanges) {
  const range = `${rangeRecord.start}-${rangeRecord.end}`;
  const [chapter, pada] = rangeRecord.start.split(".");
  const sourceFile = edition => edition === "bhamati"
    ? `Scriptures/Data/WikisourceSanskrit/Bhamati/chapter-${String(chapter).padStart(2, "0")}-pada-${String(pada).padStart(2, "0")}.txt`
    : `Scriptures/Data/GRETILSanskrit/Ratnaprabha/chapter-${String(chapter).padStart(2, "0")}-pada-${String(pada).padStart(2, "0")}.txt`;
  const rootFile = `Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-${chapter}-pada-${pada}.txt`;
  if (!canonicalRootCache.has(rootFile)) canonicalRootCache.set(rootFile, fs.readFileSync(rootFile, "utf8"));
  const [firstSutra, lastSutra] = [rangeRecord.start, rangeRecord.end].map(locator => Number(locator.split(".")[2]));
  const expectedLocators = Array.from({ length: lastSutra - firstSutra + 1 }, (_item, index) => `${chapter}.${pada}.${firstSutra + index}`);
  for (const edition of ["bhamati", "ratnaprabha"]) {
    const path = sourceFile(edition);
    if (!taggedSourceCache.has(path)) taggedSourceCache.set(path, fs.readFileSync(path, "utf8"));
    const blocks = brahmaSutraTaggedRangeBlocks(taggedSourceCache.get(path), range, canonicalRootCache.get(rootFile));
    const actualLocators = blocks.filter(block => block.type === "root").map(block => block.locator);
    assert.equal(JSON.stringify(actualLocators), JSON.stringify(expectedLocators), `${edition} contents range ${range} must contain only its exact sūtras`);
  }
}
const bhamatiRange = fs.readFileSync("Scriptures/Data/WikisourceSanskrit/Bhamati/chapter-03-pada-03.txt", "utf8");
const bhamatiRootText = fs.readFileSync("Scriptures/Data/GRETILSanskrit/BrahmaSutras/adhyaya-3-pada-3.txt", "utf8");
documentStub.body.dataset = { workId: "brahma-sutras", edition: "sanskrit-with-vachaspati-misra-bhashya" };
windowStub.location.search = "?sutra-range=3.3.1-3.3.4&adhikarana=1";
const bhamatiHost = elementStub();
const bhamatiUnit = { id: "pada-3", hidden: false };
bhamatiHost.dataset.sourceTitle = "भामती/तृतीयः अध्यायः";
bhamatiHost.closest = selector => selector === ".library-template-unit" ? bhamatiUnit : null;
renderCommentaryText(bhamatiHost, bhamatiRange, null, bhamatiRootText);
const renderedBhamatiBlocks = bhamatiHost.children[0].children;
assert.equal(renderedBhamatiBlocks.filter(block => block.className === "library-commentary-verse").length, 4);
assert.ok(renderedBhamatiBlocks.some(block => block.className === "library-commentary-prose" && /पूर्वेण संगतिमाह/u.test(block.textContent)));
assert.equal(bhamatiUnit.hidden, false, "the selected Pāda stays visible");
const otherPadaHost = elementStub();
const otherPadaUnit = { id: "pada-2", hidden: false };
otherPadaHost.closest = selector => selector === ".library-template-unit" ? otherPadaUnit : null;
assert.equal(renderCommentaryText(otherPadaHost, bhamatiRange, null), true);
assert.equal(otherPadaUnit.hidden, true, "unselected Pāda readers are hidden on an isolated adhikaraṇa page");
documentStub.body.dataset = { workId: "brahma-sutras", rootOnlyText: "true" };
const plainOtherPadaHost = elementStub();
const plainOtherPadaUnit = { id: "pada-2", hidden: false };
plainOtherPadaHost.closest = selector => selector === ".library-template-unit"
  ? plainOtherPadaUnit
  : selector === 'body[data-root-only-text="true"]' ? documentStub.body : null;
renderPlainText(plainOtherPadaHost, "अथातो ब्रह्मजिज्ञासा ( ब्रसू-3.3.1 । )", null);
assert.equal(plainOtherPadaUnit.hidden, true, "pure Sanskrit pages also hide the three unselected Pādas");
documentStub.body.dataset = {};
windowStub.location.search = "";
const toDevanagariDigits = value => String(value).replace(/[0-9]/g, digit => "०१२३४५६७८९"[Number(digit)]);
for (const chapter of [2, 3, 4]) {
  const ramanujaChapter = extractSourceSection(ramanujaVolumeTwo, String(chapter));
  assert.match(
    ramanujaChapter,
    new RegExp("^" + toDevanagariDigits(chapter) + "\\.१\\.१$", "mu"),
    "Rāmānuja volume 2 contains the start of Adhyāya " + chapter
  );
  for (const otherChapter of [2, 3, 4].filter(number => number !== chapter)) {
    assert.doesNotMatch(
      ramanujaChapter,
      new RegExp("^" + toDevanagariDigits(otherChapter) + "\\.१\\.१$", "mu"),
      "Rāmānuja Adhyāya " + chapter + " must not include Adhyāya " + otherChapter
    );
  }
  const ramanujaBlocks = commentaryBlocks(ramanujaChapter, "श्रीभाष्यम्");
  assert.ok(ramanujaBlocks.length > 0, "Rāmānuja Adhyāya " + chapter + " renders source text");
  assert.doesNotMatch(
    ramanujaBlocks.flatMap(block => block.lines).join(" "),
    /^[०-९]+(?:\.[०-९]+){1,4}$/mu,
    "numeric source locators are not visible as commentary"
  );
}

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

const brahmaShankaraHost = elementStub();
brahmaShankaraHost.dataset.sourceTitle = "ब्रह्मसूत्राणि — शाङ्करभाष्यम् — प्रथमाध्यायः";
brahmaShankaraHost.closest = () => null;
renderCommentaryText(brahmaShankaraHost, brahmaShankara, null);
const renderedShankaraBlocks = brahmaShankaraHost.children[0].children;
const renderedShankaraRoots = renderedShankaraBlocks
  .filter(block => block.className === "library-commentary-verse")
  .flatMap(block => block.children);
assert.equal(
  renderedShankaraRoots.length,
  brahmaShankaraBlocks.filter(block => block.type === "root").reduce((total, block) => total + block.lines.length, 0),
  "every parsed Śaṅkara root sūtra remains visible in the grey-bar style"
);
assert.ok(renderedShankaraRoots.every(block => block.className === "library-commentary-root-verse"));
assert.ok(renderedShankaraBlocks.some(block => block.className === "library-commentary-prose"));
assert.equal(hasAttachedCommentary(brahmaShankaraBlocks, brahmaShankaraRootIndex), true, "a Brahma Sūtra with following bhāṣya is paired");
const unpairedBrahmaBlocks = commentaryBlocks(
  "अथातो ब्रह्मजिज्ञासा ( ब्रसू-१,१.१ । )",
  "ब्रह्मसूत्राणि — शाङ्करभाष्यम्"
);
const unpairedBrahmaRootIndex = unpairedBrahmaBlocks.findIndex(block => block.type === "root");
assert.equal(hasAttachedCommentary(unpairedBrahmaBlocks, unpairedBrahmaRootIndex), false, "fixture contains an unpaired root sūtra");

const unpairedBrahmaHost = elementStub();
unpairedBrahmaHost.dataset.sourceTitle = "ब्रह्मसूत्राणि — शाङ्करभाष्यम्";
unpairedBrahmaHost.closest = () => null;
assert.equal(renderCommentaryText(unpairedBrahmaHost, "अथातो ब्रह्मजिज्ञासा ( ब्रसू-१,१.१ । )", null), true);
const renderedBrahmaRoot = unpairedBrahmaHost.children[0].children[0].children[0];
assert.equal(renderedBrahmaRoot.className, "library-commentary-root-verse", "unpaired root sūtra in a bhāṣya edition keeps the grey bar");

const pairedBrahmaHost = elementStub();
pairedBrahmaHost.dataset.sourceTitle = "ब्रह्मसूत्राणि — शाङ्करभाष्यम्";
pairedBrahmaHost.closest = () => null;
renderCommentaryText(
  pairedBrahmaHost,
  "अथातो ब्रह्मजिज्ञासा ( ब्रसू-१,१.१ । )\nअत्र अथशब्दः आनन्तर्यार्थः।",
  null
);
const pairedBrahmaBlocks = pairedBrahmaHost.children[0].children;
assert.equal(pairedBrahmaBlocks[0].children[0].className, "library-commentary-root-verse");
assert.equal(pairedBrahmaBlocks[1].className, "library-commentary-prose", "actual bhāṣya stays normal-colored below the root");

const explicitlyMarkedCommentary = [
  "[[ROOT]]",
  "पराशर उवाच ।",
  "धर्मक्षेत्रे कुरुक्षेत्रे समवेता युयुत्सवः ॥१॥",
  "[[/ROOT]]",
  "टीकायाम् अस्य श्लोकस्य विवेचनम् । अन्यत्र उद्धृतं वचनम् ॥७।३॥",
  "अपरं वाक्यम् ।"
].join("\n");
const cleanedExplicitlyMarkedCommentary = cleanWikitext(explicitlyMarkedCommentary);
assert.match(cleanedExplicitlyMarkedCommentary, /^\[\[ROOT\]\]/u);
assert.match(cleanedExplicitlyMarkedCommentary, /\[\[\/ROOT\]\]/u);
const explicitlyMarkedBlocks = commentaryBlocks(
  cleanedExplicitlyMarkedCommentary,
  "पराशरस्मृतिः — माधवीयटीका"
);
assert.equal(explicitlyMarkedBlocks.filter(block => block.type === "root").length, 1);
assert.equal(explicitlyMarkedBlocks[0].lines.length, 2);
assert.ok(
  explicitlyMarkedBlocks.some(block => block.type === "prose" && /॥७।३॥/u.test(block.lines.join(" "))),
  "numbered citations in commentary stay normal prose when explicit mūla markers are present"
);
const markedCommentaryHost = elementStub();
markedCommentaryHost.dataset.sourceTitle = "पराशरस्मृतिः — माधवीयटीका";
markedCommentaryHost.closest = () => null;
assert.equal(renderCommentaryText(markedCommentaryHost, cleanedExplicitlyMarkedCommentary, null), true);
const markedCommentaryBlocks = markedCommentaryHost.children[0].children;
assert.equal(markedCommentaryBlocks[0].className, "library-commentary-verse");
assert.equal(markedCommentaryBlocks[0].children[0].className, "library-commentary-root-verse");
assert.doesNotMatch(markedCommentaryBlocks[0].children[0].textContent, /\[\[\/?ROOT\]\]/u);
assert.equal(markedCommentaryBlocks[1].className, "library-commentary-prose");
assert.doesNotMatch(markedCommentaryBlocks.map(block => block.textContent).join(" "), /\[\[\/?ROOT\]\]/u);
assert.throws(
  () => commentaryBlocks("[[ROOT]]\nश्लोकः ॥१॥", "पराशरस्मृतिः माधवीयटीका"),
  /markers are unbalanced/u
);

const parasaraMadhaviyaChapter = cleanWikitext(
  fs.readFileSync("Scriptures/Data/ParasharaMadhaviya/reader/chapter-01.txt", "utf8")
);
const parasaraMulaMarkerCount = (parasaraMadhaviyaChapter.match(/\[\[ROOT\]\]/g) || []).length;
const parasaraMadhaviyaBlocks = commentaryBlocks(
  parasaraMadhaviyaChapter,
  "पराशरस्मृतिः — माधवीयटीका — अध्यायः १"
);
const parasaraMadhaviyaRoots = parasaraMadhaviyaBlocks.filter(block => block.type === "root");
assert.ok(parasaraMulaMarkerCount > 0, "the real Parāśara chapter retains explicit source mūla markers");
assert.equal(
  parasaraMadhaviyaRoots.length,
  parasaraMulaMarkerCount,
  "only source-marked Parāśara mūla blocks become root blocks"
);
assert.ok(
  parasaraMadhaviyaBlocks.some(block => block.type === "prose" && /\[६६\]|॥ ५ ॥/u.test(block.lines.join(" "))),
  "source-numbered quotations and commentary remain ordinary prose in the actual chapter"
);
const parasaraMadhaviyaHost = elementStub();
parasaraMadhaviyaHost.dataset.sourceTitle = "पराशरस्मृतिः — माधवीयटीका — अध्यायः १";
parasaraMadhaviyaHost.closest = () => null;
assert.equal(renderCommentaryText(parasaraMadhaviyaHost, parasaraMadhaviyaChapter, null), true);
const parasaraRendered = parasaraMadhaviyaHost.children[0].children;
assert.equal(
  parasaraRendered.filter(block => block.className === "library-commentary-verse").length,
  parasaraMulaMarkerCount,
  "actual source mūla blocks render with the grey-bar root style"
);
assert.ok(parasaraRendered.some(block => block.className === "library-commentary-prose"));
assert.doesNotMatch(parasaraRendered.map(block => block.textContent).join(" "), /\[\[\/?ROOT\]\]/u);

const pureGitaHost = elementStub();
pureGitaHost.dataset.sourceTitle = "भगवद्गीता/अर्जुनविषादयोगः";
pureGitaHost.closest = () => null;
renderPlainText(pureGitaHost, "धृतराष्ट्र उवाच\nधर्मक्षेत्रे कुरुक्षेत्रे समवेता युयुत्सवः ।\nमामकाः पाण्डवाश्चैव किमकुर्वत सञ्जय ॥१.१॥", null);
assert.equal(pureGitaHost.children[0].children[0].className, "library-sanskrit-plain-verse", "plain Sanskrit Gītā roots stay normal-colored");

const pureBrahmaHost = elementStub();
pureBrahmaHost.dataset.sourceTitle = "ब्रह्मसूत्रम्/प्रथमः अध्यायः/प्रथमः पादः";
pureBrahmaHost.closest = selector => selector.includes("data-root-only-text") ? {} : null;
renderPlainText(pureBrahmaHost, "अथातो ब्रह्मजिज्ञासा । ब्रसू-१.१.१", null);
const pureBrahmaSutra = pureBrahmaHost.children[0].children[0];
assert.equal(pureBrahmaSutra.className, "library-sanskrit-plain-sutra");
assert.equal(pureBrahmaSutra.children[0].className, "library-sanskrit-sutra-number");
assert.equal(pureBrahmaSutra.children[0].textContent, "1.1.1", "the pure mūla route exposes a bold editorial locator");
assert.equal(pureBrahmaSutra.children[1].className, "library-sanskrit-plain-verse", "plain Brahma Sūtra roots stay normal-colored");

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
