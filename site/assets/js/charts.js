// Small SVG line charts. Colours come from CSS variables, so both themes share one drawing.
const NS = 'http://www.w3.org/2000/svg';
const VARS = { a: 's1', b: 's2', ok: 's3', m: 'muted' };
const M = { l: 58, r: 14, t: 12, b: 40 };
// a narrower drawing on phones keeps the labels readable after scaling
const narrow = () => globalThis.matchMedia?.('(max-width: 520px)').matches;

export function svg(tag, attrs = {}, parent = null, text = null) {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  if (text !== null) node.textContent = text;
  if (parent) parent.append(node);
  return node;
}

export function ticks(lo, hi, n = 5) {
  const raw = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const out = [];
  for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-6; v += step) out.push(Math.abs(v) < step * 1e-6 ? 0 : v);
  return out;
}

// Tick labels take their decimals from the spacing, so neighbouring ticks never read the same.
export const tickLabel = (v, step) => (step > 0 && step < 1e4 && Math.abs(v) < 1e6 && step >= 1e-6 ? v.toFixed(Math.max(0, Math.ceil(-Math.log10(step) - 1e-9))) : format(v));

export const format = (v) => {
  if (!Number.isFinite(v)) return '–';
  const a = Math.abs(v);
  if (a >= 10000 || (a > 0 && a < 0.001)) return v.toExponential(1);
  return String(Number(v.toPrecision(3)));
};

// Keeps the lowest and highest point of every bucket, so peaks survive drawing.
export function thin(points, buckets = 600) {
  if (points.length <= buckets * 2) return points;
  const out = [points[0]], size = points.length / buckets;
  for (let b = 0; b < buckets; b++) {
    const part = points.slice(Math.floor(b * size), Math.floor((b + 1) * size));
    if (!part.length) continue;
    let lo = part[0], hi = part[0];
    for (const p of part) { if (p[1] < lo[1]) lo = p; if (p[1] > hi[1]) hi = p; }
    out.push(...(part.indexOf(lo) < part.indexOf(hi) ? [lo, hi] : [hi, lo]));
  }
  out.push(points.at(-1));
  return out;
}

// spec: {title, x, y, series: [{name, points, color, dash, markers, labels}], lines: [{y, name}], marks: [{x, name}], logX, equal}
// Sorted by position. A label goes left of its line when the next line is close or the edge is near, and each
// takes the first row in which it does not run into an earlier label.
export function placeMarks(marks, sx, right) {
  const sorted = marks.map((m) => ({ name: m.name, at: sx(m.x) })).sort((a, b) => a.at - b.at);
  const taken = [];
  return sorted.map((m, i) => {
    const anchor = (sorted[i + 1] && sorted[i + 1].at - m.at < 70) || right - m.at < 60 ? 'end' : 'start';
    // about 7.5 drawing units per character at this font size
    const width = m.name.length * 7.5, left = anchor === 'end' ? m.at - 4 - width : m.at + 4;
    let row = 0;
    while (taken.some((t) => t.row === row && left < t.right + 4 && left + width > t.left - 4)) row++;
    taken.push({ row, left, right: left + width });
    return { ...m, anchor, row };
  });
}

// Ranges with the same scale on both axes that contain every point. ratio is plot height over plot width.
export function equalScale(points, ratio) {
  const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
  const [left, right, low, high] = [Math.min(...xs), Math.max(...xs), Math.min(0, ...ys), Math.max(0, ...ys)];
  const tall = Math.max(Math.abs(low), Math.abs(high));
  const half = Math.max((right - left) / 2, tall / ratio, 0.25) * 1.18;
  const centre = (left + right) / 2;
  return [centre - half, centre + half, -half * ratio, half * ratio];
}

