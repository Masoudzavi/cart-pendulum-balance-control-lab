// What each experiment computes. No page access here, so that tests can run every control headless.
import { energy, derived, rhs } from './engine/model.js';
import { evaluate } from './engine/metrics.js';
import { placement, massLimit, periodLimit, stateSpace, transferFunction, closedLoop, eigenvalues, roots } from './design.js';
import { deg, toDeg, execute, series } from './run.js';
import { format } from './charts.js';

const num = (id, label, value, min, max, step) => ({ id, label, type: 'range', value, min, max, step });
const pick = (id, label, value, options) => ({ id, label, type: 'select', value, options });
const check = (id, label, value) => ({ id, label, type: 'check', value });
const STATE_FEEDBACK = ['PP', 'LQR R=0.01', 'LQR R=0.09', 'LQR R=0.1', 'LQR R=0.2'];
const controllerPick = (id, label, value) => pick(id, label, value, STATE_FEEDBACK.map((n) => [n, n]));
const RAIL_M = 2.5, TILT = deg(30);
const fmt = (v, unit = '') => (v === null || v === undefined ? 'none' : `${format(v)}${unit}`);

const timeChart = (title, y, runs, value, extra = {}) => ({
  title, y, x: 'time (s)', time: true,
  series: runs.map((r, i) => ({ name: r.label, points: series(r, value), color: ['a', 'b', 'ok'][i % 3], dash: i === 1 })),
  ...extra,
});
const stateCharts = (runs, lines = {}) => [
  timeChart('Cart position', 'p (m)', runs, (r) => r.x[0], { lines: lines.p ?? [] }),
  timeChart('Pole angle', 'θ (deg)', runs, (r) => toDeg(r.x[1]), { lines: lines.theta ?? [] }),
  timeChart('Applied actuator force', 'F (N)', runs, (r) => r.applied, { lines: lines.f ?? [] }),
];
const limitLines = (v, name) => [{ y: v, name }, { y: -v, name: `−${name}` }];
const metricTable = (runs, columns) => ({
  head: ['Run', ...columns.map((c) => c[0])],
  rows: runs.map((r) => [r.label, ...columns.map((c) => c[1](r.metrics, r))]),
});
const COMMON = [
  ['Outcome', (m, r) => `${m.status}${m.reason === 'horizon' ? '' : ` at ${r.end.toFixed(3)} s`}`],
  ['Peak |F| (N)', (m) => fmt(m.peak_force_N)],
  ['Max |p| (m)', (m) => fmt(m.max_cart_m)],
  ['Max |θ| (deg)', (m) => fmt(m.max_angle_deg)],
];
const plantWith = (design, factors) => {
  const p = { ...design.plant };
  for (const [k, f] of Object.entries(factors)) p[k] *= f;
  return p;
};

function workAndLoss(run, plant) {
  let balance = 0;
  const e0 = energy(run.data[0].x, derived(plant));
  return run.data.map((r, i) => {
    if (i) {
      const a = run.data[i - 1], power = (s) => (s.applied + s.disturbance) * s.x[2] - plant.c * s.x[2] ** 2 - plant.gamma * s.x[3] ** 2;
      balance += ((r.t - a.t) * (power(r) + power(a))) / 2;
    }
    return [r.t, energy(r.x, derived(plant)) - e0, balance];
  });
}

// Open-loop runs: a constant force is state feedback with zero gain.
function openLoop(design, label, force, options) {
  const run = execute(design, 'Constant force', options, label, { name: 'Constant force', kind: 'state', K: [0, 0, 0, 0], kr: 1 });
  // here 'reference' carries the force, so it must not be scored as a position target
  return { ...run, metrics: evaluate(design, { ...run, reference: 0 }, options.pulse ?? null) };
}

const polePoints = (poles) => poles.map(([re, im]) => [re, im]);
const poleZero = (title, poles, zeros) => ({
  title, x: 'real part (1/s)', y: 'imaginary part (1/s)', equal: true,
  series: [
    { name: 'poles', points: polePoints(poles), markers: 'x', color: 'b' },
    ...(zeros.length ? [{ name: 'zeros', points: polePoints(zeros), markers: 'o', color: 'a' }] : []),
  ],
});

const polyAt = (c, re, im) => c.reduce(([a, b], k) => [a * re - b * im + k, a * im + b * re], [0, 0]);
export function bode(numerator, denominator, lo = -3, hi = 2, n = 240) {
  const mag = [], phase = [];
  let previous = null;
  for (let i = 0; i < n; i++) {
    const w = 10 ** (lo + ((hi - lo) * i) / (n - 1));
    const [a, b] = polyAt(numerator, 0, w), [c, d] = polyAt(denominator, 0, w);
    const re = (a * c + b * d) / (c * c + d * d), im = (b * c - a * d) / (c * c + d * d);
    let q = toDeg(Math.atan2(im, re));
    if (previous === null) q = q > 90 ? q - 360 : q;
    else q -= 360 * Math.round((q - previous) / 360);
    previous = q;
    mag.push([w, 20 * Math.log10(Math.hypot(re, im))]);
    phase.push([w, q]);
  }
  return { mag, phase };
}

