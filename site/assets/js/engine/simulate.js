// Fixed-step RK4 counterpart of src/cartpendulum/simulation.py, checked against it in tests/js.
import { controlForce, derived, rhs } from './model.js';
import { gaussian } from './noise.js';

export const HORIZON = 'horizon';
export const RAIL = 'rail limit';
export const ANGLE = 'angle limit';
export const SINGULARITY = 'decoupling singularity';
export const DIVERGED = 'numerical limit';
export const FAILED = 'solver failure';

const dot = (a, b) => a.reduce((s, v, i) => s + v * b[i], 0);
const positive = (v) => Number.isFinite(v) && v > 0;

function rk4(f, x, h) {
  const at = (k, d) => x.map((v, i) => v + d * k[i]);
  const a = f(x), b = f(at(a, h / 2)), c = f(at(b, h / 2)), e = f(at(c, h));
  return x.map((v, i) => v + (h / 6) * (a[i] + 2 * b[i] + 2 * c[i] + e[i]));
}

function bisect(holds, lo, hi) {
  for (let i = 0; i < 48; i++) {
    const mid = (lo + hi) / 2;
    if (holds(mid)) lo = mid;
    else hi = mid;
  }
  return hi;
}

export function simulate(design, controller, options = {}) {
  const {
    x0 = [0, 0, 0, 0], reference = 0, horizon = 70, outputStep = 0.01, plant = design.plant,
    dynamics = 'nonlinear', cap = null, rail = null, angleLimit = null, pulse = null,
    samplePeriod = null, observer = null, maxStep = 0.01,
  } = options;
  if (x0.length !== 4 || ![...x0, reference].every(Number.isFinite) || ![horizon, outputStep, maxStep].every(positive)) {
    throw new RangeError('state, reference, horizon and steps must be finite and positive where required');
  }
  for (const [name, value] of Object.entries({ cap, rail, angleLimit, samplePeriod })) {
    if (value !== null && !positive(value)) throw new RangeError(`${name} must be positive`);
  }
  if (!['nonlinear', 'linear'].includes(dynamics)) throw new RangeError("dynamics must be 'nonlinear' or 'linear'");
  if (observer && !samplePeriod) throw new RangeError('the observer runs on samples: give samplePeriod');
  if (observer && Math.abs(samplePeriod - design.observer.sample_period_s) > 1e-12) {
    throw new RangeError('observer gains are fixed to their design sample period');
  }

  const p = derived(plant);
  const clip = (u) => (cap === null ? u : Math.min(cap, Math.max(-cap, u)));
  const deriv = dynamics === 'linear'
    ? (y, f) => design.A.map((row, i) => dot(row, y) + design.B[i] * f)
    : (y, f) => rhs(y, f, p);
  const pulseAt = (t) => (pulse && t >= pulse.start - 1e-12 && t < pulse.start + pulse.duration - 1e-12 ? pulse.force : 0);

  const limits = [];
  if (rail !== null) limits.push([RAIL, (y) => rail - Math.abs(y[0]), 2]);
  if (angleLimit !== null) limits.push([ANGLE, (y) => angleLimit - Math.abs(y[1]), 3]);
  // signed, so that a step which jumps across 90 degrees still shows a change of sign
  const side = Math.cos(x0[1]) < 0 ? -1 : 1;
  if (controller.kind === 'iol') limits.push([SINGULARITY, (y) => side * Math.cos(y[1]) - 1e-3, null]);
  limits.push([DIVERGED, (y) => 1e6 - Math.max(...y.map(Math.abs)), null]);

  const count = Math.round(horizon / outputStep);
  const grid = Array.from({ length: count + 1 }, (_, i) => Math.min(i * outputStep, horizon));
  if (grid.at(-1) < horizon - 1e-9) grid.push(horizon);

  const samples = samplePeriod
    ? Array.from({ length: Math.ceil(horizon / samplePeriod - 1e-9) }, (_, k) => k * samplePeriod)
    : [];
  const edges = [0, horizon, ...samples];
  if (pulse) edges.push(...[pulse.start, pulse.start + pulse.duration].filter((e) => e > 0 && e < horizon));
  let breaks = [];
  for (const b of edges.sort((a, b) => a - b)) if (!breaks.length || b - breaks.at(-1) > 1e-9) breaks.push(b);

  const obs = observer ? design.observer : null;
  const gauss = observer ? gaussian(observer.seed) : null;
  let estimate = observer ? [...(observer.initialEstimate ?? [0, 0, 0, 0])] : null;
  let held = null, measured = null, pending = null;
  let x = [...x0], t = 0, reason = HORIZON, nextOutput = 0, nextSample = 0;
  const data = [];

  // the force the law asks for, or NaN where the law is not defined
  const commandAt = (state) => {
    try {
      return controlForce(controller, state, reference);
    } catch (error) {
      if (!(error instanceof RangeError)) throw error;
      return NaN;
    }
  };
  const record = (time, state) => {
    const command = samplePeriod ? held : commandAt(state);
    const row = { t: time, x: [...state], command, applied: clip(command), disturbance: pulseAt(time) };
    if (estimate) Object.assign(row, { estimate: [...estimate], measurement: measured && [...measured] });
    data.push(row);
  };
  const takeSample = (state) => {
    if (!obs) {
      held = commandAt(state);
      return null;
    }
    measured = obs.C.map((row, i) => dot(row, state) + observer.noise_std[i] * gauss());
    held = commandAt(estimate);
    const innovation = measured.map((y, i) => y - dot(obs.C[i], estimate));
    return obs.Ad.map((row, i) => dot(row, estimate) + obs.Bd[i] * clip(held) + dot(obs.L[i], innovation));
  };

  for (const [name, fn] of limits) if (fn(x) <= 0) reason = name;
  if (reason !== HORIZON) {
    if (samplePeriod) takeSample(x);
    record(0, x);
    breaks = [0];
  }

  try {
    for (let s = 0; s + 1 < breaks.length && reason === HORIZON; s++) {
      const start = breaks[s], stop = breaks[s + 1];
      // the estimate advances only at sample instants; pulse edges split the integration but not the sampling
      if (nextSample < samples.length && start >= samples[nextSample] - 1e-9) {
        if (pending) estimate = pending;
        pending = takeSample(x);
        nextSample++;
        if (Number.isNaN(held)) {
          reason = SINGULARITY;
          t = start;
          record(t, x);
          break;
        }
      }
      const external = pulseAt(start);
      const f = samplePeriod
        ? (y) => deriv(y, clip(held) + external)
        : (y) => deriv(y, clip(controlForce(controller, y, reference)) + external);
      t = start;
      while (t < stop - 1e-10 && reason === HORIZON) {
        while (nextOutput < grid.length && grid[nextOutput] <= t + 1e-9) record(grid[nextOutput++], x);
        const target = Math.min(stop, nextOutput < grid.length ? grid[nextOutput] : stop);
        const h = Math.min(maxStep, target - t);
        const next = rk4(f, x, h);
        if (!next.every(Number.isFinite)) { reason = FAILED; break; }
        let cross = null;
        for (const [name, fn, rate] of limits) {
          let bad = fn(next) <= 0 ? h : null;
          if (bad === null && rate !== null && x[rate] * next[rate] < 0) {
            const sign = Math.sign(x[rate]);
            const turn = bisect((d) => Math.sign(rk4(f, x, d)[rate]) === sign, 0, h);
            if (fn(rk4(f, x, turn)) < 0) bad = turn;
          }
          if (bad !== null) {
            const d = bisect((d) => fn(rk4(f, x, d)) > 0, 0, bad);
            if (!cross || d < cross.d) cross = { d, name };
          }
        }
        if (cross) {
          x = rk4(f, x, cross.d);
          t += cross.d;
          reason = cross.name;
          record(t, x);
        } else {
          x = next;
          t = h === target - t ? target : t + h;
        }
      }
    }
    if (reason === HORIZON) {
      if (pending && Math.abs(horizon / samplePeriod - Math.round(horizon / samplePeriod)) < 1e-9) estimate = pending;
      record(horizon, x);
    }
  } catch (error) {
    if (!(error instanceof RangeError)) throw error;
    // a trial step reached the angle at which the law is undefined
    reason = SINGULARITY;
    if (!data.length || data.at(-1).t < t) record(t, x);
  }
  return { data, reason, end: data.at(-1).t, horizon, reference, cap };
}
