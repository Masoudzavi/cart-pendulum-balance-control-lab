"""Builds the static pages in site/ from content/. Numbers come from site/data, never typed by hand.

Usage: python scripts/build_site.py [output-folder]
"""
import html
import json
import math
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTENT = ROOT / "content"
DATA = ROOT / "site" / "data"
NAV = [("learn", "Learn"), ("labs", "Labs"), ("gallery", "Gallery"), ("research", "Research"),
       ("reference", "Reference"), ("method", "Method")]
LABS = [
    ("mechanics", "Mechanics and open loop", "Push the cart, release the pole, follow the energy.", ["pushing", "mechanics"]),
    ("linear", "State space and zeros", "Where the linear model holds, what the zeros are, what the sensors see.", ["linearisation", "structure", "sensors"]),
    ("controllers", "Controller synthesis and tracking", "Pole placement and LQR on the same step.", ["placement", "comparison", "tracking"]),
    ("limits", "Constraints and the nonlinear map", "Force limit, rail length and initial lean.", ["limits"]),
    ("estimation", "Estimation and perturbation", "Noisy sensors, an observer, pushes and mismatch.", ["estimator", "perturbation"]),
    ("frequency", "Frequency response and output geometry", "Zeros move when the measured point moves.", ["geometry", "structure"]),
    ("angle-only", "Angle-only feedback", "The pole stands up while the cart leaves.", ["paradox"]),
]