export function quadraticRoots(a, b, c) {
  if (Math.abs(a) < 1e-9) return [[-c / b, 0]];
  const d = b * b - 4 * a * c;
  if (d < 0) return [[-b / (2 * a), -Math.sqrt(-d) / (2 * a)], [-b / (2 * a), Math.sqrt(-d) / (2 * a)]];
  const q = -(b + Math.sign(b || 1) * Math.sqrt(d)) / 2;
  return [[q / a, 0], [c / q, 0]].sort((x, y) => x[0] - y[0]);
}
const rootText = (roots) => roots.map(([re, im]) => (Math.abs(im) < 1e-9 ? format(re) : `${format(re)} ${im > 0 ? '+' : '−'} ${format(Math.abs(im))}j`)).join(', ');

// Coefficients c with V c = x, where the columns of V are the mode vectors.
export function modalCoefficients(modes, x) {
  const rows = x.map((value, i) => [...modes.map((m) => m.vector[i]), value]);
  for (let col = 0; col < 4; col++) {
    let pivot = col;
    for (let r = col + 1; r < 4; r++) if (Math.abs(rows[r][col]) > Math.abs(rows[pivot][col])) pivot = r;
    [rows[col], rows[pivot]] = [rows[pivot], rows[col]];
    for (let r = 0; r < 4; r++) {
      if (r === col) continue;
      const f = rows[r][col] / rows[col][col];
      rows[r] = rows[r].map((v, k) => v - f * rows[col][k]);
    }
  }
  return rows.map((row, i) => row[4] / row[i]);
}

function modeCharts(lab, x0, exact, horizon) {
  const c = modalCoefficients(lab.modes, x0);
  const times = Array.from({ length: 101 }, (_, i) => (horizon * i) / 100);
  const styles = { unstable: 'a', 'fast stable': 'b', slow: 'ok', 'cart position': 'm' };
  return [[1, 'Pole angle split into modes (linear model)', 'θ (deg)', toDeg], [0, 'Cart position split into modes (linear model)', 'p (m)', (v) => v]].map(([k, title, y, unit]) => ({
    title, y, x: 'time (s)', time: true,
    series: [
      ...lab.modes.map((m, i) => ({ name: `${m.name} mode`, color: styles[m.name], points: times.map((t) => [t, unit(c[i] * Math.exp(m.eigenvalue * t) * m.vector[k])]) })),
      { name: 'exact plant', color: 'm', dash: true, points: series(exact, (r) => unit(r.x[k])) },
    ],
  }));
}

// Labels for poles or zeros: one per distinct point of the upper half-plane, mirrored roots named once.
function rootLabels(letter, list) {
  return list.map(([re, im], i) => {
    if (im < -1e-9) return '';
    const twins = list.filter(([r, q]) => Math.hypot(r - re, q - im) < 0.02);
    if (list.findIndex(([r, q]) => Math.hypot(r - re, q - im) < 0.02) !== i) return '';
    return `${letter} ${twins.map(([r, q]) => (Math.abs(q) < 1e-9 ? format(r) : `${format(r)}±${format(q)}j`)).join(', ')}`;
  });
}

// The positive frequencies |s| of the roots, as vertical marks on a logarithmic frequency axis.
export function frequencyMarks(poles, zeros, lowest) {
  const marks = [];
  for (const [letter, word, list] of [['p', 'pole', poles], ['z', 'zero', zeros]]) {
    const sizes = [];
    for (const r of list) {
      const size = Math.hypot(...r);
      if (size >= lowest && !sizes.some((s) => Math.abs(s.size - size) < 0.01 * size)) sizes.push({ size, right: r[0] > 1e-9 });
      else if (r[0] > 1e-9) sizes.filter((s) => Math.abs(s.size - size) < 0.01 * size).forEach((s) => { s.right = true; });
    }
    for (const s of sizes) marks.push({ x: s.size, name: `${letter} ${format(s.size)}`, word, rightHalfPlane: s.right });
  }
  return marks;
}

