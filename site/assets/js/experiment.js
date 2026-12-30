// Draws an experiment: controls, rig, playback, charts, table and downloads.
import { experiments, defaults } from './experiments.js';
import { chart } from './charts.js';
import { rig } from './rig.js';
import { csv, download, toDeg } from './run.js';

const el = (tag, attrs = {}, ...children) => {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === 'text') node.textContent = v;
    else node.setAttribute(k, v);
  }
  node.append(...children);
  return node;
};

function save(name, text, type) {
  const a = el('a', { href: URL.createObjectURL(new Blob([text], { type })), download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function table({ head, rows }, caption) {
  const t = el('table', {}, el('caption', { class: 'skip', text: caption }));
  t.append(el('thead', {}, el('tr', {}, ...head.map((h) => el('th', { scope: 'col', text: h })))));
  t.append(el('tbody', {}, ...rows.map((r) => el('tr', {}, ...r.map((c) => el('td', { text: c }))))));
  return el('div', { class: 'table', tabindex: '0', role: 'group', 'aria-label': caption }, t);
}

// a force is undefined only where the control law itself is (at 90 degrees)
const newtons = (v) => (Number.isFinite(v) ? v.toFixed(1) : 'undefined');

// State at time time: the last sample not after it, so nothing is drawn past a stop.
const at = (data, time) => {
  let lo = 0, hi = data.length - 1;
  while (lo < hi) {
    const mid = Math.ceil((lo + hi) / 2);
    if (data[mid].t <= time + 1e-9) lo = mid;
    else hi = mid - 1;
  }
  return data[lo];
};

export function mount(host, id, data, extras = {}) {
  const spec = experiments[id];
  const values = defaults(id);
  const form = el('form', { class: 'xp-controls', 'aria-label': `Settings: ${spec.title}` });
  const body = el('div', { class: 'xp-body' });
  // compact: the home page shows the motion and one selectable chart, without settings or downloads
  const compact = 'compact' in host.dataset;
  let selected = 0;
  host.classList.add('xp');
  host.replaceChildren(...(compact ? [body] : [form, body]));

  const inputs = new Map();
  for (const c of spec.controls) {
    const uid = `${host.id}-${c.id}`;
    let input;
    if (c.type === 'select') input = el('select', { id: uid }, ...c.options.map(([v, t]) => el('option', { value: v, text: t })));
    else if (c.type === 'check') input = el('input', { id: uid, type: 'checkbox' });
    else input = el('input', { id: uid, type: 'range', min: c.min, max: c.max, step: c.step });
    if (c.type === 'check') input.checked = c.value;
    else input.value = c.value;
    const label = el('label', { for: uid, text: c.label });
    const output = c.type === 'range' ? el('output', { for: uid, class: 'num', text: ` ${c.value}` }) : null;
    if (output) label.append(output);
    form.append(el('div', c.type === 'check' ? { class: 'check' } : {}, ...(c.type === 'check' ? [input, label] : [label, input])));
    inputs.set(c.id, { input, output, c });
    input.addEventListener(c.type === 'range' ? 'input' : 'change', () => {
      values[c.id] = c.type === 'check' ? input.checked : c.type === 'range' ? Number(input.value) : input.value;
      if (output) output.textContent = ` ${input.value}`;
      schedule();
    });
  }
  const reset = el('button', { type: 'button', text: 'Reset' });
  reset.addEventListener('click', () => api.set(defaults(id)));
  form.append(el('div', {}, reset));
  form.addEventListener('submit', (e) => e.preventDefault());

  let timer = null, frame = null;
  const schedule = () => { clearTimeout(timer); timer = setTimeout(render, 60); };

  function render() {
    cancelAnimationFrame(frame);
    let result;
    body.replaceChildren();
    try {
      result = spec.run(values, data);
    } catch (error) {
      body.append(el('p', { class: 'note', role: 'alert', text: `This setting could not be computed: ${error.message}` }));
      return;
    }
    const status = el('p', { class: 'xp-status', role: 'status', text: result.status ?? '' });
    body.append(status);
    const rigs = [];
    const end = Math.max(...result.runs.map((r) => r.end));
    if (result.rig) {
      const reach = Math.max(1.5, Math.abs(result.target ?? 0) + 0.5, ...result.runs.map((r) => r.metrics.max_cart_m * 1.1), result.rail ? result.rail * 1.05 : 0);
      const extent = Math.min(reach, 40);
      const lanes = el('div', { class: 'lanes' });
      body.append(lanes);
      result.runs.forEach((run, i) => {
        const note = el('span', { class: 'num' });
        const lane = el('div', { class: 'lane' }, el('div', { class: 'lane-head' }, el('b', { class: i ? 'b' : 'a', text: run.label }), note));
        lanes.append(lane);
        rigs.push({ run, note, view: rig(lane, { extent, rail: result.rail ?? null, target: result.target ?? 0, color: i ? 'b' : 'a', label: `Animation of ${run.label}. The charts and table below give the same values.` }) });
      });
    }
    let cursors = [];
    let time = 0;
    const slider = el('input', { type: 'range', min: 0, max: end, step: 0.01, value: 0, 'aria-label': 'Time in seconds' });
    const clock = el('span', { class: 'num' });
    const show = (t) => {
      time = t;
      slider.value = t;
      clock.textContent = `t = ${t.toFixed(2)} s`;
      for (const { run, note, view } of rigs) {
        const r = at(run.data, t);
        view.set(r.x[0], r.x[1], r.applied, r.disturbance);
        const stopped = run.reason !== 'horizon' && t >= run.end - 1e-9 ? ` · stopped: ${run.reason}` : '';
        note.textContent = `p ${r.x[0].toFixed(3)} m · θ ${toDeg(r.x[1]).toFixed(2)}° · F ${newtons(r.applied)}${Number.isFinite(r.applied) ? ' N' : ''}${stopped}`;
      }
      for (const c of cursors) c.cursor(t);
    };
    const play = el('button', { type: 'button', class: 'primary', text: 'Play' });
    const speed = el('select', { 'aria-label': 'Playback speed' }, ...[0.25, 1, 4, 10].map((s) => el('option', { value: s, text: `${s}×` })));
    speed.value = end > 20 ? 4 : 1;
    let playing = false, last = null;
    const stop = () => { playing = false; play.textContent = 'Play'; cancelAnimationFrame(frame); };
    const tick = (now) => {
      if (last !== null) show(Math.min(end, time + ((now - last) / 1000) * Number(speed.value)));
      last = now;
      if (time >= end) stop();
      else if (playing) frame = requestAnimationFrame(tick);
    };
    play.addEventListener('click', () => {
      if (playing) return stop();
      if (time >= end - 1e-9) show(0);
      playing = true; last = null; play.textContent = 'Pause';
      frame = requestAnimationFrame(tick);
    });
    slider.addEventListener('input', () => { stop(); show(Number(slider.value)); });
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
      play.disabled = true;
      play.title = 'Animation is off because reduced motion is set. Use the time slider.';
    }
    if (result.rig) body.append(el('div', { class: 'player' }, play, speed, slider, clock));

    const charts = el('div', { class: 'charts' });
    if (compact) {
      const choice = el('select', { 'aria-label': 'Chart signal' }, ...result.charts.map((c, i) => el('option', { value: i, text: c.title })));
      const draw = () => { charts.replaceChildren(); cursors = [chart(charts, result.charts[selected])]; cursors[0].cursor(time); };
      choice.value = selected;
      choice.addEventListener('change', () => { selected = Number(choice.value); draw(); });
      body.append(choice, charts);
      draw();
    } else {
      body.append(charts);
      cursors = result.charts.map((c) => chart(charts, c));
    }
    // open where the first run stops, so that a failure is in view; playing starts again from zero
    const stops = result.runs.filter((r) => r.reason !== 'horizon').map((r) => r.end);
    const opening = stops.length ? Math.min(...stops) : end;
    if (compact) return show(opening);
    for (const t of result.tables ?? (result.table ? [result.table] : [])) body.append(table(t, `${t.head[0]}: ${spec.title}`));

    const rows = [];
    for (let i = 0; i <= 10; i++) {
      const t = (end * i) / 10;
      rows.push([t.toFixed(2), ...result.runs.flatMap((run) => {
        if (t > run.end + 1e-9) return ['stopped', '', ''];
        const r = at(run.data, t);
        return [r.x[0].toFixed(3), toDeg(r.x[1]).toFixed(2), newtons(r.applied)];
      })]);
    }
    const head = ['t (s)', ...result.runs.flatMap((r) => [`p (m), ${r.label}`, 'θ (deg)', 'F (N)'])];
    body.append(el('details', {}, el('summary', { text: 'Values as a table' }), table({ head, rows }, `Sampled values: ${spec.title}`)));
    const files = el('div', { class: 'stage-buttons' });
    for (const run of result.runs) {
      for (const [kind, make, type] of [['JSON', download, 'application/json'], ['CSV', csv, 'text/csv']]) {
        const b = el('button', { type: 'button', text: `${kind}: ${run.label}` });
        b.addEventListener('click', () => save(`${run.id}.${kind.toLowerCase()}`, make(run), type));
        files.append(b);
      }
    }
    body.append(el('p', { class: 'xp-status num', text: `Run ${result.runs.map((r) => r.id).join(', ')} · computed in your browser` }), files);
    show(result.rig ? opening : end);
  }

  const api = {
    values,
    hostId: host.id,
    set(next) {
      for (const [key, value] of Object.entries(next)) {
        const item = inputs.get(key);
        if (!item) continue;
        values[key] = value;
        if (item.c.type === 'check') item.input.checked = value;
        else item.input.value = value;
        if (item.output) item.output.textContent = ` ${value}`;
      }
      render();
    },
  };
  render();
  extras.onReady?.(api);
  return api;
}
