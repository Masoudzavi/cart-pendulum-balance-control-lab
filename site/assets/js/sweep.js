// The stored fine sweep: force limit against initial angle for three designs, one button per run.
const CLASSES = {
  recovered: ['rec', 'R', 'recovered'],
  'rail limit': ['fail', 'T', 'stopped at the rail'],
  'angle limit': ['fail', 'A', 'stopped at the angle boundary'],
  'not recovered by horizon': ['open', 'N', 'not recovered by the horizon'],
};

export function classify(row) {
  const [style, code, words] = CLASSES[row.status];
  return { style, code, words, belowReversal: row.force_cap_N < row.reversal_force_N };
}

const el = (tag, props = {}, ...children) => {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
};

export function sweepGrid(host, sweep, api) {
  const rows = sweep.rows;
  const names = [...new Set(rows.map((r) => r.controller))];
  const caps = [...new Set(rows.map((r) => r.force_cap_N))].sort((a, b) => a - b);
  const angles = [...new Set(rows.map((r) => r.angle_deg))].sort((a, b) => b - a);
  const choice = el('select', {}, ...names.map((n) => new Option(n, n)));
  const counts = el('p', { className: 'xp-status' });
  const wrap = el('div', { className: 'table sweep', tabIndex: -1 });
  const detail = el('div', { className: 'card' });
  detail.setAttribute('role', 'status');
  host.replaceChildren(el('label', {}, 'Controller ', choice), counts, wrap, detail);

  const pick = (row) => {
    const c = classify(row);
    const load = el('button', { type: 'button', textContent: 'Run this case in the experiment above' });
    load.addEventListener('click', () => {
      api.set({ theta: row.angle_deg, cap: row.force_cap_N, rail: 2.5, first: row.controller });
      document.getElementById(api.hostId)?.scrollIntoView();
    });
    detail.replaceChildren(
      el('h3', { textContent: `${row.controller}, ${row.angle_deg}°, ${row.force_cap_N} N` }),
      el('p', { textContent: `Outcome: ${c.words}. Terminal time ${row.end_s.toFixed(3)} s. Force needed to reverse this fall: ${row.reversal_force_N.toFixed(1)} N${c.belowReversal ? ', more than this actuator has' : ''}. Stored run ${row.run_id}.` }),
      el('p', {}, el('a', { href: '../data/threshold_sweep.json', textContent: 'All 300 runs (JSON)' }), ' · ', el('a', { href: '../data/threshold_sweep.csv', textContent: 'CSV' })),
      load,
    );
  };

  const draw = () => {
    const mine = rows.filter((r) => r.controller === choice.value);
    const total = {};
    for (const r of mine) total[classify(r).words] = (total[classify(r).words] ?? 0) + 1;
    counts.textContent = `${mine.length} runs: ${Object.entries(total).map(([k, v]) => `${v} ${k}`).join(', ')}.`;
    const table = el('table', { className: 'grid-table' }, el('caption', { className: 'skip', textContent: `Outcomes for ${choice.value}` }));
    const head = el('tr', {}, el('th', { scope: 'col', textContent: 'θ₀ \\ limit (N)' }), ...caps.map((c) => el('th', { scope: 'col', textContent: c })));
    table.append(el('thead', {}, head));
    const cells = [];
    const body = el('tbody');
    for (const angle of angles) {
      const line = [];
      const tr = el('tr', {}, el('th', { scope: 'row', textContent: `${angle}°` }));
      for (const cap of caps) {
        const row = mine.find((r) => r.angle_deg === angle && r.force_cap_N === cap);
        const c = classify(row);
        const button = el('button', { type: 'button', className: `${c.style}${c.belowReversal ? ' below' : ''}`, tabIndex: -1 });
        button.append(el('b', { textContent: c.code }), el('small', { textContent: c.code === 'R' ? '' : ` ${row.end_s.toFixed(1)}` }));
        button.setAttribute('aria-label', `${angle} degrees, ${cap} newtons: ${c.words} at ${row.end_s.toFixed(1)} seconds`);
        button.addEventListener('click', () => { for (const b of cells.flat()) b.removeAttribute('aria-pressed'); button.setAttribute('aria-pressed', 'true'); pick(row); });
        line.push(button);
        tr.append(el('td', {}, button));
      }
      cells.push(line);
      body.append(tr);
    }
    cells[0][0].tabIndex = 0;
    // one tab stop for the grid; arrow keys move inside it
    body.addEventListener('keydown', (e) => {
      const move = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key];
      if (!move) return;
      const i = cells.findIndex((l) => l.includes(e.target)), j = cells[i].indexOf(e.target);
      const next = cells[i + move[0]]?.[j + move[1]];
      if (!next) return;
      e.preventDefault();
      e.target.tabIndex = -1;
      next.tabIndex = 0;
      next.focus();
    });
    table.append(body);
    wrap.replaceChildren(table);
    detail.replaceChildren(el('p', { textContent: 'Choose a cell to see the run behind it.' }));
  };
  choice.addEventListener('change', draw);
  draw();
}
