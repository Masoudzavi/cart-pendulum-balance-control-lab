// Finds the experiments on a page, loads the design data once and mounts them.
import { mount } from './experiment.js';
import { manual } from './manual.js';
import { equilibriumDiagram } from './equilibrium.js';
import { sweepGrid } from './sweep.js';
import { constraintMap } from './map.js';

const base = new URL('../../data/', import.meta.url);
const json = async (name) => {
  const response = await fetch(new URL(name, base));
  if (!response.ok) throw new Error(`${name}: ${response.status}`);
  return response.json();
};

const hosts = [...document.querySelectorAll('[data-experiment]')];
if (hosts.length) {
  try {
    const [design, lab] = await Promise.all([json('design.json'), json('lab.json')]);
    for (const host of hosts) {
      const id = host.dataset.experiment;
      if (id === 'manual') manual(host, design);
      else if (id === 'equilibrium') equilibriumDiagram(host, design, lab);
      else {
        const api = mount(host, id, { design, lab });
        const map = document.querySelector(`[data-map-for="${host.id}"]`);
        if (map) constraintMap(map, await json('stress.json'), api);
        const sweep = document.querySelector(`[data-sweep-for="${host.id}"]`);
        if (sweep) sweepGrid(sweep, await json('threshold_sweep.json'), api);
      }
    }
  } catch (error) {
    for (const host of hosts) host.textContent = `The experiment could not load (${error.message}). Serve the site folder with a web server; see the method page.`;
  }
}
