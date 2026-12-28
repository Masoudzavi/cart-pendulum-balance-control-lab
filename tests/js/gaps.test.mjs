// The mode overlay, the equilibrium diagram and the sweep map, each checked against something independent.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { experiments, defaults, modalCoefficients } from '../../site/assets/js/experiments.js';
import { equilibriumState } from '../../site/assets/js/equilibrium.js';
import { classify } from '../../site/assets/js/sweep.js';
import { execute, deg } from '../../site/assets/js/run.js';

const load = (name) => JSON.parse(readFileSync(new URL(`../../site/data/${name}.json`, import.meta.url), 'utf8'));
const design = load('design'), lab = load('lab'), data = { design, lab };
const near = (a, b, tol) => assert.ok(Math.abs(a - b) <= tol, `${a} != ${b}`);

test('every mode vector satisfies A v = lambda v', () => {
  for (const m of lab.modes) {
    design.A.forEach((row, i) => near(row.reduce((s, a, k) => s + a * m.vector[k], 0), m.eigenvalue * m.vector[i], 1e-5 * Math.max(...m.vector.map(Math.abs))));
  }
});

test('the modes add up to the linear response of the released pole', () => {
  const x0 = [0.2, deg(3), 0, deg(5)];
  const c = modalCoefficients(lab.modes, x0);
  const at = (t, k) => lab.modes.reduce((s, m, i) => s + c[i] * Math.exp(m.eigenvalue * t) * m.vector[k], 0);
  const run = execute(design, 'free', { x0, horizon: 1.5, dynamics: 'linear' }, 'free', { name: 'free', kind: 'state', K: [0, 0, 0, 0], kr: 0 });
  for (const row of run.data.filter((_, i) => i % 25 === 0)) for (let k = 0; k < 4; k++) near(at(row.t, k), row.x[k], 1e-6);
});

test('starting on the unstable mode excites only that mode', () => {
  const [exact] = experiments.mechanics.run({ ...defaults('mechanics'), start: 'unstable', theta: 1 }, data).runs;
  const c = modalCoefficients(lab.modes, exact.data[0].x);
  assert.ok(Math.abs(c[0]) > 0.01 && c.slice(1).every((v) => Math.abs(v) < 1e-9));
});

test('equilibria: upright pushes away, hanging pulls back, and only those two have no torque', () => {
  near(equilibriumState(design, lab, 0).acceleration, 0, 1e-12);
  near(equilibriumState(design, lab, 180).acceleration, 0, 1e-12);
  assert.ok(equilibriumState(design, lab, 10).acceleration > 0);
  // on both sides of hanging gravity pulls back towards it
  assert.ok(equilibriumState(design, lab, 170).acceleration > 0);
  assert.ok(equilibriumState(design, lab, -170).acceleration < 0);
  assert.ok(equilibriumState(design, lab, -10).acceleration < 0);
  assert.ok(lab.equilibria.upright.some(([re]) => re > 2));
  // hanging: an oscillation that decays, at the frequency of the coupled pendulum
  const swing = lab.equilibria.hanging.filter(([, im]) => Math.abs(im) > 1);
  const { M, m, J, l, g } = design.plant, mu = (M + m) * (J + m * l * l) - (m * l) ** 2;
  assert.equal(swing.length, 2);
  near(Math.abs(swing[0][1]), Math.sqrt(((M + m) * m * g * l) / mu), 1e-3);
  assert.ok(swing.every(([re]) => re < 0) && lab.equilibria.hanging.every(([re]) => re <= 1e-9));
});

test('the browser reproduces the outcome and stop time of all 300 stored sweep runs', () => {
  const sweep = load('threshold_sweep').rows;
  assert.equal(sweep.length, 300);
  const wrong = [];
  for (const row of sweep) {
    const run = execute(design, row.controller, { x0: [0, deg(row.angle_deg), 0, 0], cap: row.force_cap_N, rail: 2.5, angleLimit: deg(30), horizon: 70 });
    if (run.metrics.status !== row.status || Math.abs(run.end - row.end_s) > 2e-3) wrong.push([row.controller, row.angle_deg, row.force_cap_N, row.status, row.end_s, run.metrics.status, run.end]);
    if (classify(row).belowReversal) assert.notEqual(row.status, 'recovered');
  }
  assert.deepEqual(wrong, []);
});

