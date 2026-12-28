// Every control of every experiment must change what is computed: no inert inputs.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { experiments, defaults, bode, quadraticRoots } from '../../site/assets/js/experiments.js';

const load = (name) => JSON.parse(readFileSync(new URL(`../../site/data/${name}.json`, import.meta.url), 'utf8'));
const data = { design: load('design'), lab: load('lab') };

const signature = (r) => JSON.stringify([
  r.runs.map((x) => [x.label, x.end, x.reason, x.data.length, x.data.at(-1).x, x.data[Math.floor(x.data.length / 3)].x, x.data[0].command, x.config]).map((a) => a.slice(0, 7)),
  r.charts.map((c) => c.series.map((s) => [s.points.length, s.points[Math.floor(s.points.length / 2)], s.points.at(-1)])),
  r.table ?? r.tables,
  r.status,
]);

function alternatives(control) {
  if (control.type === 'check') return [!control.value];
  if (control.type === 'select') return control.options.map((o) => o[0]).filter((v) => v !== control.value);
  return [control.min, control.max].filter((v) => v !== control.value);
}

// A few settings only matter once another one is set.
const CONTEXT = { comparison: { rail: { push: 100 } }, review: { rail: { reference: 1.5 } }, mechanics: { force: { mode: 'constant' } }, estimator: { seed: { noise: true } }, limits: { rail: { cap: 250 } } };

for (const [id, spec] of Object.entries(experiments)) {
  test(`${id}: defaults compute finite results and every control has an effect`, () => {
    const result = spec.run(defaults(id), data);
    assert.ok(result.runs.length && result.charts.length);
    for (const run of result.runs) for (const row of run.data) assert.ok(row.x.every(Number.isFinite) && Number.isFinite(row.applied));
    for (const control of spec.controls) {
      const base = { ...defaults(id), ...CONTEXT[id]?.[control.id] };
      const before = signature(spec.run(base, data));
      // a limit that is never reached rightly changes nothing, so one value with an effect is enough
      const changes = alternatives(control).filter((value) => signature(spec.run({ ...base, [control.id]: value }, data)) !== before);
      assert.ok(changes.length, `${control.id} changed nothing`);
    }
  });
}

test('zeros of the virtual output match the closed form cases', () => {
  const [[left], [right]] = quadraticRoots(180, 0.01, -784);
  assert.ok(Math.abs(left + 2.086969 + 0.000056) < 1e-3 && Math.abs(right - 2.086969) < 1e-4);
  assert.deepEqual(quadraticRoots(0, 0.01, -784), [[78400, 0]]);
  const frictionless = quadraticRoots(-20, 0, -784);
  assert.ok(frictionless.every(([re]) => Math.abs(re) < 1e-12));
});

test('the frequency response agrees with a direct evaluation at one point', () => {
  const { mag, phase } = bode([1], [1, 1], 0, 0, 2);
  assert.ok(Math.abs(mag[0][1] + 10 * Math.log10(2)) < 1e-9 && Math.abs(phase[0][1] + 45) < 1e-9);
});

test('a downloaded run names its plant, solver and models, and open-loop forces are not scored as targets', () => {
  const [historical] = experiments.structure.run({ ...defaults('structure'), output: 'historical position' }, data).runs;
  const [corrected] = experiments.structure.run(defaults('structure'), data).runs;
  assert.ok(historical.config.plant.M && historical.config.solver.max_step_s && historical.config.linear_model.A);
  assert.notEqual(historical.id, corrected.id);
  assert.equal(corrected.metrics.settling_2pct_s, null);
  assert.equal(corrected.metrics.overshoot_pct, null);
  const [observed] = experiments.estimator.run(defaults('estimator'), data).runs;
  assert.ok(observed.config.observer_design.L.length);
});
