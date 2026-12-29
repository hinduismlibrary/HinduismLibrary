#!/usr/bin/env python3
"""Exercise opt-in analytics without sending data to Google."""
import functools
import http.server
import shutil
import threading
from pathlib import Path
from playwright.sync_api import sync_playwright

SITE = Path("site").resolve()
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(SITE.parent))) as server:
    # Serve the deployed project prefix just as GitHub Pages does.
    class ProjectHandler(Handler):
        def translate_path(self, path):
            if path.split("?", 1)[0].startswith("/advaita/"):
                path = "/site/" + path[len("/advaita/"):]
            return super().translate_path(path)
    server.RequestHandlerClass = functools.partial(ProjectHandler, directory=str(SITE.parent))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/advaita/"
    with sync_playwright() as p:
        system_chromium = shutil.which("chromium")
        browser = p.chromium.launch(executable_path=system_chromium) if system_chromium else p.chromium.launch()
        requests = []
        def intercept(route):
            requests.append(route.request.url)
            route.fulfill(status=200, content_type="application/javascript", body="")
        def setup_context():
            context = browser.new_context(viewport={"width":390,"height":844})
            context.route("https://www.googletagmanager.com/**", intercept)
            # The source uses absolute production URLs for the analytics asset.
            context.route("https://hinduismlibrary.github.io/advaita/assets/js/analytics-consent.js*", lambda route: route.fulfill(status=200, content_type="application/javascript", body=(SITE/"assets/js/analytics-consent.js").read_text()))
            return context

        reject_context = setup_context()
        reject_page = reject_context.new_page()
        reject_page.goto(base, wait_until="domcontentloaded")
        reject_panel = reject_page.locator("#vd-analytics-panel")
        reject_panel.wait_for(state="visible")
        assert not requests, requests
        reject_panel.get_by_role("button", name="Reject analytics").click()
        reject_page.reload(wait_until="domcontentloaded")
        reject_panel.wait_for(state="attached")
        assert not reject_panel.is_visible() and not requests
        assert reject_page.locator("#vd-analytics-settings").count() == 0

        allow_context = setup_context()
        allow_page = allow_context.new_page()
        allow_page.goto(base, wait_until="domcontentloaded")
        allow_panel = allow_page.locator("#vd-analytics-panel")
        allow_panel.wait_for(state="visible")
        allow_panel.get_by_role("button", name="Allow analytics").click()
        allow_page.wait_for_function("() => !!document.querySelector('script[src*=\"googletagmanager.com/gtag/js\"]')")
        allow_page.wait_for_timeout(300)
        assert any("G-FH734CL0CY" in url for url in requests), requests
        assert allow_page.evaluate("window['ga-disable-G-FH734CL0CY'] === false")
        assert allow_page.locator("#vd-analytics-settings").count() == 0
        allow_page.goto(base + "pages/library-work/markandeya-purana/english-translation/", wait_until="domcontentloaded")
        assert allow_page.locator("#vd-analytics-settings").count() == 0
        assert allow_page.locator("#vd-analytics-panel").is_hidden()
        browser.close()
    server.shutdown()
print("Analytics opt-in, rejection, persistence, and hidden settings button passed.")