test('neighbouring axis ticks never share a label', async () => {
  const { ticks, tickLabel } = await import('../../site/assets/js/charts.js');
  for (const [lo, hi] of [[782.3, 782.9], [-0.004, 0.004], [0, 70], [-175, 25], [0, 0.35]]) {
    const marks = ticks(lo, hi, 5), labels = marks.map((v) => tickLabel(v, marks[1] - marks[0]));
    assert.equal(new Set(labels).size, labels.length, labels.join(' '));
  }
});

test('frequency marks sit at |pole| and |zero|, and right half-plane members are flagged', async () => {
  const { frequencyMarks, quadraticRoots } = await import('../../site/assets/js/experiments.js');
  const marks = frequencyMarks(lab.open_loop_poles, quadraticRoots(180, 0.01, -784), 1e-4);
  assert.deepEqual(marks.map((m) => m.name), ['p 2.68', 'p 0.00111', 'z 2.09']);
  assert.deepEqual(marks.map((m) => m.rightHalfPlane), [true, false, true]);
});

test('mark labels are placed left of a line that has a close neighbour', async () => {
  const { placeMarks } = await import('../../site/assets/js/charts.js');
  const placed = placeMarks([{ x: 120, name: 'b' }, { x: 100, name: 'a' }, { x: 10, name: 'c' }], (v) => v, 560);
  assert.deepEqual(placed.map((m) => [m.name, m.anchor]), [['c', 'start'], ['a', 'end'], ['b', 'start']]);
});

test('commanded and applied force differ once clipped, and the run ends for the stated reason', () => {
  const result = experiments.paradox.run({ theta: 0.2, rail: '2.5', cap: '150', horizon: 10 }, data);
  const [angle] = result.runs;
  assert.equal(angle.reason, 'decoupling singularity');
  assert.ok(angle.metrics.peak_force_N <= 150 + 1e-9 && angle.metrics.peak_command_N > 1e4);
  const rows = Object.fromEntries(result.tables[0].rows);
  assert.match(rows['Why it ended'], /authority/);
  assert.ok(Number(rows['Largest |θ̈ − target| while clipped (rad/s²)']) > 0.1);
  assert.ok(Math.abs(angle.end - 1.801831) < 2e-3 && Math.abs(Math.cos(angle.data.at(-1).x[1])) < 1.1e-3);
  const exact = experiments.paradox.run({ theta: 0.2, rail: 'none', cap: 'none', horizon: 10 }, data).tables[0].rows;
  assert.ok(Number(Object.fromEntries(exact)['Largest |θ̈ − target| while not clipped (rad/s²)']) < 1e-6);
});

test('a coarse step cannot jump over the decoupling singularity', () => {
  for (const maxStep of [0.01, 0.05]) {
    const run = execute(design, 'Angle-only', { x0: [0, 0.2, 0, 0], horizon: 10, cap: 150, rail: 2.5, maxStep, outputStep: 0.05 });
    assert.equal(run.reason, 'decoupling singularity', `maxStep ${maxStep}`);
    assert.ok(Math.abs(run.end - 1.8018) < 5e-3 && Math.max(...run.data.map((r) => Math.abs(r.x[1]))) < Math.PI / 2);
  }
});

test('an equal-scale pole plot contains every pole, with the same scale on both axes', async () => {
  const { equalScale } = await import('../../site/assets/js/charts.js');
  const sets = [[[-0.33, 0.66], [-0.33, -0.66], [-0.18, 0.18]], lab.open_loop_poles, ...Object.values(lab.closed_loop_poles), [[-3, 0], [-0.1, 1.5]], [[-0.2, 0]]];
  for (const points of sets) {
    for (const ratio of [0.45, 0.75]) {
      const [x0, x1, y0, y1] = equalScale(points, ratio);
      for (const [x, y] of points) assert.ok(x > x0 && x < x1 && y > y0 && y < y1, `${x},${y} outside ${[x0, x1, y0, y1]}`);
      near((y1 - y0) / (x1 - x0), ratio, 1e-9);
    }
  }
});
