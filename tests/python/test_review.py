"""Regression tests for statements and behaviour corrected in the Stage 3 review (see docs/review)."""
import math
import sys

import numpy as np
import pytest

from cartpendulum import experiments as E
from cartpendulum import linear, model
from cartpendulum.config import ROOT, nominal
from cartpendulum.simulation import simulate

sys.path.insert(0, str(ROOT / "scripts"))
from cartpendulum.verify import check_run, check_trace, differences  # noqa: E402

P = nominal()
A, B = linear.state_space(P)


def test_the_first_doubling_from_rest_is_slower_than_the_later_ones():
    law = E.controllers.StateFeedback("free", (0, 0, 0, 0), 0.0)
    trace = simulate(law, x0=[0, math.radians(0.1), 0, 0], reference=0.0, horizon=2.0, output_step=0.001)
    times = [trace.t[np.argmax(trace.x[:, 1] >= math.radians(0.1) * 2**k)] for k in range(1, 6)]
    rate = max(np.linalg.eigvals(A).real)
    assert times[0] == pytest.approx(math.acosh(2) / rate, abs=0.005)
    assert np.diff(times)[1:] == pytest.approx(math.log(2) / rate, abs=0.006)


def test_every_design_keeps_a_fast_pair_at_the_mirrored_pole():
    for name, law in E.design().items():
        if name != "PP":
            poles = np.linalg.eigvals(A - np.outer(B, law.K))
            fast = poles[np.abs(poles) > 1]
            assert len(fast) == 2 and np.abs(fast.real + 2.685).max() < 0.005


@pytest.mark.parametrize("angle", [1, 5, 10])
def test_below_the_threshold_force_even_the_largest_push_does_not_reverse_the_fall(angle):
    cap = 0.98 * model.fall_reversal_force(math.radians(angle), P)
    hardest = E.controllers.StateFeedback("push", (0, 0, 0, 0), 1.0)
    trace = simulate(hardest, x0=[0, math.radians(angle), 0, 0], reference=-cap, horizon=20.0, angle_limit=math.radians(30))
    assert trace.reason == "angle limit" and np.all(np.diff(trace.x[:, 1]) >= 0)


def _traces():
    """A fresh full-rate run and the thinned copy that would be stored."""
    from cartpendulum import export

    trace, record = E.execute("PP", {"x0": [0, 0.05, 0, 0], "horizon": 20.0})
    full = export.clean(export.run_entry("case", trace, record, thin=False))
    stored = export.clean(export.run_entry("case", trace, record))
    return stored, full


STORED, FULL = _traces()


def _altered(change):
    trace = {k: list(v) for k, v in STORED["trace"].items()}
    change(trace)
    return check_trace(trace, FULL["trace"])


def _interior(trace):
    """Two interior samples of the angle that are neither extreme."""
    values = trace["theta_rad"]
    ok = [i for i in range(1, len(values) - 1) if values[i] not in (min(values), max(values))]
    return ok[len(ok) // 3], ok[2 * len(ok) // 3]


def test_a_faithful_thinned_trace_is_accepted_even_if_other_samples_were_kept():
    assert _altered(lambda t: None) == [] and check_run(STORED) == []
    extra = sorted(set(STORED["trace"]["t_s"]) | set(FULL["trace"]["t_s"][5::40]))
    index = [FULL["trace"]["t_s"].index(v) for v in extra]
    assert check_trace({k: [v[i] for i in index] for k, v in FULL["trace"].items()}, FULL["trace"]) == []


def test_reordered_values_with_the_same_ends_and_extremes_are_rejected():
    def swap(trace):
        i, j = _interior(trace)
        for name, values in trace.items():
            if name != "t_s":
                values[i], values[j] = values[j], values[i]

    before = STORED["trace"]["theta_rad"]
    trace = {k: list(v) for k, v in STORED["trace"].items()}
    swap(trace)
    after = trace["theta_rad"]
    assert (after[0], after[-1], min(after), max(after)) == (before[0], before[-1], min(before), max(before))
    assert any("theta_rad" in p for p in _altered(swap))


@pytest.mark.parametrize("name, change", [
    ("one altered sample", lambda t: t["p_m"].__setitem__(_interior(t)[0], t["p_m"][_interior(t)[0]] + 1e-3)),
    ("samples out of order", lambda t: [v.__setitem__(slice(10, 12), v[10:12][::-1]) for v in t.values()]),
    ("an instant that was never sampled", lambda t: t["t_s"].__setitem__(10, t["t_s"][10] + 0.0031)),
    ("continues past the end", lambda t: [v.append(v[-1] + (0.01 if k == "t_s" else 0)) for k, v in t.items()]),
    ("stops early", lambda t: [v.__delitem__(slice(-30, None)) for v in t.values()]),
    ("a stretch missing", lambda t: [v.__delitem__(slice(40, 120)) for v in t.values()]),
])
def test_altered_trajectories_are_rejected(name, change):
    assert _altered(change), name


def test_metrics_must_agree_with_the_trace_they_describe():
    run = {**STORED, "metrics": {**STORED["metrics"], "peak_force_N": STORED["metrics"]["peak_force_N"] * 1.01}}
    assert any("peak_force_N" in p for p in check_run(run))
    assert differences({"a": 1.0}, {"a": 1.01}, "x") and not differences({"a": 1.0}, {"a": 1.0 + 1e-7}, "x")


def test_every_stored_identifier_stands_for_one_configuration():
    import json

    seen = {}
    for name in ("benchmark", "stress", "angle_only", "disturbance", "sampling", "estimation"):
        for run in json.loads((ROOT / "site" / "data" / f"{name}.json").read_text(encoding="utf-8"))["runs"]:
            config = {k: run.get(k) for k in ("plant", "controller", "options", "solver", "observer")}
            assert seen.setdefault(run["run_id"], config) == config


@pytest.mark.parametrize("max_step", [0.05, 0.2])
def test_a_coarse_step_cannot_jump_over_the_decoupling_singularity(max_step):
    law = E.controllers.angle_only()
    trace = simulate(law, x0=[0, 0.2, 0, 0], horizon=10, cap=150.0, rail=2.5, max_step=max_step, rtol=1e-6, atol=1e-8)
    assert trace.reason == "decoupling singularity"
    assert trace.end == pytest.approx(1.8018, abs=2e-3) and np.abs(trace.x[:, 1]).max() < math.pi / 2


def test_validation_scripts_do_not_import_the_project():
    import re

    scripts = list((ROOT / "validation").glob("*.py"))
    assert len(scripts) >= 4
    for path in scripts:
        assert not re.search(r"^\s*(from|import)\s+cartpendulum|sys\.path", path.read_text(encoding="utf-8"), re.M), path.name
