// A browser run with its configuration, metrics and identifier, and the files made from it.
import { simulate } from './engine/simulate.js';
import { evaluate } from './engine/metrics.js';

export const deg = (v) => (v * Math.PI) / 180;
export const toDeg = (v) => (v * 180) / Math.PI;

// FNV-1a over the configuration: names a browser run. It is not the Python run id.
export function runId(config) {
  let h = 0x811c9dc5;
  for (const ch of JSON.stringify(config)) h = Math.imul(h ^ ch.charCodeAt(0), 0x01000193) >>> 0;
  return `web-${h.toString(16).padStart(8, '0')}`;
}

export function execute(design, name, options, label = name, controller = design.controllers[name]) {
  const result = simulate(design, controller, options);
  const config = {
    engine: 'browser fixed-step RK4', model_version: '1.0', controller, options,
    plant: options.plant ?? design.plant,
    solver: { output_step_s: options.outputStep ?? 0.01, max_step_s: options.maxStep ?? 0.01 },
    ...(options.dynamics === 'linear' ? { linear_model: { A: design.A, B: design.B } } : {}),
    ...(options.observer ? { observer_design: design.observer } : {}),
  };
  return { label, ...result, config, id: runId(config), metrics: evaluate(design, result, options.pulse ?? null) };
}

export const series = (run, value) => run.data.map((r) => [r.t, value(r)]);

export function download(run) {
  return JSON.stringify({ run_id: run.id, label: run.label, ...run.config, terminal: { reason: run.reason, t_s: run.end }, metrics: run.metrics, trace: run.data });
}

export function csv(run) {
  const head = 't_s,p_m,theta_rad,v_m_s,omega_rad_s,command_N,applied_N,disturbance_N';
  const est = run.data[0].estimate ? ',estimate_p_m,estimate_theta_rad,estimate_v_m_s,estimate_omega_rad_s' : '';
  const rows = run.data.map((r) => [r.t, ...r.x, r.command, r.applied, r.disturbance, ...(r.estimate ?? [])].map((v) => (Number.isFinite(v) ? v : '')).join(','));
  return `# run_id ${run.id}; ${run.reason} at ${run.end} s; configuration in the JSON download\n${head}${est}\n${rows.join('\n')}\n`;
}
