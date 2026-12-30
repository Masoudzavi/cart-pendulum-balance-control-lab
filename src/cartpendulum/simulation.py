"""Adaptive DOP853 simulation with limits, force pulses, sampled control and an observer.

The integration is split wherever an input jumps (sample instants, pulse edges). Limit
crossings are found by the solver's events, and also at turning points, so an excursion that
leaves and returns within one solver step is not missed.
"""
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq

from . import linear, model, noise
from .config import Plant, nominal
from .controllers import DomainError

HORIZON = "horizon"
RAIL = "rail limit"
ANGLE = "angle limit"
SINGULARITY = "decoupling singularity"
DIVERGED = "numerical limit"
FAILED = "solver failure"

DECOUPLING_MARGIN = 1e-3
STATE_LIMIT = 1e6


@dataclass(frozen=True)
class Pulse:
    """External force on the cart. It is not an actuator command and is never clipped."""

    start: float
    duration: float
    force: float

    def value(self, t):
        return self.force if self.start - 1e-12 <= t < self.start + self.duration - 1e-12 else 0.0


@dataclass(frozen=True)
class Observer:
    """Sampled predictor observer built on the nominal linear model."""

    sensors: tuple
    poles: tuple
    noise_std: tuple
    seed: int
    initial_estimate: tuple = (0.0, 0.0, 0.0, 0.0)

    def design(self, plant: Plant, period: float):
        from scipy import signal

        A, B = linear.state_space(plant)
        C = np.eye(4)[list(self.sensors)]
        Ad, Bd = linear.discretize(A, B, period)
        if linear.rank(linear.observability_matrix(Ad, C)) < 4:
            raise ValueError("state is not observable from these sensors")
        desired = np.exp(np.asarray(self.poles, float) * period)
        L = signal.place_poles(Ad.T, C.T, desired).gain_matrix.T
        return Ad, Bd, C, L


@dataclass
class Trace:
    t: np.ndarray
    x: np.ndarray
    command: np.ndarray
    applied: np.ndarray
    disturbance: np.ndarray
    reason: str
    horizon: float
    reference: float
    cap: float | None
    estimate: np.ndarray | None = None
    measurement: np.ndarray | None = None
    settings: dict = field(default_factory=dict)

    @property
    def end(self):
        return float(self.t[-1])


def _event(fn, direction=-1):
    fn.terminal, fn.direction = True, direction
    return fn