export function chart(host, spec) {
  const [W, H] = narrow() ? [360, 260] : [560, 300];
  const figure = document.createElement('figure');
  figure.className = 'chart';
  const caption = document.createElement('figcaption');
  caption.textContent = spec.title;
  figure.append(caption);
  const root = svg('svg', { viewBox: `0 0 ${W} ${H}`, role: 'img', 'aria-label': `${spec.title}. ${spec.y} against ${spec.x}.` }, figure);

  const tx = spec.logX ? Math.log10 : (v) => v;
  const all = spec.series.flatMap((s) => s.points).filter((p) => p.every(Number.isFinite));
  if (!all.length) { host.append(figure); return { cursor() {} }; }
  const range = (values) => {
    let lo = Math.min(...values), hi = Math.max(...values);
    if (hi - lo < 1e-9) { lo -= 1; hi += 1; }
    return [lo, hi];
  };
  let [x0, x1] = range(all.map((p) => tx(p[0])));
  let [y0, y1] = range([...all.map((p) => p[1]), ...(spec.lines ?? []).map((l) => l.y)]);
  const pad = (y1 - y0) * 0.06;
  y0 -= pad; y1 += pad;
  if (spec.equal) [x0, x1, y0, y1] = equalScale(all, (H - M.t - M.b) / (W - M.l - M.r));
  const sx = (v) => M.l + ((tx(v) - x0) / (x1 - x0)) * (W - M.l - M.r);
  const sy = (v) => H - M.b - ((v - y0) / (y1 - y0)) * (H - M.t - M.b);
  const text = { fill: 'var(--muted)', 'font-size': 13 };
  const grid = { stroke: 'var(--line)', 'stroke-width': 1 };

  for (const v of spec.logX ? ticks(x0, x1, 5).filter(Number.isInteger) : ticks(x0, x1, W < 400 ? 4 : 6)) {
    const x = M.l + ((v - x0) / (x1 - x0)) * (W - M.l - M.r);
    svg('line', { x1: x, x2: x, y1: M.t, y2: H - M.b, ...grid }, root);
    svg('text', { x, y: H - M.b + 17, 'text-anchor': 'middle', ...text }, root, format(spec.logX ? 10 ** v : v));
  }
  const marks = ticks(y0, y1, 5);
  for (const v of marks) {
    svg('line', { x1: M.l, x2: W - M.r, y1: sy(v), y2: sy(v), ...grid, 'stroke-width': v === 0 ? 2 : 1 }, root);
    svg('text', { x: M.l - 7, y: sy(v) + 4, 'text-anchor': 'end', ...text }, root, tickLabel(v, marks[1] - marks[0]));
  }
  svg('text', { x: (M.l + W - M.r) / 2, y: H - 6, 'text-anchor': 'middle', ...text }, root, spec.x);
  svg('text', { transform: `translate(14 ${(M.t + H - M.b) / 2}) rotate(-90)`, 'text-anchor': 'middle', ...text }, root, spec.y);

  for (const l of spec.lines ?? []) {
    svg('line', { x1: M.l, x2: W - M.r, y1: sy(l.y), y2: sy(l.y), stroke: 'var(--bad)', 'stroke-width': 1.5, 'stroke-dasharray': '6 5' }, root);
    svg('text', { x: W - M.r - 4, y: sy(l.y) - 4, 'text-anchor': 'end', fill: 'var(--bad)', 'font-size': 12 }, root, l.name);
  }
  for (const s of spec.series) {
    const color = `var(--${VARS[s.color ?? 'a']})`;
    const points = s.points.filter((p) => p.every(Number.isFinite));
    if (s.markers) {
      for (const [index, [x, y]] of points.entries()) {
        const cx = sx(x), cy = sy(y);
        const d = s.markers === 'x' ? `M${cx - 6} ${cy - 6}l12 12M${cx + 6} ${cy - 6}l-12 12` : `M${cx - 6} ${cy}a6 6 0 1 0 12 0a6 6 0 1 0 -12 0`;
        const mark = svg('path', { d, stroke: color, 'stroke-width': 2.2, fill: 'none' }, root);
        svg('title', {}, mark, `${s.name}: ${format(x)}, ${format(y)}`);
        // labels of crosses go above the point and labels of circles below, so a near pair stays readable
        if (s.labels?.[index]) svg('text', { x: cx, y: s.markers === 'x' ? cy - 11 : cy + 20, 'text-anchor': 'middle', fill: 'var(--text)', 'font-size': 13 }, root, s.labels[index]);
      }
    } else {
      svg('polyline', { points: thin(points).map(([x, y]) => `${sx(x).toFixed(1)},${sy(y).toFixed(1)}`).join(' '), fill: 'none', stroke: color, 'stroke-width': 2, 'stroke-dasharray': s.dash ? '7 5' : 'none', 'stroke-linejoin': 'round' }, root);
    }
  }
  // vertical markers at chosen x values, with labels kept apart
  for (const mark of placeMarks(spec.marks ?? [], sx, W - M.r)) {
    svg('line', { x1: mark.at, x2: mark.at, y1: M.t, y2: H - M.b, stroke: 'var(--muted)', 'stroke-width': 1.2, 'stroke-dasharray': '3 4' }, root);
    svg('text', { x: mark.at + (mark.anchor === 'end' ? -4 : 4), y: M.t + 13 + mark.row * 16, 'text-anchor': mark.anchor, fill: 'var(--text)', 'font-size': 13 }, root, mark.name);
  }
  const legend = document.createElement('div');
  legend.className = 'legend';
  for (const s of spec.series) {
    const item = document.createElement('span');
    item.textContent = s.markers ? `${s.name} (${s.markers === 'x' ? '×' : '○'})` : s.name;
    item.style.setProperty('--c', `var(--${VARS[s.color ?? 'a']})`);
    if (s.dash) item.className = 'dash';
    legend.append(item);
  }
  figure.append(legend);

  // pointing at a line chart reads the nearest values; the table below the charts gives them without a pointer
  const lines = spec.series.filter((s) => !s.markers);
  if (lines.length) {
    const readout = document.createElement('p');
    readout.className = 'readout';
    readout.setAttribute('aria-hidden', 'true');
    const guide = svg('line', { y1: M.t, y2: H - M.b, stroke: 'var(--muted)', 'stroke-dasharray': '2 3', visibility: 'hidden' }, root);
    root.addEventListener('pointermove', (e) => {
      const box = root.getBoundingClientRect();
      const px = Math.max(M.l, Math.min(W - M.r, ((e.clientX - box.left) / box.width) * W));
      const at = x0 + ((px - M.l) / (W - M.l - M.r)) * (x1 - x0);
      const values = lines.map((s) => {
        let best = null;
        for (const p of s.points) if (!best || Math.abs(tx(p[0]) - at) < Math.abs(tx(best[0]) - at)) best = p;
        return best && Math.abs(tx(best[0]) - at) <= (x1 - x0) * 0.02 ? `${s.name} ${format(best[1])}` : null;
      }).filter(Boolean);
      guide.setAttribute('x1', px);
      guide.setAttribute('x2', px);
      guide.setAttribute('visibility', 'visible');
      readout.textContent = `${format(spec.logX ? 10 ** at : at)}: ${values.join(' · ')}`;
    });
    root.addEventListener('pointerleave', () => { guide.setAttribute('visibility', 'hidden'); readout.textContent = ''; });
    figure.append(readout);
  }
  host.append(figure);

  const line = spec.time ? svg('line', { y1: M.t, y2: H - M.b, stroke: 'var(--text)', 'stroke-width': 1, opacity: 0.7 }, root) : null;
  // spec.marker gives the point of a curve reached at time t, for plots whose axis is not time
  const dot = spec.marker ? svg('circle', { r: 6, fill: 'none', stroke: 'var(--text)', 'stroke-width': 2 }, root) : null;
  return {
    cursor(t) {
      if (dot) {
        const [x, y] = spec.marker(t);
        dot.setAttribute('cx', sx(x));
        dot.setAttribute('cy', sy(y));
      }
      if (!line) return;
      line.setAttribute('x1', sx(t));
      line.setAttribute('x2', sx(t));
    },
  };
}
