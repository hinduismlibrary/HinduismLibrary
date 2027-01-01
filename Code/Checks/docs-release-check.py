#!/usr/bin/env python3
"""Release checks for the documentation redesign on the assembled site."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import json
import re
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright
from site_seo import base_path_for

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "visual-smoke-output"
OUT.mkdir(exist_ok=True)
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "hinduismlibrary/home")
BASE_PATH = base_path_for(REPOSITORY)


def project_path(path: str) -> str:
    return f"{BASE_PATH}{path}" if BASE_PATH else path


def uses_page_surface(actual: str, page: str) -> bool:
    return actual in {page, "rgba(0, 0, 0, 0)"}

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


def assert_in_flow_contents(page, route: str, viewport: int) -> None:
    outline = page.locator(".reader-grid > .side-toc, .side-toc").first
    reading = page.locator(".reader-grid > article.article")
    mobile = page.locator("details.mobile-toc")
    rail = page.locator(".vd-docs-toc-float")
    source_links = page.locator("#desktop-toc a, .reader-grid > .side-toc a, .side-toc a")
    has_toc = source_links.count() > 0
    assert reading.is_visible(), (route, viewport)
    assert page.locator("header.vd-global-header").evaluate("(node)=>getComputedStyle(node).position") == "sticky", (route, viewport)
    assert page.locator("header.vd-global-header .vd-reader-theme-toggle").is_visible(), (route, viewport)
    brand = page.locator("header.vd-global-header .brand").first
    brand_state = page.evaluate("""() => {
        const header=document.querySelector("header.vd-global-header");
        return {count:header?.querySelectorAll(".brand").length||0,candidates:[...(header?.querySelectorAll(".brand")||[])].map(node=>{
            const style=getComputedStyle(node),box=node.getBoundingClientRect();
            return {text:node.innerText.trim(),ariaLabel:node.getAttribute("aria-label"),display:style.display,visibility:style.visibility,opacity:style.opacity,
                width:box.width,height:box.height,parent:node.parentElement?.tagName,parentClasses:node.parentElement?.className};
        })};
    }""")
    assert brand.is_visible() and (brand.inner_text().strip() or brand.get_attribute("aria-label")), (route, viewport, brand_state)
    assert page.locator("header.vd-global-header .vd-reader-search-open").is_visible(), (route, viewport)
    if not has_toc:
        rail_shown = rail.count() > 0 and rail.evaluate("node => node.classList.contains('shown')")
        assert not rail_shown, (route, viewport, "page has no source Contents list")
        page.evaluate("window.scrollTo(0,0)")
        return
    rail.wait_for(state="attached", timeout=20000)
    wide = viewport >= 1366
    if wide:
        page.wait_for_function("() => document.querySelector('.vd-docs-toc-float')?.classList.contains('shown')")
        rail_shown = rail.evaluate("node => node.classList.contains('shown') && node.getAttribute('aria-hidden') !== 'true'")
    else:
        page.wait_for_function("() => { const node=document.querySelector('.vd-docs-toc-float'); return !node || !node.classList.contains('shown'); }")
        rail_shown = rail.evaluate("node => node.classList.contains('shown') && node.getAttribute('aria-hidden') !== 'true'")
    if wide:
        wide_state = page.evaluate("""() => {
            const main=document.querySelector('main'),rail=document.querySelector('.vd-docs-toc-float');
            const outline=document.querySelector('.reader-grid > .side-toc, .side-toc');
            return {mainLeft:main?.getBoundingClientRect().left,mainWidth:main?.getBoundingClientRect().width,
                contentLeft:main?.getBoundingClientRect().left+(parseFloat(getComputedStyle(main).paddingLeft)||0),
                railLeft:rail?.getBoundingClientRect().left,railWidth:rail?.getBoundingClientRect().width,
                shown:rail?.classList.contains('shown'),sourceHidden:outline?getComputedStyle(outline).display==='none':null,
                sourceClass:outline?.className,sourceAriaHidden:outline?.getAttribute('aria-hidden'),sourceInlineDisplay:outline?.style.display};
        }""")
        assert rail_shown and rail.is_visible() and (not outline.count() or not outline.is_visible()), (route, viewport, wide_state)
        rail_box = rail.evaluate("""node => {
            const b=node.getBoundingClientRect(), main=document.querySelector('main').getBoundingClientRect();
            const contentLeft=main.left+(parseFloat(getComputedStyle(document.querySelector('main')).paddingLeft)||0);
            const style=getComputedStyle(node);
            return {position:style.position,width:b.width,gap:contentLeft-b.right,maxHeight:style.maxHeight,
                maxHeightPx:parseFloat(style.maxHeight),viewportHeight:window.innerHeight,
                overflow:style.overflowY,current:node.querySelector('[aria-current="location"]')?.getAttribute('href')||null};
        }""")
        assert rail_box["position"] == "fixed" and 140 <= rail_box["width"] <= 280, (route, viewport, rail_box)
        assert abs(rail_box["gap"]-24) <= 1, (route, viewport, rail_box)
        bounded_height = "100vh" in rail_box["maxHeight"] or (
            rail_box["viewportHeight"] - 64 <= rail_box["maxHeightPx"] <= rail_box["viewportHeight"]
        )
        assert rail_box["overflow"] == "auto" and bounded_height, (route, viewport, rail_box)
        assert rail_box["current"], (route, viewport, rail_box)
    elif viewport <= 760:
        assert not rail_shown, (route, viewport)
        if mobile.is_visible():
            assert not outline.is_visible(), (route, viewport)
            assert page.locator("#mobile-toc a").count() > 0, (route, viewport)
        else:
            assert outline.is_visible(), (route, viewport, "source Contents should remain in flow when no mobile disclosure exists")
    else:
        flow_state = page.evaluate("""() => {
            const outline=document.querySelector('.reader-grid > .side-toc, .side-toc');
            const toc=document.querySelector('#desktop-toc');
            const rail=document.querySelector('.vd-docs-toc-float');
            const describe=node=>node?{tag:node.tagName,id:node.id,className:node.className,inline:node.getAttribute('style'),
                display:getComputedStyle(node).display,visibility:getComputedStyle(node).visibility,opacity:getComputedStyle(node).opacity,
                ariaHidden:node.getAttribute('aria-hidden'),inert:node.inert,rect:(()=>{const r=node.getBoundingClientRect();return{x:r.x,y:r.y,width:r.width,height:r.height}})()}:null;
            return {outline:describe(outline),toc:describe(toc),rail:describe(rail),mobile:describe(document.querySelector('details.mobile-toc'))};
        }""")
        assert outline.is_visible() and not rail_shown and not mobile.is_visible(), (route, viewport, "reader should keep its in-flow Contents", flow_state)
        boxes = page.evaluate("""() => {
            const outline=document.querySelector('.reader-grid > .side-toc, .side-toc');
            const reading=document.querySelector('.reader-grid > article.article');
            const o=outline.getBoundingClientRect(), r=reading.getBoundingClientRect();
            return {outlineLeft:o.left,outlineWidth:o.width,readingLeft:r.left,readingWidth:r.width,
                readingTop:r.top,outlineTop:o.top,position:getComputedStyle(outline).position,
                scroll:getComputedStyle(outline).overflowY};
        }""")
        assert abs(boxes["outlineLeft"]-boxes["readingLeft"]) <= 1, (route, viewport, boxes)
        assert abs(boxes["outlineWidth"]-boxes["readingWidth"]) <= 1, (route, viewport, boxes)
        assert boxes["readingWidth"] >= 280 and boxes["readingTop"] > boxes["outlineTop"], (route, viewport, boxes)
        assert boxes["position"] == "static" and boxes["scroll"] == "visible", (route, viewport, boxes)
    page.evaluate("window.scrollTo(0,0)")

def main():
    with tempfile.TemporaryDirectory() as tmp:
        if BASE_PATH:
            mount = Path(tmp) / BASE_PATH.lstrip("/")
            mount.parent.mkdir(parents=True, exist_ok=True)
            mount.symlink_to(ROOT / "site", target_is_directory=True)
            server_root = tmp
        else:
            server_root = str(ROOT / "site")
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=server_root))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}{project_path('/')}"
        report = []
        try:
            with sync_playwright() as playwright:
                system_chromium = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
                browser = playwright.chromium.launch(executable_path=system_chromium) if system_chromium else playwright.chromium.launch()
                # The managed Cloud browser trusts a different outbound TLS
                # inspection CA than the shell. These public, read-only source
                # requests are checked with certificate errors ignored here.
                context = browser.new_context(
                    viewport={"width": 1366, "height": 900},
                    ignore_https_errors=True,
                )
                page = context.new_page()
                page.add_init_script("""(() => {
                    const selector = 'pre.library-sanskrit-text, .library-sanskrit-plain-verse, .library-gita-verse, .library-gita-root-verse, .library-commentary-root-verse, .library-commentary-prose, .library-sanskrit-prose';
                    window.__librarySourceText = host => [...(host?.querySelectorAll(selector) || [])]
                      .map(node => node.textContent || '').join('\\n').trim();
                    window.__librarySourceNode = host => host?.querySelector(selector) || null;
                })();""")
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                routes = [""]
                # Only the root route keeps homepage behavior; directory pages use the reader shell.
                home_template_routes = set()
                for index, route in enumerate(routes):
                    page.set_viewport_size({"width": 1366, "height": 900})
                    response = page.goto(base + route, wait_until="domcontentloaded")
                    assert response and response.ok, route
                    if route and route not in home_template_routes:
                        page.wait_for_function("""() => {
                            const link = document.querySelector('link[rel~="stylesheet"][href*="docs-design.css"]');
                            return !!(link && link.sheet && link.sheet.cssRules.length);
                        }""", timeout=15000)
                    sidebar = page.locator(".vd-docs-sidebar")
                    assert sidebar.count() == 0, route
                    if not route:
                        home_groups = page.locator(".vd-topic-directory .hp-panel")
                        expected_home_titles = ["Varṇa and Social Topics", "Prasthānatrayī — Vedānta", "Itihāsas", "Purāṇas", "Smṛtis", "Advaita Darśana", "Buddhism", "Articles on Various Hindu Topics", "History & Indology"]
                        assert home_groups.count() == 9
                        home_titles = home_groups.locator(".hp-section-en").all_text_contents()
                        assert home_titles == expected_home_titles, home_titles
                        visible_groups = page.locator(".vd-topic-directory .hp-panel:visible")
                        hidden_groups = page.locator("#dharma, #advaita, #buddhism, #hindu-articles, #indology")
                        assert visible_groups.locator(".hp-section-en").all_text_contents() == expected_home_titles[1:5]
                        assert hidden_groups.count() == 5
                        assert hidden_groups.evaluate_all("nodes => nodes.every(node => node.hidden && getComputedStyle(node).display === 'none')")
                        advaita_home_link = page.locator("#advaita .hp-link-list a")
                        assert advaita_home_link.count() == 1
                        assert advaita_home_link.get_attribute("href") == project_path("/pages/advaita-treatises-and-stotrams/")
                        assert advaita_home_link.text_content().strip() == "Advaita treatises and stotrams"
                        assert page.locator(".hp-home-index").count() == 0
                        assert page.locator(".hp-home-intro").count() == 0
                        assert page.locator(".library-note").inner_text().strip() == "Every text on this website has every bhāṣya in Sanskrit and English. This is the first website of its kind, and the first website to offer books in English that have never been translated before, using advanced AI models."
                        assert page.locator(".library-catalog-note, .library-source-links, .hp-link-desc").count() == 0
                        assert page.locator(f".hp-home a[href='{project_path('/articles/scripture/')}']").count() == 0
                        assert page.locator(f".hp-home a[href='{project_path('/pages/indology/')}']").count() == 1
                        assert page.locator("#buddhism .hp-section-title").inner_text().strip() == "Buddhism"
                        assert page.locator("#buddhism .hp-link-list li").count() == 1
                        assert page.locator("#buddhism .hp-link-list a").all_text_contents() == ["Mūlamadhyamakakārikā with Candrakīrti’s Commentary"]
                        assert page.locator("#upanishads .hp-link-list li").count() == 13
                        assert page.locator("#upanishads .hp-subsection-title").inner_text().strip() == "Upaniṣads (13)"
                        assert page.locator("#prasthanatrayi .library-subgrid > .hp-link-list a").all_text_contents() == ["Brahma Sūtras", "Gītā"]
                        assert page.locator("#puranas .catalog-purana-list li").count() == 20
                        assert page.locator("#puranas .catalog-purana-list a").all_text_contents()[:3] == ["Bhāgavata Purāṇa", "Viṣṇu Purāṇa", "Garuḍa Purāṇa"]
                        assert page.locator("#smritis .catalog-smriti-list li").count() == 57
                        assert page.locator(f"#puranas a[href='{project_path('/pages/library-work/bhavisya-purana/')}']").count() == 1
                        assert page.locator("#dharma .hp-link-list a").all_text_contents() == ["Inquiry into Varṇa", "A Śāstric Lens of Varṇa — Part One", "Women’s Dharma"]
                        gap = page.locator("#itihasa .hp-section-title").evaluate("el => el.getBoundingClientRect().top - document.querySelector('#upanishads .catalog-upanishad-list').getBoundingClientRect().bottom")
                        assert 0 <= gap <= 44, gap
                        assert home_groups.locator(".hp-subsection-title").count() == 4
                        assert page.locator("#smritis .hp-subsection-title").all_text_contents() == ["Smṛtis (20)", "Upa Smṛtis (18)", "Other Smṛtis (19)"]
                        home_links = page.locator(".hp-home .hp-link-list a").evaluate_all("nodes=>nodes.map(a=>a.getAttribute('href'))")
                        assert len(home_links) == 129, home_links
                        assert page.locator(".hp-home a").count() == 129
                        assert page.locator(".hp-home a:visible").count() == 94
                        assert page.locator("#puranas .catalog-purana-list a").evaluate_all("nodes => nodes.every(a => a.href && a.innerText.trim())")
                        assert page.locator("#smritis .catalog-smriti-list a").evaluate_all("nodes => nodes.every(a => a.href && a.innerText.trim())")
                        assert home_links[0] == project_path("/articles/varna-vicara/"), home_links
                        assert page.locator("#documents").count() == 1
                        assert page.locator(f"#dharma a[href='{project_path('/articles/bhavisya-purana-addresses-varna-system/')}']").count() == 0
                        assert page.locator("body.library-catalog-home").count() == 1
                    if route == "pages/advaita-treatises-and-stotrams/":
                        assert page.get_by_role("heading", name="Advaita treatises and stotrams", level=1).count() == 1
                        assert page.locator("main .hp-link-list a").count() == 30
                    assert page.locator("main").first.is_visible(), route
                    assert page.locator("body.vd-docs-reader").count() == 1, (route, "reader marker missing")
                    if route:
                        assert page.locator("body.home-page, body#home-directory").count() == 0, (route, "non-root page retained homepage hooks")
                    else:
                        assert page.locator("body.home-page#home-directory").count() == 1, (route, "root homepage hooks changed")
                    main_x = page.locator("main").first.bounding_box()["x"]
                    assert main_x < 236, (route, main_x)
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), (route, "desktop overflow")
                    if route.startswith("articles/"):
                        assert page.locator("#source-content").is_visible(), route
                        reading = page.locator(".reader-grid > article.article")
                        assert reading.is_visible(), route
                        page.set_viewport_size({"width":1680,"height":900})
                        assert_in_flow_contents(page, route, 1680)
                        page.set_viewport_size({"width":1366,"height":900})
                        assert_in_flow_contents(page, route, 1366)
                        toc_targets = page.evaluate("""() => {
                            const links = [...document.querySelectorAll("#desktop-toc a")].map(link => link.getAttribute("href"));
                            const id_counts = new Map();
                            document.querySelectorAll("[id]").forEach(node => id_counts.set(node.id, (id_counts.get(node.id) || 0) + 1));
                            const invalid = links.filter(href => !href || !href.startsWith("#") || id_counts.get(href.slice(1)) !== 1);
                            return {links, invalid: invalid.slice(0, 20)};
                        }""")
                        links = toc_targets["links"]
                        if links:
                            assert not toc_targets["invalid"], (route, toc_targets)
                            first_href = links[0]
                            floating_link = page.locator(f'.vd-docs-toc-float a[href="{first_href}"]')
                            source_link = page.locator(f'#desktop-toc a[href="{first_href}"]')
                            link = floating_link if floating_link.count() and floating_link.is_visible() else source_link
                            assert link.is_visible(), (route, first_href, "Contents link is not visible")
                            link.click()
                            assert page.locator(f'[id="{first_href[1:]}"]').is_visible(), route
                        page.evaluate("window.scrollTo(0,0)")
                        assert page.locator("#source-content .article-cover, #source-content .vishnu-cover-art").count() == 0, route
                        expected = {"articles/hinduism-on-women/":3, "articles/a-vaishnava-lens-on-vishnu-as-the-supreme-deity/":2}
                        assert page.locator("#source-content img").count() == expected.get(route,0), route
                    if route.startswith("articles/"):
                        page.set_viewport_size({"width":1180,"height":844})
                        assert sidebar.count() == 0, route
                        assert_in_flow_contents(page, route, 1180)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), (route,"narrow laptop overflow")
                    for mobile_width in (390,):
                        page.set_viewport_size({"width":mobile_width,"height":844})
                        mobile_bar = page.locator(".vd-mobile-bar")
                        home_mobile_bar = page.locator(".hp-mobile-home-bar")
                        home_layout = not route
                        home_header_at_tablet = home_layout and mobile_width > 760
                        if home_header_at_tablet:
                            assert not mobile_bar.is_visible() and not home_mobile_bar.is_visible() and sidebar.count() == 0, (route, mobile_width)
                            assert page.locator("header.vd-global-header").is_visible(), (route, mobile_width)
                            assert page.locator("header.vd-global-header .hp-library-search input").is_visible(), (route, mobile_width)
                        elif home_layout:
                            assert not mobile_bar.is_visible() and home_mobile_bar.is_visible() and sidebar.count() == 0, (route, mobile_width)
                            assert home_mobile_bar.locator(".vd-mobile-search").is_visible(), (route, mobile_width)
                        else:
                            assert not mobile_bar.is_visible() and sidebar.count() == 0, (route, mobile_width)
                            assert page.locator("header:visible").count() >= 1, (route, mobile_width)
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), (route, mobile_width, "mobile overflow")
                        if route.startswith("articles/"):
                            assert_in_flow_contents(page, route, mobile_width)
                    page.set_viewport_size({"width":390,"height":844})
                    page.evaluate("window.scrollTo(0,0)")
                    if route.startswith("articles/"):
                        assert_in_flow_contents(page, route, 390)
                        assert page.locator("#source-content").is_visible(), route
                    report.append({"route":route or "/", "desktop":"pass", "mobile":"pass"})
                edition_routes = [
                    ("pages/library-work/markandeya-purana/english-translation/", "137", 137, True),
                    ("pages/library-work/narada/english-translation/", "22", 22, False),
                ]
                for route, chapter_count, link_count, wide in edition_routes:
                    for width in (2048, 1440, 901, 900, 390):
                        page.set_viewport_size({"width": width, "height": 900})
                        response = page.goto(base + route, wait_until="domcontentloaded")
                        assert response and response.ok, (route, width)
                        page.wait_for_function("""() => {
                            const link = document.querySelector('link[rel~="stylesheet"][href*="docs-design.css"]');
                            return !!(link && link.sheet && link.sheet.cssRules.length);
                        }""", timeout=15000)
                        state = page.evaluate("""() => {
                            const body=document.body,contents=document.querySelector('#contents');
                            const list=document.querySelector('.library-unit-list');
                            return {count:body.dataset.chapterCount,wide:body.classList.contains('library-edition-wide-toc'),
                                columns:getComputedStyle(contents).columnCount,listColumns:getComputedStyle(list).columnCount,
                                links:document.querySelectorAll('#contents .library-unit-link').length,
                                wrapped:[...document.querySelectorAll('#contents .library-unit-link')].filter(a=>{const range=document.createRange();range.selectNodeContents(a);return range.getClientRects().length>1}).length,
                                overflow:document.documentElement.scrollWidth-innerWidth};
                        }""")
                        expected_columns = "2" if wide and width > 900 else "1"
                        assert state["count"] == chapter_count and state["wide"] == wide, (route, width, state)
                        assert state["columns"] == expected_columns and state["listColumns"] == "auto", (route, width, state)
                        assert state["links"] == link_count and state["overflow"] <= 2, (route, width, state)
                        if route.startswith("pages/library-work/markandeya-purana/") and width == 2048:
                            assert state["wrapped"] == 0, (route, width, state)
                        if width == 1440 and route.startswith("pages/library-work/narada/"):
                            page.locator("#contents .library-unit-link").first.evaluate("node => node.click()")
                            page.wait_for_url("**/pages/library-work/narada/english-translation/chapter-1/")
                            assert page.locator(".library-brahma-verse").count() > 0, (route, "chapter page did not open")
                        elif width == 1440:
                            first = page.locator("#contents .library-unit-link").first
                            target = page.locator(first.get_attribute("href"))
                            first.evaluate("node => node.click()")
                            target.wait_for(state="visible")
                            assert target.is_visible(), (route, "chapter target did not open")
                    report.append({"route":route, "columns":"source threshold", "chapter-links":"pass", "mobile":"pass"})
                continuous_sanskrit_routes = [
                    ("pages/library-work/bhagavad-gita/sanskrit-text/", 18, "contents-only"),
                    ("pages/library-work/manu/sanskrit-text/", 12, "local"),
                    ("pages/library-work/visnu/sanskrit-text/", 100, "local"),
                    # Four chapter links plus the full contents hierarchy: all
                    # 190 adhikaraṇas and 15 source-listed introductions.
                    ("pages/library-work/brahma-sutras/sanskrit-text/", 209, "chapter-readers"),
                    ("pages/library-work/taittiriya-upanisad/sanskrit-text/", 3, "chapter-readers"),
                    ("pages/library-work/taittiriya-upanisad/sanskrit-with-shankara-bhashya/", 3, "chapter-readers"),
                    ("pages/library-work/yajnavalkya/sanskrit-with-vijnanesvara-bhashya/", 3, "local"),
                    ("pages/library-work/ramayana/sanskrit-text/", 606, "critical"),
                    ("pages/library-work/mahabharata/sanskrit-text/", 1995, "critical"),
                ]
                for route, expected_units, source_mode in continuous_sanskrit_routes:
                    page.set_viewport_size({"width": 1366, "height": 900})
                    response = page.goto(base + route, wait_until="domcontentloaded")
                    assert response and response.ok, route
                    page.wait_for_function("""() => {
                        const link = document.querySelector('link[rel~="stylesheet"][href*="docs-design.css"]');
                        return !!(link && link.sheet && link.sheet.cssRules.length);
                    }""", timeout=15000)
                    assert page.locator("body.library-sanskrit-edition").count() == 1, route
                    assert page.locator("#contents").is_visible(), (route, "continuous Sanskrit reader is missing its chapter contents")
                    toc_state = page.locator("#contents").evaluate("""node => {
                        const firstText = document.querySelector('.library-template-unit');
                        const links = [...node.querySelectorAll('.library-unit-link')];
                        return {beforeText: !!firstText && !!(node.compareDocumentPosition(firstText) & 4),
                            blankLinks: links.filter(link => !link.innerText.trim() || link.getClientRects().length === 0).length};
                    }""")
                    if source_mode == "chapter-readers":
                        assert not toc_state["beforeText"] and toc_state["blankLinks"] == 0, (route, "Sanskrit index should show only its contents", toc_state)
                        assert page.locator(".library-template-unit, .library-wikisource-local, .library-wikisource-api").count() == 0, (route, "Sanskrit index contains a text host")
                        links = page.locator("#contents .library-unit-link")
                        assert links.count() == expected_units, (route, "Sanskrit contents has the wrong entry count")
                        first_href = links.first.get_attribute("href")
                        assert first_href and "/chapters/chapter-1/" in first_href, (route, "first contents link does not open chapter one", first_href)
                        links.first.click()
                        route_parts = route.strip("/").split("/")
                        work_route = route_parts[2]
                        edition_route = route_parts[3]
                        page.wait_for_function(
                            "suffix => location.pathname.endsWith(suffix)",
                            arg=f"/pages/library-work/{work_route}/{edition_route}/chapters/chapter-1/",
                            timeout=15000,
                        )
                        assert page.locator("body.library-sanskrit-reader-full").count() == 1, (route, "chapter reader did not use the shared page layout")
                        if work_route == "brahma-sutras":
                            page.wait_for_selector(".library-sanskrit-plain-verse", timeout=30000)
                        elif edition_route == "sanskrit-with-shankara-bhashya":
                            page.wait_for_selector(".library-commentary-root-verse", timeout=30000)
                        else:
                            page.wait_for_function(
                                "() => document.querySelector('.library-sanskrit-text, .library-sanskrit-plain-verse, .library-sanskrit-prose')",
                                timeout=30000,
                            )
                        continue
                    if source_mode == "contents-only":
                        assert not toc_state["beforeText"] and toc_state["blankLinks"] == 0, (route, "Gītā Sanskrit page must show only its contents", toc_state)
                        assert page.locator("#contents li").count() == expected_units, (route, "Gītā Sanskrit contents has the wrong chapter count")
                        assert page.locator(".library-template-unit, .library-sanskrit-plain-verse, .library-gita-verse").count() == 0, (route, "Gītā Sanskrit contents page must not render chapter text")
                        expected_hrefs = [project_path(f"/pages/library-work/bhagavad-gita/chapters/chapter-{number}/") for number in range(1, expected_units + 1)]
                        chapter_hrefs = page.locator("#contents .library-unit-link").evaluate_all("nodes => nodes.map(node => node.getAttribute('href'))")
                        assert chapter_hrefs == expected_hrefs, (route, "chapter links do not point to their matching pages", chapter_hrefs)
                        page.locator("#contents .library-unit-link").first.click()
                        page.wait_for_url(f"**/pages/library-work/bhagavad-gita/chapters/chapter-1/")
                        assert page.locator("h1").inner_text().strip() == "अध्यायः १ — अर्जुनविषादयोगः", (route, "chapter link opened the wrong page")
                        assert page.locator(".library-sanskrit-plain-verse").count() == 47, (route, "chapter 1 Sanskrit verses are missing")
                        page.locator(".library-back a").click()
                        page.wait_for_url(f"**/pages/library-work/bhagavad-gita/sanskrit-text/")
                        continue
                    assert toc_state["beforeText"] and toc_state["blankLinks"] == 0, (route, "contents links must be visible before the full text", toc_state)
                    assert page.locator("#contents .library-unit-link").evaluate_all(
                        "nodes => nodes.every(a => a.getAttribute('href')?.startsWith('#'))"
                    ), (route, "Sanskrit contents must stay on the same full-text page")
                    if source_mode == "inline":
                        link_state = page.locator("#contents .library-unit-link").evaluate_all("nodes => nodes.map(a => ({href:a.getAttribute('href'), target:!!document.querySelector(a.getAttribute('href'))}))")
                        assert len(link_state) == expected_units and all(item["target"] for item in link_state), (route, "every Sanskrit chapter link must have an in-page target", link_state)
                        first_href = link_state[0]["href"]
                        page.locator("#contents .library-unit-link").first.click()
                        assert page.evaluate("location.hash") == first_href, (route, "chapter link did not navigate to its target", first_href)
                    if source_mode != "inline":
                        page.locator("#contents .library-unit-link").first.click()
                    if source_mode == "inline":
                        page.wait_for_function("""expected => {
                            const units = [...document.querySelectorAll('.library-template-unit')];
                            return units.length === expected && units.every(unit =>
                              getComputedStyle(unit).display !== 'none' &&
                              !!unit.querySelector('.library-sanskrit-content .library-sanskrit-text')?.textContent.trim());
                        }""", arg=expected_units, timeout=30000)
                        loaded = page.locator(".library-sanskrit-content .library-sanskrit-text").all_text_contents()
                        assert len(loaded) > expected_units, (route, len(loaded), expected_units)
                        assert all(not any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in text) for text in loaded), route
                        background = page.evaluate("""() => {
                            const body=getComputedStyle(document.body).backgroundColor;
                            const text=document.querySelector('.library-sanskrit-text');
                            const test=document.createElement('pre');
                            test.className='library-sanskrit-text'; test.textContent='परीक्षा';
                            document.body.append(test);
                            const pre=getComputedStyle(test).backgroundColor;
                            test.remove();
                            return {body,text:text?getComputedStyle(text).backgroundColor:null,pre};
                        }""")
                        assert uses_page_surface(background["text"], background["body"]) and uses_page_surface(background["pre"], background["body"]), (route, "Sanskrit text background differs from the page", background)
                    elif source_mode == "critical":
                        expected_source = {
                            "pages/library-work/ramayana/sanskrit-text/": "https://github.com/vishvAsa/rAmAyaNam/tree/96d9ced310ac27fba6d4866e6738a01188e4ac4a/vAlmIkIyam/baroda-pAThaH",
                            "pages/library-work/mahabharata/sanskrit-text/": "https://indology.info/bombay/mahabharata/welcome.html",
                        }[route]
                        local_sources = page.locator(".library-wikisource-local")
                        if local_sources.count():
                            assert local_sources.count() == expected_units, (route, "critical-edition chapter sources do not match the contents")
                            page.wait_for_function("""() => [...document.querySelectorAll('.library-wikisource-local')].slice(0, 1).every(host =>
                                host.dataset.loaded === 'true' && !!window.__librarySourceText(host))""", timeout=30000)
                            loaded = page.evaluate("""() => [...document.querySelectorAll('.library-wikisource-local')]
                                .slice(0, 1).map(host => window.__librarySourceText(host))""")
                            assert len(loaded) == 1 and all(loaded), (route, "critical-edition Sanskrit chapter did not load")
                            assert all(not any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in text) for text in loaded), route
                            background = page.locator(".library-wikisource-local").first.evaluate("node => getComputedStyle(window.__librarySourceNode(node)).backgroundColor")
                            page_background = page.locator("body").evaluate("node => getComputedStyle(node).backgroundColor")
                            assert uses_page_surface(background, page_background), (route, "Sanskrit text background differs from the page", background, page_background)
                        elif page.locator(".library-critical-edition-loader").count():
                            critical_sources = page.locator(".library-critical-edition-loader")
                            assert critical_sources.count() == expected_units, (route, "critical-edition chapter sources do not match the contents")
                            page.wait_for_function("""() => [...document.querySelectorAll('.library-critical-edition-loader')].slice(0, 1).every(host =>
                                host.dataset.loaded === 'true' && !!window.__librarySourceText(host))""", timeout=45000)
                            loaded = page.evaluate("""() => [...document.querySelectorAll('.library-critical-edition-loader')]
                                .slice(0, 1).map(host => window.__librarySourceText(host))""")
                            assert len(loaded) == 1 and all(loaded), (route, "critical-edition Sanskrit chapter did not load")
                            assert all(not any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in text) for text in loaded), route
                            if route.endswith("/mahabharata/sanskrit-text/"):
                                keys = critical_sources.evaluate_all("nodes => nodes.slice(0, 8).map(node => node.dataset.chapterKey)")
                                urls = critical_sources.evaluate_all("nodes => nodes.slice(0, 8).map(node => node.dataset.sourceUrl)")
                                assert keys == [f"1.{number}" for number in range(1, 9)], (route, "critical-edition chapter numbering does not follow the contents", keys)
                                assert all(url.endswith("/MBh01.txt") for url in urls), (route, "critical-edition parva source mapping is incorrect", urls)
                            background = critical_sources.first.evaluate("node => getComputedStyle(window.__librarySourceNode(node)).backgroundColor")
                            page_background = page.locator("body").evaluate("node => getComputedStyle(node).backgroundColor")
                            assert uses_page_surface(background, page_background), (route, "Sanskrit text background differs from the page", background, page_background)
                        else:
                            source = page.locator(".library-critical-source a")
                            assert source.count() == expected_units, (route, "critical-edition source links do not match the contents")
                            assert source.evaluate_all("(nodes, expected) => nodes.every(node => node.href === expected)", expected_source), (route, "critical-edition source link is missing or changed")
                            assert not any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in source.first.inner_text()), route
                            source_background = page.locator(".library-critical-source").first.evaluate("node => getComputedStyle(node).backgroundColor")
                            page_background = page.locator("body").evaluate("node => getComputedStyle(node).backgroundColor")
                            assert source_background in {page_background, "rgba(0, 0, 0, 0)"}, (route, source_background, page_background)
                    elif source_mode == "naradiya-ranges":
                        page.wait_for_function("""expected => {
                            const units = [...document.querySelectorAll('.library-template-unit')];
                            const local = [...document.querySelectorAll('.library-wikisource-local')];
                            return units.length === expected && local.length === expected &&
                              units.every(unit => getComputedStyle(unit).display !== 'none') &&
                              local.every(host => host.dataset.loaded === 'true' &&
                                !!window.__librarySourceText(host));
                        }""", arg=expected_units, timeout=30000)
                        range_state = page.evaluate("""() => {
                            const samples = ['doc1597801', 'doc1597802', 'doc1597841'].map(id => {
                                const unit = document.querySelector(`[id$="-${id}"]`);
                                const host = unit?.querySelector('.library-wikisource-local');
                                const text = window.__librarySourceText(host);
                                const markers = text.split(/\\r?\\n/).map(line => {
                                    const match = line.match(/(?:^|\\s)([०-९0-9]+(?:[.,][०-९0-9]+)*)\\s*[।॥]\\s*$/u);
                                    if (!match) return null;
                                    const numbers = match[1].split(/[.,]/).map(value => Number(value.replace(/[०-९]/g, digit => String('०१२३४५६७८९'.indexOf(digit)))));
                                    return numbers[numbers.length - 1];
                                }).filter(Number.isInteger);
                                const textNode = window.__librarySourceNode(host);
                                return {start: Number(host?.dataset.sourceVerseStart), end: Number(host?.dataset.sourceVerseEnd), first: markers[0], last: markers.at(-1), background: textNode ? getComputedStyle(textNode).backgroundColor : null};
                            });
                            return {samples, body: getComputedStyle(document.body).backgroundColor};
                        }""")
                        assert [(sample["start"], sample["end"], sample["first"], sample["last"]) for sample in range_state["samples"]] == [(1, 3, 1, 3), (4, 17, 4, 17), (746, 758, 746, 758)], (route, "Nāradiya Sanskrit chapter ranges do not match the printed source numbering", range_state)
                        assert all(uses_page_surface(sample["background"], range_state["body"]) for sample in range_state["samples"]), (route, "Nāradiya Sanskrit text background differs from the page", range_state)
                    elif source_mode == "bhavisya-parvans":
                        counts = page.evaluate("""expected => {
                            const units = [...document.querySelectorAll('.library-template-unit')];
                            const madhyama = document.querySelectorAll('#bhavisya-purana-madhyamaparvan-entry .library-wikisource-local');
                            const uttara = document.querySelectorAll('#bhavisya-purana-uttaraparvan-entry .library-wikisource-local');
                            return {units: units.length, madhyama: madhyama.length, uttara: uttara.length,
                                visible: units.every(unit => getComputedStyle(unit).display !== 'none')};
                        }""", expected_units)
                        assert (counts["units"], counts["madhyama"], counts["uttara"], counts["visible"]) == (expected_units, 61, 208, True), (route, counts)
                        for parent_id in ("bhavisya-purana-madhyamaparvan-entry", "bhavisya-purana-uttaraparvan-entry"):
                            page.locator(f'#contents a[href="#{parent_id}"]').click()
                            page.wait_for_function("""parentId => {
                                const host = document.querySelector(`#${parentId} .library-wikisource-local`);
                                return host?.dataset.loaded === 'true' && !!window.__librarySourceText(host);
                            }""", arg=parent_id, timeout=15000)
                            last_host = page.locator(f"#{parent_id} .library-wikisource-local").last
                            last_host.scroll_into_view_if_needed()
                            last_index = page.locator(f"#{parent_id} .library-wikisource-local").count() - 1
                            page.wait_for_function("""([parentId, index]) => {
                                const host = document.querySelectorAll(`#${parentId} .library-wikisource-local`)[index];
                                return host?.dataset.loaded === 'true' && !!window.__librarySourceText(host);
                            }""", arg=[parent_id, last_index], timeout=15000)
                        counts = page.evaluate("""() => {
                            const madhyama = [...document.querySelectorAll('#bhavisya-purana-madhyamaparvan-entry .library-wikisource-local')];
                            const uttara = [...document.querySelectorAll('#bhavisya-purana-uttaraparvan-entry .library-wikisource-local')];
                            return {madhyama: madhyama.length, uttara: uttara.length,
                                samples: [window.__librarySourceText(madhyama[0]), window.__librarySourceText(madhyama.at(-1)),
                                    window.__librarySourceText(uttara[0]), window.__librarySourceText(uttara.at(-1))],
                                body: getComputedStyle(document.body).backgroundColor,
                                text: window.__librarySourceNode(madhyama[0]) ? getComputedStyle(window.__librarySourceNode(madhyama[0])).backgroundColor : null};
                        }""")
                        assert all(counts["samples"]), (route, counts)
                        assert all(not any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in text) for text in counts["samples"]), route
                        assert uses_page_surface(counts["text"], counts["body"]), (route, "Bhaviṣya Sanskrit text background differs from the page", counts)
                    elif source_mode == "brahmanda-lalita":
                        page.wait_for_function("""() => {
                            const parent = document.querySelector('#brahmanda-purana-doc362938-entry');
                            const hosts = [...(parent?.querySelectorAll('.library-wikisource-local') || [])];
                            return parent && hosts.length === 40 && hosts.every(host =>
                              host.dataset.loaded === 'true' &&
                              !!window.__librarySourceText(host));
                        }""", timeout=30000)
                        chapters = page.locator("#brahmanda-purana-doc362938-entry .library-wikisource-local").evaluate_all(
                            "nodes => nodes.map(node => ({title: node.dataset.sourceTitle, text: window.__librarySourceText(node)}))"
                        )
                        assert len(chapters) == 40 and all(chapter["text"] for chapter in chapters), (route, "Lalitā-māhātmya chapters did not all load", len(chapters))
                        deva_digits = str.maketrans("0123456789", "०१२३४५६७८९")
                        assert all(chapter["title"].endswith("अध्यायः " + str(number).translate(deva_digits)) for number, chapter in zip(range(5, 45), chapters)), (route, "Lalitā-māhātmya source titles do not follow chapters 5–44")
                        assert all(not any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in chapter["text"]) for chapter in chapters), route
                        background = page.locator("#brahmanda-purana-doc362938-entry .library-wikisource-local").first.evaluate("node => getComputedStyle(window.__librarySourceNode(node)).backgroundColor")
                        page_background = page.locator("body").evaluate("node => getComputedStyle(node).backgroundColor")
                        assert uses_page_surface(background, page_background), (route, "Lalitā-māhātmya Sanskrit text background differs from the page", background, page_background)
                    elif source_mode == "local-batched":
                        page.wait_for_function("""() => {
                            const units = [...document.querySelectorAll('.library-template-unit')];
                            const local = [...document.querySelectorAll('.library-wikisource-local')];
                            const loaders = [...document.querySelectorAll('.library-wikisource-loader')];
                            const scans = [...document.querySelectorAll('.library-critical-source a')];
                            return units.length === 137 && local.length === 134 && loaders.length === 0 && scans.length === 3 &&
                              units.every(unit => getComputedStyle(unit).display !== 'none') &&
                              local.every(host => host.dataset.loaded === 'true' &&
                                !!window.__librarySourceText(host));
                        }""", timeout=30000)
                        loaded = page.evaluate("""() => [...document.querySelectorAll('.library-wikisource-local')]
                            .slice(0, 8).map(host => window.__librarySourceText(host))""")
                        assert len(loaded) == 8 and all(loaded), (route, "pinned Sanskrit chapter batches did not load")
                        assert all("अनुक्रमणिका]]" not in text for text in loaded), (route, "Wikisource navigation markup leaked into Sanskrit verses")
                        scan_urls = page.locator(".library-critical-source a").evaluate_all("nodes => nodes.map(node => node.href)")
                        assert len(scan_urls) == 3 and all("archive.org/details/tzeo_markandeya-purana-jibananda-vidyasagara-1879" in url for url in scan_urls), (route, "three untranscribed chapters must show their pinned public-domain scan citations", scan_urls)
                        background = page.evaluate("""() => {
                            const body=getComputedStyle(document.body).backgroundColor;
                            const text=window.__librarySourceNode(document.querySelector('.library-wikisource-local'));
                            return {body,text:text?getComputedStyle(text).backgroundColor:null};
                        }""")
                        assert uses_page_surface(background["text"], background["body"]), (route, "Sanskrit text background differs from the page", background)
                    else:
                        sample_count = min(8, expected_units)
                        page.wait_for_function("""expected => {
                            const units = [...document.querySelectorAll('.library-template-unit')];
                            const hosts = [...document.querySelectorAll('.library-wikisource-local, .library-wikisource-api, .library-wikisource-loader')];
                            const sampleCount = Math.min(8, expected);
                            return units.length === expected && hosts.length === expected &&
                              units.every(unit => getComputedStyle(unit).display !== 'none') &&
                              hosts.slice(0, sampleCount).every(host => host.dataset.loaded === 'true' &&
                                !!window.__librarySourceText(host)) &&
                              !!hosts.at(-1).dataset.sourceFile;
                        }""", arg=expected_units, timeout=30000)
                        loaded = page.evaluate("""() => {
                            const hosts=[...document.querySelectorAll('.library-wikisource-local, .library-wikisource-api, .library-wikisource-loader')];
                            return hosts.slice(0, Math.min(8, hosts.length)).map(host => window.__librarySourceText(host));
                        }""")
                        assert len(loaded) == sample_count and all(loaded), (route, "initial Sanskrit source pages did not load")
                        assert all(not any('A' <= char <= 'Z' or 'a' <= char <= 'z' for char in text) for text in loaded), route
                        assert all(not re.search(r"।[ \t]*।", text) for text in loaded), (route, "repeated spaced daṇḍas remain in the Sanskrit text")
                        if route.endswith("/manu/sanskrit-text/"):
                            assert all("अनुक्रमणिका]]" not in text and "]] द्वितीयोध्यायः]]" not in text for text in loaded), (route, "Wikisource page-navigation markup leaked into Sanskrit verses")
                        background = page.evaluate("""() => {
                            const body=getComputedStyle(document.body).backgroundColor;
                            const text=window.__librarySourceNode(document.querySelector('.library-wikisource-local'));
                            return {body,text:text?getComputedStyle(text).backgroundColor:null};
                        }""")
                        assert uses_page_surface(background["text"], background["body"]), (route, "loaded Sanskrit text background differs from the page", background)
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), (route, "mobile overflow")
                    visible_units = page.locator(".library-template-unit:visible").count()
                    expected_visible_units = expected_units
                    assert visible_units == expected_visible_units, (route, visible_units, expected_visible_units)
                    report.append({"route": route, "Sanskrit contents entries": expected_units, "source mode": source_mode, "mobile": "pass"})
                purana_routes = [
                    ("pages/library-work/bhagavata-purana/sanskrit-text/", 335, "/pages/library-work/bhagavata-purana/chapter-1/", ".library-purana-chapter-text", ".library-template-unit"),
                    ("pages/library-work/bhagavata-purana/sanskrit-with-sridhara-bhashya/", 335, "/pages/library-work/bhagavata-purana/sanskrit-with-sridhara-bhashya/chapter-1/", ".library-purana-commentary-text", ".library-purana-chapter-text"),
                    ("pages/library-work/visnu-purana/sanskrit-with-sridhara-bhashya/", 126, "/pages/library-work/visnu-purana/sanskrit-with-sridhara-bhashya/chapter-1/", ".library-purana-commentary-text", ".library-purana-chapter-text"),
                    ("pages/library-work/brahma-purana/sanskrit-text/", 246, "/pages/library-work/brahma-purana/sanskrit-text/chapter-1/", ".library-purana-chapter-text", ".library-brahma-translation"),
                    ("pages/library-work/bhavisya-purana/sanskrit-text/", 585, "/pages/library-work/bhavisya-purana/chapter-1/", ".library-purana-chapter-text", ".library-template-unit"),
                    ("pages/library-work/skanda-purana/sanskrit-text/", 1920, "/pages/library-work/skanda-purana/chapter-1/", ".library-purana-chapter-text", ".library-template-unit"),
                    ("pages/library-work/devibhagavata-purana/sanskrit-text/", 318, "/pages/library-work/devibhagavata-purana/chapter-1/", ".library-purana-chapter-text", ".library-template-unit"),
                    ("pages/library-work/markandeya-purana/sanskrit-text/", 137, "/pages/library-work/markandeya-purana/chapter-1/", ".library-purana-chapter-text", ".library-template-unit"),
                ]
                for route, expected_links, expected_chapter, text_selector, forbidden_selector in purana_routes:
                    page.set_viewport_size({"width": 1280, "height": 900})
                    response = page.goto(base + route, wait_until="domcontentloaded")
                    assert response and response.ok, route
                    assert page.locator("body.library-purana-sanskrit-contents").count() == 1, route
                    assert page.locator(".library-template-unit").count() == 0, (route, "Purāṇa Sanskrit contents must not embed chapter text")
                    links = page.locator("#contents .library-unit-link")
                    assert links.count() == expected_links, (route, links.count(), expected_links)
                    assert links.first.inner_text().strip(), route
                    links.first.click()
                    page.wait_for_url(f"**{expected_chapter}", timeout=15000)
                    assert page.locator(text_selector).count() >= 1, (route, "chapter page did not show text")
                    if "bhashya" in route:
                        assert page.locator(".library-purana-root-verse").count() >= 1, (route, "bhāṣya chapter page lacks verse blocks")
                        assert page.locator(".library-purana-bhashya").count() >= 1, (route, "bhāṣya chapter page lacks verse-level commentary")
                    assert page.locator(forbidden_selector).count() == 0, (route, "chapter page shows unrelated content")
                    assert page.locator("main").first.is_visible(), route
                    page.set_viewport_size({"width": 390, "height": 844})
                    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), (route, "mobile overflow")
                    report.append({"route": route, "Purāṇa contents entries": expected_links, "chapter": expected_chapter, "mobile": "pass"})
                # The dedicated all-reader workflow owns the remaining commentary regressions.
                browser.close()
        finally:
            server.shutdown()
    (OUT/"docs-release.json").write_text(json.dumps(report,indent=2))
    print(f"Passed responsive redesign and reader checks for {len(report)} routes.")

if __name__=="__main__":
    main()
