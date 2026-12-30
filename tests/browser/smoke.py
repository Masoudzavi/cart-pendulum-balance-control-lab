"""Opens every built page in a real browser at three widths and both themes.

Needs Playwright (pip install playwright) and an installed Edge or Chrome; set SITE_BROWSER=firefox to use
Playwright's Firefox instead (python -m playwright install firefox).
Usage: python tests/browser/smoke.py [screenshot-folder]
"""
import functools
import json
import math
import os
import tempfile
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

SITE = Path(__file__).resolve().parents[2] / "site"
WIDTHS = (390, 768, 1440)
CHECKS = """() => {
  const visible = (e) => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0; };
  const controls = [...document.querySelectorAll('button, select, summary, input:not([type=checkbox]), a.action, .top a')].filter(visible);
  return {
    overflow: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    small: controls.filter((e) => e.getBoundingClientRect().height < 43.5).map((e) => `${e.tagName} ${e.textContent.trim().slice(0, 30)} ${e.getBoundingClientRect().height}`),
    images: [...document.images].filter((i) => visible(i) && i.complete && !i.naturalWidth).map((i) => i.src),
    unlabelled: [...document.querySelectorAll('input, select')].filter((e) => !e.labels.length && !e.getAttribute('aria-label')).length,
    rawMath: /\\$\\$|\\\\frac|\\\\theta/.test([...document.querySelectorAll('main p, main li, main h2')].filter((e) => !e.querySelector('.katex')).map((e) => e.textContent).join(' ')),
    failed: [...document.querySelectorAll('[data-experiment]')].filter((e) => !e.querySelector('.xp-body')?.children.length || e.querySelector('[role=alert]')).map((e) => e.id),
    h1: document.querySelectorAll('h1').length,
  };
}"""


class Server(ThreadingHTTPServer):
    # The default queue of 5 can refuse connections when a page asks for many files at once.
    request_queue_size = 128


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main(shots: Path | None):
    server = Server(("127.0.0.1", 0), functools.partial(Quiet, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    pages = sorted(p.relative_to(SITE).as_posix() for p in SITE.rglob("*.html"))
    problems, visits = [], 0
    with sync_playwright() as play:
        if os.environ.get("SITE_BROWSER") == "firefox":
            browser = play.firefox.launch()
        else:
            try:
                browser = play.chromium.launch(channel="msedge")
            except Exception:
                browser = play.chromium.launch(channel="chrome")
        print(f"{browser.browser_type.name} {browser.version}")
        for width in WIDTHS:
            for theme in ("dark", "light"):
                context = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=theme)
                page = context.new_page()
                errors = []
                page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.on("response", lambda r: errors.append(f"{r.status} {r.url}") if r.status >= 400 else None)
                page.on("request", lambda r: errors.append(f"external request {r.url}") if not r.url.startswith((base, "data:", "blob:")) else None)
                for name in pages:
                    errors.clear()
                    page.goto(base + name, wait_until="networkidle")
                    page.evaluate("() => Promise.all([...document.images].map((i) => { i.loading = 'eager'; return i.complete ? 0 : new Promise((r) => { i.onload = i.onerror = r; }); }))")
                    result = page.evaluate(CHECKS)
                    visits += 1
                    where = f"{name} @ {width} {theme}"
                    problems += [f"{where}: {e}" for e in errors]
                    if result["overflow"] > 0:
                        problems.append(f"{where}: horizontal overflow {result['overflow']} px")
                    for key in ("small", "images", "failed"):
                        if result[key]:
                            problems.append(f"{where}: {key} {result[key][:4]}")
                    if result["unlabelled"] or result["rawMath"] or result["h1"] != 1:
                        problems.append(f"{where}: unlabelled={result['unlabelled']} rawMath={result['rawMath']} h1={result['h1']}")
                    if shots and width in (390, 1440) and name in ("index.html", "labs/limits.html", "labs/estimation.html", "learn/05-zeros.html", "learn/12-nonminimum.html", "gallery/index.html"):
                        shots.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=shots / f"{name.replace('/', '-')[:-5]}-{width}-{theme}.png", full_page=True)
                context.close()
        problems += interactions(browser, base)
        problems += new_features(browser, base)
        problems += downloads(browser, base, pages)
        if browser.browser_type.name == "chromium":
            problems += zoomed(play, base, pages, shots)
        browser.close()
    server.shutdown()
    for problem in problems[:60]:
        print(problem)
    print(f"{len(pages)} pages, {visits} visits, {len(problems)} problem(s)")
    return 1 if problems else 0


