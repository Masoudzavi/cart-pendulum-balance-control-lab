// The browser's pole placement and robustness limits against values computed by SciPy.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { placement, massLimit, periodLimit, stateSpace, eigenvalues, polynomial, roots } from '../../site/assets/js/design.js';
import { experiments, defaults } from '../../site/assets/js/experiments.js';

const load = (name) => JSON.parse(readFileSync(new URL(`../../site/data/${name}.json`, import.meta.url), 'utf8'));
const design = load('design'), lab = load('lab');
const relative = (a, b, tol) => assert.ok(Math.abs(a - b) <= tol * Math.max(1, Math.abs(b)), `${a} != ${b}`);
const pairs = ([s1, w1, s2, w2]) => [[-s1, w1], [-s1, -w1], [-s2, w2], [-s2, -w2]];

test('the browser state-space model matches the reference matrices', () => {
  const { A, B } = stateSpace(design.plant);
  A.forEach((row, i) => row.forEach((v, j) => relative(v, design.A[i][j], 1e-6)));
  B.forEach((v, i) => relative(v, design.B[i], 1e-6));
});

test('gains, achieved poles and robustness limits match SciPy', () => {
  assert.ok(lab.placement_checks.length >= 5);
  for (const check of lab.placement_checks) {
    const p = placement(design, pairs(check.pairs));
    p.K.forEach((k, i) => relative(k, check.K[i], 1e-5));
    relative(p.kr, check.kr, 1e-5);
    assert.ok(p.error < 1e-6, `${check.pairs}: ${p.error}`);
    relative(massLimit(design.plant, p.K), check.mass_limit, 1e-4);
    relative(periodLimit(design.A, design.B, p.K), check.period_limit, 1e-4);
  }
});

test('a repeated pole is still placed, to the accuracy a multiple root allows', () => {
  const p = placement(design, [[-0.5, 0], [-0.5, 0], [-0.5, 0], [-0.5, 0]]);
  assert.ok(p.error < 5e-3);
});

test('root finding recovers known roots', () => {
  const wanted = [[-3, 0], [-1, -2], [-1, 2], [0.5, 0]];
  roots(polynomial(wanted)).forEach(([re, im], i) => { relative(re, wanted[i][0], 1e-9); relative(im, wanted[i][1], 1e-9); });
  assert.equal(eigenvalues([[2, 0], [0, -1]]).length, 2);
});

test('the placement experiment reports the same settling time and force as the reference', () => {
  for (const check of lab.placement_checks.slice(0, 3)) {
    const [s1, w1, s2, w2] = check.pairs;
    const [run] = experiments.placement.run({ ...defaults('placement'), s1, w1, s2, w2 }, { design, lab }).runs;
    assert.ok(Math.abs(run.metrics.settling_2pct_s - check.settling_2pct_s) < 0.02);
    relative(run.metrics.peak_force_N, check.peak_force_N, 1e-4);
  }
});
