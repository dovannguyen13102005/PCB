"""Optional local browser checks. Start Streamlit first, then use Python with Playwright."""

import json
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = next((ROOT / "assets" / "samples").glob("*1_E*.jpg"))
URL = "http://127.0.0.1:8501"
OUT = ROOT / "tests" / "screenshots"
OUT.mkdir(exist_ok=True)


def capture(page, label, pause=600):
    page.wait_for_timeout(pause)
    page.screenshot(path=OUT / f"{label}.png", animations="disabled")
    assert page.locator('[data-testid="stMain"]').evaluate("main => main.scrollWidth <= main.clientWidth + 1")
    print(label, page.locator(".studio").evaluate(
        "app=>[app.offsetWidth,app.scrollWidth,app.offsetHeight,app.className]"
    ), flush=True)


def set_theme(page, theme):
    button = page.locator(f'[data-theme-choice="{theme}"]')
    button.click()
    page.wait_for_function("""expected =>
        document.documentElement.dataset.pcbTheme === expected &&
        !document.documentElement.hasAttribute('data-pcb-reveal')""", arg=theme)
    assert button.get_attribute("aria-pressed") == "true"
    assert page.evaluate("localStorage.getItem('pcb-vision:theme')") == theme
    assert page.locator(".studio").get_attribute("data-theme") == theme


def check_sweep(page):
    """Inspect the moving boundary in both directions, including a portrait screen."""
    for width, height in [(1440, 920), (390, 844)]:
        page.set_viewport_size({"width": width, "height": height})
        page.wait_for_timeout(1600)
        for theme in ("light", "dark"):
            page.locator(f'[data-theme-choice="{theme}"]').click()

            motion = page.wait_for_function("""() => document.getAnimations().find(
                a => a.animationName === 'pcb-reveal')""")
            duration = motion.evaluate("a => {a.pause(); return a.effect.getTiming().duration}")
            assert duration == 800, duration
            positions = []
            for pct in (25, 50, 75):
                mask, position = motion.evaluate("""async (a, pct) => {
                    a.currentTime = a.effect.getTiming().duration * pct / 100;
                    await new Promise(requestAnimationFrame);
                    const layer = getComputedStyle(document.documentElement, '::view-transition-new(root)');
                    return [layer.maskImage, parseFloat(layer.getPropertyValue('--pcb-sweep'))];
                }""", pct)
                assert "radial-gradient" in mask, mask
                positions.append(position)
                page.screenshot(path=OUT / f"sweep-{width}-{theme}-{pct}.png")
            assert 0 < positions[0] < 40 < positions[1] < 60 < positions[2] < 100, positions
            motion.evaluate("a => a.play()")
            page.wait_for_function("!document.documentElement.hasAttribute('data-pcb-reveal')")
            assert page.locator(".studio").get_attribute("data-theme") == theme
            print(width, theme, duration, "ms", positions, flush=True)
    # The portrait page scrolls even without uploading a sample.
    container = page.get_by_test_id("stMainBlockContainer")
    def traces():
        return container.evaluate("""node => {
            const css = getComputedStyle(node, '::before');
            return [css.animationName, css.backgroundPosition, css.maskPosition];
        }""")
    start = traces()
    assert "pcb-current" in start[0]
    page.locator(".sample").last.scroll_into_view_if_needed()
    page.wait_for_timeout(250)
    finish = traces()
    assert start[1] != finish[1], (start, finish)
    if "pcb-drift" in start[0]:
        assert start[2] != finish[2], (start, finish)
    page.emulate_media(reduced_motion="reduce")
    assert traces()[0] == "none"
    set_theme(page, "light")
    assert not page.evaluate("document.getAnimations().some(a => a.animationName === 'pcb-reveal')")


