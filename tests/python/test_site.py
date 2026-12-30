"""The built pages: up to date with their sources, complete, and with every local link resolving."""
import json
import re
import shutil
import sys
from html.parser import HTMLParser

import pytest

from cartpendulum.config import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402

SITE = ROOT / "site"
PAGES = sorted(SITE.rglob("*.html"))


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.links, self.ids, self.headings, self.images, self._heading = [], [], [], [], False
        self.feed(path.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.append(a["id"])
        if tag in ("a", "link") and a.get("href"):
            self.links.append((tag, a["href"]))
        if tag in ("img", "script") and a.get("src"):
            self.links.append((tag, a["src"]))
        if tag == "img":
            self.images.append(a)
        self._heading = tag == "h2"

    def handle_data(self, data):
        if self._heading:
            self.headings.append(data)
            self._heading = False


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.relative_to(SITE).as_posix())
def test_heading_levels_are_not_skipped(path):
    levels = [int(n) for n in re.findall(r"<h([1-6])[ >]", path.read_text(encoding="utf-8"))]
    assert all(b <= a + 1 for a, b in zip(levels, levels[1:])), levels


def test_counts():
    assert len(list((SITE / "learn").glob("[0-9]*.html"))) == 14
    assert len([p for p in (SITE / "labs").glob("*.html") if p.name != "index.html"]) == 7
    assert len(json.loads((SITE / "assets" / "figures" / "figures.json").read_text(encoding="utf-8"))) == 16


@pytest.mark.skipif(not shutil.which("node"), reason="node renders the equations")
def test_committed_pages_match_their_sources(tmp_path):
    built = build_site.build(tmp_path)
    assert built == sorted(p.relative_to(SITE).as_posix() for p in PAGES)
    stale = [name for name in built if (tmp_path / name).read_text(encoding="utf-8") != (SITE / name).read_text(encoding="utf-8")]
    assert not stale, "run python scripts/build_site.py"


@pytest.mark.parametrize("path", PAGES, ids=lambda p: p.relative_to(SITE).as_posix())
def test_page(path):
    page = Page(path)
    assert len(page.ids) == len(set(page.ids))
    for tag, target in page.links:
        if target.startswith(("http://", "https://")):
            assert tag == "a", f"external resource {target}"  # pages load nothing from elsewhere
            continue
        if target.startswith("data:"):
            continue
        assert not target.startswith("/"), f"{target} breaks under a base path"
        file, _, anchor = target.partition("#")
        resolved = (path.parent / file).resolve() if file else path
        assert resolved.is_file(), target
        if anchor and resolved.suffix == ".html":
            assert anchor in Page(resolved).ids, target
    assert all(image.get("alt") for image in page.images)
    assert not re.search(r"\{\{|\x00", path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("path", sorted((SITE / "learn").glob("[0-9]*.html")), ids=lambda p: p.stem)
def test_every_lesson_has_the_teaching_loop(path):
    page = Page(path)
    assert page.headings == ["Predict", "The idea", "The mathematics", "Experiment", "What it shows, and what it does not", "Exercise"]
    text = path.read_text(encoding="utf-8")
    assert "data-experiment" in text and "<details>" in text


def test_every_figure_has_verifiable_provenance():
    import hashlib

    from cartpendulum import experiments as E

    folder = SITE / "assets" / "figures"
    reference = Page(SITE / "reference" / "index.html").ids
    gallery = (SITE / "gallery" / "index.html").read_text(encoding="utf-8")
    for figure in json.loads((folder / "figures.json").read_text(encoding="utf-8")):
        record = json.loads((folder / f"{figure['id']}.provenance.json").read_text(encoding="utf-8"))
        assert record["equations"] and set(record["equations"]) <= set(reference) and record["method"]
        assert record["plant"]["M"] == 10
        data = folder / record["plotted_data"]["file"]
        assert hashlib.sha256(data.read_bytes()).hexdigest() == record["plotted_data"]["sha256"]
        assert f"data-{record['plotted_data']['sha256'][:12]}" in gallery
        for run in record["simulations"]:
            assert run["run_id"] == E.run_id_of(run["config"])


def test_reference_page_names_the_current_metrics_version():
    from cartpendulum import METRICS_VERSION

    assert f"Metrics, version {METRICS_VERSION}<" in (ROOT / "site" / "reference" / "index.html").read_text(encoding="utf-8")


def test_readme_step_table_matches_the_data():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    values = build_site.values()
    for name, key in (("Pole placement", "pp"), ("LQR R = 0.01", "r001"), ("LQR R = 0.2", "r02")):
        assert f"| {name} | {values[key + '.settle']} | {values[key + '.peak']} | {values[key + '.overshoot']} |" in text


def test_readme_findings_match_the_data():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    values = build_site.values()
    for quoted in (values["mismatch.pp.m"] + " %", values["period.pp"] + " s", values["period.r001"] + " s",
                   values["rail.pp.command"], values["paradox.p"].lstrip("−")[:2] + " m"):
        assert quoted.split()[0] in text, quoted
    assert float(values["mismatch.lqr.m"]) > 2
