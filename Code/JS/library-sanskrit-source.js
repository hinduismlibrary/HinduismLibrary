(() => {
  const API = "https://sa.wikisource.org/w/api.php";
  const LOCAL_SOURCE_BASE = (() => {
    const scriptUrl = document.currentScript?.src;
    if (scriptUrl) return new URL("../data/", scriptUrl);
    const projectRoot = window.location.pathname.match(/^\/[^/]+(?=\/pages\/)/)?.[0] || "";
    return new URL(`${projectRoot}/assets/data/`, window.location.origin);
  })();
  const normalize = value => String(value || "")
    .toLocaleLowerCase("sa")
    .replace(/[\s्‌‍ः।॥।.,;:—–-]+/gu, "");
  const asciiDigits = value => String(value || "").replace(/[०-९]/g, digit => String("०१२३४५६७८९".indexOf(digit)));
  const devanagariDigits = value => String(value || "").replace(/[0-9]/g, digit => "०१२३४५६७८९"[Number(digit)]);
  function matchesChapterTitle(sourceTitle, chapterTitle) {
    const source = asciiDigits(sourceTitle);
    const chapter = asciiDigits(chapterTitle);
    const chapterNumbers = chapter.match(/\d+/g) || [];
    const sourceNumbers = source.match(/\d+/g) || [];
    if (chapterNumbers.length) {
      const hasUnitMarker = /अध्याय|adhyaya|chapter|sarga|canto|section|काण्ड|खण्ड|पटल|pada/i.test(source);
      return hasUnitMarker && sourceNumbers.length > 0
        && Number(sourceNumbers[sourceNumbers.length - 1]) === Number(chapterNumbers[chapterNumbers.length - 1]);
    }
    const wanted = normalize(chapter);
    return Boolean(wanted && normalize(source).includes(wanted));
  }
  const localSourceCache = new Map();
  const criticalEditionCache = new Map();
  const GITA_SHANKARA_CHAPTER_HEADINGS = [
    "प्रथमोऽध्यायः", "द्वितीयोऽध्यायः", "तृतीयोऽध्यायः", "चतुर्थोऽध्यायः",
    "पञ्चमोऽध्यायः", "षष्ठोऽध्यायः", "सप्तमोऽध्यायः", "अष्टमोऽध्यायः",
    "नवमोऽध्यायः", "दशमोऽध्यायः", "एकादशोऽध्यायः", "द्वादशोऽध्यायः",
    "त्रयोदशोऽध्यायः", "चतुर्दशोऽध्यायः", "पञ्चदशोऽध्यायः", "षोडशोऽध्यायः",
    "सप्तदशोऽध्यायः"
  ];

  function activeUnit() {
    const id = decodeURIComponent(window.location.hash.slice(1));
    return id ? document.getElementById(id) : null;
  }

  function showMessage(host, text) {
    const p = document.createElement("p");
    p.lang = "sa";
    p.textContent = text;
    host.replaceChildren(p);
  }

  function isGitaEdition(host) {
    return Boolean(host?.closest("body.library-gita-edition"));
  }

  function hidesSourceCredit(host) {
    return Boolean(host?.closest('body[data-hide-source-credit="true"]'));
  }

  async function parsePage(title) {
    const url = new URL(API);
    url.search = new URLSearchParams({
      action: "parse", page: title, prop: "text", format: "json", origin: "*"
    }).toString();
    const response = await fetch(url, { mode: "cors" });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (!data.parse?.text?.["*"]) throw new Error("Source page has no parsed text");
    return data.parse.text["*"];
  }

  function makeSourceLink(title) {
    const link = document.createElement("a");
    link.href = `https://sa.wikisource.org/wiki/${encodeURIComponent(title.replaceAll(" ", "_"))}`;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.title = title;
    link.textContent = "स्रोतः";
    return link;
  }

  function makeEditionSourceLink(url) {
    const link = document.createElement("a");
    link.href = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = "स्रोतग्रन्थः";
    return link;
  }

  function decodeHtmlEntities(value) {
    const textarea = document.createElement("textarea");
    textarea.innerHTML = String(value || "");
    return textarea.value;
  }

  function normalizeDandaPairs(value) {
    return String(value || "")
      .replace(/(?:[ \t]*।){2,}[ \t]*/g, "॥ ")
      .replace(/(?:[ \t]*॥){2,}[ \t]*/g, "॥ ");
  }

  function cleanBrahmaSutraCommentaryProse(lines) {
    return String((Array.isArray(lines) ? lines : []).map(line => String(line || "").trim()).filter(Boolean).join(" "))
      .replace(/\s*\/\/\s*/g, " ॥ ")
      .replace(/\s*\/\s*/g, "। ")
      .replace(/\s+/g, " ")
      .replace(/\s+([।॥])/g, "$1")
      .replace(/([।॥])(?=\S)/g, "$1 ")
      .trim();
  }

  function cleanRenderedSanskrit(body) {
    const digits = "०१२३४५६७८९";
    return String(body?.innerText || body?.textContent || "")
      .replace(/\r/g, "")
      .split(/\r?\n/)
      .map(line => line.replace(/[ \t]+/g, " ").trim())
      .map(line => !line || (/[\u0900-\u097f]/u.test(line) && !/[A-Za-z]/.test(line))
        ? line.replace(/[0-9]/g, digit => digits[Number(digit)]) : "")
      .map(normalizeDandaPairs)
      .join("\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  function renderSourceText(host, body, sourceLink, sectionKey = "", verseStart = "", verseEnd = "") {
    const section = extractSourceSection(cleanRenderedSanskrit(body), sectionKey);
    renderPlainText(host, extractVerseRange(section, verseStart, verseEnd), sourceLink);
  }

  function isCommentarySource(host) {
    const title = String(host?.dataset?.sourceTitle || "");
    return Boolean(host?.closest("body.library-sanskrit-bhashya-edition"))
      || /भाष्य|टीका|मिताक्षरा|व्याख्या|दीपिका|सौरभ|भामती|रत्नप्रभा|न्यायनिर्णय|कल्पतरु|परिमल/u.test(title);
  }

  function isRootVerseParagraph(paragraph) {
    const text = String(paragraph || "").trim();
    if (!text || text.length > 900 || !/[\u0900-\u097f]/u.test(text)) return false;
    const lines = text.split("\n").map(line => line.trim()).filter(Boolean);
    if (!lines.length || lines.length > 14) return false;
    if (/^(?:भाष्य(?:म्)?|टीका|ननु|तत्र|अत्र|अतः|कथम्|उच्यते|व्याख्या)(?:\s|$)/u.test(lines[0])) return false;
    if (/^ए[.।]\s*[०-९0-9]/u.test(lines[0])) return false;
    const lastLine = lines[lines.length - 1];
    // A verse with its source number, for example ॥१.२॥ or ॥ या०ध०२.१.
    const numbered = /(?:॥|।)\s*(?:[^\s॥।]{1,16}\s+)?[०-९0-9]+(?:[.,-]\s*[०-९0-9]+)*\s*(?:॥|।)?\s*$/u.test(lastLine);
    // Some metrical source blocks use a closing double-danda without a number.
    const unnumberedStanza = lines.length >= 2
      && /॥\s*$/.test(lastLine)
      && (text.match(/॥/g) || []).length >= 2;
    return numbered || unnumberedStanza;
  }

  function isBrahmaSutraAdhikaranaHeading(line) {
    const text = String(line || "").trim();
    return text.length <= 150
      && !/[।॥]/u.test(text)
      && /^(?:[०-९0-9]+(?:[-.][०-९0-9]+)*\s+)?[^\n]{1,120}धिकरण(?:म्|म|ं)?(?:\s*(?:\/.*|\([^)]*\)|[-–]?\s*[०-९0-9-]+)?)$/u.test(text);
  }

  function cleanBrahmaSutraAdhikaranaColophon(line) {
    return String(line || "")
      .replace(/(?:॥|।)\s*(?:इति\s*)?[\p{L}\p{M}]+अधिकरण(?:म्|म|ं)\s*समाप्तम्\s*(?:॥|।)\s*$/u, "")
      .trim();
  }

  function isRootVersePadaParagraph(paragraph) {
    const text = String(paragraph || "").trim();
    if (!text || text.length > 180 || !/[\u0900-\u097f]/u.test(text)) return false;
    const lines = text.split("\n").map(line => line.trim()).filter(Boolean);
    if (lines.length !== 1 || !/[।॥]\s*$/.test(lines[0])) return false;
    return !/^(?:भाष्य(?:म्)?|टीका|ननु|तत्र|अत्र|अतः|कथम्|उच्यते|व्याख्या|ए[.।]|स्वयमेव|श्रुतिः)(?:\s|$)/u.test(lines[0])
      && !/(?:हेतुमाह|इत्यर्थः|उपव्याख्यान|भाष्य(?:म्)?|टीका)/u.test(lines[0]);
  }

  function isRootSutraParagraph(paragraph, previous, sourceTitle) {
    const title = String(sourceTitle || "");
    if (!/सूत्र|भामती|श्रीभाष्य|भास्करभाष्य|पारिजातसौरभ|अणुभाष्य|मध्वभाष्य|गोविन्दभाष्य|शैवभाष्य|श्रीकरभाष्य|विज्ञानामृत|रत्नप्रभा|न्यायनिर्णय|कल्पतरु|परिमल/u.test(title)) return false;
    const text = String(paragraph || "").trim();
    const lines = text.split("\n").map(line => line.trim()).filter(Boolean);
    const previousText = String(previous || "");
    const inlineSutraMarker = /ब्रसू[-–.]\s*[०-९0-9]/u.test(text);
    const precedingSutraCue = /(?:\/\s*सू\.?\s*[०-९0-9]+|सूत्र(?:म्|म)?\s*[-:：]|सूत्रकारः\s*[-:：])\s*$/u.test(previousText);
    const sutraHeading = /(?:अधिकरण|अध्याय|पाद)(?:म्|ः)?\s*$/u.test(text);
    return (inlineSutraMarker || precedingSutraCue)
      && lines.length === 1
      && text.length <= 180
      && /[\u0900-\u097f]/u.test(text)
      && (inlineSutraMarker || !/[।॥]/u.test(text))
      && !sutraHeading
      && !/सूत्र(?:म्|म)?\s*[-:：]\s*$/u.test(text)
      && !/सूत्रकारः\s*[-:：]\s*$/u.test(text)
      && !/^(?:भाष्य(?:म्)?|टीका|ननु|तत्र|अत्र|अतः|कथम्|उच्यते|व्याख्या)(?:\s|$)/u.test(text);
  }

  function isSourceLocatorLine(line) {
    const text = String(line || "").trim();
    return /^(?:[0-9०-९]+(?:[.,][0-9०-९]+){1,4}|ए\.?\s*[0-9०-९.,_-]+|शा\.?भा\.?\s*[0-9०-९.,_-]*|भाष्य(?:म्)?\s*[0-9०-९.,_-]*|टीका\s*[0-9०-९.,_-]*)$/u.test(text);
  }

  function brahmaSutraRootLocator(lines) {
    for (const line of Array.isArray(lines) ? lines : [lines]) {
      const text = String(line || "").trim();
      const marked = text.match(/(?:ब्रसू|ब्रह्मसूत्र)\s*[-–.]?\s*([०-९0-9]+)\s*[.,]\s*([०-९0-9]+)\s*[.,]\s*([०-९0-9]+)/u);
      const leading = text.match(/^([०-९0-9]+)\s*[.,]\s*([०-९0-9]+)\s*[.,]\s*([०-९0-9]+)(?=\s|$)/u);
      const match = marked || leading;
      if (match) return match.slice(1, 4).map(asciiDigits).join(".");
    }
    return "";
  }

  function brahmaSutraLocatorIsInRange(locator, range) {
    const locatorParts = String(locator || "").split(".").map(Number);
    const rangeParts = String(range || "").split("-").map(part => asciiDigits(part).split(".").map(Number));
    if (locatorParts.length !== 3 || rangeParts.length !== 2 || rangeParts.some(parts => parts.length !== 3)) return false;
    return locatorParts[0] === rangeParts[0][0]
      && locatorParts[1] === rangeParts[0][1]
      && locatorParts[0] === rangeParts[1][0]
      && locatorParts[1] === rangeParts[1][1]
      && locatorParts[2] >= rangeParts[0][2]
      && locatorParts[2] <= rangeParts[1][2];
  }

  function brahmaSutraBlockLocators(blocks) {
    const roots = blocks.filter(block => block.type === "root");
    const locators = roots.map(block => block.locator || brahmaSutraRootLocator(block.lines));
    let previous = -1;
    for (let next = 0; next < locators.length; next += 1) {
      if (!locators[next]) continue;
      if (previous >= 0) {
        const before = locators[previous].split(".").map(Number);
        const after = locators[next].split(".").map(Number);
        if (before.length === 3 && after.length === 3
          && before[0] === after[0] && before[1] === after[1]
          && after[2] - before[2] === next - previous) {
          for (let index = previous + 1; index < next; index += 1) {
            locators[index] = `${before[0]}.${before[1]}.${before[2] + index - previous}`;
          }
        }
      }
      previous = next;
    }
    return locators;
  }

  function brahmaSutraLeadingSourceLocator(line) {
    const match = asciiDigits(String(line || "").trim())
      .match(/^([1-4])\.([1-4])\.(\d+)(?=\s|$)/u);
    return match ? `${match[1]}.${match[2]}.${match[3]}` : "";
  }

  function brahmaSutraRangeLocator(line) {
    const text = asciiDigits(String(line || "").trim());
    const match = text.match(/^([1-4])\.([1-4])\.{1,2}(\d+)(?=\s|[॥।]|$)/u);
    return match ? `${match[1]}.${match[2]}.${match[3]}` : "";
  }

  function brahmaSutraExactSourceLocator(line) {
    const match = asciiDigits(String(line || "").trim())
      .match(/^([1-4])\.([1-4])\.(\d+)$/u);
    return match ? `${match[1]}.${match[2]}.${match[3]}` : "";
  }

  function extractBrahmaSutraSourceChapter(text, chapterNumber) {
    const chapter = Number(chapterNumber);
    if (!Number.isInteger(chapter) || chapter < 1 || chapter > 4) return "";
    const lines = String(text || "").replace(/\r/g, "").split("\n");
    const startLocator = `${chapter}.1.1`;
    const start = lines.findIndex(line => brahmaSutraLeadingSourceLocator(line) === startLocator);
    if (start < 0) return "";
    const nextChapterLocator = chapter < 4 ? `${chapter + 1}.1.1` : "";
    const end = nextChapterLocator
      ? lines.findIndex((line, index) => index > start && brahmaSutraLeadingSourceLocator(line) === nextChapterLocator)
      : -1;
    return lines.slice(start, end > start ? end : lines.length).join("\n").trim();
  }

  const brahmaSutraSourceRootCache = new Map();

  function normalizedBrahmaSutraRoot(value) {
    return String(value || "")
      .normalize("NFC")
      .replace(/\[\[\/?ROOT\]\]/gu, "")
      .replace(/ब्रसू\s*[-–.]\s*[०-९0-9.]+/gu, "")
      .replace(/[०-९0-9]/gu, "")
      .replace(/[^\p{L}\p{M}]/gu, "");
  }

  function brahmaSutraRootSimilarity(left, right) {
    const a = normalizedBrahmaSutraRoot(left);
    const b = normalizedBrahmaSutraRoot(right);
    if (!a || !b) return 0;
    if (a === b) return 1;
    const previous = Array.from({ length: b.length + 1 }, (_value, index) => index);
    for (let row = 1; row <= a.length; row += 1) {
      let diagonal = previous[0];
      previous[0] = row;
      for (let column = 1; column <= b.length; column += 1) {
        const above = previous[column];
        previous[column] = Math.min(
          previous[column] + 1,
          previous[column - 1] + 1,
          diagonal + (a[row - 1] === b[column - 1] ? 0 : 1)
        );
        diagonal = above;
      }
    }
    return 1 - previous[b.length] / Math.max(a.length, b.length);
  }

  function alignBrahmaSutraSourceRoots(canonicalRoots, sourceBlocks) {
    const canonical = Array.isArray(canonicalRoots) ? canonicalRoots : [];
    const source = Array.isArray(sourceBlocks) ? sourceBlocks : [];
    const skipCost = 0.52;
    const costs = Array.from({ length: canonical.length + 1 }, () =>
      Array(source.length + 1).fill(Number.POSITIVE_INFINITY)
    );
    const steps = Array.from({ length: canonical.length + 1 }, () =>
      Array(source.length + 1).fill(null)
    );
    costs[0][0] = 0;

    const setStep = (nextCanonical, nextSource, cost, step) => {
      if (cost < costs[nextCanonical][nextSource]) {
        costs[nextCanonical][nextSource] = cost;
        steps[nextCanonical][nextSource] = step;
      }
    };

    for (let canonicalIndex = 0; canonicalIndex <= canonical.length; canonicalIndex += 1) {
      for (let sourceIndex = 0; sourceIndex <= source.length; sourceIndex += 1) {
        const current = costs[canonicalIndex][sourceIndex];
        if (!Number.isFinite(current)) continue;
        if (canonicalIndex < canonical.length) {
          setStep(canonicalIndex + 1, sourceIndex, current + skipCost, { type: "skip-canonical" });
        }
        if (sourceIndex < source.length) {
          setStep(canonicalIndex, sourceIndex + 1, current + skipCost, { type: "skip-source" });
        }
        if (canonicalIndex < canonical.length && sourceIndex < source.length) {
          const candidate = source[sourceIndex];
          const canonicalRoot = canonical[canonicalIndex];
          const canonicalNumber = Number(String(canonicalRoot.locator || "").split(".").at(-1));
          const sourceParts = String(candidate.sourceLocator || "").split(".");
          const samePada = sourceParts[0] === String(canonicalRoot.locator || "").split(".")[0]
            && sourceParts[1] === String(canonicalRoot.locator || "").split(".")[1];
          const sourceDistance = Math.abs(candidate.sourceSutra - canonicalNumber);
          const score = candidate.root.lines.length
            ? brahmaSutraRootSimilarity(candidate.root.lines.join(" "), canonicalRoot.lines.join(" "))
            : samePada && sourceDistance <= 1 ? 0.72 - sourceDistance * 0.08 : 0;
          if (score >= 0.5) {
            const positionPenalty = Math.min(0.2, sourceDistance * 0.01);
            setStep(canonicalIndex + 1, sourceIndex + 1, current + (1 - score) + positionPenalty, {
              type: "match",
              canonicalIndex,
              sourceIndex
            });
          }
          if (candidate.root.lines.length && canonicalIndex + 1 < canonical.length) {
            const pairedText = `${canonicalRoot.lines.join(" ")} ${canonical[canonicalIndex + 1].lines.join(" ")}`;
            const pairScore = brahmaSutraRootSimilarity(candidate.root.lines.join(" "), pairedText);
            if (pairScore >= 0.55) {
              setStep(canonicalIndex + 2, sourceIndex + 1, current + (1 - pairScore) + 0.02, {
                type: "match-pair",
                canonicalIndex,
                sourceIndex
              });
            }
          }
        }
      }
    }

    const aligned = new Map();
    let canonicalIndex = canonical.length;
    let sourceIndex = source.length;
    while (canonicalIndex > 0 || sourceIndex > 0) {
      const step = steps[canonicalIndex][sourceIndex];
      if (!step) break;
      if (step.type === "match") {
        aligned.set(canonical[step.canonicalIndex].locator, source[step.sourceIndex]);
        canonicalIndex -= 1;
        sourceIndex -= 1;
      } else if (step.type === "match-pair") {
        aligned.set(canonical[step.canonicalIndex].locator, source[step.sourceIndex]);
        aligned.set(canonical[step.canonicalIndex + 1].locator, source[step.sourceIndex]);
        canonicalIndex -= 2;
        sourceIndex -= 1;
      } else if (step.type === "skip-canonical") {
        canonicalIndex -= 1;
      } else {
        sourceIndex -= 1;
      }
    }
    return aligned;
  }

  function brahmaSutraSourceRangeBlocks(text, range, canonicalRootText = "", sourceStartHint = 0) {
    const match = String(range || "").match(/^([1-4])\.([1-4])\.(\d+)-([1-4])\.([1-4])\.(\d+)$/u);
    if (!match || match[1] !== match[4] || match[2] !== match[5]) return [];
    const chapter = Number(match[1]);
    const pada = Number(match[2]);
    const isAlignedBrahmaSutraEdition = ["sanskrit-with-nimbarka-bhashya", "sanskrit-with-madhva-bhashya", "sanskrit-with-baladeva-bhashya", "sanskrit-with-vallabha-bhashya", "sanskrit-with-vijnanabhikshu-bhashya"].includes(document.body?.dataset?.edition || "");
    const first = Number(match[3]);
    const last = Number(match[6]);
    if (first < 1 || last < first) return [];
    const lines = String(text || "").replace(/\r/g, "").split("\n");
    const locatorOnLine = line => brahmaSutraRangeLocator(line);
    const findLocator = (locator, from, to = lines.length) => lines.findIndex((line, index) =>
      index >= from && index < to && locatorOnLine(line) === locator
    );
    const findNextDistinctLocator = (locator, from, to = lines.length) => lines.findIndex((line, index) => {
      if (index <= from || index >= to) return false;
      const candidate = locatorOnLine(line);
      return candidate && candidate !== locator;
    });
    const canonicalRoots = canonicalRootText
      ? rootOnlyBlocks(canonicalRootText, "", `${chapter}.${pada}.${first}`, `${chapter}.${pada}.${last}`)
      : [];
    if (canonicalRoots.length) {
      let sourceByPada = brahmaSutraSourceRootCache.get(text);
      if (!sourceByPada) {
        sourceByPada = new Map();
        brahmaSutraSourceRootCache.set(text, sourceByPada);
        if (brahmaSutraSourceRootCache.size > 8) {
          brahmaSutraSourceRootCache.delete(brahmaSutraSourceRootCache.keys().next().value);
        }
      }
      const cacheKey = `${chapter}.${pada}`;
      let sourceBlocks = sourceByPada.get(cacheKey);
      if (!sourceBlocks) {
        sourceBlocks = [];
        const padaStart = findLocator(`${chapter}.${pada}.1`, 0);
        let padaEnd = -1;
        if (pada < 4) padaEnd = findLocator(`${chapter}.${pada + 1}.1`, Math.max(0, padaStart + 1));
        if (padaEnd < 0 && chapter < 4) padaEnd = findLocator(`${chapter + 1}.1.1`, Math.max(0, padaStart + 1));
        const sourceStart = padaStart >= 0 ? padaStart : 0;
        const sourceEnd = padaEnd > sourceStart ? padaEnd : lines.length;
        const sourceLocators = new Map();
        for (let lineIndex = sourceStart; lineIndex < sourceEnd; lineIndex += 1) {
          const locator = locatorOnLine(lines[lineIndex]);
          if (locator && !sourceLocators.has(locator)) sourceLocators.set(locator, lineIndex);
        }
        for (const [sourceLocator, sourceOffset] of sourceLocators) {
          const sourceRange = `${sourceLocator}-${sourceLocator}`;
          const parsed = brahmaSutraSourceRangeBlocks(text, sourceRange, "", sourceOffset);
          const root = parsed.find(block => block.type === "root");
          const hasCommentary = parsed.some(block => block.type === "prose" && block.lines.some(Boolean));
          if (!root && !hasCommentary) continue;
          const sourceSutra = Number(sourceLocator.split(".")[2]) || 0;
          sourceBlocks.push({
            sourceSutra,
            sourceLocator,
            sourceOffset,
            root: root || { type: "root", lines: [], locator: sourceLocator },
            blocks: parsed
          });
        }
        sourceBlocks.sort((left, right) => left.sourceOffset - right.sourceOffset);
        sourceByPada.set(cacheKey, sourceBlocks);
      }
      const fullPadaRoots = rootOnlyBlocks(canonicalRootText, "", `${chapter}.${pada}.1`, `${chapter}.${pada}.999`);
      const alignmentKey = `${cacheKey}:alignment`;
      let alignedSourceByCanonical = sourceByPada.get(alignmentKey);
      if (!alignedSourceByCanonical) {
        alignedSourceByCanonical = alignBrahmaSutraSourceRoots(fullPadaRoots, sourceBlocks);
        sourceByPada.set(alignmentKey, alignedSourceByCanonical);
      }
      const alignedBlocks = [];
      for (const canonicalRoot of canonicalRoots) {
        alignedBlocks.push(canonicalRoot);
        const source = alignedSourceByCanonical.get(canonicalRoot.locator);
        if (!source) continue;
        const commentary = source.blocks
          .filter(block => block.type === "prose")
          .map(block => ({ ...block, lines: [block.lines.join(" ")] }))
          .filter(Boolean);
        if (commentary.length) alignedBlocks.push(...commentary);
      }
      return alignedBlocks;
    }
    const canonicalByLocator = new Map(canonicalRoots.map(root => [root.locator, root]));
    let start = -1;
    const hint = Math.max(0, Number(sourceStartHint) || 0);
    for (let sutra = first; sutra <= last && start < 0; sutra += 1) {
      start = findLocator(`${chapter}.${pada}.${sutra}`, hint);
    }
    if (start < 0) return canonicalRoots;
    const lastLocator = `${chapter}.${pada}.${last}`;
    const lastStart = findLocator(lastLocator, start);
    let end = lastStart >= 0 ? findNextDistinctLocator(lastLocator, lastStart) : -1;
    if (end < 0 && pada < 4) end = findLocator(`${chapter}.${pada + 1}.1`, start + 1);
    if (end < 0 && chapter < 4) end = findLocator(`${chapter + 1}.1.1`, start + 1);
    const rangeEnd = end > start ? end : lines.length;
    const blocks = [];
    for (let sutra = first; sutra <= last; sutra += 1) {
      const locator = `${chapter}.${pada}.${sutra}`;
      const segmentStart = findLocator(locator, start, rangeEnd);
      if (segmentStart < 0) {
        const canonicalRoot = canonicalByLocator.get(locator);
        if (!canonicalRoot) return [];
        blocks.push(canonicalRoot);
        continue;
      }
      const followingLocator = `${chapter}.${pada}.${sutra}`;
      const following = sutra < last ? `${chapter}.${pada}.${sutra + 1}` : "";
      const expectedNext = following ? findLocator(following, segmentStart + 1, rangeEnd) : -1;
      const next = expectedNext > segmentStart
        ? expectedNext
        : findNextDistinctLocator(followingLocator, segmentStart, rangeEnd);
      const segmentEnd = next > segmentStart ? next : rangeEnd;
      const segment = lines.slice(segmentStart, segmentEnd);
      let rootText = "";
      let rootLine = -1;
      for (let index = segmentStart; index < segmentEnd; index += 1) {
        if (locatorOnLine(lines[index]) !== locator) continue;
        const leading = lines[index].trim();
        const sameLineText = brahmaSutraExactSourceLocator(leading) === locator
          ? ""
          : leading.replace(/^\s*[०-९0-9]+\s*[.,]\s*[०-९0-9]+\s*[.,]\s*[०-९0-9]+\s*(?:॥|।)?\s*/u, "").trim();
        const unnumberedNimbarkaRoot = isAlignedBrahmaSutraEdition
          && sameLineText.length <= 180
          && /[।॥]\s*$/u.test(sameLineText);
        if (sameLineText && (unnumberedNimbarkaRoot || (isRootVerseParagraph(sameLineText)
          && verseMarkerNumbers(sameLineText)?.at(-1) === sutra))) {
          rootText = sameLineText;
          rootLine = index;
          break;
        }
        let candidateIndex = index + 1;
        while (candidateIndex < segmentEnd && !lines[candidateIndex].trim()) candidateIndex += 1;
        while (candidateIndex < segmentEnd && brahmaSutraExactSourceLocator(lines[candidateIndex]) === locator) {
          candidateIndex += 1;
          while (candidateIndex < segmentEnd && !lines[candidateIndex].trim()) candidateIndex += 1;
        }
        const candidate = lines[candidateIndex]?.trim() || "";
        if (isRootVerseParagraph(candidate) && verseMarkerNumbers(candidate)?.at(-1) === sutra) {
          rootText = candidate;
          rootLine = candidateIndex;
          break;
        }
      }
      const commentary = [];
      let commentaryLayer = "";
      let commentaryLines = [];
      const flushCommentary = () => {
        const lines = commentaryLines
          .map(line => line.trim())
          .map(cleanBrahmaSutraAdhikaranaColophon)
          .filter(line => line && !brahmaSutraRangeLocator(line) && !isBrahmaSutraAdhikaranaHeading(line));
        if (lines.length) commentary.push({ type: "prose", lines, ...(commentaryLayer ? { layer: commentaryLayer } : {}) });
        commentaryLines = [];
      };
      segment.forEach((line, index) => {
        if (segmentStart + index === rootLine) return;
        if (line.trim() === "⟦वेदान्तकौस्तुभम्⟧") {
          flushCommentary();
          commentaryLayer = "kaustubha";
          return;
        }
        commentaryLines.push(line);
      });
      flushCommentary();
      const canonicalRoot = canonicalByLocator.get(locator);
      if ((!rootText || rootLine < 0) && !canonicalRoot) {
        if (commentary.length) {
          blocks.push(...commentary);
          continue;
        }
        return [];
      }
      blocks.push(canonicalRoot || { type: "root", lines: [rootText], locator });
      if (commentary.length) blocks.push(...commentary);
    }
    return blocks;
  }

  function brahmaSutraTaggedRangeBlocks(text, range, canonicalRootText = "") {
    const match = String(range || "").match(/^([1-4])\.([1-4])\.(\d+)-([1-4])\.([1-4])\.(\d+)$/u);
    if (!match || match[1] !== match[4] || match[2] !== match[5]) return [];
    const chapter = Number(match[1]);
    const pada = Number(match[2]);
    const first = Number(match[3]);
    const last = Number(match[6]);
    if (first < 1 || last < first) return [];
    const lines = String(text || "").replace(/\r/g, "").split("\n");
    const groups = [];
    const markerLine = index => {
      const line = asciiDigits(String(lines[index] || "").trim());
      const found = line.match(/^(.*?)\s*(?:ब्रसू|ब्रह्मसूत्र)\s*[-–.]\s*([1-4])\.([1-4])\.(\d+[a-z]?)\s*$/u);
      if (!found) return null;
      return {
        locator: `${found[2]}.${found[3]}.${found[4]}`,
        rootText: found[1].trim()
      };
    };
    for (let index = 0; index < lines.length; index += 1) {
      const marker = markerLine(index);
      if (!marker) continue;
      const previous = groups[groups.length - 1];
      const group = previous?.locator === marker.locator
        ? previous
        : { locator: marker.locator, firstLine: index, markerLines: [], rootLines: [] };
      if (group !== previous) groups.push(group);
      group.markerLines.push(index);
      group.rootLines.push(marker.rootText);
    }
    const commentaryByLocator = new Map();
    for (let index = 0; index < groups.length; index += 1) {
      const group = groups[index];
      const [groupChapter, groupPada, groupSutra] = group.locator.split(".").map(Number);
      const next = groups[index + 1];
      const end = next?.firstLine ?? lines.length;
      const markerLines = new Set(group.markerLines);
      const prose = lines.slice(group.firstLine + 1, end)
        .map((line, offset) => ({ line: line.trim(), index: group.firstLine + 1 + offset }))
        .filter(item => item.line && !markerLines.has(item.index))
        .filter(item => !isSourceLocatorLine(item.line) && !/^[_—–-]{8,}$/u.test(item.line))
        .map(item => item.line);
      commentaryByLocator.set(group.locator, prose.join(" "));
    }
    const roots = canonicalRootText
      ? rootOnlyBlocks(canonicalRootText, "", `${chapter}.${pada}.${first}`, `${chapter}.${pada}.${last}`)
      : groups
        .filter(group => {
          const [groupChapter, groupPada, groupSutra] = group.locator.split(".").map(Number);
          return groupChapter === chapter && groupPada === pada && groupSutra >= first && groupSutra <= last;
        })
        .map(group => ({ type: "root", locator: group.locator, lines: [group.rootLines.filter(Boolean).join(" ")] }));
    const blocks = [];
    for (const root of roots) {
      const locator = root.locator || brahmaSutraRootLocator(root.lines);
      if (!locator) continue;
      blocks.push({ ...root, locator });
      const commentary = commentaryByLocator.get(locator) || "";
      if (commentary) blocks.push({ type: "prose", lines: [commentary] });
    }
    return blocks;
  }

  function hideBrahmaSutraUnitOutsideRange(host, range) {
    const match = String(range || "").match(/^([1-4])\.([1-4])\.(\d+)-([1-4])\.([1-4])\.(\d+)$/u);
    const unit = host?.closest?.(".library-template-unit");
    const pada = String(unit?.id || "").match(/^pada-(\d+)$/u);
    if (!match || !pada || Number(match[2]) === Number(pada[1])) return false;
    unit.hidden = true;
    host.replaceChildren?.();
    host.dataset.loaded = "true";
    return true;
  }

  function commentaryBlocks(text, sourceTitle, forceCommentary = false, brahmaSutraEdition = false) {
    const sourceText = String(text || "").replace(/\r/g, "");
    const openRootCount = (sourceText.match(/\[\[ROOT\]\]/g) || []).length;
    const closeRootCount = (sourceText.match(/\[\[\/ROOT\]\]/g) || []).length;
    if (openRootCount !== closeRootCount) {
      throw new Error("Explicit Sanskrit root-verse markers are unbalanced");
    }
    const explicitRootBodies = new Map();
    const hasExplicitRootMarkers = openRootCount > 0;
    const textWithRootTokens = hasExplicitRootMarkers
      ? sourceText.replace(/\[\[ROOT\]\]([\s\S]*?)\[\[\/ROOT\]\]/g, (_match, body) => {
        const token = `\uE000ROOT${explicitRootBodies.size}\uE001`;
        explicitRootBodies.set(token, String(body).trim());
        return `\n\n${token}\n\n`;
      })
      : sourceText;
    const paragraphs = [];
    let current = [];
    for (const rawLine of textWithRootTokens.split("\n")) {
      const line = rawLine.trim();
      if (!line) {
        if (current.length) paragraphs.push(current);
        current = [];
      } else current.push(line);
    }
    if (current.length) paragraphs.push(current);

    const blocks = [];
    const commentary = Boolean(forceCommentary)
      || /भाष्य|टीका|मिताक्षरा|व्याख्या|दीपिका|सौरभ|भामती|रत्नप्रभा|न्यायनिर्णय|कल्पतरु|परिमल/u.test(String(sourceTitle || ""));
    paragraphs.forEach((paragraph, paragraphIndex) => {
      const displayParagraph = brahmaSutraEdition
        ? paragraph.filter(line => !isBrahmaSutraAdhikaranaHeading(line))
        : paragraph;
      if (!displayParagraph.length) return;
      const paragraphText = displayParagraph.join("\n");
      if (displayParagraph.length === 1 && explicitRootBodies.has(displayParagraph[0])) {
        const lines = explicitRootBodies.get(displayParagraph[0]).split("\n").map(line => line.trim()).filter(Boolean);
        if (lines.length) blocks.push({
          type: "root",
          lines,
          locator: brahmaSutraEdition ? brahmaSutraRootLocator(lines) : ""
        });
        return;
      }
      if (!commentary && isRootVerseParagraph(paragraphText)) {
        blocks.push({ type: "root", lines: paragraph });
        return;
      }
      const rootIndices = new Set();
      if (!hasExplicitRootMarkers) {
        displayParagraph.forEach((line, index) => {
          const previous = index
            ? displayParagraph[index - 1]
            : paragraphIndex
              ? paragraphs[paragraphIndex - 1][paragraphs[paragraphIndex - 1].length - 1]
              : "";
          if (!isRootVerseParagraph(line) && !isRootSutraParagraph(line, previous, sourceTitle)) return;
          rootIndices.add(index);
          const markerParts = verseMarkerNumbers(line)?.length || 0;
          const padasToCollect = commentary && markerParts < 2 ? 0 : 3;
          for (let cursor = index - 1, padas = 0; cursor >= 0 && padas < padasToCollect; cursor--, padas++) {
            if (!isRootVersePadaParagraph(displayParagraph[cursor])) break;
            rootIndices.add(cursor);
          }
        });
      }

      for (let index = 0; index < displayParagraph.length;) {
        if (rootIndices.has(index)) {
          const root = [];
          while (index < displayParagraph.length && rootIndices.has(index)) root.push(displayParagraph[index++]);
          blocks.push({
            type: "root",
            lines: root,
            locator: brahmaSutraEdition ? brahmaSutraRootLocator(root) : ""
          });
          continue;
        }
        const prose = [];
        while (index < displayParagraph.length && !rootIndices.has(index)) {
          if (!isSourceLocatorLine(displayParagraph[index])) prose.push(displayParagraph[index]);
          index += 1;
        }
        if (prose.length) blocks.push({ type: "prose", lines: prose });
      }
    });
    return blocks;
  }

  function filterBrahmaSutraCommentaryRange(blocks, host, range) {
    const match = String(range || "").match(/^([1-4])\.([1-4])\.(\d+)-([1-4])\.([1-4])\.(\d+)$/u);
    if (!match || match[1] !== match[4] || match[2] !== match[5]) return [];
    const rootLocators = brahmaSutraBlockLocators(blocks);
    if (rootLocators.some(Boolean)) {
      let include = false;
      let rootIndex = 0;
      const selected = [];
      for (const block of blocks) {
        if (block.type === "root") {
          const locator = rootLocators[rootIndex++] || "";
          include = brahmaSutraLocatorIsInRange(locator, range);
          if (include) selected.push({ ...block, locator });
        } else if (include) selected.push(block);
      }
      return selected;
    }
    const pada = Number(match[2]);
    const unitId = host?.closest(".library-template-unit")?.id || "";
    let offset = 0;
    const padaUnit = unitId.match(/^pada-(\d+)$/u);
    if (padaUnit) {
      if (Number(padaUnit[1]) !== pada) return [];
    } else {
      const counts = String(document.body?.dataset?.brahmaSutraPadaCounts || "")
        .split(",").map(value => Number(value) || 0);
      if (counts.length < 4 || counts.slice(0, pada - 1).some(count => count < 1)) return [];
      offset = counts.slice(0, pada - 1).reduce((sum, count) => sum + count, 0);
    }
    const first = offset + Number(match[3]);
    const last = offset + Number(match[6]);
    let rootNumber = 0;
    let include = false;
    const selected = [];
    for (const block of blocks) {
      if (block.type === "root") {
        rootNumber += 1;
        include = rootNumber >= first && rootNumber <= last;
        if (include) selected.push(block);
      } else if (include) selected.push(block);
    }
    return selected;
  }

  function compactBrahmaSutraCommentaryBlocks(blocks) {
    const compact = [];
    for (const block of blocks) {
      if (block.type === "root") {
        compact.push(block);
        continue;
      }
      const text = (block.lines || []).map(line => String(line || "").trim()).filter(Boolean).join(" ");
      if (!text) continue;
      const previous = compact[compact.length - 1];
      if (previous?.type === "prose" && previous.layer === block.layer) previous.lines[0] += ` ${text}`;
      else compact.push({ type: "prose", lines: [text], ...(block.layer ? { layer: block.layer } : {}) });
    }
    return compact;
  }

  function rootOnlyBlocks(text, sourceTitle, rangeStart = "", rangeEnd = "") {
    return String(text || "").replace(/\r/g, "").split("\n")
      .map(line => line.trim())
      .filter(line => /ब्रसू[-–.]\s*[०-९0-9]/u.test(line))
      .map(line => {
        const locator = line.match(/ब्रसू[-–.]\s*([०-९0-9]+)\.([०-९0-9]+)\.([०-९0-9]+[a-z]?)/u);
        return {
          type: "root",
          locator: locator
            ? `${asciiDigits(locator[1])}.${asciiDigits(locator[2])}.${asciiDigits(locator[3])}`
            : "",
          lines: [line]
        };
      })
      .filter(block => {
        if (!rangeStart || !rangeEnd || !block.locator) return true;
        const locator = block.locator.split(".").map(Number);
        const start = asciiDigits(rangeStart).split(".").map(Number);
        const end = asciiDigits(rangeEnd).split(".").map(Number);
        if (locator.length !== 3 || start.length !== 3 || end.length !== 3) return false;
        const compare = (left, right) => {
          for (let index = 0; index < 3; index += 1) {
            if (left[index] !== right[index]) return left[index] < right[index] ? -1 : 1;
          }
          return 0;
        };
        return compare(locator, start) >= 0 && compare(locator, end) <= 0;
      });
  }

  function hasAttachedCommentary(blocks, index) {
    return blocks[index]?.type === "root" && blocks[index + 1]?.type === "prose";
  }

  function displayRootText(lines, stripSutraLocator = false) {
    const text = normalizeDandaPairs(lines.join("\n"))
      .replace(/\[\[\/?ROOT\]\]/gu, "")
      .replace(/\s*\(?\s*ब्रसू[-–.]\s*[०-९0-9][^)]*\)?\s*/u, " ")
      .trim();
    return stripSutraLocator
      ? text.replace(/^\s*[०-९0-9]+\s*[.,]\s*[०-९0-9]+\s*[.,]\s*[०-९0-9]+\s*/u, "").trim()
      : text;
  }

  function renderCommentaryText(host, text, sourceLink, canonicalRootText = "") {
    const nodes = [];
    const isBrahmaSutraEdition = document.body?.dataset?.workId === "brahma-sutras";
    const isRamanujaBrahmaSutraEdition = document.body?.dataset?.edition === "sanskrit-with-ramanuja-bhashya";
    const isAlignedBrahmaSutraEdition = ["sanskrit-with-nimbarka-bhashya", "sanskrit-with-madhva-bhashya", "sanskrit-with-baladeva-bhashya", "sanskrit-with-vallabha-bhashya", "sanskrit-with-vijnanabhikshu-bhashya"].includes(document.body?.dataset?.edition || "");
    const isTaggedBrahmaSutraEdition = [
      "sanskrit-with-vachaspati-misra-bhashya",
      "sanskrit-with-govindananda-bhashya",
      "sanskrit-with-bhaskara-bhashya",
      "sanskrit-with-srikantha-bhashya",
      "sanskrit-with-sripati-bhashya",
      "sanskrit-with-anandagiri-tika-bhashya",
      "sanskrit-with-amalananda-bhashya",
      "sanskrit-with-appayya-diksita-bhashya"
    ].includes(document.body?.dataset?.edition || "");
    const range = isBrahmaSutraEdition
      ? new URLSearchParams(window.location.search).get("sutra-range") || ""
      : "";
    if (range && hideBrahmaSutraUnitOutsideRange(host, range)) return true;
    if (sourceLink && !isGitaEdition(host) && !hidesSourceCredit(host)) {
      const attribution = document.createElement("p");
      attribution.className = "library-source-attribution";
      attribution.lang = "sa-Deva";
      attribution.append(sourceLink);
      nodes.push(attribution);
    }
    const wrapper = document.createElement("div");
    wrapper.className = "library-sanskrit-commentary";
    wrapper.lang = "sa-Deva";
    const sourceTitle = String(host?.dataset?.sourceTitle || "");
    const isBrahmaSutraChapterOne = document.body?.dataset?.workId === "brahma-sutras"
      && /\/sanskrit-with-shankara-bhashya\/chapters\/chapter-1\/?$/.test(window.location.pathname);
    if (isBrahmaSutraChapterOne) {
      document.body.classList.add("brahma-sutra-chapter-one-clean");
      if (!document.getElementById("brahma-sutra-chapter-one-clean-style")) {
        const style = document.createElement("style");
        style.id = "brahma-sutra-chapter-one-clean-style";
        style.textContent = "body.brahma-sutra-chapter-one-clean .library-commentary-prose, body.brahma-sutra-chapter-one-clean .library-commentary-root-verse { max-width: 78ch !important; white-space: normal !important; overflow-wrap: normal !important; } body.brahma-sutra-chapter-one-clean .library-commentary-prose { margin: 0 !important; }";
        document.head.append(style);
      }
    }
    let blocks = commentaryBlocks(text, sourceTitle, true, isBrahmaSutraEdition);
    if (isBrahmaSutraEdition) {
      if (range) {
        if (isRamanujaBrahmaSutraEdition || isAlignedBrahmaSutraEdition) {
          const sourceRangeBlocks = brahmaSutraSourceRangeBlocks(text, range, canonicalRootText);
          blocks = sourceRangeBlocks.length
            ? sourceRangeBlocks
            : filterBrahmaSutraCommentaryRange(blocks, host, range);
        } else if (isTaggedBrahmaSutraEdition) {
          blocks = brahmaSutraTaggedRangeBlocks(text, range, canonicalRootText);
        } else {
          blocks = filterBrahmaSutraCommentaryRange(blocks, host, range);
        }
        if (!blocks.some(block => block.type === "root")) {
          showMessage(host, "एतस्य अधिकरणस्य पाठः उपलब्धो नास्ति।");
          host.dataset.loaded = "true";
          return true;
        }
      }
      blocks = compactBrahmaSutraCommentaryBlocks(blocks);
    }
    for (let index = 0; index < blocks.length; index += 1) {
      const block = blocks[index];
      if (block.type === "root") {
        const verse = document.createElement("div");
        verse.className = "library-commentary-verse";
        if (block.locator) verse.dataset.sutraLocator = block.locator;
        if (isBrahmaSutraEdition) {
          verse.style.setProperty("margin", "0", "important");
          verse.style.setProperty("padding", "0 0 .35rem .9rem", "important");
        }
        for (const line of block.lines) {
          const root = document.createElement("p");
          root.className = "library-commentary-root-verse";
          root.lang = "sa-Deva";
          root.textContent = displayRootText([line], isBrahmaSutraEdition);
          if (isBrahmaSutraEdition) root.style.setProperty("margin", "0", "important");
          verse.append(root);
        }
        wrapper.append(verse);
      } else {
        const prose = document.createElement("p");
        prose.className = "library-commentary-prose";
        if (isBrahmaSutraEdition) {
          prose.style.setProperty("margin", "0", "important");
          prose.style.setProperty("white-space", "normal", "important");
        }
        const isBrahmaSutraChapterOne = document.body?.dataset?.workId === "brahma-sutras"
          && /\/sanskrit-with-shankara-bhashya\/chapters\/chapter-1\/?$/.test(window.location.pathname);
        const proseText = isBrahmaSutraChapterOne
          ? normalizeDandaPairs(cleanBrahmaSutraCommentaryProse(block.lines))
          : normalizeDandaPairs(block.lines.join("\n"));
        if (block.layer === "kaustubha") {
          const layerLabel = document.createElement("strong");
          layerLabel.className = "library-commentary-layer-label";
          layerLabel.lang = "sa-Deva";
          layerLabel.textContent = "वेदान्तकौस्तुभम् — ";
          prose.append(layerLabel, document.createTextNode(proseText));
        } else prose.textContent = proseText;
        wrapper.append(prose);
      }
    }
    nodes.push(wrapper);
    host.replaceChildren(...nodes);
    host.dataset.loaded = "true";
    return true;
  }

  function renderPlainText(host, text, sourceLink, canonicalRootText = "") {
    if (!text) throw new Error("Source page has no clean Devanāgarī text");
    if (host?.closest('body[data-root-only-text="true"]')) {
      const range = new URLSearchParams(window.location.search).get("sutra-range") || "";
      if (range && hideBrahmaSutraUnitOutsideRange(host, range)) return;
      const rangeMatch = range.match(/^([1-4]\.[1-4]\.\d+)-([1-4]\.[1-4]\.\d+)$/u);
      const roots = rootOnlyBlocks(
        text,
        String(host?.dataset?.sourceTitle || ""),
        rangeMatch?.[1] || "",
        rangeMatch?.[2] || ""
      );
      if (!roots.length) throw new Error("Source page has no root sūtra text");
      const wrapper = document.createElement("div");
      wrapper.className = "library-sanskrit-plain-text";
      wrapper.lang = "sa-Deva";
      for (const block of roots) {
        const sutra = document.createElement("div");
        sutra.className = "library-sanskrit-plain-sutra";
        if (block.locator) {
          const number = document.createElement("strong");
          number.className = "library-sanskrit-sutra-number";
          number.textContent = block.locator;
          sutra.append(number);
        }
        const paragraph = document.createElement("p");
        paragraph.className = "library-sanskrit-plain-verse";
        paragraph.lang = "sa-Deva";
        paragraph.textContent = displayRootText(block.lines);
        sutra.append(paragraph);
        wrapper.append(sutra);
      }
      host.replaceChildren(wrapper);
      host.dataset.loaded = "true";
      return;
    }
    const commentaryEdition = isCommentarySource(host);
    if (commentaryEdition && renderCommentaryText(host, text, sourceLink, canonicalRootText)) return;
    const nodes = [];
    if (sourceLink && !isGitaEdition(host) && !hidesSourceCredit(host)) {
      const attribution = document.createElement("p");
      attribution.className = "library-source-attribution";
      attribution.lang = "sa-Deva";
      attribution.append(sourceLink);
      nodes.push(attribution);
    }
    const blocks = commentaryBlocks(text, String(host?.dataset?.sourceTitle || ""), commentaryEdition);
    const hasRoot = blocks.some(block => block.type === "root");
    if (!hasRoot) {
      const pre = document.createElement("pre");
      pre.className = "library-sanskrit-text";
      pre.lang = "sa-Deva";
      pre.textContent = normalizeDandaPairs(text);
      nodes.push(pre);
    } else {
      const wrapper = document.createElement("div");
      wrapper.className = commentaryEdition ? "library-sanskrit-commentary" : "library-sanskrit-plain-text";
      wrapper.lang = "sa-Deva";
      for (const block of blocks) {
        const paragraph = document.createElement("p");
        paragraph.className = block.type === "root"
          ? (commentaryEdition ? "library-commentary-root-verse" : "library-sanskrit-plain-verse")
          : "library-sanskrit-prose";
        paragraph.lang = "sa-Deva";
        paragraph.textContent = block.type === "root"
          ? displayRootText(block.lines)
          : normalizeDandaPairs(block.lines.join("\n"));
        wrapper.append(paragraph);
      }
      nodes.push(wrapper);
    }
    host.replaceChildren(...nodes);
    host.dataset.loaded = "true";
  }

  function appendResults(host, results) {
    const list = document.createElement("ul");
    list.className = "hp-link-list";
    for (const [index, result] of results.slice(0, 6).entries()) {
      const item = document.createElement("li");
      const link = makeSourceLink(result.title);
      link.textContent = `स्रोतः ${String(index + 1).replace(/[0-9]/g, digit => "०१२३४५६७८९"[Number(digit)])}`;
      item.append(link);
      list.append(item);
    }
    host.replaceChildren(list);
  }

  function cleanWikitext(source) {
    const openRootSentinel = "\uE000ROOTOPEN\uE001";
    const closeRootSentinel = "\uE000ROOTCLOSE\uE001";
    let text = String(source || "")
      .replace(/\[\[ROOT\]\]/g, openRootSentinel)
      .replace(/\[\[\/ROOT\]\]/g, closeRootSentinel)
      .replace(/<!--[\s\S]*?-->/g, "");
    // Wikisource's header template contains page navigation and source
    // metadata only. Keep previous/next links out of the verse text.
    text = text.replace(/\{\{header\b[\s\S]*?\}\}/gi, "");
    text = text
      .replace(/<ref\b[^>]*>[\s\S]*?<\/ref\s*>/gi, "")
      .replace(/<ref\b[^>]*\/>/gi, "");
    for (let i = 0; i < 60 && /\{\{/.test(text); i++) {
      const next = text.replace(/\{\{([^{}]*)\}\}/g, (_match, body) => {
        const parts = String(body).split("|").slice(1);
        return parts
          .map(part => part.trim())
          .filter(part => /[\u0900-\u097f]/u.test(part) && !/^[-\w ]+\s*=/.test(part))
          .join(" ");
      });
      if (next === text) break;
      text = next;
    }
    text = text
      .replace(/<br\s*\/?\s*>/gi, "\n")
      .replace(/<\/?poem\b[^>]*>/gi, "\n")
      .replace(/<\/?(?:div|p|span|small|big|center|blockquote|section|sup|sub|noinclude|includeonly|tr|td|table)\b[^>]*>/gi, "\n")
      .replace(/<[^>]*>/g, "")
      .replace(/\[\[([^\]|]+)\|([^\]]+)\]\]/g, "$2")
      .replace(/\[\[([^\]]+)\]\]/g, "$1")
      .replace(/\[(?:https?:\/\/[^\s\]]+\s+)?([^\]]+)\]/g, "$1")
      .replace(/'{2,5}/g, "")
      .replace(/^={2,}\s*|\s*={2,}$/gm, "")
      .replace(/^\s*[*#;:]+\s*/gm, "")
      .replace(/&nbsp;|&#160;/gi, " ")
      .replace(/[ \t]+$/gm, "");
    text = decodeHtmlEntities(text);
    const digits = "०१२३४५६७८९";
    return text.split(/\r?\n/)
      .map(line => line.trim())
      .map(line => line === openRootSentinel
        ? "[[ROOT]]"
        : line === closeRootSentinel
          ? "[[/ROOT]]"
        : /^[1-4]\.[1-4]\.\.[0-9]+$/u.test(line)
          ? line.replace(/[0-9]/g, digit => digits[Number(digit)])
        : /^\d+(?:[.,]\d+){1,4}$/u.test(line)
          ? line.replace(/[0-9]/g, digit => digits[Number(digit)])
        : !line || (/[\u0900-\u097f]/u.test(line) && !/[A-Za-z]/.test(line))
        ? line.replace(/[0-9]/g, digit => digits[Number(digit)]) : "")
      .map(normalizeDandaPairs)
      .join("\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  function verseMarkerNumbers(line) {
    const text = String(line || "").replace(/॥\s*बृह\.?\s*(?=[०-९0-9])/gu, "॥ ");
    const sourceLocator = text.match(/^\s*([0-9०-९]+(?:[.,][0-9०-९]+){1,4})\s*$/u);
    if (sourceLocator) {
      return sourceLocator[1].split(/[.,]/).map(part => Number(asciiDigits(part)));
    }
    const expandedSourceMarker = text.match(/(?:^|[\s।॥])([0-9०-९]+(?:[-\s]+[0-9०-९]+){1,3})\s*(?:॥|।)\s*$/u);
    if (expandedSourceMarker) {
      return expandedSourceMarker[1].split(/[\s-]+/u).map(part => Number(asciiDigits(part)));
    }
    const marker = text.match(/(?:^|[\s।॥])([0-9०-९]+(?:[.,][0-9०-९]+)*)\s*(?:॥|।)\s*$/u)
      || text.match(/(?:॥|।)\s*([0-9०-९]+(?:[.,][0-9०-९]+)*)\s*(?:॥|।)/u);
    return marker
      ? marker[1].split(/[.,]/).map(part => Number(asciiDigits(part)))
      : null;
  }

  function extractGitaShankaraChapter(text, chapterNumber) {
    const heading = GITA_SHANKARA_CHAPTER_HEADINGS[Number(chapterNumber) - 1];
    if (!heading) return "";
    const lines = String(text || "").split("\n");
    const wanted = normalize(heading);
    const start = lines.findIndex(line => normalize(line) === wanted);
    if (start < 0) return "";
    const following = new Set(GITA_SHANKARA_CHAPTER_HEADINGS.slice(Number(chapterNumber)).map(normalize));
    let end = lines.length;
    for (let index = start + 1; index < lines.length; index++) {
      const line = normalize(lines[index]);
      if (following.has(line)) {
        end = index;
        break;
      }
    }
    return lines.slice(start + 1, end)
      .filter(line => !/^\s*वर्गः\s*[:：]/u.test(line))
      .join("\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  function extractSourceSection(text, sectionKey) {
    const key = String(sectionKey || "").split(".").filter(Boolean);
    if (!key.length) return text;
    const lines = String(text || "").split("\n");
    const chapterMarkers = lines.map((line, index) => {
      const match = line.match(/^\s*([0-9०-९]+)\s*\(\s*[0-9०-९]+\s*\)\s*$/u);
      return match ? { index, numbers: [match[1].replace(/[०-९]/g, digit => String("०१२३४५६७८९".indexOf(digit)))] } : null;
    }).filter(Boolean);
    const matchesKey = numbers => key.every((part, index) =>
      numbers[index] !== undefined && String(numbers[index]) === asciiDigits(part));
    let start = -1;
    let end = lines.length;
    if (chapterMarkers.length) {
      const selected = chapterMarkers.findIndex(marker => matchesKey(marker.numbers));
      if (selected >= 0) {
        start = selected === 0 ? 0 : chapterMarkers[selected - 1].index + 1;
        end = chapterMarkers[selected + 1]?.index ?? lines.length;
      }
    }
    if (start < 0) {
      const refs = lines.map((line, index) => {
        const numbers = verseMarkerNumbers(line);
        if (!numbers) return null;
        return { index, numbers };
      }).filter(Boolean);
      const hasThreePartChapterLocators = key.length === 1
        && refs.some(ref => ref.numbers.length >= 3 && matchesKey(ref.numbers));
      const sectionRefs = hasThreePartChapterLocators
        ? refs.filter(ref => ref.numbers.length >= 3)
        : refs;
      const selected = sectionRefs.findIndex(ref => ref.numbers.length >= key.length && matchesKey(ref.numbers));
      if (selected < 0) return text;
      let next = selected + 1;
      while (next < sectionRefs.length && (sectionRefs[next].numbers.length < key.length || matchesKey(sectionRefs[next].numbers))) next++;
      const selectedLine = lines[sectionRefs[selected].index] || "";
      const startsWithLocator = /^\s*[0-9०-९]+(?:[.,][0-9०-९]+){1,4}\s*$/u.test(selectedLine);
      start = selected === 0
        ? 0
        : startsWithLocator
          ? sectionRefs[selected].index
          : sectionRefs[selected - 1].index + 1;
      end = sectionRefs[next]?.index ?? lines.length;
    }
    const section = lines.slice(start, end).filter(line => !/^\s*[0-9०-९]+\s*\(\s*[0-9०-९]+\s*\)\s*$/u.test(line)).join("\n").trim();
    return section || text;
  }

  function extractVerseRange(text, startValue, endValue) {
    const start = Number(startValue);
    const end = Number(endValue);
    if (!Number.isInteger(start) || start < 1) return text;
    const lines = String(text || "").split("\n");
    const markers = lines.map((line, index) => {
      const numbers = verseMarkerNumbers(line);
      if (!numbers) return null;
      return { index, verse: numbers[numbers.length - 1] };
    }).filter(Boolean);
    if (!markers.length) return text;
    const previous = start > 1 ? markers.find(marker => marker.verse === start - 1) : null;
    const first = markers.find(marker => marker.verse === start);
    const last = Number.isInteger(end) && end >= start
      ? markers.find(marker => marker.verse === end)
      : null;
    if ((start > 1 && !previous) || !first || (Number.isInteger(end) && end >= start && !last)) return text;
    const firstLine = start === 1 ? 0 : previous.index + 1;
    const lastLine = last ? last.index : lines.length - 1;
    return lines.slice(firstLine, lastLine + 1).join("\n").trim() || text;
  }

  function parseCriticalEditionParva(source) {
    const chapters = new Map();
    for (const rawLine of String(source || "").replace(/\r/g, "").split("\n")) {
      const match = rawLine.match(/^(\d{8})[A-Za-z]?\s+(.+)$/u);
      if (!match) continue;
      const chapter = Number(match[1].slice(2, 5));
      const verse = Number(match[1].slice(5, 8));
      if (!chapters.has(chapter)) chapters.set(chapter, new Map());
      const verses = chapters.get(chapter);
      if (!verses.has(verse)) verses.set(verse, []);
      verses.get(verse).push(match[2].trim());
    }
    const devanagari = value => String(value).replace(/[0-9]/g, digit => "०१२३४५६७८९"[Number(digit)]);
    return new Map([...chapters.entries()].map(([chapter, verses]) => [chapter, [...verses.entries()]
      .sort(([left], [right]) => left - right)
      .map(([verse, lines]) => verse === 0
        ? lines.join(" ")
        : `${lines.join(" ")} ॥ ${devanagari(chapter)}.${devanagari(verse)} ॥`)
      .filter(Boolean).join("\n\n")]));
  }

  async function loadCriticalEditionWork(host) {
    if (host.dataset.loaded === "true" || host.dataset.loading === "true") return;
    host.dataset.loading = "true";
    const sourceUrl = host.dataset.sourceUrl || "";
    const chapter = Number(String(host.dataset.chapterKey || "").split(".")[1]);
    try {
      if (!criticalEditionCache.has(sourceUrl)) {
        criticalEditionCache.set(sourceUrl, fetch(sourceUrl, { mode: "cors" }).then(async response => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          return parseCriticalEditionParva(await response.text());
        }).catch(error => {
          criticalEditionCache.delete(sourceUrl);
          throw error;
        }));
      }
      const chapters = await criticalEditionCache.get(sourceUrl);
      renderPlainText(host, chapters.get(chapter) || "", makeEditionSourceLink(sourceUrl));
    } catch (error) {
      showMessage(host, "आलोचनात्मकसंस्करणस्य पाठः प्राप्तुं न शक्यते। स्रोतं पश्यतु।");
      if (!isGitaEdition(host) && !hidesSourceCredit(host)) {
        const source = document.createElement("p");
        source.append(makeEditionSourceLink(sourceUrl));
        host.append(source);
      }
    } finally {
      delete host.dataset.loading;
    }
  }

  async function loadLocalWikisource(host) {
    if (host.dataset.loaded === "true" || host.dataset.loading === "true") return;
    host.dataset.loading = "true";
    try {
      const sourceUrl = new URL(host.dataset.sourceFile, LOCAL_SOURCE_BASE).href;
      if (!localSourceCache.has(sourceUrl)) {
        localSourceCache.set(sourceUrl, fetch(sourceUrl).then(async response => {
          if (!response.ok) throw new Error(`HTTP ${response.status}`);
          return cleanWikitext(await response.text());
        }).catch(error => {
          localSourceCache.delete(sourceUrl);
          throw error;
        }));
      }
      const completeText = await localSourceCache.get(sourceUrl);
      const sectionKey = host.dataset.sourceSectionKey || "";
      const isShankaraGita = (host.dataset.sourceTitle || "").includes("भगवद्गीताभाष्यम् -श्रीशङ्करकृतम्");
      const shankaraChapter = isShankaraGita && /^\d+$/.test(sectionKey) ? Number(sectionKey) : 0;
      const isRamanujaBrahmaSutra = document.body?.dataset?.workId === "brahma-sutras"
        && document.body?.dataset?.edition === "sanskrit-with-ramanuja-bhashya";
      const isNimbarkaBrahmaSutra = document.body?.dataset?.workId === "brahma-sutras"
        && ["sanskrit-with-nimbarka-bhashya", "sanskrit-with-madhva-bhashya", "sanskrit-with-baladeva-bhashya", "sanskrit-with-vallabha-bhashya", "sanskrit-with-vijnanabhikshu-bhashya"]
          .includes(document.body?.dataset?.edition || "");
      const isTaggedBrahmaSutra = document.body?.dataset?.workId === "brahma-sutras"
        && ["sanskrit-with-vachaspati-misra-bhashya", "sanskrit-with-govindananda-bhashya",
          "sanskrit-with-bhaskara-bhashya",
          "sanskrit-with-srikantha-bhashya", "sanskrit-with-sripati-bhashya",
          "sanskrit-with-anandagiri-tika-bhashya", "sanskrit-with-amalananda-bhashya",
          "sanskrit-with-appayya-diksita-bhashya"]
          .includes(document.body?.dataset?.edition || "");
      const section = shankaraChapter
        ? extractGitaShankaraChapter(completeText, shankaraChapter)
        : isRamanujaBrahmaSutra && /^\d+$/.test(sectionKey)
          ? extractBrahmaSutraSourceChapter(completeText, Number(sectionKey)) || extractSourceSection(completeText, sectionKey)
          : extractSourceSection(completeText, sectionKey);
      const text = extractVerseRange(section, host.dataset.sourceVerseStart, host.dataset.sourceVerseEnd);
      if (!text) throw new Error("Source page contains no Devanāgarī text");
      let canonicalRootText = "";
      const range = new URLSearchParams(window.location.search).get("sutra-range") || "";
      let rootSourceFile = host.dataset.brahmaSutraRootSourceFile || "";
      if (host.dataset.brahmaSutraRootSourceFiles) {
        try {
          const rangeStart = range.match(/^([1-4])\.([1-4])\./u);
          const rootFiles = JSON.parse(host.dataset.brahmaSutraRootSourceFiles);
          if (rangeStart) rootSourceFile = rootFiles[`${rangeStart[1]}.${rangeStart[2]}`] || rootSourceFile;
        } catch (_error) {
          // Keep the single-Pāda root file fallback for existing local readers.
        }
      }
      if ((isTaggedBrahmaSutra || isRamanujaBrahmaSutra || isNimbarkaBrahmaSutra) && range && rootSourceFile) {
        const rootSourceUrl = new URL(rootSourceFile, LOCAL_SOURCE_BASE).href;
        try {
          if (!localSourceCache.has(rootSourceUrl)) {
            localSourceCache.set(rootSourceUrl, fetch(rootSourceUrl).then(async response => {
              if (!response.ok) throw new Error(`HTTP ${response.status}`);
              return cleanWikitext(await response.text());
            }).catch(error => {
              localSourceCache.delete(rootSourceUrl);
              throw error;
            }));
          }
          canonicalRootText = await localSourceCache.get(rootSourceUrl);
        } catch (_error) {
          canonicalRootText = "";
        }
      }
      const link = document.createElement("a");
      link.href = host.dataset.sourceUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "स्रोतः";
      renderPlainText(host, text, link, canonicalRootText);
    } catch (error) {
      const title = host.dataset.sourceTitle || "";
      const url = host.dataset.sourceUrl || "";
      delete host.dataset.loading;
      if (title) return loadApiWikisource(host);
      showMessage(host, "स्थानीयस्रोतपाठः लोड् न जातः। स्रोतं पश्यतु।");
      if (!isGitaEdition(host) && !hidesSourceCredit(host)) {
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "स्रोतः";
        const p = document.createElement("p");
        p.append(link);
        host.append(p);
      }
    } finally {
      delete host.dataset.loading;
    }
  }

  async function loadApiWikisource(host) {
    if (host.dataset.loaded === "true" || host.dataset.loading === "true") return;
    host.dataset.loading = "true";
    const title = host.dataset.sourceTitle || "";
    const url = host.dataset.sourceUrl || `https://sa.wikisource.org/wiki/${encodeURIComponent(title.replaceAll(" ", "_"))}`;
    try {
      const sourceHtml = await parsePage(title);
      const doc = new DOMParser().parseFromString(sourceHtml, "text/html");
      const body = doc.querySelector(".mw-parser-output") || doc.body;
      body.querySelectorAll("script,style,form,iframe,object,.mw-editsection,.navbox,.metadata,.printfooter,.catlinks,.reflist,.toc,nav").forEach(node => node.remove());
      const link = document.createElement("a");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "स्रोतः";
      renderSourceText(
        host,
        body,
        link,
        host.dataset.sourceSectionKey || "",
        host.dataset.sourceVerseStart || "",
        host.dataset.sourceVerseEnd || ""
      );
    } catch (error) {
      showMessage(host, "स्रोतपाठं प्राप्तुं न शक्यते।");
      if (!isGitaEdition(host) && !hidesSourceCredit(host)) {
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        link.textContent = "स्रोतः";
        const p = document.createElement("p");
        p.append(link);
        host.append(p);
      }
    } finally {
      delete host.dataset.loading;
    }
  }

  async function loadSource(host) {
    if (host.dataset.loaded === "true" || host.dataset.loading === "true") return;
    host.dataset.loading = "true";
    const work = host.dataset.workTitle || "";
    const commentary = host.dataset.commentaryTitle || "";
    const author = host.dataset.commentaryAuthor || "";
    const editionSource = host.dataset.editionSource || "";
    const chapter = host.dataset.chapterTitle || "";
    const query = [work, commentary, author, chapter].filter(Boolean).join(" ");
    try {
      const url = new URL(API);
      url.search = new URLSearchParams({
        action: "query", list: "search", srnamespace: "0", srlimit: "8",
        srsearch: query, format: "json", origin: "*"
      }).toString();
      const response = await fetch(url, { mode: "cors" });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const data = await response.json();
      const results = data.query?.search || [];
      const best = chapter ? results.find(result => {
        const title = normalize(result.title);
        const matchesEdition = !commentary || title.includes(normalize(commentary)) || (author && title.includes(normalize(author)));
        return title.includes(normalize(work)) && matchesEdition && matchesChapterTitle(result.title, chapter);
      }) : null;
      if (!best) {
        if (results.length && !isGitaEdition(host) && !hidesSourceCredit(host)) appendResults(host, results);
        else showMessage(host, hidesSourceCredit(host) ? "पाठः न लब्धः।" : "अयं पाठः विकिस्रोतसि न लब्धः।");
        if (editionSource && !isGitaEdition(host) && !hidesSourceCredit(host)) {
          const p = document.createElement("p");
          p.append(makeEditionSourceLink(editionSource));
          host.append(p);
        }
        return;
      }

      const sourceHtml = await parsePage(best.title);
      const doc = new DOMParser().parseFromString(sourceHtml, "text/html");
      const body = doc.querySelector(".mw-parser-output") || doc.body;
      body.querySelectorAll("script,style,form,iframe,object,.mw-editsection,.navbox,.metadata,.printfooter,.catlinks,.reflist,.toc,nav").forEach(node => node.remove());
      host.dataset.sourceTitle = best.title;
      renderSourceText(
        host,
        body,
        makeSourceLink(best.title),
        host.dataset.sourceSectionKey || "",
        host.dataset.sourceVerseStart || "",
        host.dataset.sourceVerseEnd || ""
      );
    } catch (error) {
      showMessage(
        host,
        isGitaEdition(host) || hidesSourceCredit(host)
          ? "पाठं प्राप्तुं न शक्यते।"
          : "स्रोतपाठं प्राप्तुं न शक्यते। विकिस्रोतसि अन्वेषणं पश्यतु।"
      );
      if (!isGitaEdition(host) && !hidesSourceCredit(host)) {
        const link = makeSourceLink(query);
        link.href = `https://sa.wikisource.org/wiki/Special:Search?search=${encodeURIComponent(query)}`;
        const p = document.createElement("p");
        p.append(link);
        host.append(p);
      }
      if (editionSource && !isGitaEdition(host) && !hidesSourceCredit(host)) {
        const source = document.createElement("p");
        source.append(makeEditionSourceLink(editionSource));
        host.append(source);
      }
    } finally {
      delete host.dataset.loading;
    }
  }

  function loadCurrent() {
    const unit = activeUnit();
    const local = unit?.querySelector(".library-wikisource-local");
    const direct = unit?.querySelector(".library-wikisource-api");
    const critical = unit?.querySelector(".library-critical-edition-loader");
    const remote = unit?.querySelector(".library-wikisource-loader");
    if (local) loadLocalWikisource(local);
    else if (direct) loadApiWikisource(direct);
    else if (critical) loadCriticalEditionWork(critical);
    else if (remote) loadSource(remote);
  }

  function filterPreRenderedBrahmaSutraRange(range) {
    const match = String(range || "").match(/^([1-4])\.([1-4])\.(\d+)-([1-4])\.([1-4])\.(\d+)$/u);
    if (!match || match[1] !== match[4] || match[2] !== match[5]) return false;
    const chapterInPath = window.location.pathname.match(/\/chapters\/chapter-([1-4])\//u)?.[1];
    if (chapterInPath && chapterInPath !== match[1]) return false;

    const selectedPada = Number(match[2]);
    const firstSutra = Number(match[3]);
    const lastSutra = Number(match[6]);
    const unit = activeUnit()
      || document.getElementById(`pada-${selectedPada}`)
      || document.getElementById("chapter-text");
    if (!unit) return false;
    if (unit.querySelector(".library-wikisource-local, .library-wikisource-api, .library-critical-edition-loader, .library-wikisource-loader")) return false;
    const rootSelector = ".library-commentary-verse, .library-sanskrit-plain-sutra, p.library-commentary-root-verse, p.library-sanskrit-plain-verse";
    const allRoots = Array.from(unit.querySelectorAll(rootSelector));
    const roots = allRoots.filter(root => {
      let ancestor = root.parentElement;
      while (ancestor && ancestor !== unit) {
        if (ancestor.matches?.(rootSelector)) return false;
        ancestor = ancestor.parentElement;
      }
      return true;
    });
    if (!roots.length) return false;
    const hasSutraLocators = roots.some(root => root.dataset?.sutraLocator);

    const padaUnit = unit.id.match(/^pada-(\d+)$/u)?.[1];
    let offset = 0;
    if (padaUnit) {
      if (Number(padaUnit) !== selectedPada) return false;
    } else {
      const counts = String(document.body?.dataset?.brahmaSutraPadaCounts || "")
        .split(",").map(value => Number(value) || 0);
      if (counts.length < 4 || counts.slice(0, selectedPada - 1).some(count => count < 1)) return false;
      offset = counts.slice(0, selectedPada - 1).reduce((sum, count) => sum + count, 0);
    }
    const first = offset + firstSutra;
    const last = offset + lastSutra;
    const groupKept = new Map();
    roots.forEach((root, index) => {
      const keep = hasSutraLocators
        ? brahmaSutraLocatorIsInRange(root.dataset?.sutraLocator || "", range)
        : index + 1 >= first && index + 1 <= last;
      root.hidden = !keep;
      const group = root.closest(".library-sanskrit-content");
      if (group) groupKept.set(group, Boolean(groupKept.get(group) || keep));
      if (keep) {
        if (root.classList.contains("library-commentary-verse")) {
          root.style.setProperty("margin", "0", "important");
          root.style.setProperty("padding", "0 0 .35rem .9rem", "important");
        }
        root.querySelectorAll(".library-commentary-root-verse, .library-sanskrit-plain-verse").forEach(line => {
          line.style.setProperty("margin", "0", "important");
        });
      }
    });
    // Keep prose until the next root, then drop prose attached to unselected roots.
    for (const group of new Set(roots.map(root => root.closest(".library-sanskrit-content")).filter(Boolean))) {
      let keepCommentary = false;
      for (const child of Array.from(group.children)) {
        if (child.matches?.(rootSelector)) keepCommentary = !child.hidden;
        else if (child.matches?.(".library-commentary-prose, .library-sanskrit-prose")) {
          child.hidden = !keepCommentary;
          if (keepCommentary) {
            child.style.setProperty("margin", "0", "important");
            child.style.setProperty("white-space", "normal", "important");
          }
        }
      }
    }
    for (const [group, keep] of groupKept) {
      group.hidden = !keep;
    }
    document.querySelectorAll(".library-template-unit").forEach(candidate => {
      candidate.hidden = candidate !== unit;
    });
    unit.querySelectorAll(".library-unit-title").forEach(heading => { heading.hidden = true; });
    const selectedGroup = roots[first - 1]?.closest(".library-sanskrit-content");
    const selectedHeading = selectedGroup && Array.from(selectedGroup.children)
      .find(child => child.matches?.(".library-unit-title"));
    if (selectedHeading) {
      selectedHeading.textContent = `पादः ${devanagariDigits(String(selectedPada))}`;
      selectedHeading.hidden = false;
    }
    document.querySelectorAll(".library-gita-chapter-title").forEach(heading => { heading.hidden = true; });
    document.body.classList.add("library-sanskrit-focused-adhikarana");
    return true;
  }

  async function loadCompleteSanskritWork() {
    const hosts = Array.from(document.querySelectorAll(
      ".library-wikisource-local, .library-wikisource-api, .library-critical-edition-loader, .library-wikisource-loader"
    ));
    const loadHost = host => {
      if (host.classList.contains("library-wikisource-local")) return loadLocalWikisource(host);
      if (host.classList.contains("library-wikisource-api")) return loadApiWikisource(host);
      if (host.classList.contains("library-critical-edition-loader")) return loadCriticalEditionWork(host);
      return loadSource(host);
    };
    const requestedRange = new URLSearchParams(window.location.search).get("sutra-range") || "";
    if (document.body.dataset.workId === "brahma-sutras" && requestedRange) {
      if (filterPreRenderedBrahmaSutraRange(requestedRange)) return;
      const rangeMatch = requestedRange.match(/^([1-4])\.([1-4])\.\d+-([1-4])\.([1-4])\.\d+$/u);
      const validRange = Boolean(rangeMatch && rangeMatch[1] === rangeMatch[3] && rangeMatch[2] === rangeMatch[4]);
      const selectedPada = rangeMatch ? Number(rangeMatch[2]) : 0;
      const selectedUnit = validRange
        ? activeUnit() || document.getElementById(`pada-${selectedPada}`) || document.getElementById("chapter-text")
        : null;
      const selectedHost = selectedUnit?.querySelector(
        ".library-wikisource-local, .library-wikisource-api, .library-critical-edition-loader, .library-wikisource-loader"
      );
      if (selectedUnit && selectedHost) {
        document.body.classList.add("library-sanskrit-focused-adhikarana");
        document.querySelectorAll(".library-template-unit").forEach(unit => {
          unit.hidden = unit !== selectedUnit;
        });
        document.querySelectorAll(".library-gita-chapter-title").forEach(heading => {
          heading.hidden = true;
        });
        const number = new URLSearchParams(window.location.search).get("adhikarana") || "";
        const heading = selectedUnit.querySelector(".library-unit-title");
        if (heading && /^\d+$/u.test(number)) heading.textContent = `अधिकरणम् ${devanagariDigits(number)}`;
        await loadHost(selectedHost);
        return;
      }
    }
    const loadPool = async (pool, concurrency) => {
      let next = 0;
      await Promise.all(Array.from({ length: Math.min(concurrency, pool.length) }, async () => {
        while (next < pool.length) await loadHost(pool[next++]);
      }));
    };
    const pinned = hosts.filter(host => !host.classList.contains("library-wikisource-loader"));
    const search = hosts.filter(host => host.classList.contains("library-wikisource-loader"));
    if (hosts.length <= 256) {
      await Promise.all([loadPool(pinned, 24), loadPool(search, 4)]);
      return;
    }
    const startForUnit = unit => {
      unit?.querySelectorAll(
        ".library-wikisource-local, .library-wikisource-api, .library-critical-edition-loader, .library-wikisource-loader"
      ).forEach(host => {
        observer.unobserve(host);
        void loadHost(host);
      });
    };
    if (typeof IntersectionObserver !== "function") {
      await Promise.all([loadPool(pinned, 24), loadPool(search, 4)]);
      return;
    }
    const observer = new IntersectionObserver(entries => {
      entries.forEach(entry => {
        if (!entry.isIntersecting) return;
        observer.unobserve(entry.target);
        void loadHost(entry.target);
      });
    }, { rootMargin: "1400px 0px" });
    hosts.forEach(host => observer.observe(host));
    startForUnit(activeUnit());
    window.addEventListener("hashchange", () => startForUnit(activeUnit()));
  }

  if (document.body.classList.contains("library-edition-page")) {
    if (document.body.classList.contains("library-sanskrit-edition")) {
      loadCompleteSanskritWork();
    } else {
      window.addEventListener("hashchange", loadCurrent);
      if (window.location.hash) loadCurrent();
    }
  }
})();