def interactions(browser, base):
    """Operates the controls the way a reader would."""
    problems = []
    page = browser.new_page(viewport={"width": 1440, "height": 900}, accept_downloads=True)
    page.on("pageerror", lambda e: problems.append(f"interaction: {e}"))

    def expect(condition, message):
        if not condition:
            problems.append(f"interaction: {message}")

    page.goto(base + "labs/limits.html", wait_until="networkidle")
    xp = page.locator("#xp-limits")
    run_id = lambda: xp.locator("p.xp-status.num").inner_text()
    before = run_id()
    xp.locator("#xp-limits-cap").focus()
    page.keyboard.press("ArrowRight")
    page.wait_for_timeout(500)
    expect(run_id() != before, "keyboard change of the force limit did not recompute")
    page.get_by_role("button", name="LQR R=0.1, 5 degrees, 200 newtons", exact=False).click()
    page.wait_for_timeout(300)
    expect(xp.locator("#xp-limits-first").input_value() == "LQR R=0.1" and xp.locator("#xp-limits-cap").input_value() == "200", "map cell did not load its case")
    slider = xp.get_by_label("Time in seconds")
    slider.focus()
    page.keyboard.press("Home")
    start = xp.locator(".lane-head span").first.inner_text()
    xp.get_by_role("button", name="Play").click()
    page.wait_for_timeout(600)
    xp.get_by_role("button", name="Pause").click()
    expect(xp.locator(".lane-head span").first.inner_text() != start, "playback did not move")
    page.keyboard.press("End")
    for kind in ("JSON", "CSV"):
        with page.expect_download() as info:
            xp.get_by_role("button", name=f"{kind}: A:", exact=False).click()
        text = Path(info.value.path()).read_text(encoding="utf-8")
        expect("web-" in text and len(text) > 1000, f"{kind} download is empty")
    xp.get_by_role("button", name="Reset").click()
    page.wait_for_timeout(300)
    expect(xp.locator("#xp-limits-cap").input_value() == "100", "reset did not restore the default")

    page.goto(base + "learn/01-falling.html", wait_until="networkidle")
    status = page.locator("#xp-manual .xp-status")
    page.get_by_role("button", name="Start", exact=True).click()
    page.wait_for_selector("#xp-manual .xp-status:has-text('passed 30')", timeout=15000)
    expect("passed 30" in status.inner_text(), f"unaided pole should fall, got: {status.inner_text()}")
    page.get_by_role("button", name="Scripted demonstration").click()
    page.wait_for_timeout(2000)
    expect("Scripted controller" in status.inner_text(), "scripted demonstration did not run")
    page.get_by_role("button", name="Stop and reset").click()
    expect("Ready" in status.inner_text(), "manual reset failed")

    page.goto(base + "index.html", wait_until="networkidle")
    theme = lambda: page.evaluate("document.documentElement.dataset.theme")
    first = theme()
    page.locator("#theme").click()
    page.reload(wait_until="networkidle")
    expect(theme() != first, "theme choice was not kept")
    page.keyboard.press("Tab")
    expect(page.evaluate("document.activeElement.className") == "skip", "first Tab is not the skip link")

    context = browser.new_context(reduced_motion="reduce")
    still = context.new_page()
    still.goto(base + "labs/limits.html", wait_until="networkidle")
    expect(still.locator("#xp-limits").get_by_role("button", name="Play").is_disabled(), "play is enabled under reduced motion")
    context.close()

    # 200 % zoom of a 1280 px window is a 640 px layout
    zoomed = browser.new_page(viewport={"width": 640, "height": 450})
    for name in ("index.html", "labs/estimation.html", "learn/08-lqr.html", "reference/index.html"):
        zoomed.goto(base + name, wait_until="networkidle")
        over = zoomed.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        expect(over <= 0, f"{name} overflows by {over} px at 200 % zoom")
    return problems


