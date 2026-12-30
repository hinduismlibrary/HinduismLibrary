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

  function cleanRenderedSanskrit(body) {
    const digits = "०१२३४५६७८९";
    return String(body?.innerText || body?.textContent || "")
      .replace(/\r/g, "")
      .split(/\r?\n/)
      .map(line => line.replace(/[ \t]+/g, " ").trim())
      .map(line => !line || (/[\u0900-\u097f]/u.test(line) && !/[A-Za-z]/.test(line))
        ? line.replace(/[0-9]/g, digit => digits[Number(digit)]) : "")
      .join("\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  function renderSourceText(host, body, sourceLink) {
    const text = cleanRenderedSanskrit(body);
    if (!text) throw new Error("Source page has no clean Devanāgarī text");
    const attribution = document.createElement("p");
    attribution.className = "library-source-attribution";
    attribution.lang = "sa-Deva";
    attribution.append(sourceLink);
    const pre = document.createElement("pre");
    pre.className = "library-sanskrit-text";
    pre.lang = "sa-Deva";
    pre.textContent = text;
    host.replaceChildren(attribution, pre);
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
      .join("\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  async function loadLocalWikisource(host) {
    if (host.dataset.loaded === "true" || host.dataset.loading === "true") return;
    host.dataset.loading = "true";
    try {
      const response = await fetch(new URL(host.dataset.sourceFile, LOCAL_SOURCE_BASE));
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const text = cleanWikitext(await response.text());
      if (!text) throw new Error("Source page contains no Devanāgarī text");
      const attribution = document.createElement("p");
      attribution.className = "library-source-attribution";
      attribution.lang = "sa-Deva";
      const link = document.createElement("a");
      link.href = host.dataset.sourceUrl;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "स्रोतः";
      attribution.append(link);
      const pre = document.createElement("pre");
      pre.className = "library-sanskrit-text";
      pre.lang = "sa-Deva";
      pre.textContent = text;
      host.replaceChildren(attribution, pre);
      host.dataset.loaded = "true";
    } catch (error) {
      const title = host.dataset.sourceTitle || "";
      const url = host.dataset.sourceUrl || "";
      delete host.dataset.loading;
      if (title) return loadApiWikisource(host);
      showMessage(host, "स्थानीयस्रोतपाठः लोड् न जातः। स्रोतं पश्यतु।");
      const link = document.createElement("a");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "स्रोतः";
      const p = document.createElement("p");
      p.append(link);
      host.append(p);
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
      renderSourceText(host, body, link);
    } catch (error) {
      showMessage(host, "स्रोतपाठं प्राप्तुं न शक्यते।");
      const link = document.createElement("a");
      link.href = url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.textContent = "स्रोतः";
      const p = document.createElement("p");
      p.append(link);
      host.append(p);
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
      const editionMatch = results.find(result => {
        const title = normalize(result.title);
        const matchesEdition = !commentary || title.includes(normalize(commentary)) || (author && title.includes(normalize(author)));
        return title.includes(normalize(work)) && matchesEdition;
      });
      const best = editionMatch || (!commentary ? results.find(result => normalize(result.title).includes(normalize(work))) : null);
      if (!best) {
        if (results.length) appendResults(host, results);
        else showMessage(host, "अयं पाठः विकिस्रोतसि न लब्धः।");
        if (editionSource) {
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
      renderSourceText(host, body, makeSourceLink(best.title));
    } catch (error) {
      showMessage(host, "स्रोतपाठं प्राप्तुं न शक्यते। विकिस्रोतसि अन्वेषणं पश्यतु।");
      const link = makeSourceLink(query);
      link.href = `https://sa.wikisource.org/wiki/Special:Search?search=${encodeURIComponent(query)}`;
      const p = document.createElement("p");
      p.append(link);
      host.append(p);
      if (editionSource) {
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
    const remote = unit?.querySelector(".library-wikisource-loader");
    if (local) loadLocalWikisource(local);
    else if (direct) loadApiWikisource(direct);
    else if (remote) loadSource(remote);
  }

  async function loadCompleteSanskritWork() {
    const hosts = Array.from(document.querySelectorAll(
      ".library-wikisource-local, .library-wikisource-api, .library-wikisource-loader"
    ));
    let next = 0;
    const workerCount = Math.min(8, hosts.length);
    await Promise.all(Array.from({ length: workerCount }, async () => {
      while (next < hosts.length) {
        const host = hosts[next++];
        if (host.classList.contains("library-wikisource-local")) await loadLocalWikisource(host);
        else if (host.classList.contains("library-wikisource-api")) await loadApiWikisource(host);
        else await loadSource(host);
      }
    }));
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
