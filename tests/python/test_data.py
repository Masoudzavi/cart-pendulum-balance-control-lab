"""The committed datasets: integrity, schema, thinning, and the numbers quoted in the documentation."""
import json
import re

import numpy as np
import pytest

from cartpendulum import experiments as E
from cartpendulum import export
from cartpendulum.config import ROOT

DATA = ROOT / "site" / "data"
RUN_STUDIES = ["benchmark", "stress", "angle_only", "disturbance", "sampling", "estimation"]


def load(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def runs(study):
    return {r["label"]: r for r in load(study)["runs"]}


def test_manifest_matches_every_file():
    listing = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    assert listing == export.manifest(DATA)


@pytest.mark.parametrize("study", RUN_STUDIES)
def test_every_run_carries_its_configuration(study):
    for run in load(study)["runs"]:
        assert {"run_id", "schema_version", "model_version", "metrics_version", "tier", "plant", "controller",
                "options", "settings", "solver", "events", "metrics", "trace"} <= run.keys()
        assert run["tier"] in "HCNX"
        times = run["trace"]["t_s"]
        assert times == sorted(times) and times[0] == 0
        assert times[-1] == pytest.approx(run["metrics"]["end_s"], abs=1e-5)
        assert run["events"] == [{"type": run["metrics"]["reason"], "t_s": pytest.approx(times[-1], abs=1e-5)}]


def test_thinning_keeps_ends_and_every_extreme():
    trace, _ = E.execute("PP", {"x0": [0, 0.05, 0, 0], "horizon": 20.0})
    cols = export.columns(trace)
    keep = export.keep_indices(cols, len(trace.t))
    assert keep[0] == 0 and keep[-1] == len(trace.t) - 1 and len(keep) < len(trace.t) / 2
    for values in cols.values():
        assert values[keep].max() == values.max() and values[keep].min() == values.min()


def test_stored_numbers_match_a_fresh_run():
    stored = runs("stress")["LQR R=0.1 | 5 deg | 100 N"]
    _, fresh = dict(E.stress())["LQR R=0.1 | 5 deg | 100 N"]
    assert stored["run_id"] == fresh["run_id"]
    assert stored["metrics"]["end_s"] == pytest.approx(fresh["metrics"]["end_s"], rel=1e-5)


def documented():
    """(document, text) pairs: every number quoted in the docs, formatted from the datasets."""
    bench, stress = runs("benchmark"), load("stress")
    by_label = {r["label"]: r for r in stress["runs"]}
    pp, hard, strong = (by_label[k]["metrics"] for k in
                        ("PP | 5 deg | 100 N", "LQR R=0.1 | 5 deg | 100 N", "LQR R=0.1 | 5 deg | 200 N"))
    critical = load("sampling")["critical_period_s"]
    for name, label in (("PP", "N PP"), ("LQR R=0.01", "N LQR R=0.01")):
        m = bench[label]["metrics"]
        yield "ERRATA.md", f"{m['settling_2pct_s']:.2f} s"
        yield "ERRATA.md", f"{m['overshoot_pct']:.2f} %" if name == "PP" else f"{m['settling_2pct_s']:.2f} s"
    yield "ERRATA.md", f"{bench['H PP']['metrics']['peak_force_N']:.3f} N"
    yield "ERRATA.md", f"{bench['C PP']['metrics']['peak_force_N']:.3f} N"
    yield "ERRATA.md", f"{pp['peak_command_N']:.0f} N"
    yield "ERRATA.md", f"{hard['end_s']:.2f} s"
    assert pp["saturation_s"] == 0 and hard["saturation_s"] > 0 and strong["status"] == "recovered"
    for angle in ("2.0", "5.0", "10.0"):
        key = angle if angle in stress["reversal_force_N"] else angle[:-2]
        yield "METHOD.md", f"{stress['reversal_force_N'][key]:.1f} N"
    for value in critical.values():
        yield "METHOD.md", f"{value:.3f} s"


@pytest.mark.parametrize("document, text", list(documented()))
def test_documented_numbers_come_from_the_data(document, text):
    content = (ROOT / "docs" / document).read_text(encoding="utf-8")
    assert re.search(rf"(?<![\d.]){re.escape(text)}", content), f"{text} not found in {document}"
