import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { evaluate } from '../../site/assets/js/engine/metrics.js';
import { controlForce, derived, energy, rhs } from '../../site/assets/js/engine/model.js';
import { simulate } from '../../site/assets/js/engine/simulate.js';

const ref = JSON.parse(readFileSync(new URL('../../site/data/parity.json', import.meta.url)));
const { design } = ref;
const plant = derived(design.plant);

function run(entry) {
  const o = entry.options;
  const options = {
    x0: o.x0, reference: o.reference, horizon: o.horizon, dynamics: o.dynamics, cap: o.cap, rail: o.rail,
    angleLimit: o.angle_limit, pulse: o.pulse, samplePeriod: o.sample_period, observer: o.observer,
  };
  return simulate(design, design.controllers[entry.controller], options);
}

// absolute tolerance plus a relative part for the large excursions of the unlimited cases
const close = (a, b, tol, what) => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${what}: ${a} vs ${b}`);

for (const entry of ref.cases) {
  test(`parity with the Python reference: ${entry.id}`, () => {
    const out = run(entry);
    const m = evaluate(design, out, entry.options.pulse);
    assert.equal(out.reason, entry.metrics.reason);
    assert.equal(m.status, entry.metrics.status);
    close(out.end, entry.metrics.end_s, 1e-5, 'end time');
    assert.equal(out.data.length, entry.rows);
    entry.index.forEach((row, k) => {
      const mine = out.data[row], [t, p, q, v, w, command, applied, disturbance] = entry.samples[k];
      close(mine.t, t, 1e-5, 't');
      [p, q, v, w].forEach((value, i) => close(mine.x[i], value, 2e-5, `x${i} at ${t}`));
      close(mine.command, command, 2e-4, `command at ${t}`);
      close(mine.applied, applied, 2e-4, `applied at ${t}`);
      assert.equal(mine.disturbance, disturbance);
      entry.estimates?.[k].forEach((value, i) => close(mine.estimate[i], value, 2e-5, `estimate${i} at ${t}`));
    });
    for (const key of ['peak_force_N', 'rms_force_N', 'max_cart_m', 'max_angle_deg', 'saturation_fraction']) {
      close(m[key], entry.metrics[key], 2e-3, key);
    }
    for (const key of ['settling_2pct_s', 'rise_10_90_s', 'recovery_after_s']) {
      if (entry.metrics[key] == null) assert.equal(m[key] ?? null, null, key);
      else close(m[key], entry.metrics[key], 2e-3, key);
    }
  });
}

test('energy balance in the browser model', () => {
  const x = [0.2, 0.3, 0.4, -0.2], force = 2, e = 1e-6, d = rhs(x, force, plant);
  const rate = (energy(x.map((v, i) => v + e * d[i]), plant) - energy(x.map((v, i) => v - e * d[i]), plant)) / (2 * e);
  close(rate, force * x[2] - plant.c * x[2] ** 2 - plant.gamma * x[3] ** 2, 1e-5, 'power');
});

test('angle-only law produces the requested acceleration', () => {
  const law = design.controllers['Angle-only'], x = [0, 0.2, 0, 0];
  close(rhs(x, controlForce(law, x), plant)[3], -0.2, 1e-12, 'angular acceleration');
});

test('a tighter rail is found when the excursion turns inside one step', () => {
  const c = design.controllers['LQR R=0.01'], x0 = [0, (5 * Math.PI) / 180, 0, 0];
  const free = simulate(design, c, { x0, horizon: 20, outputStep: 0.001 });
  const peak = Math.max(...free.data.map((r) => Math.abs(r.x[0])));
  const out = simulate(design, c, { x0, horizon: 20, rail: peak - 2e-6, outputStep: 0.5 });
  assert.equal(out.reason, 'rail limit');
});

// force clipping puts kinks in the right-hand side, so RK4 is not fourth order here
test('halving the step changes the saturated stop time by less than 20 microseconds', () => {
  const entry = ref.cases.find((c) => c.id === 'saturated-lqr'), o = entry.options;
  const options = { x0: o.x0, cap: o.cap, rail: o.rail, angleLimit: o.angle_limit };
  const c = design.controllers[entry.controller];
  close(simulate(design, c, options).end, simulate(design, c, { ...options, maxStep: 0.005 }).end, 2e-6, 'end');
});

test('invalid settings are rejected', () => {
  const c = design.controllers.PP;
  for (const bad of [{ horizon: 0 }, { cap: -1 }, { x0: [0, NaN, 0, 0] }, { dynamics: 'other' }, { samplePeriod: 0 }]) {
    assert.throws(() => simulate(design, c, bad), RangeError);
  }
});