def run(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 1000}, reduced_motion="no-preference", color_scheme="dark")
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda msg: print(msg.text[:300]) if msg.type == "error" else None)
    page.set_default_timeout(9000)
    page.goto(URL)
    try:
        page.locator("#drop").wait_for(timeout=30000)
        page.wait_for_function("document.fonts.status==='loaded'")
        assert page.locator(".studio").get_attribute("data-theme") == "dark"
        if "sweep" in sys.argv:
            page.locator("#daylight").evaluate("e => e.decode()")
            check_sweep(page)
            assert not errors, errors
            return
        capture(page, "desktop", 1300)
        assert page.locator("#macro").evaluate("img => img.naturalWidth > 1000")
        assert page.locator(".sample").count() == 4
        assert page.evaluate("document.fonts.check('600 18px Inter')")
        set_theme(page, "light")
        assert page.locator("#daylight").is_visible()
        assert page.locator("#daylight").evaluate("img => img.naturalWidth > 1000")
        capture(page, "daylight")
        page.reload()
        page.locator("#drop").wait_for(timeout=30000)
        assert page.locator(".studio").get_attribute("data-theme") == "light"
        page.wait_for_timeout(1200)
        laser = page.locator(".laser")
        assert laser.evaluate("e=>getComputedStyle(e).animationName") == "sweep"
        # Check the visible scan at a repeatable point in its cycle.
        laser.evaluate("e=>{const a=e.getAnimations()[0]; a.pause(); a.currentTime=2600}")
        page.locator(".etch").evaluate("e=>{const a=e.getAnimations()[0]; a.pause(); a.currentTime=2600}")
        page.screenshot(path=OUT / "daylight-scan.png")
        for target in (laser, page.locator(".etch")):
            target.evaluate("e=>e.getAnimations()[0].play()")
        for width, height in [(1280, 800), (820, 1010), (390, 900), (340, 780)]:
            page.set_viewport_size({"width":width, "height":height})
            capture(page, f"daylight-{width}", 250)
        set_theme(page, "dark")
        capture(page, "dark-mobile")
        set_theme(page, "light")
        page.locator('[data-open="library"]').click()
        assert page.locator("#library article").count() == 9
        capture(page, "library")
        page.keyboard.press("Escape")
        page.locator("#tiled").click()
        page.wait_for_timeout(800)
        page.locator("#size").select_option("320")
        page.wait_for_timeout(650)
        print("tiled", page.locator("#size").input_value(), flush=True)
        page.locator("#reset").click()
        page.locator("#size").wait_for(state="hidden")
        page.set_viewport_size({"width":1366,"height":900})
        if "layout" in sys.argv:
            return
        page.locator(".sample").first.click()
        page.wait_for_timeout(1800)
        page.screenshot(path=OUT / "busy.png", animations="disabled")
        page.locator(".metric-band").wait_for(timeout=120000)
        capture(page, "result")
        print(page.locator(".metric-band").inner_text(), flush=True)
        page.locator('[data-open="log"]').click()
        page.locator("#log article").first.wait_for()
        capture(page, "log")
        page.locator("#close").click()
        frame = page.frame_locator("iframe").first
        frame.locator("canvas").first.wait_for()
        print("viewer",frame.locator("body").inner_text()[:460])
        frame.locator('[data-mode="original"]').click()
        assert frame.locator("#btnBoxes").is_disabled()
        frame.locator('[data-mode="compare"]').click()
        frame.locator("#splitHandle").press("ArrowLeft")
        assert int(frame.locator("#splitHandle").get_attribute("aria-valuenow")) < 50
        frame.locator('[data-mode="annotated"]').click()
        frame.locator(".defect-item").last.click()
        assert frame.locator(".defect-item").last.get_attribute("aria-pressed") == "true"
        page.wait_for_timeout(400)
        zoom = frame.locator("#zoomReadout").inner_text()
        assert frame.locator("html").get_attribute("data-pcb-theme") == "light"
        assert page.locator(".coordinates.light").is_visible()
        set_theme(page, "dark")
        assert frame.locator("html").get_attribute("data-pcb-theme") == "dark"
        assert page.locator(".coordinates.light").count() == 0
        assert frame.locator("#zoomReadout").inner_text() == zoom
        capture(page, "dark-result")
        set_theme(page, "light")
        assert frame.locator(".defect-item").last.get_attribute("aria-pressed") == "true"
        assert frame.locator("#zoomReadout").inner_text() == zoom
        frame.locator("#btnFit").click()
        page.locator("iframe").first.scroll_into_view_if_needed()
        capture(page, "viewer")
        page.set_viewport_size({"width":390, "height":850})
        page.locator("#home").scroll_into_view_if_needed()
        capture(page, "mobile-result")
        page.locator("iframe").first.scroll_into_view_if_needed()
        capture(page, "mobile-viewer")
        page.set_viewport_size({"width":1366, "height":900})
        files = page.locator('[data-testid="stDownloadButton"] button')
        for i in range(3):
            with page.expect_download() as downloaded:
                files.nth(i).click()
            path = downloaded.value.path()
            print("report",downloaded.value.suggested_filename, path.stat().st_size)
            assert path.stat().st_size > 0
            if i == 2:
                assert json.loads(path.read_bytes())["inference"]["mode"] == "full_image"
        capture(page, "report")
        pill = page.get_by_role("button", name="CS", exact=True)
        pill.click()
        count = page.locator(".coordinates tbody tr").count()
        assert count > 0
        assert "CS" not in page.locator(".coordinates tbody").inner_text()
        page.locator('.coordinates th[data-key="confidence"] button').click()
        page.locator("#expand").click()
        assert page.locator("dialog[open] .coordinates").is_visible()
        with page.expect_download() as downloaded:
            page.locator("#csv").click()
        assert len(downloaded.value.path().read_text(encoding="utf-8-sig").splitlines()) == count + 1
        page.keyboard.press("Escape")
        set_theme(page, "dark")
        assert page.locator(".coordinates tbody tr").count() == count
        assert page.locator('.coordinates th[aria-sort]').get_attribute("data-key") == "confidence"
        set_theme(page, "light")
        assert page.locator(".metric-band").is_visible()
        page.locator("#remove").click()
        page.locator("#drop").wait_for()
        with page.expect_file_chooser() as chooser:
            page.locator("#drop").click()
        chooser.value.set_files(str(SAMPLE))
        page.locator("#run").wait_for()
        capture(page, "preview")
        page.locator("#tiled").click()
        page.wait_for_timeout(950)
        page.locator("#run").click()
        page.locator(".metric-band").wait_for(timeout=30000)
        capture(page, "tiled")
        page.locator("#edit").click()
        page.locator("#conf").press("End")
        page.locator(".metric-band").wait_for(state="hidden")
        page.locator("#run").click()
        page.locator(".pass-notice").wait_for(timeout=30000)
        page.locator("#remove").click()
        page.locator("#drop").wait_for()
        page.locator("#drop").evaluate("""async (drop) => {
            const res = await fetch(drop.getRootNode().querySelector('.sample img').src);
            const files = new DataTransfer();
            files.items.add(new File([await res.blob()],'dropped.jpg',{type:'image/jpeg'}));
            drop.dispatchEvent(new DragEvent('drop', {bubbles:true,dataTransfer:files}));
        }""")
        page.locator("#run").wait_for()
        assert page.locator("#name").inner_text() == "dropped.jpg"
        with page.expect_file_chooser() as chooser:
            page.locator("#replace").click()
        chooser.value.set_files({"name":"bad.png","mimeType":"image/png","buffer":b"not an image"})
        page.locator("#notice.error").wait_for()
        assert page.locator("#run").is_disabled()
        page.locator("#remove").click()
        page.locator("#drop").wait_for()
        page.emulate_media(reduced_motion="reduce")
        set_theme(page, "dark")
        set_theme(page, "light")
        assert page.locator(".laser").evaluate("e=>getComputedStyle(e).animationName") == "none"
        assert not errors, errors
        print("Done.", flush=True)
    except Exception:
        print(page.locator("body").inner_text()[:1800])
        page.screenshot(path=OUT / "failure.png", animations="disabled")
        raise
    finally:
        page.close()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("PCB_BROWSER", "msedge"), headless=True)
        run(browser)
        browser.close()
