// The 36 stored constraint runs as a grid of buttons. Picking a cell loads it into the experiment.
const WORDS = { recovered: ['rec', 'recovered'], 'rail limit': ['fail', 'rail'], 'angle limit': ['fail', 'angle'], 'not recovered by horizon': ['open', 'not yet'] };

export function constraintMap(host, stress, api) {
  const cells = stress.runs.map((r) => {
    const [name, angle, cap] = r.label.split(' | ');
    return { name, angle: parseInt(angle, 10), cap: parseInt(cap, 10), run: r };
  });
  const caps = [...new Set(cells.map((c) => c.cap))];
  for (const name of new Set(cells.map((c) => c.name))) {
    const heading = document.createElement('h3');
    heading.textContent = name;
    const grid = document.createElement('div');
    grid.className = 'map';
    grid.style.setProperty('--n', caps.length);
    grid.append(document.createElement('span'), ...caps.map((c) => Object.assign(document.createElement('span'), { textContent: `${c} N` })));
    for (const angle of new Set(cells.map((c) => c.angle))) {
      grid.append(Object.assign(document.createElement('span'), { textContent: `${angle}°` }));
      for (const cap of caps) {
        const { run } = cells.find((c) => c.name === name && c.angle === angle && c.cap === cap);
        const m = run.metrics, [style, word] = WORDS[m.status];
        const text = style === 'rec' ? word : `${word} ${m.end_s.toFixed(1)} s`;
        const button = Object.assign(document.createElement('button'), { type: 'button', className: style, textContent: text });
        button.setAttribute('aria-label', `${name}, ${angle} degrees, ${cap} newtons: ${text}. Load this case.`);
        button.addEventListener('click', () => {
          api.set({ theta: angle, cap, rail: 2.5, first: name });
          document.getElementById(api.hostId ?? '')?.scrollIntoView();
        });
        grid.append(button);
      }
    }
    host.append(heading, grid);
  }
}
