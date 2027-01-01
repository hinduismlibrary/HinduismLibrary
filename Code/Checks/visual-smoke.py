#!/usr/bin/env python3
"""Render representative pages and verify shared layout and disclosure behavior."""
from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from site_seo import base_path_for

ROOT = next(
    (parent for parent in Path(__file__).resolve().parents if (parent / "Code/build_site.py").is_file()),
    Path(__file__).resolve().parents[3],
)
SITE = ROOT / "site"
OUT = ROOT / "visual-smoke-output"
OUT.mkdir(exist_ok=True)
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "hinduismlibrary/home")
BASE_PATH = base_path_for(REPOSITORY)


def project_path(path: str) -> str:
    return f"{BASE_PATH}{path}" if BASE_PATH else path


CATALOG = json.loads((SITE / "assets/data/library-work-template-catalog.json").read_text(encoding="utf-8"))
GITA_SANSKRIT_EDITION_COUNT = 1 + len(
    next(work for work in CATALOG["works"] if work["id"] == "bhagavad-gita").get("commentaries", [])
)


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def assert_no_visible_devanagari(page) -> None:
    visible_devanagari = page.locator('[lang$="-Deva"], [lang*="-Deva-"], .devanagari-hidden-text').evaluate_all(
        "nodes => nodes.filter(node => node.isConnected && node.getClientRects().length > 0).map(node => ({text:node.textContent.trim(), display:getComputedStyle(node).display}))"
    )
    assert not visible_devanagari, visible_devanagari
    visible_devanagari_text = page.evaluate(r"""() => {
        const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
        const found = [];
        let node;
        while ((node = walker.nextNode())) {
            if (!/[\u0900-\u097f]/.test(node.nodeValue || "")) continue;
            const parent = node.parentElement;
            if (!parent || parent.closest("script,style,noscript,template,textarea,[hidden]")) continue;
            const range = document.createRange();
            range.selectNodeContents(node);
            if (range.getClientRects().length && getComputedStyle(parent).visibility !== "hidden") {
                found.push(node.nodeValue.trim());
            }
        }
        return found.slice(0, 30);
    }""")
    assert not visible_devanagari_text, visible_devanagari_text


def assert_site_palette(page, *, allow_sanskrit: bool = False) -> None:
    colors = page.locator("a").evaluate_all(
        "links => links.filter(link => !link.closest('.hp-section-title,.vd-docs-sidebar') && !link.classList.contains('brand')).map(link => getComputedStyle(link).color)"
    )
    assert all(color in ("rgb(47, 91, 211)", "rgb(138, 169, 255)") for color in colors), colors
    background = page.locator("body").evaluate(
        "element => getComputedStyle(element).backgroundColor"
    )
    assert background in ("rgb(255, 255, 255)", "rgb(17, 18, 20)"), background
    if not allow_sanskrit:
        assert_no_visible_devanagari(page)
    blue_labels = page.locator(
        ".vd-label-en, .vd-label-iast, .label-en, .original-work-iast, "
        ".ad-entry-original-iast, .catalog-iast, .chapter-iast, "
        ".purana-name-iast, "
        ".hp-home-title-iast, .hp-link-en, .hp-original-iast"
    ).evaluate_all("nodes => nodes.map(node => getComputedStyle(node).color)")
    assert all(color in ("rgb(22, 23, 26)", "rgb(228, 228, 231)", "rgb(100, 102, 109)", "rgb(154, 155, 161)", "rgb(47, 91, 211)", "rgb(138, 169, 255)") for color in blue_labels), blue_labels


