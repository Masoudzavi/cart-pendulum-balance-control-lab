// The cart and pendulum drawn from computed states. Position is to scale; cart and rod sizes are not.
import { svg } from './charts.js';

const H = 170, FLOOR = 138, ROD = 78;

export function rig(host, { extent, rail = null, target = 0, color = 'a', label }) {
  const narrow = matchMedia('(max-width: 520px)').matches;
  const W = narrow ? 380 : 640;
  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, class: 'rig', role: 'img', 'aria-label': label }, host);
  const sx = (p) => W / 2 + (p / extent) * (W / 2 - 60);
  svg('line', { x1: 10, x2: W - 10, y1: FLOOR + 14, y2: FLOOR + 14, stroke: 'var(--control)', 'stroke-width': 2 }, root);
  const step = (extent > 12 ? 10 : extent > 4 ? 2 : 0.5) * (narrow ? 2 : 1);
  for (let v = -Math.floor(extent / step) * step; v <= extent + 1e-9; v += step) {
    svg('line', { x1: sx(v), x2: sx(v), y1: FLOOR + 14, y2: FLOOR + 19, stroke: 'var(--control)' }, root);
    svg('text', { x: sx(v), y: H - 2, 'text-anchor': 'middle', fill: 'var(--muted)', 'font-size': 11 }, root, `${Number(v.toFixed(1))} m`);
  }
  // the limit applies to the centre of the cart (the pivot): the run ends when it reaches this line
  if (rail !== null) {
    for (const end of [-rail, rail]) {
      svg('line', { x1: sx(end), x2: sx(end), y1: 30, y2: FLOOR + 14, stroke: 'var(--bad)', 'stroke-width': 2, 'stroke-dasharray': '6 3' }, root);
      svg('text', { x: sx(end), y: 24, 'text-anchor': 'middle', fill: 'var(--bad)', 'font-size': 11 }, root, 'limit');
    }
  }
  svg('line', { x1: sx(target), x2: sx(target), y1: 12, y2: FLOOR + 14, stroke: 'var(--ok)', 'stroke-dasharray': '4 5' }, root);
  const offView = svg('text', { x: W / 2, y: 16, 'text-anchor': 'middle', fill: 'var(--bad)', 'font-size': 13 }, root);
  const group = svg('g', {}, root);
  svg('rect', { x: -28, y: FLOOR - 14, width: 56, height: 22, rx: 4, fill: `var(--${color === 'b' ? 's2' : 's1'})` }, group);
  for (const x of [-18, 18]) svg('circle', { cx: x, cy: FLOOR + 9, r: 5, fill: 'var(--muted)' }, group);
  const rod = svg('line', { x1: 0, y1: FLOOR - 14, stroke: 'var(--text)', 'stroke-width': 5, 'stroke-linecap': 'round' }, group);
  const mass = svg('circle', { r: 11, fill: 'var(--text)' }, group);
  svg('circle', { cx: 0, cy: FLOOR - 14, r: 3.5, fill: 'var(--bg)' }, group);
  const force = svg('path', { stroke: 'var(--ok)', 'stroke-width': 3, fill: 'none' }, root);
  const push = svg('path', { stroke: 'var(--bad)', 'stroke-width': 3, fill: 'none', 'stroke-dasharray': '5 3' }, root);

  const arrow = (from, y, newtons) => {
    if (!Number.isFinite(newtons) || Math.abs(newtons) < 0.05) return '';
    const dir = Math.sign(newtons), length = 12 + Math.min(70, Math.abs(newtons) * 0.4), to = from + dir * length;
    return `M${from} ${y}H${to}M${to - dir * 8} ${y - 6}L${to} ${y}L${to - dir * 8} ${y + 6}`;
  };
  return {
    set(p, theta, applied = 0, disturbance = 0) {
      const x = sx(Math.max(-extent * 1.1, Math.min(extent * 1.1, p)));
      offView.textContent = Math.abs(p) > extent * 1.1 ? `cart is off view at ${p.toFixed(1)} m` : '';
      group.setAttribute('transform', `translate(${x} 0)`);
      // theta is counter-clockwise from upright: positive leans left on screen.
      const tipX = -ROD * Math.sin(theta), tipY = FLOOR - 14 - ROD * Math.cos(theta);
      rod.setAttribute('x2', tipX); rod.setAttribute('y2', tipY);
      mass.setAttribute('cx', tipX); mass.setAttribute('cy', tipY);
      force.setAttribute('d', arrow(x + Math.sign(applied) * 32, FLOOR - 4, applied));
      push.setAttribute('d', arrow(x + Math.sign(disturbance) * 32, FLOOR - 24, disturbance));
    },
  };
}