def simulate(
    controller,
    *,
    x0=(0.0, 0.0, 0.0, 0.0),
    reference=0.0,
    horizon=70.0,
    output_step=0.01,
    plant: Plant | None = None,
    dynamics="nonlinear",
    cap=None,
    rail=None,
    angle_limit=None,
    pulse: Pulse | None = None,
    sample_period=None,
    observer: Observer | None = None,
    design_plant: Plant | None = None,
    rtol=1e-9,
    atol=1e-11,
    max_step=0.05,
) -> Trace:
    plant = plant or nominal()
    design_plant = design_plant or nominal()
    x = np.asarray(x0, float).copy()
    values = [*x, reference, horizon, output_step]
    if x.shape != (4,) or not np.all(np.isfinite(values)) or horizon <= 0 or output_step <= 0 or max_step <= 0:
        raise ValueError("state, reference, horizon and steps must be finite and positive where required")
    for name, limit in (("cap", cap), ("rail", rail), ("angle_limit", angle_limit), ("sample_period", sample_period)):
        if limit is not None and not (np.isfinite(limit) and limit > 0):
            raise ValueError(f"{name} must be positive")
    if dynamics not in ("nonlinear", "linear"):
        raise ValueError("dynamics must be 'nonlinear' or 'linear'")
    if observer and not sample_period:
        raise ValueError("the observer runs on samples: give sample_period")

    A, B = linear.state_space(plant)
    # an undefined command (NaN) stays undefined: min and max would silently turn it into the limit
    clip = (lambda u: u) if cap is None else (lambda u: u if np.isnan(u) else min(cap, max(-cap, u)))
    deriv = (lambda y, f: A @ y + B * f) if dynamics == "linear" else (lambda y, f: model.rhs(y, f, plant))

    limits = []
    if rail is not None:
        limits.append((RAIL, lambda y: rail - abs(y[0]), 2))
    if angle_limit is not None:
        limits.append((ANGLE, lambda y: angle_limit - abs(y[1]), 3))
    if controller.kind == "iol":
        # signed, so that a step which jumps across 90 degrees still shows a change of sign
        side = -1.0 if np.cos(x0[1]) < 0 else 1.0
        limits.append((SINGULARITY, lambda y: side * np.cos(y[1]) - DECOUPLING_MARGIN, None))
    limits.append((DIVERGED, lambda y: STATE_LIMIT - np.max(np.abs(y)), None))

    estimate = gauss = obs = None
    if observer:
        obs = observer.design(design_plant, sample_period)
        estimate = np.asarray(observer.initial_estimate, float).copy()
        gauss = noise.gaussian(observer.seed)
    held = measured = None

    count = int(round(horizon / output_step))
    grid = np.minimum(np.arange(count + 1) * output_step, horizon)
    if grid[-1] < horizon - 1e-9:
        grid = np.append(grid, horizon)

    breaks = {0.0, float(horizon)}
    samples = []
    if sample_period:
        samples = [k * sample_period for k in range(int(np.ceil(horizon / sample_period - 1e-9)))]
        breaks.update(samples)
    if pulse:
        breaks.update(e for e in (pulse.start, pulse.start + pulse.duration) if 0 < e < horizon)
    ordered = []
    for b in sorted(breaks):
        if not ordered or b - ordered[-1] > 1e-9:
            ordered.append(b)
    breaks = ordered

    rows = []
    next_output, next_sample = 0, 0
    reason, t = HORIZON, 0.0

    def command_at(state):
        """The force the law asks for, or NaN where the law is not defined."""
        try:
            return controller.force(state, reference)
        except DomainError:
            return float("nan")

    def record(time, state):
        command = held if sample_period else command_at(state)
        rows.append(
            (time, state.copy(), command, clip(command), pulse.value(time) if pulse else 0.0,
             None if estimate is None else estimate.copy(), None if measured is None else measured.copy())
        )

    def take_sample(state):
        nonlocal held, measured, estimate
        if not observer:
            held = command_at(state)
            return None
        Ad, Bd, C, L = obs
        measured = C @ state + np.array([s * gauss() for s in observer.noise_std])
        held = command_at(estimate)
        return Ad @ estimate + Bd * clip(held) + L @ (measured - C @ estimate)

    for name, fn, _ in limits:
        if fn(x) <= 0:
            reason = name
    pending = None
    if reason != HORIZON:
        if sample_period:
            take_sample(x)
        record(0.0, x)
        breaks = [0.0]

    for start, stop in zip(breaks[:-1], breaks[1:]):
        # the estimate advances only at sample instants; pulse edges split the integration but not the sampling
        if next_sample < len(samples) and start >= samples[next_sample] - 1e-9:
            if pending is not None:
                estimate = pending
            pending = take_sample(x)
            next_sample += 1
            if np.isnan(held):
                reason, t = SINGULARITY, start
                record(start, x)
                break
        external = pulse.value(start) if pulse else 0.0
        if sample_period:
            force = lambda y: clip(held) + external
        else:
            force = lambda y: clip(controller.force(y, reference)) + external
        events = [_event(lambda _, y, fn=fn: fn(y)) for _, fn, _ in limits]
        turning = sorted({i for _, _, i in limits if i is not None})
        for i in turning:
            fn = lambda _, y, i=i: y[i]
            fn.terminal, fn.direction = False, 0
            events.append(fn)
        try:
            sol = solve_ivp(lambda _, y: deriv(y, force(y)), (start, stop), x, method="DOP853",
                            rtol=rtol, atol=atol, max_step=max_step, events=events, dense_output=True)
        except (DomainError, FloatingPointError, OverflowError) as error:
            # a trial step reached the angle at which the law is undefined, or the arithmetic failed
            reason = SINGULARITY if isinstance(error, DomainError) else FAILED
            if not rows or rows[-1][0] < start:
                record(start, x)
            break
        end = float(sol.t[-1])
        fired = [(float(sol.t_events[k][0]), name) for k, (name, _, _) in enumerate(limits) if len(sol.t_events[k])]
        if fired:
            end, reason = min(fired)
        elif sol.status < 0:
            reason = FAILED
        hidden = _hidden_crossing(sol, limits, turning, end)
        if hidden:
            end, reason = hidden

        while next_output < len(grid) and grid[next_output] < end - 1e-9:
            record(float(grid[next_output]), sol.sol(grid[next_output]))
            next_output += 1
        x = sol.sol(end)
        t = end
        if reason != HORIZON:
            record(end, x)
            break
    else:
        if reason == HORIZON:
            # the final row is a sample instant only if the horizon is a whole number of periods
            if pending is not None and abs(horizon / sample_period - round(horizon / sample_period)) < 1e-9:
                estimate = pending
            record(t, x)

    columns = list(zip(*rows))
    return Trace(
        t=np.array(columns[0]), x=np.array(columns[1]), command=np.array(columns[2]), applied=np.array(columns[3]),
        disturbance=np.array(columns[4]), reason=reason, horizon=float(horizon), reference=float(reference), cap=cap,
        estimate=np.array(columns[5]) if observer else None,
        measurement=np.array(columns[6]) if observer else None,
    )


def _hidden_crossing(sol, limits, turning, end):
    """Earliest violation revealed by a turning point of p or theta before `end`."""
    offset = len(limits)
    found = []
    for k, index in enumerate(turning):
        for when in sol.t_events[offset + k]:
            if when >= end:
                continue
            state = sol.sol(when)
            for name, fn, i in limits:
                if i == index and fn(state) < 0:
                    nodes = [s for s in sol.t if s < when and fn(sol.sol(s)) > 0]
                    if nodes:
                        first = brentq(lambda s: fn(sol.sol(s)), nodes[-1], float(when), xtol=1e-12)
                        found.append((float(first), name))
    return min(found) if found else None
