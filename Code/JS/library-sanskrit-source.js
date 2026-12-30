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
    return /भाष्य|भाष्यम्|टीका|मिताक्षरा|व्याख्या|दीपिका/u.test(title);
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
    const numbered = /(?:॥|।)\s*(?:[^\s॥।]{0,16})?[०-९0-9]+(?:[.,][०-९0-9]+)*\s*(?:॥|।)?\s*$/u.test(lastLine);
    // Some metrical source blocks use a closing double-danda without a number.
    const unnumberedStanza = lines.length >= 2
      && /॥\s*$/.test(lastLine)
      && (text.match(/॥/g) || []).length >= 2;
    return numbered || unnumberedStanza;
  }

  function isRootVersePadaParagraph(paragraph) {
    const text = String(paragraph || "").trim();
    if (!text || text.length > 180 || !/[\u0900-\u097f]/u.test(text)) return false;
    const lines = text.split("\n").map(line => line.trim()).filter(Boolean);
    if (lines.length !== 1 || !/[।॥]\s*$/.test(lines[0])) return false;
    return !/^(?:भाष्य(?:म्)?|टीका|ननु|तत्र|अत्र|अतः|कथम्|उच्यते|व्याख्या|ए[.।])(?:\s|$)/u.test(lines[0]);
  }

  function isRootSutraParagraph(paragraph, previous, sourceTitle) {
    if (!/सूत्र/u.test(String(sourceTitle || ""))) return false;
    const text = String(paragraph || "").trim();
    const lines = text.split("\n").map(line => line.trim()).filter(Boolean);
    return /सूत्र/u.test(String(previous || ""))
      && lines.length === 1
      && text.length <= 180
      && /[\u0900-\u097f]/u.test(text)
      && !/[।॥]/u.test(text);
  }

  function renderCommentaryText(host, text, sourceLink) {
    const nodes = [];
    if (sourceLink && !isGitaEdition(host)) {
      const attribution = document.createElement("p");
      attribution.className = "library-source-attribution";
      attribution.lang = "sa-Deva";
      attribution.append(sourceLink);
      nodes.push(attribution);
    }
    const wrapper = document.createElement("div");
    wrapper.className = "library-sanskrit-commentary";
    wrapper.lang = "sa-Deva";
    const paragraphs = String(text || "").trim().split(/\n\s*\n+/).filter(Boolean);
    const sourceTitle = String(host?.dataset?.sourceTitle || "");
    const rootIndices = new Set();
    paragraphs.forEach((paragraph, index) => {
      const previous = index ? paragraphs[index - 1] : "";
      if (!isRootVerseParagraph(paragraph) && !isRootSutraParagraph(paragraph, previous, sourceTitle)) return;
      rootIndices.add(index);
      for (let cursor = index - 1, padas = 0; cursor >= 0 && padas < 3; cursor--, padas++) {
        if (!isRootVersePadaParagraph(paragraphs[cursor])) break;
        rootIndices.add(cursor);
      }
    });
    if (!rootIndices.size) return false;
    for (let index = 0; index < paragraphs.length;) {
      if (rootIndices.has(index)) {
        const verse = document.createElement("div");
        verse.className = "library-commentary-verse";
        while (index < paragraphs.length && rootIndices.has(index)) {
          const root = document.createElement("p");
          root.className = "library-commentary-root-verse";
          root.textContent = paragraphs[index].trim();
          verse.append(root);
          index += 1;
        }
        wrapper.append(verse);
        continue;
      }
      const prose = document.createElement("p");
      prose.className = "library-commentary-prose";
      prose.textContent = paragraphs[index].trim();
      wrapper.append(prose);
      index += 1;
    }
    nodes.push(wrapper);
    host.replaceChildren(...nodes);
    host.dataset.loaded = "true";
    return true;
  }

  function renderPlainText(host, text, sourceLink) {
    if (!text) throw new Error("Source page has no clean Devanāgarī text");
    if (isCommentarySource(host) && renderCommentaryText(host, text, sourceLink)) return;
    const nodes = [];
    if (sourceLink && !isGitaEdition(host)) {
      const attribution = document.createElement("p");
      attribution.className = "library-source-attribution";
      attribution.lang = "sa-Deva";
      attribution.append(sourceLink);
      nodes.push(attribution);
    }
    const pre = document.createElement("pre");
    pre.className = "library-sanskrit-text";
    pre.lang = "sa-Deva";
    pre.textContent = normalizeDandaPairs(text);
    nodes.push(pre);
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
    let text = String(source || "").replace(/<!--[\s\S]*?-->/g, "");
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
      .map(line => !line || (/[\u0900-\u097f]/u.test(line) && !/[A-Za-z]/.test(line))
        ? line.replace(/[0-9]/g, digit => digits[Number(digit)]) : "")
      .map(normalizeDandaPairs)
      .join("\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  function verseMarkerNumbers(line) {
    const text = String(line || "");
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
      const selected = refs.findIndex(ref => ref.numbers.length >= key.length && matchesKey(ref.numbers));
      if (selected < 0) return text;
      let next = selected + 1;
      while (next < refs.length && (refs[next].numbers.length < key.length || matchesKey(refs[next].numbers))) next++;
      start = selected === 0 ? 0 : refs[selected - 1].index + 1;
      end = refs[next]?.index ?? lines.length;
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
      if (!isGitaEdition(host)) {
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
      const section = shankaraChapter
        ? extractGitaShankaraChapter(completeText, shankaraChapter)
        : extractSourceSection(completeText, sectionKey);
      const text = extractVerseRange(section, host.dataset.sourceVerseStart, host.dataset.sourceVerseEnd);
      if (!text) throw new Error("Source page contains no Devanāgarī text");
      const attribution = document.createElement("p");
      attribution.className = "library-source-attribution";
      attribution.lang = "sa-Deva";
      const link = document.createElement("a");
      link.href = host.dataset.sourceUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "स्रोतः";
      if (!isGitaEdition(host)) attribution.append(link);
      const pre = document.createElement("pre");
      pre.className = "library-sanskrit-text";
      pre.lang = "sa-Deva";
      pre.textContent = text;
      host.replaceChildren(...(attribution.childNodes.length ? [attribution] : []), pre);
      host.dataset.loaded = "true";
    } catch (error) {
      const title = host.dataset.sourceTitle || "";
      const url = host.dataset.sourceUrl || "";
      delete host.dataset.loading;
      if (title) return loadApiWikisource(host);
      showMessage(host, "स्थानीयस्रोतपाठः लोड् न जातः। स्रोतं पश्यतु।");
      if (!isGitaEdition(host)) {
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
      if (!isGitaEdition(host)) {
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
        if (results.length && !isGitaEdition(host)) appendResults(host, results);
        else showMessage(host, "अयं पाठः विकिस्रोतसि न लब्धः।");
        if (editionSource && !isGitaEdition(host)) {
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
        isGitaEdition(host)
          ? "स्रोतपाठं प्राप्तुं न शक्यते।"
          : "स्रोतपाठं प्राप्तुं न शक्यते। विकिस्रोतसि अन्वेषणं पश्यतु।"
      );
      if (!isGitaEdition(host)) {
        const link = makeSourceLink(query);
        link.href = `https://sa.wikisource.org/wiki/Special:Search?search=${encodeURIComponent(query)}`;
        const p = document.createElement("p");
        p.append(link);
        host.append(p);
      }
      if (editionSource && !isGitaEdition(host)) {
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
