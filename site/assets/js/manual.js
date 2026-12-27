// Lesson 1: balance the pole by hand, or watch a scripted controller do it.
import { rhs, derived, controlForce } from './engine/model.js';
import { rig } from './rig.js';

const PUSH = 150, DT = 0.01, LIMIT = (30 * Math.PI) / 180;

export function manual(host, design) {
  host.classList.add('xp');
  const body = document.createElement('div');
  body.className = 'xp-body';
  host.replaceChildren(body);
  const status = document.createElement('p');
  status.className = 'xp-status';
  status.setAttribute('role', 'status');
  const stage = document.createElement('div');
  const buttons = document.createElement('div');
  buttons.className = 'stage-buttons';
  body.append(status, stage, buttons);
  const view = rig(stage, { extent: 3, rail: 2.5, label: 'Cart and pendulum that you push left and right' });
  const plant = derived(design.plant);

  let x, t, mode = null, held = 0, frame = null, previous = null, spare = 0, lean = 3;
  const make = (text, on) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.textContent = text;
    if (on) b.addEventListener('click', on);
    buttons.append(b);
    return b;
  };
  const reset = () => {
    cancelAnimationFrame(frame);
    mode = null; held = 0; t = 0; x = [0, (lean * Math.PI) / 180, 0, 0];
    view.set(x[0], x[1], 0);
    status.textContent = `Ready. The pole leans ${lean > 0 ? 'left' : 'right'} by ${Math.abs(lean)}°. Press Start, then hold ← or → (keys or buttons).`;
  };
  const step = () => {
    const force = mode === 'script' ? Math.max(-200, Math.min(200, controlForce(design.controllers['LQR R=0.01'], x, 0))) : held * PUSH;
    const add = (a, k, h) => a.map((v, i) => v + h * k[i]);
    const k1 = rhs(x, force, plant), k2 = rhs(add(x, k1, DT / 2), force, plant), k3 = rhs(add(x, k2, DT / 2), force, plant), k4 = rhs(add(x, k3, DT), force, plant);
    x = x.map((v, i) => v + (DT / 6) * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]));
    t += DT;
    view.set(x[0], x[1], force);
    let end = null;
    if (Math.abs(x[1]) >= LIMIT) end = `The pole passed 30° after ${t.toFixed(1)} s.`;
    else if (Math.abs(x[0]) >= 2.5) end = `The cart reached the end of the rail after ${t.toFixed(1)} s.`;
    else if (t >= 20) end = 'Still up after 20 s.';
    if (end) { mode = null; status.textContent = end; }
    else if (mode === 'script') status.textContent = `Scripted controller (LQR R=0.01): t = ${t.toFixed(1)} s, θ = ${((x[1] * 180) / Math.PI).toFixed(2)}°`;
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
    status.textContent = kind === 'script' ? 'Scripted controller running.' : 'Go. Half speed.';
    frame = requestAnimationFrame(loop);
  };

  make('Start', () => start('hand'));
  for (const [text, dir, key] of [['← Push left', -1, 'ArrowLeft'], ['Push right →', 1, 'ArrowRight']]) {
    const b = make(text);
    const press = (e) => { e.preventDefault(); held = dir; };
    const release = () => { if (held === dir) held = 0; };
    b.addEventListener('pointerdown', press);
    for (const type of ['pointerup', 'pointercancel', 'pointerleave', 'blur']) b.addEventListener(type, release);
    b.addEventListener('keydown', (e) => { if (e.key === ' ' || e.key === 'Enter') press(e); });
    b.addEventListener('keyup', release);
    addEventListener('keydown', (e) => { if (mode === 'hand' && e.key === key) press(e); });
    addEventListener('keyup', (e) => { if (e.key === key) release(); });
  }
  make('Scripted demonstration', () => start('script'));
  make('Stop and reset', () => { lean = -lean; reset(); });
  reset();
}
