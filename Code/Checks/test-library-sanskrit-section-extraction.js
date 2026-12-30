const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const sourcePath = "Code/JS/library-sanskrit-source.js";
const source = fs.readFileSync(sourcePath, "utf8");
const instrumented = source.replace(
  /\}\)\(\);\s*$/,
  "window.__sanskritSourceTest = { extractSourceSection };\n})();"
);
assert.notEqual(instrumented, source, "could not expose section extractor to the regression fixture");

const windowStub = {
  location: { pathname: "/advaita/pages/test/", origin: "https://example.test", hash: "" },
  addEventListener() {}
};
const documentStub = {
  currentScript: null,
  body: { classList: { contains: () => false } }
};
vm.runInNewContext(instrumented, { window: windowStub, document: documentStub, URL, URLSearchParams });

const extractSourceSection = windowStub.__sanskritSourceTest.extractSourceSection;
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

console.log("Marker-only Sanskrit source sections pass.");