export const experiments = {
  energy: {
    title: 'Energy of the unforced and pushed pendulum',
    controls: [num('theta', 'Initial angle (deg)', 5, 1, 179, 1), pick('friction', 'Damping (c and γ)', '1', [['0', 'none'], ['1', 'nominal'], ['100', '100 × nominal'], ['1000', '1000 × nominal']]), num('force', 'Constant cart force (N)', 0, -100, 100, 5), num('horizon', 'Duration (s)', 4, 1, 10, 1)],
    run(v, { design }) {
      const plant = plantWith(design, { c: Number(v.friction), gamma: Number(v.friction) });
      const run = openLoop(design, 'nonlinear plant', v.force, { x0: [0, deg(v.theta), 0, 0], reference: v.force, horizon: v.horizon, plant });
      const e = workAndLoss(run, plant);
      return {
        runs: [run], rig: true,
        charts: [
          ...stateCharts([run]).slice(0, 2),
          { title: 'Energy change against work done minus losses', y: 'J', x: 'time (s)', time: true, series: [{ name: 'E(t) − E(0)', points: e.map((r) => [r[0], r[1]]), color: 'a' }, { name: '∫(Fv − cv² − γω²) dt', points: e.map((r) => [r[0], r[2]]), color: 'b', dash: true }] },
        ],
        table: { head: ['Quantity', 'Value'], rows: [['Energy change (J)', fmt(e.at(-1)[1])], ['Work minus losses (J)', fmt(e.at(-1)[2])], ['Difference (J)', fmt(e.at(-1)[1] - e.at(-1)[2])]] },
      };
    },
  },
  linearisation: {
    title: 'Exact and linear model side by side',
    controls: [num('theta', 'Initial angle (deg)', 5, 1, 45, 1), num('omega', 'Initial angular rate (deg/s)', 0, -40, 40, 5), num('horizon', 'Duration (s)', 1.5, 0.5, 4, 0.5)],
    run(v, { design }) {
      const x0 = [0, deg(v.theta), 0, deg(v.omega)];
      const exact = openLoop(design, 'exact', 0, { x0, horizon: v.horizon });
      const linear = openLoop(design, 'linear', 0, { x0, horizon: v.horizon, dynamics: 'linear' });
      const plant = derived(design.plant), sweep = { exact: [], linear: [] };
      for (let q = -60; q <= 60; q += 1) {
        const x = [0, deg(q), 0, deg(v.omega)];
        sweep.exact.push([q, rhs(x, 0, plant)[3]]);
        sweep.linear.push([q, design.A[3].reduce((s, a, i) => s + a * x[i], 0)]);
      }
      const here = [rhs(x0, 0, plant)[3], design.A[3].reduce((s, a, i) => s + a * x0[i], 0)];
      return {
        runs: [exact, linear], rig: true,
        charts: [
          { title: 'Angular acceleration with no force', y: 'θ̈ (rad/s²)', x: 'θ (deg)', series: [{ name: 'exact', points: sweep.exact, color: 'a' }, { name: 'linear', points: sweep.linear, color: 'b', dash: true }] },
          timeChart('Pole angle after release', 'θ (deg)', [exact, linear], (r) => toDeg(r.x[1])),
        ],
        table: { head: ['At the initial state', 'θ̈ (rad/s²)'], rows: [['exact', fmt(here[0])], ['linear', fmt(here[1])], ['relative error', fmt(((here[1] - here[0]) / here[0]) * 100, ' %')]] },
      };
    },
  },
  instability: {
    title: 'Growth of a small lean',
    controls: [num('theta', 'Initial angle (deg)', 0.1, 0.1, 5, 0.1), num('horizon', 'Duration (s)', 2, 1, 4, 0.5)],
    run(v, { design, lab }) {
      const x0 = [0, deg(v.theta), 0, 0];
      const exact = openLoop(design, 'exact', 0, { x0, horizon: v.horizon });
      const linear = openLoop(design, 'linear', 0, { x0, horizon: v.horizon, dynamics: 'linear' });
      const pole = Math.max(...lab.open_loop_poles.map((p) => p[0]));
      return {
        runs: [exact, linear], rig: true,
        charts: [
          timeChart('Pole angle, logarithmic scale', 'log₁₀ |θ / 1 deg|', [exact, linear], (r) => Math.log10(Math.abs(toDeg(r.x[1])))),
          poleZero('Open-loop poles', lab.open_loop_poles, []),
        ],
        table: { head: ['Quantity', 'Value'], rows: [['Unstable pole (1/s)', format(pole)], ['Doubling time ln 2 / p (s)', format(Math.LN2 / pole)], ['Time for the exact run to reach 10 × the initial angle (s)', fmt(exact.data.find((r) => Math.abs(r.x[1]) >= 10 * x0[1])?.t ?? null)]] },
      };
    },
  },
  mechanics: {
    title: 'Open-loop mechanics',
    controls: [pick('mode', 'Cart force', 'none', [['none', 'no force'], ['pulse', 'pulse, 0.2 s to 0.4 s'], ['constant', 'constant']]), num('force', 'Force (N)', 40, -150, 150, 5), pick('start', 'Initial state', 'angles', [['angles', 'angle and rate below'], ['unstable', 'on the unstable mode'], ['fast stable', 'on the fast stable mode']]), num('theta', 'Initial angle (deg)', 3, -45, 45, 1), num('omega', 'Initial angular rate (deg/s)', 0, -40, 40, 5), pick('friction', 'Damping (c and γ)', '1', [['0', 'none'], ['1', 'nominal'], ['1000', '1000 × nominal']]), num('horizon', 'Duration (s)', 2, 0.5, 6, 0.5)],
    run(v, { design, lab }) {
      const plant = plantWith(design, { c: Number(v.friction), gamma: Number(v.friction) });
      const mode = lab.modes.find((m) => m.name === v.start);
      const x0 = mode ? mode.vector.map((value) => value * deg(v.theta)) : [0, deg(v.theta), 0, deg(v.omega)];
      const common = { x0, horizon: v.horizon, plant, reference: v.mode === 'constant' ? v.force : 0 };
      if (v.mode === 'pulse') common.pulse = { start: 0.2, duration: 0.2, force: v.force };
      const exact = openLoop(design, 'exact', 0, common);
      // the linear model is defined for the nominal plant only
      const runs = Number(v.friction) === 1 ? [exact, openLoop(design, 'linear (local)', 0, { ...common, dynamics: 'linear' })] : [exact];
      return {
        runs, rig: true,
        charts: [
          ...stateCharts(runs).slice(0, 2),
          { title: 'Phase portrait', x: 'θ (deg)', y: 'ω (deg/s)', marker: (t) => { const r = exact.data.findLast((d) => d.t <= t + 1e-9) ?? exact.data[0]; return [toDeg(r.x[1]), toDeg(r.x[3])]; }, series: runs.map((r, i) => ({ name: r.label, points: r.data.map((d) => [toDeg(d.x[1]), toDeg(d.x[3])]), color: i ? 'b' : 'a', dash: !!i })) },
          timeChart('Mechanical energy of the exact plant', 'E (J)', [exact], (r) => energy(r.x, derived(plant))),
          // the modes belong to the nominal plant released with no force
          ...(Number(v.friction) === 1 && v.mode === 'none' ? modeCharts(lab, x0, exact, v.horizon) : []),
        ],
        status: Number(v.friction) === 1 ? '' : 'The linear model is built for nominal damping, so only the exact plant is shown.',
      };
    },
  },
  structure: {
    title: 'Poles, zeros and frequency response',
    controls: [pick('output', 'Output', 'position', [['position', 'cart position, corrected model'], ['angle', 'pole angle, corrected model'], ['historical position', 'cart position, historical matrix']]), num('force', 'Step force (N)', 10, -50, 50, 5), num('horizon', 'Step duration (s)', 1.5, 0.5, 3, 0.5)],
    run(v, { design, lab }) {
      const tf = lab.tf[v.output], response = bode(tf.num, tf.den);
      const angle = v.output === 'angle';
      const historical = v.output === 'historical position';
      const d = historical ? { ...design, A: design.A.map((r, i) => r.map((a, j) => ((i === 2 && j === 3) || (i === 3 && j === 2) ? -a : a))) } : design;
      const run = openLoop(d, 'linear model', v.force, { reference: v.force, horizon: v.horizon, dynamics: 'linear', outputStep: 0.005 });
      return {
        runs: [run], rig: false,
        charts: [
          poleZero('Poles and zeros', tf.poles, tf.zeros),
          { title: 'Magnitude', x: 'frequency (rad/s)', y: 'dB', logX: true, series: [{ name: 'magnitude', points: response.mag, color: 'a' }] },
          { title: 'Phase', x: 'frequency (rad/s)', y: 'deg', logX: true, series: [{ name: 'phase', points: response.phase, color: 'a' }] },
          timeChart(angle ? 'Angle after a force step' : 'Cart position after a force step', angle ? 'θ (deg)' : 'p (m)', [run], (r) => (angle ? toDeg(r.x[1]) : r.x[0])),
        ],
        table: { head: ['Quantity', 'Value'], rows: [['Zeros (1/s)', rootText(tf.zeros)], ['Poles (1/s)', rootText(tf.poles)], ['Numerator, highest power first', tf.num.map(format).join(', ')], ['Denominator, highest power first', tf.den.map(format).join(', ')]] },
      };
    },
  },
  sensors: {
    title: 'What the sensors can see',
    controls: [pick('sensors', 'Measured', 'angle', [['position+angle', 'cart position and pole angle'], ['position', 'cart position only'], ['angle', 'pole angle only']]), num('offset', 'Initial cart position (m)', 0.5, 0, 2, 0.25)],
    run(v, { design, lab }) {
      const info = lab.sensors[v.sensors];
      const still = openLoop(design, 'cart at origin', 0, { x0: [0, deg(0.5), 0, 0], horizon: 1.5, dynamics: 'linear' });
      const moved = openLoop(design, 'cart shifted', 0, { x0: [v.offset, deg(0.5), 0, 0], horizon: 1.5, dynamics: 'linear' });
      const outputs = { 'position+angle': [0, 1], position: [0], angle: [1] }[v.sensors];
      const names = [['Measured cart position', 'p (m)', (r) => r.x[0]], ['Measured pole angle', 'θ (deg)', (r) => toDeg(r.x[1])]];
      return {
        runs: [still, moved], rig: false,
        charts: outputs.map((i) => timeChart(names[i][0], names[i][1], [still, moved], names[i][2])),
        table: { head: ['Quantity', 'Value'], rows: [['Controllability rank (one force input)', `${lab.controllability_rank} of 4`], ['Observability rank', `${info.rank} of 4`], ['Unobservable modes (1/s)', info.unobservable_modes.length ? rootText(info.unobservable_modes) : 'none']] },
        status: info.rank < 4 ? 'The two runs start at different cart positions, and this measurement is the same for both.' : 'The measurement tells the two starting positions apart.',
      };
    },
  },
  tracking: {
    title: 'State feedback and position tracking',
    controls: [controllerPick('controller', 'Design', 'PP'), num('reference', 'Position reference (m)', 1, -1.5, 1.5, 0.25), num('offset', 'Unknown constant force (N)', 0, -5, 5, 0.5), check('prefilter', 'Use the designed reference gain', true)],
    run(v, { design, lab }) {
      const base = design.controllers[v.controller];
      const law = { ...base, kr: v.prefilter ? base.kr : 1 };
      const options = { reference: v.reference, horizon: 70 };
      if (v.offset) options.pulse = { start: 0, duration: 71, force: v.offset };
      const run = execute(design, v.controller, options, v.controller, law);
      return {
        runs: [run], rig: true, target: v.reference,
        charts: [...stateCharts([run], { p: [{ y: v.reference, name: 'reference' }] }), poleZero('Closed-loop poles', lab.closed_loop_poles[v.controller], [])],
        table: { head: ['Quantity', 'Value'], rows: [['Gain K', base.K.map(format).join(', ')], ['Prefilter kr used', format(law.kr)], ['Final position (m)', fmt(run.data.at(-1).x[0])], ['Final position error (m)', fmt(v.reference - run.data.at(-1).x[0])], ['2 % settling (s)', fmt(run.metrics.settling_2pct_s)], ['Overshoot (%)', fmt(run.metrics.overshoot_pct)]] },
        status: v.prefilter ? '' : 'With a reference gain of 1 instead of the designed one, the cart settles far from the reference.',
      };
    },
  },
  placement: {
    title: 'Place the four poles yourself',
    controls: [num('s1', 'First pair: decay rate (1/s)', 0.33, 0.1, 3, 0.01), num('w1', 'First pair: frequency (rad/s)', 0.66, 0, 2, 0.01), num('s2', 'Second pair: decay rate (1/s)', 0.18, 0.1, 1.5, 0.01), num('w2', 'Second pair: frequency (rad/s)', 0.18, 0, 1.5, 0.01), num('reference', 'Position reference (m)', 1, -1.5, 1.5, 0.25)],
    run(v, { design }) {
      const poles = [[-v.s1, v.w1], [-v.s1, -v.w1], [-v.s2, v.w2], [-v.s2, -v.w2]];
      const chosen = placement(design, poles);
      const options = { reference: v.reference, horizon: 70, angleLimit: TILT };
      const yours = execute(design, 'custom', options, 'your poles', { name: 'custom', kind: 'state', K: chosen.K, kr: chosen.kr });
      const original = execute(design, 'PP', options, 'original poles');
      const runs = [yours, original];
      const robust = (K) => [massLimit(design.plant, K), periodLimit(design.A, design.B, K)];
      const [mass, period] = robust(chosen.K), [massOriginal, periodOriginal] = robust(design.controllers.PP.K);
      const factor = (m) => (m === null ? 'over 5' : format(m));
      return {
        runs, rig: true, target: v.reference,
        charts: [
          { title: 'Requested and achieved closed-loop poles', x: 'real part (1/s)', y: 'imaginary part (1/s)', equal: true, series: [{ name: 'requested', points: chosen.requested, markers: 'o', color: 'a' }, { name: 'achieved', points: chosen.achieved, markers: 'x', color: 'b' }] },
          ...stateCharts(runs, { p: [{ y: v.reference, name: 'reference' }] }),
        ],
        tables: [
          { head: ['Design', 'Value'], rows: [['Requested poles (1/s)', rootText(chosen.requested)], ['Achieved poles (1/s)', rootText(chosen.achieved)], ['Largest distance, one-to-one pairing (1/s)', format(chosen.error)], ['Characteristic polynomial, largest relative error', format(chosen.residual)], ['Gain K (N/m, N/rad, N·s/m, N·s/rad)', chosen.K.map((k) => k.toFixed(3)).join(', ')], ['Reference gain kr (N/m)', chosen.kr.toFixed(4)]] },
          { head: ['Response and robustness', 'your poles', 'original poles'], rows: [
            ['2 % settling (s)', fmt(yours.metrics.settling_2pct_s), fmt(original.metrics.settling_2pct_s)],
            ['Overshoot (%)', fmt(yours.metrics.overshoot_pct), fmt(original.metrics.overshoot_pct)],
            ['Peak force (N)', fmt(yours.metrics.peak_force_N), fmt(original.metrics.peak_force_N)],
            ['Largest lean (deg)', fmt(yours.metrics.max_angle_deg), fmt(original.metrics.max_angle_deg)],
            ['Linear model stable up to this pendulum mass factor', factor(mass), factor(massOriginal)],
            ['Stable up to this update period (s)', fmt(period), fmt(periodOriginal)],
          ] },
        ],
        status: ['The gain is computed in your browser by Ackermann’s formula. No force limit or rail here.', ...chosen.warnings].join(' '),
      };
    },
  },
  comparison: {
    title: 'Pole placement and LQR on the same step',
    controls: [controllerPick('first', 'Controller A', 'PP'), controllerPick('second', 'Controller B', 'LQR R=0.1'), num('reference', 'Position step (m)', 1, 0.25, 1.5, 0.25), num('horizon', 'Duration (s)', 70, 20, 90, 10), num('push', 'Disturbance push at 30 s (N)', 0, 0, 100, 10), check('rail', 'Stop at a ±2.5 m rail', false)],
    run(v, { design }) {
      const options = { reference: v.reference, horizon: v.horizon };
      if (v.rail) options.rail = RAIL_M;
      if (v.push) options.pulse = { start: 30, duration: 0.5, force: v.push };
      const runs = [execute(design, v.first, options, `A: ${v.first}`), execute(design, v.second, options, `B: ${v.second}`)];
      const all = STATE_FEEDBACK.map((n) => execute(design, n, { reference: v.reference, horizon: v.horizon }, n));
      const squared = (run) => run.metrics.rms_force_N ** 2 * run.end;
      return {
        runs, rig: true, target: v.reference, rail: v.rail ? RAIL_M : null,
        charts: [
          ...stateCharts(runs),
          { title: 'Effort against settling time, undisturbed step', x: '2 % settling time (s)', y: 'peak |F| (N)', series: all.map((r, i) => ({ name: r.label, points: r.metrics.settling_2pct_s === null ? [] : [[r.metrics.settling_2pct_s, r.metrics.peak_force_N]], markers: i === 0 ? 'x' : 'o', color: i === 0 ? 'b' : 'a' })) },
        ],
        status: v.push && v.horizon <= 30 ? 'The push at 30 s is not inside this run, so it is never applied.' : '',
        table: metricTable(runs, [...COMMON, ['Rise (s)', (m) => fmt(m.rise_10_90_s)], ['2 % settling (s)', (m) => fmt(m.settling_2pct_s)], ['Overshoot (%)', (m) => fmt(m.overshoot_pct)], ['RMS F (N)', (m) => fmt(m.rms_force_N)], ['∫F² dt (N²s)', (m, r) => fmt(squared(r))]]),
      };
    },
  },
  limits: {
    title: 'Force limit, rail length and initial lean',
    controls: [num('theta', 'Initial angle (deg)', 5, 1, 12, 1), num('cap', 'Force limit (N)', 100, 10, 250, 10), num('rail', 'Rail half-length (m)', 2.5, 1, 6, 0.5), controllerPick('first', 'Controller A', 'PP'), controllerPick('second', 'Controller B', 'LQR R=0.01')],
    run(v, { design }) {
      const options = { x0: [0, deg(v.theta), 0, 0], cap: v.cap, rail: v.rail, angleLimit: TILT, horizon: 70 };
      const runs = [execute(design, v.first, options, `A: ${v.first}`), execute(design, v.second, options, `B: ${v.second}`)];
      const needed = (design.plant.M + design.plant.m) * design.plant.g * Math.tan(deg(v.theta));
      return {
        runs, rig: true, rail: v.rail,
        charts: [...stateCharts(runs, { p: limitLines(v.rail, 'rail'), f: limitLines(v.cap, 'limit') }), timeChart('Commanded force before the limit', 'F (N)', runs, (r) => r.command)],
        table: metricTable(runs, [...COMMON, ['Peak command (N)', (m) => fmt(m.peak_command_N)], ['Saturated (s)', (m) => fmt(m.saturation_s)]]),
        status: v.cap < needed ? `The limit is below the ${format(needed)} N needed to start reversing this fall.` : `Starting to reverse this fall needs more than ${format(needed)} N.`,
      };
    },
  },
  perturbation: {
    title: 'Push, parameter mismatch and sampled control',
    controls: [controllerPick('first', 'Controller A', 'PP'), controllerPick('second', 'Controller B', 'LQR R=0.01'), num('push', 'Push at 1 s for 0.5 s (N)', 20, -150, 150, 10), num('mass', 'Pendulum mass factor', 1, 0.5, 2.5, 0.05), num('damping', 'Damping factor', 1, 0, 50, 1), pick('period', 'Control update', '0', [['0', 'continuous'], ['0.05', 'every 0.05 s'], ['0.1', 'every 0.1 s'], ['0.2', 'every 0.2 s'], ['0.3', 'every 0.3 s'], ['0.4', 'every 0.4 s']])],
    run(v, { design }) {
      const options = { x0: [0, deg(0.5), 0, 0], cap: 200, rail: RAIL_M, angleLimit: TILT, horizon: 70, plant: plantWith(design, { m: v.mass, c: v.damping, gamma: v.damping }) };
      if (v.push) options.pulse = { start: 1, duration: 0.5, force: v.push };
      if (Number(v.period)) options.samplePeriod = Number(v.period);
      const runs = [execute(design, v.first, options, `A: ${v.first}`), execute(design, v.second, options, `B: ${v.second}`)];
      return {
        runs, rig: true, rail: RAIL_M,
        charts: [...stateCharts(runs, { p: limitLines(RAIL_M, 'rail') }), timeChart('External push (not an actuator command)', 'N', [runs[0]], (r) => r.disturbance)],
        table: metricTable(runs, [...COMMON, ['RMS F (N)', (m) => fmt(m.rms_force_N)], ['Recovery after push', (m) => (m.disturbance_outcome === 'recovered' ? `${fmt(m.recovery_after_s)} s` : m.disturbance_outcome ?? 'no push')]]),
        status: 'Gains are those designed for the nominal plant; they are not redesigned here.',
      };
    },
  },
  estimator: {
    title: 'Feedback from an estimated state',
    controls: [pick('sensors', 'Measured', 'position+angle', [['position+angle', 'cart position and pole angle'], ['position', 'cart position only']]), check('noise', 'Sensor noise', true), num('seed', 'Noise seed', 2026, 2026, 2035, 1), num('guess', 'Initial angle estimate error (deg)', 0, -3, 3, 0.5), num('mass', 'True pendulum mass factor', 1, 0.7, 1.5, 0.05), num('push', 'Push at 8 s (N)', 0, 0, 100, 10)],
    run(v, { design, lab }) {
      const both = v.sensors === 'position+angle';
      const std = both ? [0.002, deg(0.1)] : [0.002];
      const options = {
        x0: [0, deg(2), 0, 0], rail: RAIL_M, angleLimit: TILT, horizon: 20, samplePeriod: 0.01,
        plant: plantWith(design, { m: v.mass }),
        observer: { seed: v.seed, noise_std: v.noise ? std : std.map(() => 0), initialEstimate: [0, deg(2 + v.guess), 0, 0] },
      };
      if (v.push) options.pulse = { start: 8, duration: 0.5, force: v.push };
      const run = execute({ ...design, observer: lab.observers[v.sensors] }, 'LQR R=0.1', options, 'LQR R=0.1 with observer');
      const rms = [0, 1, 2, 3].map((i) => {
        const half = run.data.filter((r) => r.t >= run.end / 2);
        return Math.sqrt(half.reduce((s, r) => s + (r.x[i] - r.estimate[i]) ** 2, 0) / half.length);
      });
      const trio = (title, y, i, scale, sensor) => ({
        title, y, x: 'time (s)', time: true,
        series: [
          ...(sensor === null ? [] : [{ name: 'measured', points: run.data.filter((r) => r.measurement).map((r) => [r.t, scale(r.measurement[sensor])]), color: 'ok' }]),
          { name: 'true', points: series(run, (r) => scale(r.x[i])), color: 'a' },
          { name: 'estimate', points: series(run, (r) => scale(r.estimate[i])), color: 'b', dash: true },
        ],
      });
      return {
        runs: [run], rig: true, rail: RAIL_M,
        charts: [
          trio('Cart position', 'p (m)', 0, (q) => q, 0),
          trio('Pole angle', 'θ (deg)', 1, toDeg, both ? 1 : null),
          trio('Cart velocity (never measured)', 'v (m/s)', 2, (q) => q, null),
          timeChart('Angle estimation error', 'θ − estimate (deg)', [run], (r) => toDeg(r.x[1] - r.estimate[1])),
          timeChart('Applied actuator force', 'F (N)', [run], (r) => r.applied),
        ],
        status: v.guess === -2 ? 'The estimate starts at zero, as in the stored runs.' : 'The stored runs start the estimate at zero: set the estimate error to −2° to match them.',
        table: { head: ['Quantity', 'Value'], rows: [['Outcome', run.metrics.status], ['RMS force (N)', fmt(run.metrics.rms_force_N)], ['RMS position error, second half (m)', fmt(rms[0])], ['RMS angle error, second half (deg)', fmt(toDeg(rms[1]))]] },
      };
    },
  },
  geometry: {
    title: 'Where the output is measured changes its zeros',
    controls: [num('r', 'Height r of the output point, y = p − r sin θ (m)', 1, 0, 4, 0.05), pick('damping', 'Rotational damping γ', '1', [['1', 'nominal'], ['0', 'none'], ['1000', '1000 × nominal']])],
    run(v, { design, lab }) {
      const plant = plantWith(design, { gamma: Number(v.damping) });
      const p = derived(plant);
      const zeros = quadraticRoots(p.Jt - p.h * v.r, p.gamma, -p.h * p.g);
      const tf = transferFunction(plant, v.r);
      // root iteration leaves rounding dust on the pole at the origin and on real poles
      const poles = roots(tf.den).map((r) => r.map((v) => (Math.abs(v) < 1e-9 ? 0 : v)));
      const response = bode(tf.num, tf.den, -4, 2);
      const marks = frequencyMarks(poles, zeros, 1e-4);
      const labelled = poleZero('Zeros of y / F', poles, zeros);
      labelled.series[0].labels = rootLabels('p', poles);
      if (labelled.series[1]) labelled.series[1].labels = rootLabels('z', zeros);
      // the linear model of the selected plant, under the gain designed for nominal damping
      const selected = { ...design, ...stateSpace(plant) };
      const run = execute(selected, 'LQR R=0.01', { reference: 1, horizon: 12, dynamics: 'linear', plant }, 'linear LQR step');
      const closed = eigenvalues(closedLoop(selected.A, selected.B, design.controllers['LQR R=0.01'].K));
      const output = (r) => r.x[0] - v.r * Math.sin(r.x[1]);
      return {
        runs: [run], rig: false,
        charts: [
          labelled,
          { title: 'Magnitude of y / F', x: 'frequency (rad/s)', y: 'dB', logX: true, marks, series: [{ name: 'magnitude', points: response.mag, color: 'a' }] },
          { title: 'Phase of y / F', x: 'frequency (rad/s)', y: 'deg', logX: true, marks, series: [{ name: 'phase', points: response.phase, color: 'a' }] },
          { title: 'Closed-loop 1 m step: two outputs', x: 'time (s)', y: 'm', time: true, series: [{ name: 'cart position p', points: series(run, (r) => r.x[0]), color: 'a' }, { name: 'output y', points: series(run, output), color: 'b', dash: true }] },
        ],
        tables: [{ head: ['Mark', 'Frequency (rad/s)', 'What it is'], rows: marks.map((m) => [m.name, format(m.x), `${m.word}${m.rightHalfPlane ? ', in the right half-plane' : ', in the left half-plane'}`]) },
          { head: ['Quantity', 'Value'], rows: [['Zeros (1/s)', rootText(zeros)], ['Zeros in the right half-plane', String(zeros.filter((z) => z[0] > 1e-9).length)], ['Height where the s² term vanishes, Jt / h (m)', format(p.Jt / p.h)], ['Lowest y in the first 2 s (m)', fmt(Math.min(...run.data.filter((r) => r.t <= 2).map(output)))], ['Poles (1/s)', rootText(poles)], ['Closed-loop step: gain designed at nominal damping, poles with this damping (1/s)', rootText(closed)]] }],
        status: 'The plant is unstable open loop: the curves are the transfer function on the imaginary axis, not a response you could measure.',
      };
    },
  },
  paradox: {
    title: 'Angle-only feedback against full-state feedback',
    controls: [num('theta', 'Initial angle (rad)', 0.2, 0.05, 0.5, 0.05), pick('rail', 'Rail', 'none', [['none', 'unlimited'], ['2.5', '±2.5 m'], ['10', '±10 m']]), pick('cap', 'Force limit', 'none', [['none', 'unlimited'], ['150', '150 N'], ['300', '300 N']]), num('horizon', 'Duration (s)', 10, 2, 30, 1)],
    run(v, { design }) {
      const options = { x0: [0, v.theta, 0, 0], horizon: v.horizon };
      if (v.rail !== 'none') options.rail = Number(v.rail);
      if (v.cap !== 'none') options.cap = Number(v.cap);
      const angle = execute(design, 'Angle-only', options, 'angle-only');
      const full = execute(design, 'LQR R=0.01', options, 'LQR R=0.01');
      const runs = [angle, full], law = design.controllers['Angle-only'], plant = derived(design.plant);
      const residual = (r) => rhs(r.x, r.applied, plant)[3] - (-(law.wn ** 2) * r.x[1] - 2 * law.zeta * law.wn * r.x[3]);
      const cap = options.cap ?? null;
      const clipped = (r) => cap !== null && Math.abs(r.command) > cap;
      const largest = (rows) => (rows.length ? Math.max(...rows.map((r) => Math.abs(residual(r)))) : null);
      const firstClip = angle.data.find(clipped);
      const last = angle.data.at(-1);
      const REASONS = { horizon: 'none: the run reached its full duration', 'rail limit': 'the cart reached the rail', 'decoupling singularity': 'cos θ fell to 0.001: the force lost its authority over the angle' };
      const [positionChart, angleChart] = stateCharts(runs, options.rail ? { p: limitLines(options.rail, 'rail') } : {});
      return {
        runs, rig: true, rail: options.rail ?? null,
        charts: [
          positionChart, angleChart,
          timeChart('Force applied by the actuator', 'F (N)', runs, (r) => r.applied, { lines: cap === null ? [] : limitLines(cap, 'limit') }),
          timeChart('Force the law commands, on a logarithmic scale (not applied beyond the limit)', 'log₁₀ |u / 1 N|', runs, (r) => Math.log10(Math.max(1, Math.abs(r.command))), { lines: cap === null ? [] : [{ y: Math.log10(cap), name: 'actuator limit' }] }),
          timeChart('Authority of the force over the angle, angle-only run', 'cos θ', [angle], (r) => Math.cos(r.x[1]), { lines: [{ y: 0, name: 'singularity' }] }),
          timeChart('Cart velocity: the dynamics the law leaves free', 'v (m/s)', runs, (r) => r.x[2]),
          timeChart('Departure from the target angle equation, angle-only run', 'θ̈ − target (rad/s²)', [angle], residual),
        ],
        tables: [
          { head: ['Angle-only run', 'Value'], rows: [
            ['Why it ended', REASONS[angle.reason] ?? angle.reason],
            ['When (s)', angle.end.toFixed(3)],
            ['Force first clipped at (s)', firstClip ? firstClip.t.toFixed(3) : 'never'],
            ['Time clipped (s)', fmt(angle.metrics.saturation_s)],
            ['Largest commanded |u| (N)', fmt(angle.metrics.peak_command_N)],
            ['Largest applied |F| (N)', fmt(angle.metrics.peak_force_N)],
            ['Largest |θ̈ − target| while not clipped (rad/s²)', fmt(largest(angle.data.filter((r) => !clipped(r))))],
            ['Largest |θ̈ − target| while clipped (rad/s²)', fmt(largest(angle.data.filter(clipped)))],
            ['Final angle (deg) and cos θ', `${toDeg(last.x[1]).toFixed(2)}, ${Math.cos(last.x[1]).toFixed(4)}`],
          ] },
          metricTable(runs, [...COMMON, ['Final p (m)', (m) => fmt(m.final_state[0])], ['Final v (m/s)', (m) => fmt(m.final_state[2])], ['First force (N)', (m, r) => fmt(r.data[0].command)]]),
        ],
        status: cap === null ? 'No force limit: commanded and applied force are the same.' : firstClip ? 'The force is clipped: from that moment the cancellation is no longer exact.' : 'This limit is never reached.',
      };
    },
  },
  review: {
    title: 'Design review against a specification',
    controls: [controllerPick('first', 'Candidate A', 'PP'), controllerPick('second', 'Candidate B', 'LQR R=0.01'), num('reference', 'Position step (m)', 1, 0.5, 2, 0.25), num('rail', 'Rail half-length (m)', 2.5, 1.25, 4, 0.25), num('cap', 'Force limit (N)', 100, 1, 200, 1), num('settle', 'Required 2 % settling (s)', 30, 10, 60, 5), pick('period', 'Control update', '0.05', [['0.01', 'every 0.01 s'], ['0.05', 'every 0.05 s'], ['0.2', 'every 0.2 s']])],
    run(v, { design }) {
      const options = { reference: v.reference, horizon: 70, rail: v.rail, cap: v.cap, angleLimit: TILT, samplePeriod: Number(v.period), pulse: { start: 40, duration: 0.5, force: 20 } };
      const runs = [execute(design, v.first, options, `A: ${v.first}`), execute(design, v.second, options, `B: ${v.second}`)];
      const settled = (run) => {
        const before = run.data.filter((r) => r.t <= 40);
        if (run.end < 40) return null;
        let last = -1;
        before.forEach((r, i) => { if (Math.abs(r.x[0] / v.reference - 1) > 0.02) last = i; });
        return last + 1 < before.length ? before[last + 1]?.t ?? 0 : null;
      };
      const verdict = (ok) => (ok ? 'pass' : 'FAIL');
      return {
        runs, rig: true, rail: v.rail, target: v.reference,
        charts: stateCharts(runs, { p: [...limitLines(v.rail, 'rail'), { y: v.reference, name: 'reference' }] }),
        table: metricTable(runs, [
          ['Settles in time', (m, r) => { const s = settled(r); return `${verdict(s !== null && s <= v.settle)} (${fmt(s, ' s')})`; }],
          ['Stays on rail and upright', (m) => verdict(m.reason === 'horizon')],
          ['Never saturates', (m) => `${verdict(m.saturation_s === 0)} (peak command ${format(m.peak_command_N)} N)`],
          ['Back in the bands after a 20 N push at 40 s', (m) => `${verdict(m.recovered)} (${m.disturbance_outcome === 'recovered' ? fmt(m.recovery_after_s, ' s') : m.disturbance_outcome})`],
        ]),
        status: 'One scenario and one set of numbers: a pass here is not a robustness guarantee.',
      };
    },
  },
};

export const defaults = (id) => Object.fromEntries(experiments[id].controls.map((c) => [c.id, c.value]));