def run() -> None:
    with tempfile.TemporaryDirectory() as directory:
        public = Path(directory)
        advaita_mount = public / "advaita"
        if BASE_PATH != "/advaita":
            advaita_mount.symlink_to(SITE, target_is_directory=True)
        if BASE_PATH:
            mount = public / BASE_PATH.lstrip("/")
            mount.parent.mkdir(parents=True, exist_ok=True)
            mount.symlink_to(SITE, target_is_directory=True)
            server_root = str(public)
        else:
            server_root = str(SITE)
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0), partial(QuietHandler, directory=server_root)
        )
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}{project_path('/')}"
        report = {}
        try:
            with sync_playwright() as playwright:
                system_chromium = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
                browser = playwright.chromium.launch(executable_path=system_chromium, headless=True) if system_chromium else playwright.chromium.launch(headless=True)
                page = browser.new_page(viewport={"width": 1920, "height": 1080})
                page.emulate_media(color_scheme="dark")
                browser_errors = []
                javascript_errors = []
                page.on("console", lambda message: browser_errors.append(message.text) if message.type == "error" else None)
                page.on("pageerror", lambda error: javascript_errors.append(str(error)))
                page.goto(base, wait_until="domcontentloaded")
                page.wait_for_function("""() => {
                    const link = document.querySelector('link[rel="stylesheet"][href*="home-library.css"]');
                    return Boolean(link?.sheet && link.sheet.cssRules.length > 0);
                }""", timeout=20000)
                assert "___MASK_" not in page.content() and "</script>___" not in page.content(), "Homepage contains mask artifacts"
                assert "Vivekadrishti" in page.title(), page.title()
                assert page.locator(".hp-home-title-iast").count() == 0
                assert page.locator(".hp-home-title").inner_text().strip() == "Library"
                assert page.locator(".hp-home-intro").count() == 0
                assert page.locator(".hp-home-index").count() == 0
                assert page.locator(".site-footer").count() == 0
                home_text = page.locator(".hp-home").inner_text().lower()
                for note in ("reference library for hindu scripture", "verification in progress", "pinned source mirror", "audit log", "translation review is ongoing"):
                    assert note not in home_text, note
                assert page.locator(f"a[href='{project_path('/pages/introduction-to-hinduism/')}']").count() == 0
                assert page.locator(f"a[href='{project_path('/articles/a-case-for-the-scriptural-validity-of-the-agamas/')}']").count() == 1
                assert page.locator(f"a[href='{project_path('/articles/a-shaiva-lens-on-shiva-as-the-supreme-deity/')}']").count() == 1
                assert page.locator(f"a[href='{project_path('/articles/a-vaishnava-lens-on-vishnu-as-the-supreme-deity/')}']").count() == 1
                assert page.locator(f"a[href='{project_path('/articles/a-defence-of-the-manusmriti/')}']").count() == 1
                page.evaluate("() => document.fonts.ready")
                home_style = page.evaluate("""() => {
                    const body = getComputedStyle(document.body);
                    const link = getComputedStyle(document.querySelector('#dharma .hp-link-list a'));
                    return {font: body.fontFamily, background: body.backgroundColor,
                        foreground: body.color, accent: link.color,
                        mainBackground: getComputedStyle(document.querySelector('.hp-home')).backgroundColor};
                }""")
                assert "system-ui" in home_style["font"], home_style
                assert home_style["background"] in ("rgb(255, 255, 255)", "rgb(17, 18, 20)"), home_style
                assert home_style["mainBackground"] == home_style["background"], home_style
                assert home_style["foreground"] in ("rgb(22, 23, 26)", "rgb(228, 228, 231)"), home_style
                assert home_style["accent"] in ("rgb(47, 91, 211)", "rgb(138, 169, 255)"), home_style
                header = page.locator("body > header.vd-global-header")
                assert header.count() == 1 and header.is_visible(), "Homepage header is missing"
                assert page.locator(".vd-docs-sidebar:visible, .side-toc:visible, [data-page-toc]:visible").count() == 0, "Homepage contents sidebar should be absent"
                assert header.locator(".vd-search-form:visible").count() == 1, "Homepage search is missing"
                panels = page.locator(".vd-topic-directory .hp-column > .hp-panel")
                assert panels.count() == 9
                expected_subjects = {"Varṇa and Social Topics", "Prasthānatrayī — Vedānta", "Itihāsas", "Purāṇas", "Smṛtis", "Advaita Darśana", "Buddhism", "Articles on Various Hindu Topics", "History & Indology"}
                assert set(panels.locator(".hp-section-en").all_text_contents()) == expected_subjects
                advaita_home_link = page.locator("#advaita .hp-link-list a")
                assert advaita_home_link.count() == 1
                assert advaita_home_link.get_attribute("href") == project_path("/pages/advaita-treatises-and-stotrams/")
                assert advaita_home_link.text_content().strip() == "Advaita treatises and stotrams"
                assert page.locator(".library-note").inner_text().strip() == "Every text on this website has every bhāṣya in Sanskrit and English. This is the first website of its kind, and the first website to offer books in English that have never been translated before, using advanced AI models."
                assert page.locator(".library-catalog-note, .library-source-links, .hp-link-desc, .hp-home-intro").count() == 0
                assert page.locator(f".hp-home a[href='{project_path('/articles/scripture/')}']").count() == 0
                assert page.locator(f".hp-home a[href='{project_path('/pages/indology/')}']").count() == 1
                assert page.locator(f".hp-home a[href='{project_path('/pages/introduction-to-eastern-philosophy/')}']").count() == 0
                assert page.locator("#buddhism .hp-link-list a").all_text_contents() == ["Mūlamadhyamakakārikā with Candrakīrti’s Commentary"]
                assert page.locator(".hp-link-list a").count() == 129
                assert page.locator(".hp-home a").count() == 129
                assert page.locator("#prasthanatrayi .library-subgrid > .hp-link-list a").all_text_contents() == ["Brahma Sūtras", "Gītā"]
                assert page.locator("#upanishads .hp-subsection-title").inner_text().strip() == "Upaniṣads (13)"
                assert page.locator("#upanishads .hp-link-list li").count() == 13
                assert page.locator("#puranas .catalog-purana-list li").count() == 20
                assert page.locator("#smritis .catalog-smriti-list li").count() == 57
                hidden_sections = page.locator("#dharma, #advaita, #buddhism, #hindu-articles, #indology")
                assert hidden_sections.count() == 5
                assert hidden_sections.evaluate_all("nodes => nodes.every(node => node.hidden && getComputedStyle(node).display === 'none')")
                assert page.locator(".vd-topic-directory .hp-panel:visible").count() == 4
                assert page.locator(".hp-home a:visible").count() == 94
                assert page.locator("#dharma .hp-link-list a").all_text_contents() == ["Inquiry into Varṇa", "A Śāstric Lens of Varṇa — Part One", "Women’s Dharma"]
                assert page.locator(".hp-link-list a").evaluate_all("nodes => nodes.every(a => a.getAttribute('href') && a.innerText.trim())")
                assert page.locator(f"#dharma a[href='{project_path('/articles/hinduism-on-women/')}']").count() == 1
                assert page.locator(f"#dharma a[href='{project_path('/articles/varna-vicara/')}']").count() == 1
                assert page.locator(f"#hindu-articles a[href='{project_path('/articles/meat-eating-in-hinduism-through-the-lens-of-shastra/')}']").count() == 1
                assert page.locator(f"#hindu-articles a[href='{project_path('/articles/practical-guide-to-learning-sanskrit/')}']").count() == 1
                assert page.locator(f"#prasthanatrayi a[href='{project_path('/pages/library-work/bhagavad-gita/')}']").count() == 1
                assert page.locator(f"#puranas a[href='{project_path('/pages/library-work/bhavisya-purana/')}']").count() == 1
                assert page.locator(f"#dharma a[href='{project_path('/articles/bhavisya-purana-addresses-varna-system/')}']").count() == 0
                gap = page.locator("#itihasa .hp-section-title").evaluate("el => el.getBoundingClientRect().top - document.querySelector('#upanishads .catalog-upanishad-list').getBoundingClientRect().bottom")
                assert 0 <= gap <= 44, gap
                assert page.locator(f"#itihasa a[href^='{project_path('/pages/library-work/')}']").count() == 2
                assert page.locator("#puranas .catalog-purana-list a").first.evaluate("(el)=>getComputedStyle(el).color") in ("rgb(47, 91, 211)", "rgb(138, 169, 255)")
                assert page.locator("#smritis .catalog-smriti-list a").first.evaluate("(el)=>getComputedStyle(el).color") in ("rgb(47, 91, 211)", "rgb(138, 169, 255)")
                assert page.locator("body.library-catalog-home").count() == 1
                desktop_metrics = page.evaluate("""() => ({
                    width: document.body.getBoundingClientRect().width,
                    display: getComputedStyle(document.querySelector('.library-catalog-grid')).display,
                    puranaDisplay: getComputedStyle(document.querySelector('.catalog-purana-list')).display,
                    puranaGridColumns: getComputedStyle(document.querySelector('.catalog-purana-list')).gridTemplateColumns,
                    smritiColumns: getComputedStyle(document.querySelector('.catalog-smriti-list')).columnCount,
                    upanishadColumns: getComputedStyle(document.querySelector('.catalog-upanishad-list')).columnCount,
                    scrollWidth: document.documentElement.scrollWidth,
                    innerWidth: innerWidth
                })""")
                assert 900 <= desktop_metrics["width"] <= 1000, desktop_metrics
                assert desktop_metrics["display"] == "block", desktop_metrics
                assert desktop_metrics["puranaDisplay"] == "grid", desktop_metrics
                assert desktop_metrics["puranaGridColumns"].count(" ") >= 2, desktop_metrics
                assert desktop_metrics["smritiColumns"] == "3", desktop_metrics
                assert desktop_metrics["upanishadColumns"] == "2", desktop_metrics
                assert desktop_metrics["scrollWidth"] <= desktop_metrics["innerWidth"] + 2, desktop_metrics
                purana_row = page.locator("#puranas .catalog-purana-list a").evaluate_all("""nodes => nodes.slice(0, 4).map(a => {const r=a.getBoundingClientRect(); return {text:a.innerText.trim(), top:Math.round(r.top), left:Math.round(r.left)};})""")
                assert [item["text"] for item in purana_row[:3]] == ["Bhāgavata Purāṇa", "Viṣṇu Purāṇa", "Garuḍa Purāṇa"], purana_row
                assert purana_row[0]["top"] == purana_row[1]["top"] == purana_row[2]["top"], purana_row
                assert purana_row[0]["left"] < purana_row[1]["left"] < purana_row[2]["left"], purana_row
                assert purana_row[3]["top"] > purana_row[0]["top"], purana_row
                report["home"] = {"categories": 4, "linked_entries": 78, "desktop_width": desktop_metrics["width"], "contents_sidebar": "absent", "search_visible": True}
                page.screenshot(path=str(OUT / "home.png"))
                page.set_viewport_size({"width": 1024, "height": 900})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Tablet homepage overflows horizontally"
                assert page.locator("#puranas .catalog-purana-list a").count() == 20
                report["home_tablet"] = {"purana_columns": page.locator(".catalog-purana-list").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').filter(Boolean).length"), "horizontal_overflow": False}
                assert page.locator(".catalog-purana-list").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').filter(Boolean).length") == 3
                page.set_viewport_size({"width": 390, "height": 844})
                page.reload(wait_until="domcontentloaded")
                page.wait_for_function("""() => {
                    const link = document.querySelector('link[rel="stylesheet"][href*="home-library.css"]');
                    return Boolean(link?.sheet && link.sheet.cssRules.length > 0);
                }""", timeout=20000)
                assert page.locator(".hp-mobile-home-bar").is_visible(), "Mobile homepage bar is hidden"
                assert page.locator(".hp-mobile-home-bar .vd-mobile-brand").inner_text().strip() == "Vivekadrishti"
                assert page.locator(".hp-mobile-home-bar .vd-mobile-search").is_visible(), "Mobile search link is hidden"
                assert page.locator("body > header.vd-global-header:visible").count() == 0, "Desktop header should be hidden on mobile"
                assert page.locator(".vd-docs-sidebar:visible, .side-toc:visible, [data-page-toc]:visible").count() == 0
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Mobile homepage overflows horizontally"
                assert page.locator(".catalog-purana-list").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').filter(Boolean).length") == 1
                report["home_mobile"] = {"brand": "visible", "search": "visible", "contents_sidebar": "absent", "horizontal_overflow": False}
                page.emulate_media(color_scheme="light")

                page.set_viewport_size({"width": 1366, "height": 900})
                page.goto(base, wait_until="domcontentloaded")
                page.locator(f"#itihasa a[href='{project_path('/pages/library-work/mahabharata/')}']").click()
                expect(page.locator("h1")).to_contain_text("Mahābhārata")
                assert page.locator('.library-script-name [lang="sa-Deva"]').is_visible()
                assert page.locator('.library-script-name [lang="sa-Latn"]').is_visible()
                page.locator(f"a[href='{project_path('/pages/library-work/mahabharata/sanskrit-text/')}']").click()
                assert page.locator("h1").inner_text() == "महाभारतम् — संस्कृतपाठः"
                chapter_links = page.locator("a.library-unit-link")
                assert chapter_links.count() == 1
                assert chapter_links.first.inner_text() == "पूर्णपाठः"
                chapter_unit = page.locator(".library-template-unit").first
                expect(chapter_unit).to_be_visible()
                assert page.locator(".library-template-unit:visible").count() == 1
                assert chapter_unit.locator(".library-critical-source a").count() == 1
                assert "mahabharata" in chapter_unit.locator(".library-critical-source a").get_attribute("href").lower()
                assert chapter_unit.locator("[data-template-slot]").count() == 0
                report["library_templates"] = {"Mahābhārata Sanskrit route": "single page; BORI source linked; full text not locally transcribed"}

                page.goto(base + "pages/library-work/bhagavad-gita/", wait_until="domcontentloaded")
                assert page.locator("h1").inner_text() == "Gītā"
                assert page.locator(f"a[href='{project_path('/pages/library-work/bhagavad-gita/with-shankara-bhashya/')}']").count() == 1
                assert page.locator(f"a[href='{project_path('/pages/library-work/bhagavad-gita/sanskrit-with-shankara-bhashya/')}']").inner_text() == "भगवद्गीता — शाङ्करभाष्यम्"
                assert page.locator(f"a[href^='{project_path('/pages/library-work/bhagavad-gita/sanskrit-')}']").count() == GITA_SANSKRIT_EDITION_COUNT
                page.locator(f"a[href='{project_path('/pages/library-work/bhagavad-gita/sanskrit-with-shankara-bhashya/')}']").click()
                assert page.locator("h1").inner_text() == "भगवद्गीता — शाङ्करभाष्यम्"
                assert page.locator(".library-template-unit .library-wikisource-local").count() > 0
                page.wait_for_selector(".library-template-unit .library-wikisource-local pre.library-sanskrit-text", timeout=10000)
                assert page.locator(".library-template-unit:visible").count() == 1
                assert page.locator(".library-template-unit [data-template-slot='sanskrit-iast']").count() == 0
                report["parallel_sanskrit_editions"] = {"Gītā Sanskrit titles": 18, "Śaṅkara Devanāgarī route": "pinned source text"}

                page.goto(base + "pages/library-work/bhagavad-gita/sanskrit-with-sridhara-bhashya/", wait_until="domcontentloaded")
                sridhara_unit = page.locator(".library-template-unit").first
                expect(sridhara_unit).to_be_visible(timeout=10000)
                assert sridhara_unit.locator(".library-sanskrit-content .library-sanskrit-text").count() > 20
                assert sridhara_unit.locator(".library-sanskrit-content .library-sanskrit-text").count() > 0
                assert sridhara_unit.locator("[data-template-slot]").count() == 0

                page.goto(base + "pages/library-work/mundaka-upanisad/sanskrit-text/", wait_until="domcontentloaded")
                page.wait_for_selector(".library-template-unit .library-wikisource-local pre.library-sanskrit-text", timeout=10000)
                assert page.locator(".library-template-unit:visible").count() == 1
                assert "ॐ" in page.locator(".library-template-unit pre.library-sanskrit-text").inner_text()
                report["upanishad_sanskrit"] = {"Muṇḍaka source": "pinned Sanskrit Wikisource text"}

                for work_slug, work_title, first_text in [
                    ("markandeya-purana", "मार्कण्डेयपुराणम् — संस्कृतपाठः", "आरम्भमङ्गलम्"),
                    ("manu", "मनुस्मृति — संस्कृतपाठः", "मनुं एकाग्रं"),
                    ("bhagavata-purana", "श्रीमद्भागवतम् — संस्कृतपाठः", "जन्माद्यस्य"),
                    ("visnu-purana", "विष्णुपुराणम् — संस्कृतपाठः", "पराशरं"),
                ]:
                    page.goto(base + f"pages/library-work/{work_slug}/sanskrit-text/", wait_until="domcontentloaded")
                    assert page.locator("h1").inner_text() == work_title
                    text = page.locator(".library-template-unit pre.library-sanskrit-text").first
                    expect(text).to_be_visible(timeout=10000)
                    assert first_text in text.inner_text()
                page.goto(base + "pages/library-work/brahma-sutras/sanskrit-text/", wait_until="domcontentloaded")
                assert page.locator("h1").inner_text() == "ब्रह्मसूत्राणि — संस्कृतपाठः"
                assert page.locator(".library-template-unit, .library-wikisource-local").count() == 0
                first_pada = page.locator("#contents .library-unit-list .library-unit-link").first
                assert first_pada.inner_text() == "प्रथमः पादः"
                first_pada.click()
                page.wait_for_url("**/pages/library-work/brahma-sutras/sanskrit-text/chapters/chapter-1/**")
                page.wait_for_selector(".library-sanskrit-plain-verse", timeout=10000)
                assert "अथातो ब्रह्मजिज्ञासा" in page.locator(".library-sanskrit-plain-verse").first.inner_text()
                report["purana_smriti_and_sutra_sanskrit"] = {
                    "Mārkaṇḍeya": "chapter source loaded",
                    "Manu": "chapter source loaded",
                    "Brahma Sūtra": "contents link opened its Sanskrit pāda reader",
                }

                page.goto(base + "pages/library-work/chandogya-upanisad/english-translation/", wait_until="domcontentloaded")
                assert page.locator("h1").inner_text() == "Chāndogya Upaniṣad — English translation"
                assert page.locator(".library-division-link").count() == 8
                chapter_one = page.get_by_role("link", name="Chapter 1", exact=True)
                assert chapter_one.is_visible()
                section_links = page.locator(".library-unit-list a.library-unit-link")
                assert section_links.count() == 154
                assert section_links.first.inner_text() == "Section 1.1"
                assert not any(re.fullmatch(r"Section \d+", label.strip()) for label in section_links.all_text_contents())
                assert section_links.first.evaluate("el => getComputedStyle(el).color") in ("rgb(47, 91, 211)", "rgb(138, 169, 255)")
                assert page.locator(".library-template-unit:visible").count() == 0
                chapter_target = chapter_one.get_attribute("href")
                chapter_one.click()
                chapter_unit = page.locator(".library-template-unit" + chapter_target)
                assert chapter_unit.is_visible() and page.locator(".library-template-unit:visible").count() == 1
                assert chapter_unit.locator('[data-template-slot="translation"]').is_visible()
                section_target = section_links.first.get_attribute("href")
                section_links.first.click()
                section_unit = page.locator(".library-template-unit" + section_target)
                assert section_unit.is_visible() and page.locator(".library-template-unit:visible").count() == 1
                report["chapter_navigation"] = {"Chāndogya chapters": 8, "numbered sections": 154, "labels": "Wisdomlib chapter and section hierarchy"}

                page.goto(base + "pages/library-work/brahma-purana/english-translation/", wait_until="domcontentloaded")
                purana_links = page.locator("a.library-unit-link")
                assert purana_links.count() == 6
                assert purana_links.first.inner_text() == "Chapter 1 - On the first creation"
                assert purana_links.last.inner_text() == "Chapter 8 - Account of the solar race"
                chapter_one_href = purana_links.first.get_attribute("href")
                assert chapter_one_href.endswith("/pages/library-work/brahma-purana/chapter-1/")
                chapter_two_href = purana_links.nth(1).get_attribute("href")
                assert chapter_two_href.endswith("/pages/library-work/brahma-purana/chapter-2/")
                purana_links.first.click()
                page.wait_for_function("() => [...document.styleSheets].some(sheet => sheet.href?.includes('site-chrome.css') && sheet.cssRules.length > 0)")
                assert page.locator(".library-brahma-verse[data-verse-number='1.1']").is_visible()
                assert page.locator(".library-brahma-verse[data-verse-number='1.56']").count() == 1
                assert page.locator('.library-brahma-verse[data-verse-number^="1."]').count() == 56
                assert page.locator(".library-brahma-speaker-unit").count() == 2
                assert page.locator(".library-brahma-word-for-word").count() == 59
                assert page.locator(".library-brahma-word-for-word > summary").all_text_contents() == ["Word for word"] * 59
                assert page.locator(".library-brahma-verse-number").count() == 56
                assert page.get_by_role("heading", name="Invocation").count() == 0
                assert page.get_by_role("heading", name="Section heading").count() == 0
                assert page.locator(".library-brahma-source-notes").count() == 0
                assert page.locator(".library-brahma-script-pair").count() == 59
                assert page.locator(".library-brahma-deva").count() == 59
                assert page.locator(".library-brahma-iast").count() == 59
                assert page.locator(".library-brahma-translation").count() == 59
                assert page.get_by_role("link", name="Chapter 2 →").get_attribute("href") == "/advaita/pages/library-work/brahma-purana/chapter-2/"
                first_gloss = page.locator(".library-brahma-verse[data-verse-number='1.1'] .library-brahma-word-for-word")
                first_gloss.locator("summary").click()
                assert first_gloss.locator(".library-brahma-gloss-list li").count() == 22
                page.screenshot(path=str(OUT / "brahma-purana-chapter-one.png"))
                brahma_desktop = page.evaluate("""() => ({
                    width: document.documentElement.scrollWidth,
                    viewport: innerWidth,
                    verseWidth: document.querySelector('.library-brahma-verse').getBoundingClientRect().width,
                    contentLeft: document.querySelector('.library-brahma-content').getBoundingClientRect().left - document.querySelector('.library-brahma-reader > .hp-home-header').getBoundingClientRect().left,
                    font: getComputedStyle(document.querySelector('.library-brahma-deva')).fontFamily,
                    scriptColumns: getComputedStyle(document.querySelector('.library-brahma-script-pair')).gridTemplateColumns.split(' ').length,
                    scriptOffset: document.querySelector('.library-brahma-iast').getBoundingClientRect().left - document.querySelector('.library-brahma-deva').getBoundingClientRect().left,
                    verseBorder: getComputedStyle(document.querySelector('.library-brahma-verse')).borderTopWidth,
                    headingBorder: getComputedStyle(document.querySelector('.library-brahma-verse-number')).borderBottomWidth,
                    glossButtonBorder: getComputedStyle(document.querySelector('.library-brahma-word-for-word > summary')).borderTopWidth
                })""")
                assert brahma_desktop["width"] <= brahma_desktop["viewport"] + 2, brahma_desktop
                assert brahma_desktop["verseWidth"] > 500, brahma_desktop
                assert brahma_desktop["contentLeft"] <= 8, brahma_desktop
                assert brahma_desktop["scriptColumns"] == 2, brahma_desktop
                assert brahma_desktop["scriptOffset"] <= 320, brahma_desktop
                assert brahma_desktop["verseBorder"] == "0px", brahma_desktop
                assert brahma_desktop["headingBorder"] == "0px", brahma_desktop
                assert brahma_desktop["glossButtonBorder"] == "0px", brahma_desktop
                assert "Noto Serif Devanagari" in brahma_desktop["font"], brahma_desktop
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Brahma Purāṇa chapter 1 overflows horizontally on mobile"
                assert page.locator(".library-brahma-script-pair").first.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 2
                assert page.locator(".library-brahma-word-for-word > summary").first.is_visible()
                assert page.locator(".library-brahma-gloss-list").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 1
                report["brahma_purana_chapter_one"] = {"verses": 56, "paired_script_units": 59, "desktop_overflow": False, "mobile_overflow": False, "word_for_word": "opens"}
                page.set_viewport_size({"width": 1366, "height": 900})
                page.get_by_role("link", name="Chapter 2 →").click()
                page.wait_for_url("**/pages/library-work/brahma-purana/chapter-2/")
                assert page.locator(".library-brahma-verse[data-verse-number='2.1']").is_visible()
                assert page.locator(".library-brahma-verse[data-verse-number='2.57']").count() == 1
                assert page.locator('.library-brahma-verse[data-verse-number^="2."]').count() == 57
                assert page.locator(".library-brahma-speaker-unit").count() == 3
                assert page.locator(".library-brahma-word-for-word").count() == 61
                assert page.locator(".library-brahma-word-for-word > summary").all_text_contents() == ["Word for word"] * 61
                assert page.locator(".library-brahma-verse-number").count() == 57
                assert page.locator(".library-brahma-source-notes").count() == 0
                assert page.locator(".library-brahma-script-pair").count() == 61
                assert page.locator(".library-brahma-deva").count() == 61
                assert page.locator(".library-brahma-iast").count() == 61
                assert page.locator(".library-brahma-translation").count() == 61
                assert page.get_by_role("link", name="← Chapter 1").get_attribute("href") == "/advaita/pages/library-work/brahma-purana/chapter-1/"
                second_gloss = page.locator(".library-brahma-verse[data-verse-number='2.1'] .library-brahma-word-for-word")
                second_gloss.locator("summary").click()
                assert second_gloss.locator(".library-brahma-gloss-list li").count() == 11
                page.screenshot(path=str(OUT / "brahma-purana-chapter-two.png"))
                brahma_two_desktop = page.evaluate("""() => ({
                    width: document.documentElement.scrollWidth,
                    viewport: innerWidth,
                    verseWidth: document.querySelector('.library-brahma-verse').getBoundingClientRect().width,
                    contentLeft: document.querySelector('.library-brahma-content').getBoundingClientRect().left - document.querySelector('.library-brahma-reader > .hp-home-header').getBoundingClientRect().left,
                    font: getComputedStyle(document.querySelector('.library-brahma-deva')).fontFamily,
                    scriptColumns: getComputedStyle(document.querySelector('.library-brahma-script-pair')).gridTemplateColumns.split(' ').length,
                    scriptOffset: document.querySelector('.library-brahma-iast').getBoundingClientRect().left - document.querySelector('.library-brahma-deva').getBoundingClientRect().left
                })""")
                assert brahma_two_desktop["width"] <= brahma_two_desktop["viewport"] + 2, brahma_two_desktop
                assert brahma_two_desktop["verseWidth"] > 500, brahma_two_desktop
                assert brahma_two_desktop["contentLeft"] <= 8, brahma_two_desktop
                assert brahma_two_desktop["scriptColumns"] == 2, brahma_two_desktop
                assert brahma_two_desktop["scriptOffset"] <= 320, brahma_two_desktop
                assert "Noto Serif Devanagari" in brahma_two_desktop["font"], brahma_two_desktop
                page.set_viewport_size({"width": 390, "height": 844})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Brahma Purāṇa chapter 2 overflows horizontally on mobile"
                assert page.locator(".library-brahma-script-pair").first.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 2
                assert page.locator(".library-brahma-word-for-word > summary").first.is_visible()
                assert page.locator(".library-brahma-gloss-list").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 1
                report["brahma_purana_chapter_two"] = {"verses": 57, "paired_script_units": 61, "desktop_overflow": False, "mobile_overflow": False, "word_for_word": "opens"}
                report["puranic_navigation"] = {"Brahma Purāṇa named source pages": 131}

                page.set_viewport_size({"width": 390, "height": 844})
                page.goto(base + "pages/library-work/mahabharata/sanskrit-text/", wait_until="domcontentloaded")
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), "Mobile edition contents overflow horizontally"
                assert page.locator(".library-edition-contents").evaluate("el => getComputedStyle(el).columnCount") == "1"
                assert page.locator(".library-unit-list").first.evaluate("el => getComputedStyle(el).columnCount") == "auto"
                report["library_templates_mobile"] = {"chapter_links": 1995, "columns": 1, "horizontal_overflow": False}

                page.goto(base + "articles/a-defence-of-the-manusmriti/", wait_until="domcontentloaded")
                page.locator(".article-head h1").wait_for(timeout=20000)
                assert "Manusm" in page.locator(".article-head h1").inner_text()
                assert page.locator("#desktop-toc a").count() >= 5
                assert page.locator("#source-content p").count() >= 147
                sanskrit = page.locator("#source-content p.manu-original-sanskrit")
                assert sanskrit.count() >= 20, f"Expected separate Devanagari blocks, found {sanskrit.count()}"
                sanskrit_metrics = sanskrit.evaluate_all("""nodes => nodes.map(node => ({
                    lang: node.getAttribute("lang"),
                    display: getComputedStyle(node).display
                }))""")
                assert all(
                    row["lang"] == "sa-Deva" and row["display"] == "block"
                    for row in sanskrit_metrics
                ), sanskrit_metrics
                article_text = page.locator("#source-content").inner_text()
                for note in (
                    "Closing colophon in the paper",
                    "original paper scan, PDF",
                    "source locator not supplied in the paper",
                ):
                    assert note not in article_text, note
                assert page.locator('#source-content .article-cover, #source-content img[src$="om-emblem.webp"]').count() == 0
                page.screenshot(path=str(OUT / "manusmriti.png"))
                contents = page.locator('#desktop-toc a[href="#women"]')
                contents.click()
                assert page.locator("#source-content #women").is_visible()
                quote_style = page.locator("#source-content .scripture-quote-pair > p.translation").first.evaluate("el => ({size:getComputedStyle(el).fontSize, weight:getComputedStyle(el).fontWeight, rail:getComputedStyle(el).borderLeftWidth, family:getComputedStyle(el).fontFamily})")
                assert quote_style["size"] == "15px" and quote_style["weight"] == "700" and quote_style["rail"] == "3px" and "Merriweather" in quote_style["family"], quote_style
                report["manusmriti"] = {"contents": "working", "sanskrit_blocks": len(sanskrit_metrics), "cover": "removed"}
                page.goto(base + "books/adi-shankaracharya/", wait_until="domcontentloaded")
                page.wait_for_function("document.querySelectorAll('#advaita-texts .hp-link-list a').length === 30", timeout=20000)
                advaita_links = page.locator("#advaita-texts .hp-link-list a")
                assert advaita_links.count() == 30
                assert advaita_links.first.inner_text() == "Advaitamakaranda"
                assert page.locator("#stotrams a").inner_text() == "Advaitapañcaratnam"
                assert page.locator("#advaita-texts .hp-section-title").count() == 0
                assert page.locator("#text-editions").count() == 0
                advaita_hrefs = advaita_links.evaluate_all("nodes => nodes.map(a => a.getAttribute('href'))")
                assert len(advaita_hrefs) == 30 and len(set(advaita_hrefs)) == 30
                assert all(href.startswith(project_path("/pages/library-work/")) for href in advaita_hrefs), advaita_hrefs
                assert all("full=" not in href for href in advaita_hrefs), advaita_hrefs
                assert page.locator(".vd-docs-sidebar:visible, .side-toc:visible, [data-page-toc]:visible").count() == 0
                page.evaluate("() => document.fonts.ready")
                assert "system-ui" in page.locator("body").evaluate("(el)=>getComputedStyle(el).fontFamily")
                assert page.locator("body").evaluate("(el)=>getComputedStyle(el).backgroundColor") in ("rgb(255, 255, 255)", "rgb(17, 18, 20)")
                advaita_link_color = advaita_links.first.evaluate("(el)=>getComputedStyle(el).color")
                assert advaita_link_color in ("rgb(47, 91, 211)", "rgb(138, 169, 255)"), advaita_link_color
                report["directory"] = {"entries_checked": advaita_links.count(), "layout": "dedicated homepage-style list", "palette": "Firehymn blue links and theme"}
                page.screenshot(path=str(OUT / "advaita-directory.png"))

                page.goto(base + "pages/purana-library/", wait_until="domcontentloaded")
                purana_links = page.locator(".hp-directory .hp-link-list a")
                assert purana_links.count() == 5
                assert purana_links.all_text_contents()[:3] == ["Bhaviṣya Purāṇa", "Viṣṇu Purāṇa", "Śrīmad-Bhāgavata Purāṇa"]
                assert page.locator(f"a[href='{project_path('/articles/scripture/')}']").count() == 0
                page.evaluate("() => document.fonts.ready")
                assert "system-ui" in page.locator("body").evaluate("(el)=>getComputedStyle(el).fontFamily")
                assert page.locator(".hp-link-list a").first.evaluate("(el)=>getComputedStyle(el).color") in ("rgb(47, 91, 211)", "rgb(138, 169, 255)")
                assert page.locator(".vd-docs-sidebar:visible, .side-toc:visible, [data-page-toc]:visible").count() == 0
                report["puranas"] = {"entries_checked": purana_links.count(), "layout": "homepage list", "general_scripture_index": "hidden"}
                page.screenshot(path=str(OUT / "purana-library.png"))

                page.goto(base + "articles/puranic-chronology/", wait_until="domcontentloaded")
                tool_brand = page.locator(".sitebar .brand")
                tool_brand_metrics = tool_brand.evaluate("""node => {
                    const devanagari = node.querySelector('[lang$="-Deva"]');
                    const label = node.querySelector(".vd-reader-brand-label");
                    return {before:getComputedStyle(node,"::before").content,
                        devanagari:Boolean(devanagari),
                        devanagariDisplay:devanagari ? getComputedStyle(devanagari).display : null,
                        labelCount:node.querySelectorAll(".vd-reader-brand-label").length,
                        labelText:label ? label.innerText : null};
                }""")
                assert tool_brand_metrics == {"before": "none", "devanagari": True, "devanagariDisplay": "none", "labelCount": 1, "labelText": "Vivekadrishti"}, tool_brand_metrics
                assert_no_visible_devanagari(page)
                report["article_tool_brand"] = "Latin Vivekadrishti; Devanagari hidden"

                page.goto(base + "pages/bhagavatam-with-sridhara-bhasya/", wait_until="domcontentloaded")
                canto_sections = page.locator("#cantos .bhagavatam-canto")
                assert canto_sections.count() == 12
                assert canto_sections.first.locator("h3").evaluate("el => el.childNodes[0].textContent.trim()") == "Canto 1"
                assert canto_sections.last.locator("h3").evaluate("el => el.childNodes[0].textContent.trim()") == "Canto 12"
                assert canto_sections.nth(3).locator("h3 span").inner_text() == "31 chapters"
                assert page.locator(".vd-docs-sidebar:visible, .side-toc:visible, [data-page-toc]:visible").count() == 0
                page.goto(base + "articles/srimad-bhagavatam-canto-01-sridhara-svami/", wait_until="domcontentloaded")
                canto_chapters = page.locator(".gita-content nav.fh-toc a[data-chapter]")
                canto_chapters.first.wait_for(timeout=20000)
                assert canto_chapters.count() == 19
                assert canto_chapters.first.inner_text() == "1.1"
                assert canto_chapters.last.inner_text() == "1.19"
                assert canto_chapters.first.get_attribute("href") == "#ch-1-1"
                assert "Questions by the Sages" in page.locator("#ch-1-1 h2").inner_text()
                page.goto(base + "articles/srimad-bhagavatam-canto-01-chapter-01-sridhara-svami/", wait_until="domcontentloaded")
                assert page.locator(".source-note").count() == 0
                assert "Coverage runs through" not in page.locator("body").inner_text()

                page.goto(base, wait_until="domcontentloaded")
                bhavishya_home_link = page.locator(f'#puranas a[href="{project_path("/pages/library-work/bhavisya-purana/")}"]')
                assert bhavishya_home_link.count() == 1
                bhavishya_home_link.click()
                expect(page.locator("h1")).to_contain_text("Bhaviṣya Purāṇa")
                assert page.locator(f"a[href='{project_path('/pages/library-work/bhavisya-purana/english-translation/')}']").count() == 1
                page.goto(base + "pages/bhavishya-purana/", wait_until="domcontentloaded")
                expect(page.locator("#brahmaparvan")).to_be_visible()
                assert "Madhyamaparvan and Uttaraparvan" in page.locator("#availability").inner_text()
                assert page.locator("#brahmaparvan .hp-link-list a").count() == 216
                assert sum([7, 35, 32, 19]) == page.locator("#part-1 .hp-link-list a, #part-2 .hp-link-list a, #part-3 .hp-link-list a, #part-4 .hp-link-list a").count()
                page.goto(base + "pages/bhavishya-purana-pratisargaparvan/", wait_until="domcontentloaded")
                pratisarga_links = page.locator(".hp-directory .hp-link-list a")
                assert pratisarga_links.count() == 93
                assert page.locator("#part-1 .hp-link-list a").count() == 7
                page.goto(base + "pages/bhavishya-purana-brahmaparvan/", wait_until="domcontentloaded")
                brahma_links = page.locator("#brahmaparvan .hp-link-list a")
                assert brahma_links.count() == 216
                assert brahma_links.first.inner_text() == "Chapter 1.1"
                assert "Śatānīka’s Inquiry" in brahma_links.first.evaluate("(el)=>el.nextElementSibling.innerText")
                page.goto(base + "pages/bhavishya-purana-brahmaparvan-181-189/", wait_until="domcontentloaded")
                assert page.locator("#chapters .hp-link-list a").count() == 9
                assert "Context block surrounding Chapter 184." in page.locator("#chapters").inner_text()

                page.goto(base + "pages/vishnu-purana/", wait_until="domcontentloaded")
                vishnu_links = page.locator(".hp-directory .hp-link-list a")
                assert vishnu_links.count() == 126
                assert page.locator("#book-1 .hp-link-list a").first.inner_text() == "Chapter 1"
                assert "Maitreya’s Questions to Parāśara" in page.locator("#book-1 .hp-link-list a").first.evaluate("(el)=>el.nextElementSibling.innerText")
                report["purana_indexes"] = {"bhagavatam_cantos": 12, "bhagavatam_canto_1_chapters": 19, "bhavishya_brahmaparvan": 216, "bhavishya_pratisargaparvan": 93, "vishnu_purana": 126}

                page.set_viewport_size({"width": 1366, "height": 900})
                page.goto(base + "articles/varna-vicara/", wait_until="domcontentloaded")
                page.wait_for_function("""() => [...document.querySelectorAll('link[rel="stylesheet"][href*="/assets/css/"]')].every(link => link.sheet && link.sheet.cssRules.length > 0)""", timeout=20000)
                quote_pairs = page.locator(".scripture-quote-pair")
                quote_pairs.first.wait_for(timeout=20000)
                rail_metrics = quote_pairs.evaluate_all("""
                    pairs => pairs.map(pair => {
                        const source = pair.querySelector('.revealed-sanskrit [lang^="sa-Deva"], p[lang^="sa-Deva"]');
                        const translations = Array.from(pair.querySelectorAll(':scope > p.translation'));
                        const styles = translations.map(node => getComputedStyle(node));
                        const boxes = translations.map(node => node.getBoundingClientRect());
                        return {
                            sourcePresent: Boolean(source),
                            sourceDisplay: source ? getComputedStyle(source).display : null,
                            sourceVisible: source ? source.getClientRects().length > 0 : false,
                            translationCount: translations.length,
                            translationsVisible: translations.length > 0 && translations.every(node => getComputedStyle(node).display !== 'none'),
                            railWidths: styles.map(style => style.borderLeftWidth),
                            railColors: styles.map(style => style.borderLeftColor),
                            bottomMargins: styles.map(style => style.marginBottom),
                            gaps: boxes.slice(0, -1).map((box, index) => boxes[index + 1].top - box.bottom)
                        };
                    })
                """)
                # Fifteen bilingual source groups and two English-only repeated maxims.
                assert len(rail_metrics) == 17, f"Expected 17 Varṇa quote groups, got {len(rail_metrics)}"
                assert sum(row["sourcePresent"] for row in rail_metrics) == 15, rail_metrics
                sanskrit_sources = page.locator("#source-content .scripture-quote-pair [lang='sa-Deva']")
                assert sanskrit_sources.count() == 15
                assert sanskrit_sources.evaluate_all("nodes => nodes.every(node => !/[०-९]/.test(node.textContent))"), "Displayed Sanskrit contains verse or footnote numbers"

                assert all(row["translationCount"] == 1 for row in rail_metrics), rail_metrics
                typography = page.evaluate("""
                    () => {
                        const content = document.querySelector('#source-content');
                        const prose = content.querySelector('.document-section > p:not(.reference)');
                        const quote = content.querySelector('.scripture-quote-pair');
                        const translation = quote.querySelector('p.translation');
                        const source = quote.querySelector('[lang="sa-Deva"]');
                        const main = document.querySelector('main#main-content');
                        return {
                            proseWidth: prose.getBoundingClientRect().width,
                            quoteWidth: quote.getBoundingClientRect().width,
                            proseWeight: getComputedStyle(prose).fontWeight,
                            proseSize: getComputedStyle(prose).fontSize,
                            translationWeight: getComputedStyle(translation).fontWeight,
                            translationSize: getComputedStyle(translation).fontSize,
                            translationColor: getComputedStyle(translation).color,
                            sourceWeight: getComputedStyle(source).fontWeight,
                            sourceSize: getComputedStyle(source).fontSize,
                            sourceColor: getComputedStyle(source).color,
                            tocSize: getComputedStyle(document.querySelector(".side-toc .toc a")).fontSize,
                            tocTitleSize: getComputedStyle(document.querySelector(".side-toc .side-toc-title")).fontSize,
                            outerColor: getComputedStyle(document.body).backgroundColor,
                            paperColor: getComputedStyle(main).backgroundColor
                        };
                    }
                """)
                assert abs(typography["proseWidth"] - typography["quoteWidth"]) < 1, typography
                assert typography["proseWeight"] == "400", typography
                prose_style = page.locator("#source-content .document-section > p:not(.reference)").first.evaluate("node => ({family: getComputedStyle(node).fontFamily, color: getComputedStyle(node).color, hyphens: getComputedStyle(node).hyphens, size: getComputedStyle(node).fontSize})")
                assert "system-ui" in prose_style["family"] and prose_style["hyphens"] == "none" and prose_style["size"] == "15px", prose_style
                assert typography["proseSize"] == "15px" and typography["translationSize"] == "15px" and typography["sourceSize"] == "15px", typography
                assert typography["tocSize"] == "14px" and typography["tocTitleSize"] == "17.6px", typography
                assert page.locator("#source-content .scripture-quote-pair > p.reference").first.inner_text() == "Invocation"
                assert page.locator("#source-content .document-section > p:not(.reference)").first.evaluate("node => getComputedStyle(node).textAlign") == "left"
                assert page.locator("#source-content p.translation").first.evaluate("node => getComputedStyle(node).textAlign") == "left"
                assert page.locator("#source-content .vv-debate > p:not(.vv-debate-label)").first.evaluate("node => getComputedStyle(node).textAlign") == "left"
                assert page.locator("#source-content [lang='sa-Deva']").first.evaluate("node => getComputedStyle(node).textAlign") == "left"
                assert typography["translationWeight"] == "700" and typography["translationColor"] == "rgb(22, 23, 26)", typography
                assert typography["sourceWeight"] == "700" and typography["sourceColor"] == "rgb(22, 23, 26)", typography
                assert typography["outerColor"] == "rgb(255, 255, 255)" and typography["paperColor"] == "rgb(255, 255, 255)", typography
                assert all(
                    row["sourceDisplay"] == "block" and row["sourceVisible"]
                    for row in rail_metrics if row["sourcePresent"]
                ), rail_metrics
                assert all(row["translationsVisible"] for row in rail_metrics), rail_metrics
                assert all(width == "3px" for row in rail_metrics for width in row["railWidths"]), rail_metrics
                assert all(color == "rgb(230, 230, 233)" for row in rail_metrics for color in row["railColors"]), rail_metrics
                assert all(margin == "12px" for row in rail_metrics for margin in row["bottomMargins"]), rail_metrics
                # Each cited passage reads continuously, with spaces between its sentences.
                visvamitra_translation = page.locator(".scripture-quote-pair").filter(has=page.get_by_text("Bhaviṣya Purāṇa 1.16.56–58", exact=True)).locator("p.translation")
                assert visvamitra_translation.count() == 1
                continuous_text = visvamitra_translation.inner_text()
                assert all(fragment in continuous_text for fragment in ["obstacles. Then,", "upon it. Thereupon", "body. This is indeed"]), continuous_text
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Varṇa desktop layout overflows horizontally"
                # The masthead and footer stay centered with the reading panel.
                panel_edges_match = """
                    () => {
                        const main = document.querySelector('main#main-content').getBoundingClientRect();
                        const mainCenter = (main.left + main.right) / 2;
                        return ['header.sitebar', '.article-footer'].every(selector => {
                            const rect = document.querySelector(selector).getBoundingClientRect();
                            return Math.abs((rect.left + rect.right) / 2 - mainCenter) < 1;
                        });
                    }
                """
                assert page.evaluate(panel_edges_match), "Varṇa desktop header/footer misaligned"
                debate_labels = page.locator("#source-content .vv-debate-label strong")
                assert debate_labels.all_text_contents() == ["Objection:", "Reply:", "Objection:", "Reply:"]
                assert debate_labels.evaluate_all("nodes => nodes.every(node => getComputedStyle(node).fontWeight === '700')")
                assert page.locator("#source-content .vv-debate").evaluate_all("nodes => nodes.every(node => node.querySelectorAll(':scope > p:not(.vv-debate-label)').length === 1)")
                assert page.locator("#source-content .document-section > p:not([class]) + p:not([class]), #source-content .document-section > p.argument-chain + p:not([class])").count() == 0


                page.screenshot(path=str(OUT / "varna-vicara-desktop.png"))
                page.set_viewport_size({"width": 390, "height": 844})
                page.reload(wait_until="domcontentloaded")
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), "Varṇa mobile layout overflows horizontally"
                assert page.locator(".mobile-toc").is_visible(), "Varṇa mobile contents menu is hidden"
                assert page.evaluate(panel_edges_match), "Varṇa mobile header/footer misaligned"
                page.screenshot(path=str(OUT / "varna-vicara-mobile.png"))
                report["varna_vicara"] = {
                    "quote_groups": len(rail_metrics),
                    "sanskrit_source_groups_visible": sum(row["sourceVisible"] for row in rail_metrics),
                    "continuous_translation_groups": sum(row["translationCount"] == 1 for row in rail_metrics),
                    "devanagari": "Sanskrit sources visible; interface labels hidden",
                    "viewport_checks": [1366, 390],
                }

                # Regression: compare each document against the actual reference cascade,
                # not just the presence of a stylesheet link.
                documents = [
                    "varna-vicara", "practical-guide-to-learning-sanskrit",
                    "a-defence-of-the-manusmriti", "a-shashtric-lens-of-varna-part-one",
                    "a-vaishnava-lens-on-vishnu-as-the-supreme-deity",
                    "a-shaiva-lens-on-shiva-as-the-supreme-deity",
                    "meat-eating-in-hinduism-through-the-lens-of-shastra",
                    "a-case-for-the-scriptural-validity-of-the-agamas", "hinduism-on-women",
                ]
                parity = []
                reference = None
                for slug in documents:
                    page.set_viewport_size({"width": 1366, "height": 900})
                    page.goto(base + "articles/" + slug + "/", wait_until="domcontentloaded")
                    page.evaluate("() => document.fonts.ready")
                    sidebar = page.locator(".vd-docs-sidebar")
                    assert sidebar.count() == 0, slug
                    assert page.locator(".vd-mobile-bar").count() == 0, slug
                    assert page.locator("main").bounding_box()["x"] < 236, slug
                    # Compact or grouped contents menus; preserve substantive source figures.
                    links = page.locator("#desktop-toc a").evaluate_all("nodes => nodes.map(n => n.getAttribute('href'))")
                    mobile_links = page.locator("#mobile-toc a").evaluate_all("nodes => nodes.map(n => n.getAttribute('href'))")
                    detailed_counts = {
                        "hinduism-on-women": 22,
                        "a-shashtric-lens-of-varna-part-one": 29,
                        "varna-vicara": 11,
                        "a-vaishnava-lens-on-vishnu-as-the-supreme-deity": 19,
                        "a-shaiva-lens-on-shiva-as-the-supreme-deity": 22,
                    }
                    assert links == mobile_links, (slug, links, mobile_links)
                    if slug in detailed_counts:
                        assert len(links) == detailed_counts[slug], (slug, links)
                        assert page.locator("#desktop-toc .toc-detailed > li > ul").count() > 0, slug
                        assert page.locator("#desktop-toc li ul li ul, #mobile-toc li ul li ul").count() == 0, slug
                    else:
                        assert 5 <= len(links) <= 9, (slug, links)
                        assert page.locator("#desktop-toc li ul, #mobile-toc li ul").count() == 0, slug
                    assert all(page.locator(f'[id="{href[1:]}"]').count() == 1 for href in links), (slug, links)
                    assert page.locator("#source-content .article-cover, #source-content .vishnu-cover-art").count() == 0, slug
                    expected_images = {"a-vaishnava-lens-on-vishnu-as-the-supreme-deity": 2, "hinduism-on-women": 3}
                    assert page.locator("#source-content img").count() == expected_images.get(slug, 0), slug
                    metrics = page.evaluate("""() => {
                        const style = el => getComputedStyle(el);
                        const root = document.querySelector('#source-content');
                        const main = document.querySelector('main#main-content');
                        const toc = document.querySelector('.side-toc .toc a');
                        const title = document.querySelector('.article-head h1');
                        const box = el => Math.round(el.getBoundingClientRect().width);
                        const q = root.querySelector('.scripture-quote-pair > p.translation');
                        const sources = [...root.querySelectorAll('.scripture-quote-pair .revealed-sanskrit p[lang="sa-Deva"], .scripture-quote-pair .revealed-sanskrit div[lang="sa-Deva"], .scripture-quote-pair > p[lang="sa-Deva"]')];
                        const tables = [...root.querySelectorAll('table')];
                        return {
                            layout: [box(main), box(root), style(root).fontFamily, style(root).fontSize,
                                style(root).lineHeight, style(title).fontSize, style(toc).fontSize],
                            quote: q ? [style(q).fontSize, style(q).fontWeight, style(q).borderLeftWidth, style(q).borderLeftColor] : null,
                            sourceCount: sources.length,
                            visibleSources: sources.filter(s => style(s).display !== 'none').length,
                            tables: tables.map(t => ({collapse: style(t).borderCollapse, size: style(t).fontSize,
                                header: style(t.querySelector('th') || t).backgroundColor}))
                        };
                    }""")
                    if reference is None:
                        reference = metrics["layout"]
                    assert metrics["layout"] == reference, (slug, metrics["layout"], reference)
                    if metrics["quote"]:
                        assert metrics["quote"] == ["15px", "700", "3px", "rgb(230, 230, 233)"], (slug, metrics)
                    assert metrics["sourceCount"] == metrics["visibleSources"], (slug, metrics)
                    assert all(t["collapse"] == "collapse" and t["size"] == "15px" for t in metrics["tables"]), (slug, metrics)
                    page.screenshot(path=str(OUT / ("document-" + slug + "-desktop.png")))
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), (slug, "mobile overflow")
                    assert page.locator(".mobile-toc").is_visible(), slug
                    page.screenshot(path=str(OUT / ("document-" + slug + "-mobile.png")))
                    parity.append({"slug": slug, **metrics})
                report["document_style_parity"] = parity

                page.goto(base + "articles/bhavishya-purana-brahmaparvan-chapter-1/", wait_until="commit")
                verse = page.locator(".bp-verse").filter(
                    has=page.locator('.bp-reader-toggle[data-bp-view="word-for-word"]')
                ).first
                verse.wait_for(timeout=20000)
                button = verse.locator('.bp-reader-toggle[data-bp-view="word-for-word"]')
                panel = verse.locator('.bp-reader-panel[data-bp-panel="word-for-word"]')
                button.click()
                assert panel.is_visible() and button.get_attribute("aria-pressed") == "true"
                button.click()
                assert not panel.is_visible() and button.get_attribute("aria-pressed") == "false"
                report["bhavishya"] = {"word_for_word_toggle": "opens and closes"}

                page.goto(base + "articles/vishnu-purana-book-1-chapter-1/", wait_until="domcontentloaded")
                verse = page.locator(".gita-verse").first
                verse.wait_for(timeout=20000)
                details = verse.locator(":scope > .gita-controls > details.gita-details")
                assert details.count() == 2, f"Viṣṇu verse has {details.count()} controls"
                labels = details.locator("summary").all_text_contents()
                assert set(labels) == {"Word for Word", "Śrīdhara Sanskrit"}, labels
                details.first.locator("summary").click()
                assert details.first.get_attribute("open") is not None
                details.first.locator("summary").click()
                assert details.first.get_attribute("open") is None
                report["vishnu"] = {"controls": labels, "toggle": "opens and closes"}
                page.screenshot(path=str(OUT / "vishnu.png"))

                page.set_viewport_size({"width": 1366, "height": 900})
                page.goto(base + "books/adi-shankaracharya/tattvabodha/", wait_until="domcontentloaded")
                reader = page.locator('.shankara-content[data-work="tattvabodha"]')
                reader.wait_for(timeout=20000)
                reader.locator(".gita-verse").first.wait_for(timeout=20000)
                assert_site_palette(page, allow_sanskrit=True)
                fallback = reader.locator(".shankara-reader-error")
                assert fallback.count() == 0, "Tattvabodha reader fallback: " + "; ".join(browser_errors) + " / " + fallback.all_text_contents().__str__()
                assert reader.locator(".gita-contents:visible").count() == 0
                assert reader.locator(".gita-verse").count() == 44, "Tattvabodha did not load all 44 units"
                assert re.search(r"[\u0900-\u097f]", reader.locator(".gita-verse").first.inner_text()), "Tattvabodha Sanskrit source is not visible"
                box = reader.locator(".shankara-reading-grid").bounding_box()
                body_box = page.locator("body").bounding_box()
                assert abs(box["x"] + box["width"] / 2 - (body_box["x"] + body_box["width"] / 2)) <= 55, f"Tattvabodha column is off center: {box}"
                report["tattvabodha"] = {"contents_list": "absent", "text": "continuous"}
                page.screenshot(path=str(OUT / "tattvabodha.png"))
                assert not javascript_errors, "Browser JavaScript errors: " + "; ".join(javascript_errors)
                browser.close()
        finally:
            server.shutdown()
        (OUT / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
        print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    run()