def new_features(browser, base):
    problems = []
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    page.on("pageerror", lambda e: problems.append(f"new features: {e}"))

    def expect(condition, message):
        if not condition:
            problems.append(f"new features: {message}")

    page.goto(base + "labs/mechanics.html", wait_until="networkidle")
    push = page.locator("#xp-pushing")
    readout = lambda: push.locator(".readout").inner_text()
    start = readout()
    push.get_by_role("button", name="Step 0.1 s, push right").click()
    expect("t 0.1 s" in readout() and "F 150 N" in readout(), f"step button: {readout()}")
    push.get_by_role("button", name="Stop and reset").click()
    expect(readout() == start, "reset after stepping")
    push.get_by_role("button", name="Start", exact=True).click()
    hold = push.get_by_role("button", name="Hold to push right", exact=False)
    hold.focus()
    page.keyboard.down("Space")
    page.wait_for_timeout(600)
    expect("F 150 N" in readout() and hold.get_attribute("aria-pressed") == "true", f"holding Space: {readout()}")
    page.keyboard.up("Space")
    page.wait_for_timeout(200)
    expect("F 0 N" in readout(), f"release: {readout()}")
    box = hold.bounding_box()
    page.mouse.move(box["x"] + 10, box["y"] + 10)
    page.mouse.down()
    page.wait_for_timeout(300)
    expect("F 150 N" in readout(), "holding the pointer")
    page.mouse.up()
    charts = page.locator("#xp-mechanics .chart figcaption").all_inner_texts()
    expect(sum("split into modes" in c for c in charts) == 2, f"mode overlay missing: {charts}")

    page.goto(base + "learn/07-placement.html", wait_until="networkidle")
    place = page.locator("#xp-placement")
    before = place.locator("table").first.inner_text()
    place.locator("#xp-placement-s1").focus()
    page.keyboard.press("End")
    page.wait_for_timeout(500)
    after = place.locator("table").first.inner_text()
    expect(after != before and "-3" in after, f"moving a pole did not change the gain table: {after[:80]}")

    page.goto(base + "learn/12-nonminimum.html", wait_until="networkidle")
    page.locator("#xp-geometry-r").focus()
    page.keyboard.press("Home")  # r = 0, the cart itself
    page.wait_for_timeout(500)
    drawn = page.evaluate("[...document.querySelectorAll('#xp-geometry svg text')].map((t) => t.textContent)")
    expect(all(label in drawn for label in ("p 2.68", "p 0.00111", "z 2.09")), f"frequency labels missing: {drawn[:30]}")
    clipped = page.evaluate("""() => [...document.querySelectorAll('#xp-geometry svg')].flatMap((s) => {
      const box = s.getBoundingClientRect();
      return [...s.querySelectorAll('text')].filter((t) => /^[pz] /.test(t.textContent)).filter((t) => {
        const r = t.getBoundingClientRect(); return r.left < box.left - 1 || r.right > box.right + 1; }).map((t) => t.textContent); })""")
    expect(not clipped, f"labels cut off: {clipped}")

    # damping changes the poles shown, not only the zeros
    poles = lambda: page.locator("#xp-geometry tr:has(td:text-is('Poles (1/s)')) td").nth(1).inner_text()
    nominal_poles = poles()
    page.locator("select#xp-geometry-damping").select_option("1000")
    page.wait_for_timeout(500)
    expect("2.68" in nominal_poles and "2.73" in poles() and "2.64" in poles(), f"poles with damping: {nominal_poles} / {poles()}")

    page.goto(base + "labs/controllers.html", wait_until="networkidle")
    compare = page.locator("#xp-comparison")
    compare.locator("#xp-comparison-push").focus()
    page.keyboard.press("End")
    compare.locator("#xp-comparison-horizon").focus()
    page.keyboard.press("Home")  # 20 s: the push at 30 s is never applied
    page.wait_for_timeout(500)
    expect("never applied" in compare.locator(".xp-status").first.inner_text(), "unapplied push is not reported")
    place = page.locator("#xp-placement")
    for name in ("w1", "w2"):
        place.locator(f"#xp-placement-{name}").focus()
        page.keyboard.press("Home")
    for name in ("s1", "s2"):
        place.locator(f"#xp-placement-{name}").evaluate("(e) => { e.value = 0.5; e.dispatchEvent(new Event('input')); }")
    page.wait_for_timeout(500)
    expect("repeated" in place.locator(".xp-status").first.inner_text(), "repeated poles are not flagged")

    page.goto(base + "learn/13-angle-only.html", wait_until="networkidle")
    paradox = page.locator("#xp-paradox")
    paradox.locator("select#xp-paradox-rail").select_option("2.5")
    paradox.locator("select#xp-paradox-cap").select_option("150")
    page.wait_for_timeout(500)
    text = paradox.inner_text()
    expect("lost its authority" in text and "Force applied by the actuator" in text and "Force the law commands" in text,
           "capped angle-only run does not explain itself")

    page.goto(base + "learn/02-dynamics.html", wait_until="networkidle")
    diagram = page.locator("#xp-equilibrium")
    for name, words in (("Upright", "unstable equilibrium"), ("Hanging", "stable equilibrium"), ("Horizontal", "not an equilibrium")):
        diagram.get_by_role("button", name=name, exact=True).click()
        expect(words in diagram.locator("p[role=status]").inner_text(), f"equilibrium {name}")

    page.goto(base + "labs/limits.html", wait_until="networkidle")
    # the run that stopped at the rail has its cart centre on the drawn limit
    offset = page.evaluate("""() => {
      const lane = document.querySelector('#xp-limits .lane svg');
      const limit = Math.min(...[...lane.querySelectorAll('line[stroke="var(--bad)"]')].map((l) => +l.getAttribute('x1')));
      return +lane.querySelector('g').getAttribute('transform').match(/translate\\(([-\\d.]+)/)[1] - limit;
    }""")
    expect(abs(offset) < 0.5, f"cart centre is {offset} units from the limit at the stop")

    sweep = page.locator("[data-sweep-for]")
    expect(sweep.locator("tbody button").count() == 100, "100 cells per controller")
    seen = 0
    for name in ("PP", "LQR R=0.01", "LQR R=0.1"):
        sweep.locator("select").select_option(name)
        seen += sweep.locator("tbody button").count()
    expect(seen == 300, f"{seen} sweep cells")
    first = sweep.locator("tbody button").first
    first.focus()
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowRight")
    expect("9 degrees, 40 newtons" in page.evaluate("document.activeElement.getAttribute('aria-label')"), "arrow keys in the sweep grid")
    page.keyboard.press("Enter")
    detail = sweep.locator("[role=status]").inner_text()
    expect("9°, 40 N" in detail and "Terminal time" in detail, f"sweep detail: {detail}")
    sweep.get_by_role("button", name="Run this case", exact=False).click()
    page.wait_for_timeout(300)
    xp = page.locator("#xp-limits")
    expect([xp.locator(f"#xp-limits-{k}").input_value() for k in ("theta", "cap", "first")] == ["9", "40", "LQR R=0.1"], "sweep cell did not load")
    page.close()
    return problems