def read(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def values() -> dict:
    """Every number the pages quote, formatted once."""
    out = {}
    bench = {r["label"]: r["metrics"] for r in read("benchmark")["runs"]}
    for key, label in (("pp", "N PP"), ("r001", "N LQR R=0.01"), ("r009", "N LQR R=0.09"), ("r01", "N LQR R=0.1"), ("r02", "N LQR R=0.2"), ("hpp", "H PP"), ("cpp", "C PP")):
        m = bench[label]
        out[f"{key}.settle"] = f"{m['settling_2pct_s']:.2f}"
        out[f"{key}.peak"] = f"{m['peak_force_N']:.3f}"
        out[f"{key}.overshoot"] = f"{m['overshoot_pct']:.2f}"
        out[f"{key}.rise"] = f"{m['rise_10_90_s']:.2f}"
    stress = read("stress")
    runs = {r["label"]: r["metrics"] for r in stress["runs"]}
    out["stress.count"] = str(len(runs))
    pp = runs["PP | 5 deg | 100 N"]
    out["rail.pp.time"], out["rail.pp.command"] = f"{pp['end_s']:.2f}", f"{pp['peak_command_N']:.0f}"
    hard = runs["LQR R=0.1 | 5 deg | 100 N"]
    out["rail.lqr.time"] = f"{hard['end_s']:.2f}"
    for angle, force in stress["reversal_force_N"].items():
        out[f"reversal.{float(angle):.0f}"] = f"{force:.1f}"
    out["sweep.count"] = str(len(read("threshold_sweep")["rows"]))
    lab = read("lab")
    pole = max(p[0] for p in lab["open_loop_poles"])
    zero = max(z[0] for z in lab["tf"]["position"]["zeros"])
    out.update({"pole": f"{pole:.6f}", "zero": f"{zero:.6f}", "doubling": f"{math.log(2) / pole:.3f}",
                "slowpole": f"{-sorted(p[0] for p in lab['open_loop_poles'])[1]:.5f}",
                "hslowpole": f"{-sorted(p[0] for p in lab['historical_poles'])[1]:.5f}",
                "bound": f"{lab['sensitivity_bound']:.3f}"})
    placements = lab["placement_checks"]
    for key, row in (("base", placements[0]), ("slow", placements[1]), ("fast", placements[2])):
        out[f"place.{key}.settle"] = f"{row['settling_2pct_s']:.1f}"
        out[f"place.{key}.force"] = f"{row['peak_force_N']:.1f}"
        out[f"place.{key}.over"] = f"{row['overshoot_pct']:.0f}"
        out[f"place.{key}.mass"] = f"{row['mass_limit']:.2f}"
    sampling = read("sampling")["critical_period_s"]
    out["period.pp"], out["period.r001"], out["period.r01"] = (f"{sampling[n]:.3f}" for n in ("PP", "LQR R=0.01", "LQR R=0.1"))
    mismatch = {(r["controller"], r["parameter"]): r for r in read("mismatch")["rows"]}
    out["mismatch.pp.m"] = f"{(mismatch[('PP', 'm')]['upper_factor'] - 1) * 100:.0f}"
    out["mismatch.lqr.m"] = f"{mismatch[('LQR R=0.01', 'm')]['upper_factor']:.2f}"
    estimation = {r["label"]: r["metrics"] for r in read("estimation")["runs"]}
    out["noise.both"] = f"{estimation['observer, sensor noise']['rms_force_N']:.1f}"
    out["noise.single"] = f"{estimation['position sensor only, noise']['rms_force_N']:.1f}"
    for key, label in (("zero", "observer, no noise"), ("true", "observer, no noise, estimate started at the true angle")):
        out[f"start.{key}.cart"] = f"{estimation[label]['max_cart_m']:.2f}"
        out[f"start.{key}.force"] = f"{estimation[label]['peak_force_N']:.0f}"
    angle = {r["label"]: r["metrics"] for r in read("angle_only")["runs"]}
    out["paradox.p"] = f"{angle['ideal unlimited']['final_state'][0]:.2f}".replace("-", "−")
    out["paradox.v"] = f"{angle['ideal unlimited']['final_state'][2]:.2f}".replace("-", "−")
    out["paradox.force"] = f"{angle['ideal unlimited']['peak_command_N']:.1f}"
    out["paradox.railtime"] = f"{angle['rail bounded']['end_s']:.2f}"
    out["paradox.capped.time"] = f"{angle['rail and 150 N bounded']['end_s']:.2f}"
    out["mark.slow"] = f"{-sorted(p[0] for p in lab['open_loop_poles'])[1]:.3g}"
    out["mark.pole"], out["mark.zero"] = f"{pole:.3g}", f"{zero:.3g}"
    return out


def fill(text: str, table: dict) -> str:
    def swap(match):
        return table[match.group(1)]  # an unknown name stops the build

    return re.sub(r"\{\{([a-z0-9._]+)\}\}", swap, text)


class Math_:
    """Collects TeX from all pages and renders it with one call."""

    pattern = re.compile(r"\$\$(.+?)\$\$|\$(.+?)\$", re.S)

    def __init__(self):
        self.items = []

    def hold(self, text):
        def swap(match):
            display = match.group(1) is not None
            self.items.append([match.group(1) or match.group(2), display])
            return f"\x00{len(self.items) - 1}\x00"

        return self.pattern.sub(swap, text)

    def render(self, pages: dict):
        done = subprocess.run(["node", str(ROOT / "scripts" / "render_math.mjs")], input=json.dumps(self.items),
                              capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            raise RuntimeError(done.stderr[-2000:])
        rendered = json.loads(done.stdout)
        return {path: re.sub("\x00(\\d+)\x00", lambda m: rendered[int(m.group(1))], text) for path, text in pages.items()}


def shell(path: str, title: str, description: str, body: str, math: bool) -> str:
    depth = path.count("/")
    root = "../" * depth
    section = path.split("/")[0]
    current = ' aria-current="page"'
    nav = "".join(f'<a href="{root}{key}/index.html"{current if key == section else ""}>{label}</a>' for key, label in NAV)
    katex = f'<link rel="stylesheet" href="{root}assets/vendor/katex/katex.min.css">\n' if math else ""
    scripted = "data-experiment" in body
    module = f'<script type="module" src="{root}assets/js/page.js"></script>\n' if scripted else ""
    noscript = "<noscript><p class=\"note\">The experiments need JavaScript. The text, figures and data files work without it.</p></noscript>\n" if scripted else ""
    name = "Balance Control Lab"
    full = name if title == name else f"{title} · {name}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(full)}</title>
<meta name="description" content="{html.escape(description)}">
<link rel="icon" href="data:,">
<link rel="stylesheet" href="{root}assets/css/site.css">
{katex}<script src="{root}assets/js/theme.js"></script>
{module}</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap"><a class="brand" href="{root}index.html">Balance Control Lab</a>
<nav aria-label="Sections">{nav}<button type="button" id="theme" hidden>Theme</button></nav></div></header>
<main id="main" class="wrap" tabindex="-1">
{noscript}{body}
</main>
<footer><div class="wrap"><p>Independent engineering project by Masoud Esmaeili, 2026, extending the original 2025 study. All results are numerical simulation; nothing here was measured on hardware.</p></div></footer>
</body>
</html>
"""


def front_matter(text: str):
    match = re.match(r"<!--\n(.*?)\n-->\n", text, re.S)
    meta = dict(line.split(": ", 1) for line in match.group(1).splitlines())
    return meta, text[match.end():]


def lessons():
    out = []
    for path in sorted((CONTENT / "lessons").glob("*.html")):
        meta, body = front_matter(path.read_text(encoding="utf-8"))
        out.append((path.stem, meta, body))
    return out


def lesson_pages():
    items = lessons()
    pages = {}
    for index, (stem, meta, body) in enumerate(items):
        number = index + 1
        previous = f'<a class="action" href="{items[index - 1][0]}.html">← {index}. {items[index - 1][1]["title"]}</a>' if index else "<span></span>"
        following = (f'<a class="action primary" href="{items[index + 1][0]}.html">{number + 1}. {items[index + 1][1]["title"]} →</a>'
                     if index + 1 < len(items) else '<a class="action primary" href="../labs/index.html">Open the laboratories →</a>')
        head = (f'<p class="crumbs"><a href="index.html">Learn</a> / Lesson {number} of {len(items)}</p>\n'
                f'<article class="prose">\n<h1>{meta["title"]}</h1>\n<p class="lede">{meta["question"]}</p>\n')
        lab = dict((key, title) for key, title, _, _ in LABS)[meta["lab"]]
        tail = (f'<p>Go further in the laboratory: <a href="../labs/{meta["lab"]}.html">{lab}</a>.</p>\n'
                f'</article>\n<nav class="pager" aria-label="Lessons">{previous}{following}</nav>')
        pages[f"learn/{stem}.html"] = (meta["title"], meta["question"], head + body + tail)
    parts = [("The falling system", 1, 4), ("Input, output, sensors", 5, 6), ("Two design methods", 7, 8),
             ("Limits and uncertainty", 9, 12), ("Beyond, and judgement", 13, 14)]
    row = lambda stem, meta: f'<li><a href="{stem}.html">{meta["title"]}</a><br><span class="lede">{meta["question"]}</span></li>'
    rows = "".join(f'<h2>{name}</h2><ol class="toc" start="{first}">{"".join(row(s, m) for s, m, _ in items[first - 1:last])}</ol>' for name, first, last in parts)
    pages["learn/index.html"] = ("Learn", "Fourteen lessons from a falling pole to a design review.",
                                 f'<h1>Fourteen lessons</h1><p class="lede">Each one asks for a prediction, derives the model it needs and lets you test it. Read them in order, or jump to a question.</p>{rows}')
    return pages


def lab_pages():
    pages, cards = {}, []
    for key, title, summary, experiments in LABS:
        cards.append(f'<div class="card"><h3><a href="{key}.html">{title}</a></h3><p>{summary}</p></div>')
        intro = (CONTENT / "pages" / f"lab-{key}.html").read_text(encoding="utf-8")
        blocks = []
        for name in experiments:
            extra = f'\n<h2>Stored results, {{{{stress.count}}}} runs</h2>\n<p>Green border: recovered. Dashed red: stopped at a limit. Choose a cell to load it above.</p>\n<div data-map-for="xp-{name}"></div>\n<h2 id="sweep">Fine sweep, {{{{sweep.count}}}} runs</h2>\n<p>Initial angle against force limit on a ±2.5 m rail. R recovered, T stopped at the rail, A stopped at the angle boundary, with the terminal time in seconds. Faded cells have less force than is needed to reverse the fall. Sampled cases only: nothing is implied between cells.</p>\n<div data-sweep-for="xp-{name}"></div>' if name == "limits" else ""
            heading = (CONTENT / "pages" / "experiment-titles.json")
            label = json.loads(heading.read_text(encoding="utf-8"))[name]
            host = 'data-experiment="manual" data-mode="lab"' if name == "pushing" else f'data-experiment="{name}"'
            blocks.append(f'<h2>{label}</h2>\n<div id="xp-{name}" {host}></div>{extra}')
        pages[f"labs/{key}.html"] = (title, summary, f'<p class="crumbs"><a href="index.html">Labs</a> / {title}</p>\n<h1>{title}</h1>\n{intro}\n' + "\n".join(blocks))
    pages["labs/index.html"] = ("Labs", "Seven laboratories running the model in your browser.",
                                f'<h1>Seven laboratories</h1><p class="lede">The model runs in your browser. Every run has an identifier and can be downloaded with its configuration.</p><h2>Choose a question</h2><div class="grid">{"".join(cards)}</div>')
    return pages


NUMBERS = {f"eq-{name}": f"E{i}" for i, name in enumerate(
    ("motion", "energy", "linear", "transfer", "feedback", "lqr", "limits", "observer", "output", "angle"), 1)}


def gallery_page():
    figures = json.loads((ROOT / "site" / "assets" / "figures" / "figures.json").read_text(encoding="utf-8"))
    blocks = []
    for number, f in enumerate(figures, 1):
        base = f"../assets/figures/{f['id']}"
        links = " · ".join(f'<a href="../data/{name}">{name}</a>' for name in f["data"])
        runs_used = f["run_ids"] or f["simulation_ids"]
        ids = f"Runs: <code>{', '.join(runs_used)}</code>. " if runs_used else ""
        equations = ", ".join(f'<a href="../reference/index.html#{e}">{NUMBERS[e]}</a>' for e in f["equations"])
        source = f'<p>Equations {equations}. {f["method"]} Plotted numbers <code>{f["dataset_id"]}</code>. <a href="{base}.provenance.json">Parameters and configuration</a>.</p>'
        blocks.append(
            f'<figure id="{f["id"]}"><a href="{base}.png" aria-label="Open figure {number} at full size"><img class="only-dark" src="{base}-dark.svg" alt="{html.escape(f["alt"])}" loading="lazy" width="{f["width"]}" height="{f["height"]}">'
            f'<img class="only-light" src="{base}-light.svg" alt="{html.escape(f["alt"])}" loading="lazy" width="{f["width"]}" height="{f["height"]}"></a>'
            f'<figcaption><p><strong>{number}. {f["title"]}.</strong> {f["caption"]}</p><p><em>Limitation:</em> {f["limitation"]}</p>'
            f'{source}'
            f'<p>Evidence {f["tier"]}. {ids}<a href="{base}.png">PNG</a> · <a href="{base}-dark.svg">SVG</a> · <a href="{base}.csv">plotted numbers</a>{" · " + links if links else ""}</p></figcaption></figure>')
    return ("Gallery", "Sixteen reproducible figures with their data.",
            f'<h1>Sixteen figures</h1><p class="lede">Drawn by <code>scripts/render_figures.py</code> from the model and the stored runs, in the order of the argument.</p>\n' + "\n".join(blocks))


def pages() -> dict:
    out = {}
    titles = {"index.html": ("home", "Balance Control Lab", "Explore how a cart and pendulum is balanced, and where the designs stop working."),
              "research/index.html": ("research", "Research summary", "Question, method, results and what they do not show."),
              "reference/index.html": ("reference", "Reference", "Equations, symbols, metrics, glossary and citations."),
              "method/index.html": ("method", "Method and data", "Solvers, reproducibility, data files and checks.")}
    for path, (stem, title, description) in titles.items():
        out[path] = (title, description, (CONTENT / "pages" / f"{stem}.html").read_text(encoding="utf-8"))
    out.update(lesson_pages())
    out.update(lab_pages())
    out["gallery/index.html"] = gallery_page()
    return out


def build(folder: Path) -> list:
    table, math = values(), Math_()
    drafts, has_math = {}, {}
    for path, (title, description, body) in pages().items():
        held = math.hold(fill(body, table))
        has_math[path] = "\x00" in held
        drafts[path] = shell(path, title, fill(description, table), held, has_math[path])
    for path, text in math.render(drafts).items():
        target = folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
    return sorted(drafts)


if __name__ == "__main__":
    built = build(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site")
    print(f"{len(built)} pages")
