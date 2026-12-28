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
from verify_data import differences  # noqa: E402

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


def test_data_comparison_ignores_which_samples_thinning_kept():
    stored = {"trace": {"t_s": [0, 1, 2, 3], "p_m": [0.0, 0.5, 1.0, 0.0]}}
    other = {"trace": {"t_s": [0, 2, 3], "p_m": [0.0, 1.0, 0.0]}}
    assert differences(stored, other, "x.json") == []
    other["trace"]["p_m"][1] = 1.1
    assert differences(stored, other, "x.json")


@pytest.mark.parametrize("max_step", [0.05, 0.2])
def test_a_coarse_step_cannot_jump_over_the_decoupling_singularity(max_step):
    law = E.controllers.angle_only()
    trace = simulate(law, x0=[0, 0.2, 0, 0], horizon=10, cap=150.0, rail=2.5, max_step=max_step, rtol=1e-6, atol=1e-8)
    assert trace.reason == "decoupling singularity"
    assert trace.end == pytest.approx(1.8018, abs=2e-3) and np.abs(trace.x[:, 1]).max() < math.pi / 2