def zoomed(play, base, pages, shots):
    """Every page under the browser's own 200 % zoom, set through its zoom preference (Edge or Chrome)."""
    problems = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        (Path(profile) / "Default").mkdir()
        level = {"partition": {"default_zoom_level": {"x": math.log(2) / math.log(1.2)}}}
        (Path(profile) / "Default" / "Preferences").write_text(json.dumps(level), encoding="utf-8")
        try:
            context = play.chromium.launch_persistent_context(profile, channel="msedge", no_viewport=True, args=["--window-size=1280,900"])
        except Exception:
            context = play.chromium.launch_persistent_context(profile, channel="chrome", no_viewport=True, args=["--window-size=1280,900"])
        page = context.new_page()
        page.on("pageerror", lambda e: problems.append(f"200 % zoom: {e}"))
        for name in pages:
            page.goto(base + name, wait_until="networkidle")
            width, ratio = page.evaluate("[innerWidth, devicePixelRatio]")
            if ratio != 2 or width > 660:
                problems.append(f"200 % zoom was not applied: width {width}, ratio {ratio}")
                break
            result = page.evaluate(CHECKS)
            if result["overflow"] > 0:
                problems.append(f"{name} at 200 % zoom: overflows by {result['overflow']} px")
            for key in ("small", "failed"):
                if result[key]:
                    problems.append(f"{name} at 200 % zoom: {key} {result[key][:3]}")
            if shots and name in ("labs/controllers.html", "learn/12-nonminimum.html", "learn/13-angle-only.html"):
                shots.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=shots / f"zoom200-{name.replace('/', '-')[:-5]}.png", full_page=True)
        context.close()
    print(f"{len(pages)} pages at 200 % browser zoom")
    return problems


def downloads(browser, base, pages):
    """Every JSON and CSV button of every experiment: complete, consistent with each other, exact at the end."""
    problems, count = [], 0
    page = browser.new_page(viewport={"width": 1280, "height": 900}, accept_downloads=True)
    for name in pages:
        page.goto(base + name, wait_until="networkidle")
        buttons = page.locator(".xp .stage-buttons button", has_text="JSON:")
        for index in range(buttons.count()):
            files = []
            for button in (buttons.nth(index), buttons.nth(index).locator("xpath=following-sibling::button[1]")):
                with page.expect_download() as info:
                    button.click()
                files.append(Path(info.value.path()).read_text(encoding="utf-8"))
                count += 1
            data = json.loads(files[0])
            rows = files[1].strip().splitlines()[2:]
            last = [float(v) for v in rows[-1].split(",")]
            end = data["trace"][-1]
            ok = (
                {"run_id", "plant", "controller", "options", "solver", "terminal", "metrics", "trace"} <= data.keys()
                and len(rows) == len(data["trace"])
                and data["terminal"]["t_s"] == end["t"] == last[0]
                and last[1:5] == end["x"]
                and data["metrics"]["end_s"] == end["t"]
                and data["metrics"]["final_state"] == end["x"]
                and data["run_id"] in files[1].splitlines()[0]
            )
            if not ok:
                problems.append(f"download: {name} #{index}")
    page.close()
    print(f"{count} downloaded files checked")
    return problems


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]) if len(sys.argv) > 1 else None))
