// Push the cart by hand. Lesson 1 asks you to keep the pole up; the mechanics lab lets it swing.
import { rhs, derived, controlForce, energy } from './engine/model.js';
import { rig } from './rig.js';

const DT = 0.01;

export function manual(host, design) {
  const lab = host.dataset.mode === 'lab';
  const limit = ((lab ? 90 : 30) * Math.PI) / 180;
  host.classList.add('xp');
  const body = document.createElement('div');
  body.className = 'xp-body';
  host.replaceChildren(body);
  const status = document.createElement('p');
  status.className = 'xp-status';
  status.setAttribute('role', 'status');
  const readout = document.createElement('p');
  readout.className = 'readout';
  const stage = document.createElement('div');
  const settings = document.createElement('div');
  settings.className = 'stage-buttons';
  const buttons = document.createElement('div');
  buttons.className = 'stage-buttons';
  const stepping = document.createElement('div');
  stepping.className = 'stage-buttons';
  body.append(status, stage, readout, settings, buttons, stepping);
  const view = rig(stage, { extent: 3, rail: 2.5, label: 'Cart and pendulum that you push left and right' });
  const plant = derived(design.plant);

  let x, t, mode = null, held = 0, frame = null, previous = null, spare = 0, force = 0;
  const choose = (label, options, value) => {
    const wrap = document.createElement('label');
    wrap.textContent = `${label} `;
    const select = document.createElement('select');
    for (const [v, text] of options) select.add(new Option(text, v));
    select.value = value;
    wrap.append(select);
    settings.append(wrap);
    return select;
  };
  const push = choose('Push force', [[50, '50 N'], [150, '150 N'], [300, '300 N']], 150);
  const lean = choose('Initial lean', [[-10, '10° right'], [-3, '3° right'], [0, 'upright'], [3, '3° left'], [10, '10° left']], 3);

  const draw = () => {
    view.set(x[0], x[1], force);
    readout.textContent = `t ${t.toFixed(1)} s · p ${x[0].toFixed(3)} m · θ ${((x[1] * 180) / Math.PI).toFixed(1)}° · F ${force.toFixed(0)} N · E ${energy(x, plant).toFixed(1)} J`;
  };
  const reset = () => {
    cancelAnimationFrame(frame);
    mode = null; held = 0; t = 0; force = 0; x = [0, (Number(lean.value) * Math.PI) / 180, 0, 0];
    draw();
    status.textContent = 'Ready. Press Start and hold ← or → (arrow keys or buttons), or advance in 0.1 s steps.';
  };
  const over = () => {
    if (Math.abs(x[1]) >= limit) return `The pole passed ${lab ? 90 : 30}° after ${t.toFixed(1)} s.`;
    if (Math.abs(x[0]) >= 2.5) return `The cart reached the end of the rail after ${t.toFixed(1)} s.`;
    if (t >= 20 - 1e-9) return 'Reached 20 s.';
    return null;
  };
  const step = () => {
    force = mode === 'script' ? Math.max(-200, Math.min(200, controlForce(design.controllers['LQR R=0.01'], x, 0))) : held * Number(push.value);
    const add = (a, k, h) => a.map((v, i) => v + h * k[i]);
    const k1 = rhs(x, force, plant), k2 = rhs(add(x, k1, DT / 2), force, plant), k3 = rhs(add(x, k2, DT / 2), force, plant), k4 = rhs(add(x, k3, DT), force, plant);
    x = x.map((v, i) => v + (DT / 6) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]));
    t += DT;
    draw();
    const end = over();
    if (end) { mode = null; status.textContent = end; }
  };
  const loop = (now) => {
    // half speed, so that a person has time to react
    spare += Math.min(0.1, (now - (previous ?? now)) / 1000) * 0.5;
    previous = now;
    while (spare >= DT && mode) { step(); spare -= DT; }
    if (mode) frame = requestAnimationFrame(loop);
  };
  const start = (kind) => {
    reset();
    mode = kind; previous = null; spare = 0;
    status.textContent = kind === 'script' ? 'Scripted controller (LQR R=0.01) running.' : 'Running at half speed.';
    frame = requestAnimationFrame(loop);
  };
  const make = (row, text, on) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = text;
    if (on) b.addEventListener('click', on);
    row.append(b);
    return b;
  };

  make(buttons, 'Start', () => start('hand'));
  for (const [text, dir, key] of [['← Hold to push left', -1, 'ArrowLeft'], ['Hold to push right →', 1, 'ArrowRight']]) {
    const b = make(buttons, text);
    b.className = 'hold';
    const press = (e) => { e.preventDefault(); held = dir; b.setAttribute('aria-pressed', 'true'); };
    const release = () => { if (held === dir) held = 0; b.setAttribute('aria-pressed', 'false'); };
    release();
    b.addEventListener('pointerdown', press);
    b.addEventListener('contextmenu', (e) => e.preventDefault());
    for (const type of ['pointerup', 'pointercancel', 'pointerleave', 'blur']) b.addEventListener(type, release);
    b.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') press(e); });
    b.addEventListener('keyup', release);
    addEventListener('keydown', (e) => { if (mode === 'hand' && e.key === key) press(e); });
    addEventListener('keyup', (e) => { if (e.key === key) release(); });
    addEventListener('blur', release);
  }
  if (!lab) make(buttons, 'Scripted demonstration', () => start('script'));
  make(buttons, 'Stop and reset', reset);
  for (const [text, dir] of [['Step 0.1 s, push left', -1], ['Step 0.1 s, no force', 0], ['Step 0.1 s, push right', 1]]) {
    make(stepping, text, () => {
      cancelAnimationFrame(frame);
      mode = null;
      if (over()) return;
      held = dir;
      for (let i = 0; i < 10 && !over(); i++) step();
      held = 0;
      status.textContent = over() ?? 'Stepped 0.1 s.';
    });
  }
  lean.addEventListener('change', reset);
  reset();
}
