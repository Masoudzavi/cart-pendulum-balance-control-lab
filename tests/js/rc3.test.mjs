// Regression tests for the findings of the second independent review (release candidate 3).
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { experiments, defaults } from '../../site/assets/js/experiments.js';
import { transferFunction, stateSpace, characteristic, placement, matchError, roots } from '../../site/assets/js/design.js';
import { execute, download, csv, runId } from '../../site/assets/js/run.js';

const load = (name) => JSON.parse(readFileSync(new URL(`../../site/data/${name}.json`, import.meta.url), 'utf8'));
const design = load('design'), lab = load('lab'), data = { design, lab };
const near = (a, b, tol) => assert.ok(Math.abs(a - b) <= tol, `${a} != ${b}`);

test('the transfer function at nominal damping is the Python one', () => {
  const tf = transferFunction(design.plant, 0);
  lab.tf.position.den.forEach((v, i) => near(tf.den[i], v, 1e-6 * Math.max(1, Math.abs(v))));
  lab.tf.position.num.forEach((v, i) => near(tf.num[i], v, 1e-8));
});

for (const factor of ['0', '1', '1000']) {
  test(`lesson 12 uses one plant for zeros, poles, curves and step: damping x${factor}`, () => {
    const plant = { ...design.plant, gamma: design.plant.gamma * Number(factor) };
    const tf = transferFunction(plant, 1), want = characteristic(stateSpace(plant).A);
    want.forEach((v, i) => near(tf.den[i], v, 1e-9 * Math.max(1, Math.abs(v))));
    const result = experiments.geometry.run({ ...defaults('geometry'), damping: factor }, data);
    const shown = result.charts[0].series.find((s) => s.name === 'poles').points;
    assert.ok(matchError(roots(tf.den), shown) < 1e-6);
    assert.equal(result.runs[0].config.plant.gamma, plant.gamma);
    near(result.runs[0].config.linear_model.A[3][3], stateSpace(plant).A[3][3], 1e-15);
    // the curve at one frequency equals the formula evaluated directly
    const [w, db] = result.charts[1].series[0].points[120];
    const at = (c) => c.reduce(([a, b], k) => [-b * w + k, a * w], [0, 0]);
    near(db, 20 * Math.log10(Math.hypot(...at(tf.num)) / Math.hypot(...at(tf.den))), 1e-9);
  });
}

test('an off-grid zero-force pulse changes neither the estimate nor the motion', () => {
  const law = 'LQR R=0.1';
  const go = (pulse) => execute(design, law, { x0: [0, 0.035, 0, 0], horizon: 1, samplePeriod: 0.01, outputStep: 0.0005, pulse, observer: { seed: 2026, noise_std: [0.002, 0.0017] } });
  const plain = go(null), split = go({ start: 0.2375, duration: 0.004, force: 0 });
  plain.data.forEach((row, i) => {
    row.estimate.forEach((v, k) => near(split.data[i].estimate[k], v, 1e-8));
    row.x.forEach((v, k) => near(split.data[i].x[k], v, 1e-8));
  });
});

for (const [name, angle] of [['at', Math.PI / 2], ['just below', Math.PI / 2 - 5e-7], ['just above', -Math.PI / 2 - 5e-7]]) {
  for (const samplePeriod of [null, 0.1]) {
    test(`a start ${name} 90 degrees stops with a reason (sampling ${samplePeriod})`, () => {
      const run = execute(design, 'Angle-only', { x0: [0, angle, 0, 0], horizon: 1, cap: 150, ...(samplePeriod ? { samplePeriod } : {}) });
      assert.equal(run.reason, 'decoupling singularity');
      assert.equal(run.metrics.status, 'decoupling singularity');
      assert.equal(run.data.length, 1);
      assert.equal(run.metrics.peak_command_N, null);
      assert.equal(JSON.parse(download(run)).trace[0].command, null);
      assert.ok(!csv(run).includes('NaN'));
    });
  }
}

test('a push after the end of the run is not applied, never recovered', () => {
  const run = execute(design, 'LQR R=0.1', { horizon: 20, pulse: { start: 30, duration: 0.5, force: 50 } });
  assert.equal(run.metrics.disturbance_outcome, 'not applied');
  assert.equal(run.metrics.status, 'push not applied');
  assert.equal(run.metrics.recovery_after_s, null);
  assert.equal(run.metrics.recovered, false);
  assert.match(experiments.comparison.run({ ...defaults('comparison'), push: 50, horizon: 20 }, data).status, /never applied/);
});

test('every experiment download gives back its own identifier', () => {
  for (const [id, spec] of Object.entries(experiments)) {
    for (const run of spec.run(defaults(id), data).runs) {
      const { run_id, label, terminal, metrics, trace, ...config } = JSON.parse(download(run));
      assert.equal(runId(config), run_id, `${id}: ${label}`);
    }
  }
});

test('poles are paired one to one, and repeated poles are flagged', () => {
  near(matchError([[-1, 0], [-2, 0]], [[-1, 0], [-1, 0]]), 1, 1e-12);
  near(matchError([[-1, 1], [-1, -1], [-2, 0], [-3, 0]], [[-3, 0], [-1, -1], [-2, 0], [-1, 1]]), 0, 1e-12);
  const plain = placement(design, [[-0.33, 0.66], [-0.33, -0.66], [-0.18, 0.18], [-0.18, -0.18]]);
  assert.ok(plain.residual < 1e-9 && plain.error < 1e-9 && plain.warnings.length === 0);
  const repeated = placement(design, [[-1, 0], [-1, 0], [-1, 0], [-1, 0]]);
  assert.ok(repeated.residual < 1e-9, 'the gain itself is accurate');
  assert.ok(repeated.error > 1e-6 && repeated.error < 1e-2);
  assert.match(repeated.warnings.join(' '), /repeated/);
});

test('close frequency labels never share space, and no pole is printed as rounding dust', async () => {
  const { placeMarks } = await import('../../site/assets/js/charts.js');
  for (const damping of ['0', '1', '1000']) {
    for (const r of [0, 1, 2.25, 4]) {
      const result = experiments.geometry.run({ ...defaults('geometry'), damping, r }, data);
      for (const width of [360 - 14, 560 - 14]) {
        const sx = (w) => 58 + ((Math.log10(w) + 4) / 6) * (width - 58);
        const boxes = placeMarks(result.charts[1].marks, sx, width).map((m) => {
          const left = m.anchor === 'end' ? m.at - 4 - m.name.length * 7.5 : m.at + 4;
          return { row: m.row, left, right: left + m.name.length * 7.5 };
        });
        boxes.forEach((a, i) => boxes.slice(i + 1).forEach((b) => assert.ok(a.row !== b.row || a.right <= b.left || b.right <= a.left, `${damping}, r = ${r}`)));
      }
      for (const point of result.charts[0].series[0].points) for (const v of point) assert.ok(v === 0 || Math.abs(v) > 1e-6, `dust ${v}`);
    }
  }
});
