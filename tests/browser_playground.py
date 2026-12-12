"""Real Chrome tests of the original design token browser playground.
Test only. No customer records, remote assets or application dependencies.
"""
import functools
import http.server
import os
from pathlib import Path
import shutil
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright, expect

ROOT=Path(os.environ.get("TOKEN_DEMO_ROOT") or Path(__file__).resolve().parents[1]).resolve()

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*_):
        pass

class TokenPlaygroundBrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        exe=os.environ.get("BROWSER_EXECUTABLE") or next(
            (p for name in ("google-chrome","chromium","chromium-browser")
             if (p:=shutil.which(name))),None)
        if not exe:
            raise RuntimeError("CHROME_REQUIRED_NO_SKIP")
        cls.engine=sync_playwright().start()
        cls.browser=cls.engine.chromium.launch(executable_path=exe,headless=True,
            args=["--no-sandbox","--disable-dev-shm-usage","--disable-background-networking"])
        cls.server=http.server.ThreadingHTTPServer(("127.0.0.1",0),
            functools.partial(QuietHandler,directory=str(ROOT)))
        cls.worker=threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.worker.start()
        cls.origin=f"http://127.0.0.1:{cls.server.server_port}"
        print("Observed Chrome:",cls.browser.version,flush=True)

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.engine.stop()
        cls.server.shutdown()
        cls.server.server_close()
        cls.worker.join(timeout=5)

    def setUp(self):
        self.context=self.browser.new_context(viewport={"width":375,"height":812},accept_downloads=True)
        self.addCleanup(self.context.close)
        self.external=[]
        self.errors=[]
        def allow_local(route):
            if route.request.url.startswith(self.origin+"/"):
                route.continue_()
            else:
                self.external.append(route.request.url)
                route.abort()
        self.context.route("**/*",allow_local)
        self.page=self.context.new_page()
        self.page.on("pageerror",lambda err:self.errors.append(str(err)))
        self.page.goto(self.origin)
        self.page.wait_for_function("document.querySelector('#compiled')?.value.includes('--color-brand: #2563eb;')")

    def tearDown(self):
        self.assertEqual(self.external,[],"No external resources")
        self.assertEqual(self.errors,[],"No JavaScript errors")

    def _set(self,selector,value):
        self.page.locator(selector).evaluate(
            "(el,value)=>{el.value=value;el.dispatchEvent(new Event('input',{bubbles:true}));}",value)

    def test_real_compilation_alias_and_css_download(self):
        css=self.page.locator("#compiled").input_value()
        self.assertIn("--color-action: #2563eb;",css)
        self.assertIn("--spacing-base: 16px;",css)
        expect(self.page.locator("#metric")).to_contain_text("numerical example only")
        self._set("#brand","#ee3377")
        self._set("#surface","#f6f6f6")
        self._set("#spacing","24")
        new_css=self.page.locator("#compiled").input_value()
        self.assertIn("--color-action: #ee3377;",new_css)
        self.assertIn("--color-brand: #ee3377;",new_css)
        self.assertIn("--spacing-base: 24px;",new_css)
        expect(self.page.locator("#spacing-output")).to_have_text("24")
        self.assertEqual(self.page.locator("#preview-action").evaluate(
            "el=>getComputedStyle(el).backgroundColor"),"rgb(238, 51, 119)")
        with self.page.expect_download() as pending:
            self.page.locator("#download").click()
        download=pending.value
        self.assertEqual(download.suggested_filename,"fictional-theme-tokens.css")
        self.assertIsNone(download.failure())
        with tempfile.TemporaryDirectory(prefix="fictional-design-css-") as directory:
            destination=Path(directory)/"theme.css"
            download.save_as(destination)
            self.assertEqual(destination.read_text(encoding="utf-8"),new_css)
        expect(self.page.locator("#status")).to_contain_text("nothing uploaded")
        self.page.locator("#reset").click()
        expect(self.page.locator("#brand")).to_have_value("#2563eb")
        expect(self.page.locator("#spacing-output")).to_have_text("16")
        self.assertEqual(self.page.locator("#compiled").input_value(),css)
        expect(self.page.locator("#brand")).to_be_focused()

    def test_resolved_theme_review_alias_changes_invalid_input_and_reset(self):
        expect(self.page.locator("#comparison-status")).to_have_text("0 of 5 resolved tokens changed from the starting theme.")
        self.assertEqual(self.page.locator("#theme-changes li").count(),0)
        self._set("#brand-hex","#ee3377")
        expect(self.page.locator("#comparison-status")).to_contain_text("2 of 5")
        self.assertEqual(self.page.locator("#theme-changes li").all_text_contents(),[
            "color.action: #2563eb → #ee3377","color.brand: #2563eb → #ee3377"])
        self._set("#spacing","24")
        expect(self.page.locator("#comparison-status")).to_contain_text("3 of 5")
        expect(self.page.locator("#theme-changes li").last).to_have_text("spacing.base: 16px → 24px")
        self._set("#brand-hex","invalid")
        expect(self.page.locator("#comparison-status")).to_contain_text("unavailable")
        self.assertEqual(self.page.locator("#theme-changes li").count(),0)
        expect(self.page.locator("#download")).to_be_disabled()
        self._set("#brand-hex","#2563eb")
        expect(self.page.locator("#comparison-status")).to_contain_text("1 of 5")
        self.page.locator("#reset").click()
        expect(self.page.locator("#comparison-status")).to_contain_text("0 of 5")
        self.assertEqual(self.page.locator("#theme-changes li").count(),0)
        expect(self.page.locator("#brand")).to_be_focused()

    def test_responsive_and_semantic_controls(self):
        self.assertEqual(self.page.locator("h1").count(),1)
        self.assertEqual(self.page.locator("main").count(),1)
        self.assertTrue(self.page.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content").find("connect-src 'none'")>=0)
        for width,height in ((320,700),(375,812),(812,375),(1440,900)):
            with self.subTest(width=width):
                self.page.set_viewport_size({"width":width,"height":height})
                layout=self.page.evaluate("""() => ({
                  page:document.documentElement.scrollWidth,
                  viewport:innerWidth,
                  rows:document.querySelectorAll('textarea').length,
                  controls:document.querySelectorAll('input').length
                })""")
                self.assertLessEqual(layout["page"],layout["viewport"])
                self.assertEqual(layout["rows"],1)
                self.assertEqual(layout["controls"],5)


    def test_hosted_control_audit_and_hostile_metadata_inert(self):
        self.page.goto(self.origin+"/audit.html")
        expect(self.page.locator("#status")).to_contain_text("3 illustrative findings")
        self.assertEqual(self.page.locator("#rows li").count(),2)
        self.page.locator("#fixture").fill('[{"id":"fictional-safe","name":"<img src=x onerror=alert(1)>","foreground":"#111111","background":"#ffffff","width":48,"height":48}]')
        self.page.locator("#run-audit").click()
        expect(self.page.locator("#status")).to_contain_text("0 illustrative findings")
        self.assertEqual(self.page.locator("#rows img").count(),0)
        expect(self.page.locator("#rows li strong")).to_contain_text("<img src=x onerror=alert(1)>")
        self.page.locator("#fixture").fill('[{"id":"bad","name":"","foreground":"red","background":"#ffffff","width":12,"height":12}]')
        self.page.locator("#run-audit").click()
        expect(self.page.locator("#status")).to_contain_text("Rejected:")
        self.assertEqual(self.page.locator("#rows li").count(),0)
        self.page.locator("#reset-audit").click()
        expect(self.page.locator("#fixture")).to_be_focused()
        self.page.set_viewport_size({"width":320,"height":700})
        self.assertLessEqual(self.page.evaluate("document.documentElement.scrollWidth"),320)
        self.assertIn("connect-src 'none'",self.page.locator('meta[http-equiv="Content-Security-Policy"]').get_attribute("content"))


    def _tab_to(self, selector):
        for _ in range(16):
            if self.page.locator(selector).evaluate("el=>el===document.activeElement"):
                style=self.page.locator(selector).evaluate(
                    "el=>({style:getComputedStyle(el).outlineStyle,width:parseFloat(getComputedStyle(el).outlineWidth)})")
                self.assertNotEqual(style["style"],"none")
                self.assertGreaterEqual(style["width"],2)
                return
            self.page.keyboard.press("Tab")
        self.fail("Keyboard Tab did not reach "+selector)

    def test_keyboard_hex_spacing_reset_and_download(self):
        # Native color-picker popups differ by platform: edit a labeled hex field.
        expect(self.page.get_by_label("Brand hex (#RRGGBB)")).to_be_visible(timeout=3000)
        original=self.page.locator("#compiled").input_value()
        self._tab_to("#brand-hex")
        self.page.keyboard.press("ControlOrMeta+A")
        self.page.keyboard.insert_text("invalid")
        expect(self.page.locator("#brand-hex")).to_have_attribute("aria-invalid","true")
        expect(self.page.locator("#download")).to_be_disabled()
        self.assertEqual(self.page.locator("#compiled").input_value(),original)
        self.page.keyboard.press("ControlOrMeta+A")
        self.page.keyboard.insert_text("#ee3377")
        expect(self.page.locator("#brand-hex")).to_have_attribute("aria-invalid","false")
        expect(self.page.locator("#brand")).to_have_value("#ee3377")
        self._tab_to("#spacing")
        self.page.keyboard.press("ArrowRight")
        expect(self.page.locator("#spacing-output")).to_have_text("20")
        css=self.page.locator("#compiled").input_value()
        self.assertIn("--color-brand: #ee3377;",css)
        self.assertIn("--color-action: #ee3377;",css)
        self.assertIn("--spacing-base: 20px;",css)
        self._tab_to("#download")
        with self.page.expect_download() as pending:
            self.page.keyboard.press("Enter")
        download=pending.value
        self.assertEqual(download.suggested_filename,"fictional-theme-tokens.css")
        self.assertIsNone(download.failure())
        with tempfile.TemporaryDirectory(prefix="fictional-keyboard-css-") as directory:
            destination=Path(directory)/"theme.css"
            download.save_as(destination)
            self.assertEqual(destination.read_text(encoding="utf-8"),css)
        self.page.keyboard.press("Shift+Tab")
        expect(self.page.locator("#reset")).to_be_focused()
        self.page.keyboard.press("Enter")
        expect(self.page.locator("#brand")).to_be_focused()
        expect(self.page.locator("#brand-hex")).to_have_value("#2563eb")
        expect(self.page.locator("#spacing-output")).to_have_text("16")
        self.assertEqual(self.page.locator("#compiled").input_value(),original)


    def test_control_audit_uses_unrounded_threshold_with_rounded_display(self):
        self.page.goto(self.origin+"/audit.html")
        self.page.locator("#fixture").fill('[{"id":"fictional-below","name":"Invented below","foreground":"#6e7978","background":"#ffffff","width":48,"height":48},{"id":"fictional-above","name":"Invented above","foreground":"#6e7977","background":"#ffffff","width":48,"height":48}]')
        self.page.locator("#run-audit").click()
        expect(self.page.locator("#status")).to_contain_text("1 illustrative findings")
        rows=self.page.locator("#rows li")
        self.assertEqual(rows.count(),2)
        for index in (0,1):
            expect(rows.nth(index)).to_contain_text("4.50:1")
            expect(rows.nth(index)).to_contain_text("rounded display; threshold uses unrounded ratio")
        expect(rows.nth(0)).to_contain_text("LOW_TEXT_CONTRAST_EXAMPLE")
        expect(rows.nth(1)).to_contain_text("No modeled heuristic flags")
        self.page.locator("#fixture").fill('[{"id":"fictional-invalid"}]')
        self.page.locator("#run-audit").click()
        expect(self.page.locator("#status")).to_contain_text("Rejected:")
        self.assertEqual(self.page.locator("#rows li").count(),0)


if __name__=="__main__":
    unittest.main(verbosity=2)


