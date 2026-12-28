// Where can the pendulum rest, and what happens if it is nudged? Gravity alone, cart force zero.
import { rhs, derived, energy } from './engine/model.js';
import { chart, svg, format } from './charts.js';

export function equilibriumState(design, lab, degrees) {
  const plant = derived(design.plant), theta = (degrees * Math.PI) / 180;
  const x = [0, theta, 0, 0];
  const acceleration = rhs(x, 0, plant)[3];
  const name = degrees === 0 ? 'upright' : Math.abs(degrees) === 180 ? 'hanging' : null;
  const poles = name ? lab.equilibria[name] : null;
  const kind = name === 'upright' ? 'unstable equilibrium' : name === 'hanging' ? 'stable equilibrium (damped oscillation)' : 'not an equilibrium';
  const effect = name ? 'no gravity torque: at rest it stays at rest' : `gravity turns the pole ${acceleration > 0 ? 'further counter-clockwise' : 'back clockwise'}, ${Math.abs(degrees) < 180 ? 'away from upright' : ''}`;
  return { theta, acceleration, potential: energy(x, plant), name, poles, kind, effect };
}

const poleText = (poles) => poles.map(([re, im]) => (Math.abs(im) < 1e-9 ? format(re) : `${format(re)} ${im > 0 ? '+' : '−'} ${format(Math.abs(im))}j`)).join(', ');

export function equilibriumDiagram(host, design, lab) {
  host.classList.add('xp');
  const body = document.createElement('div');
  body.className = 'xp-body';
  host.replaceChildren(body);
  const controls = document.createElement('div');
  controls.className = 'stage-buttons';
  const label = document.createElement('label');
  label.textContent = 'Pole angle from upright (deg) ';
  const slider = Object.assign(document.createElement('input'), { type: 'range', min: -180, max: 180, step: 5, value: 30 });
  slider.setAttribute('aria-label', 'Pole angle from upright in degrees');
  label.append(slider);
  const picture = document.createElement('div');
  picture.className = 'equilibrium';
  const text = document.createElement('p');
  text.setAttribute('role', 'status');
  const plot = document.createElement('div');
  body.append(controls, label, picture, text, plot);

  const root = svg('svg', { viewBox: '0 0 260 230', class: 'rig', role: 'img', 'aria-label': 'Cart and pole at the chosen angle. The sentence below describes it.' }, picture);
  svg('line', { x1: 20, x2: 240, y1: 133, y2: 133, stroke: 'var(--control)', 'stroke-width': 2 }, root);
  svg('rect', { x: 102, y: 110, width: 56, height: 22, rx: 4, fill: 'var(--s1)' }, root);
  svg('circle', { cx: 130, cy: 110, r: 82, fill: 'none', stroke: 'var(--line)', 'stroke-dasharray': '3 5' }, root);
  const rod = svg('line', { x1: 130, y1: 110, stroke: 'var(--text)', 'stroke-width': 5, 'stroke-linecap': 'round' }, root);
  const bob = svg('circle', { r: 11, fill: 'var(--text)' }, root);
  const turn = svg('path', { stroke: 'var(--bad)', 'stroke-width': 3, fill: 'none' }, root);

  const show = () => {
    const degrees = Number(slider.value), s = equilibriumState(design, lab, degrees);
    const tip = (a, r) => [130 - r * Math.sin(a), 110 - r * Math.cos(a)];
    const [x, y] = tip(s.theta, 82);
    rod.setAttribute('x2', x); rod.setAttribute('y2', y);
    bob.setAttribute('cx', x); bob.setAttribute('cy', y);
    // an arrow along the circle in the direction gravity turns the pole
    if (s.name) turn.setAttribute('d', '');
    else {
      const sweep = Math.sign(s.acceleration) * 0.45, [a, b] = tip(s.theta + sweep, 100), [c, d] = tip(s.theta, 100), [e, f] = tip(s.theta + sweep - Math.sign(sweep) * 0.14, 107), [g, h] = tip(s.theta + sweep - Math.sign(sweep) * 0.14, 93);
      turn.setAttribute('d', `M${c} ${d}A100 100 0 0 ${sweep > 0 ? 0 : 1} ${a} ${b}M${e} ${f}L${a} ${b}L${g} ${h}`);
    }
    text.textContent = `θ = ${degrees}°: ${s.kind}; ${s.effect.replace(/, $/, '')}. θ̈ at rest = ${format(s.acceleration)} rad/s². Potential energy ${format(s.potential)} J.${s.poles ? ` Linear-model eigenvalues (1/s): ${poleText(s.poles)}.` : ''}`;
    plot.replaceChildren();
    const curve = Array.from({ length: 73 }, (_, i) => [i * 5 - 180, equilibriumState(design, lab, i * 5 - 180).potential]);
    chart(plot, { title: 'Potential energy: a hilltop at upright, a valley at hanging', x: 'θ (deg)', y: 'V (J)', series: [{ name: 'V = h g cos θ', points: curve, color: 'a' }, { name: 'chosen angle', points: [[degrees, s.potential]], markers: 'o', color: 'b' }] });
  };
  for (const [name, value] of [['Upright', 0], ['Hanging', 180], ['Small lean', 10], ['Horizontal', 90]]) {
    const b = Object.assign(document.createElement('button'), { type: 'button', textContent: name });
    b.addEventListener('click', () => { slider.value = value; show(); });
    controls.append(b);
  }
  slider.addEventListener('input', show);
  show();
}
