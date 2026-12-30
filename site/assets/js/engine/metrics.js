// Same definitions as src/cartpendulum/metrics.py (version 2).
import { HORIZON } from './simulate.js';

const maxAbs = (values) => values.reduce((m, v) => Math.max(m, Math.abs(v)), 0);
// largest magnitude of the defined values; null if the force was never defined
const peak = (values) => (values.some(Number.isFinite) ? maxAbs(values.filter(Number.isFinite)) : null);

export function disturbanceOutcome(run, pulse, recovered) {
  if (pulse.force === 0 || pulse.duration <= 0 || pulse.start >= run.end - 1e-9 || pulse.start + pulse.duration <= 0) return 'not applied';
  if (run.reason !== HORIZON) return 'run ended early';
  // a push still acting when the run ends has not been recovered from
  if (pulse.start + pulse.duration > run.end + 1e-9) return 'not recovered';
  return recovered ? 'recovered' : 'not recovered';
}

export function evaluate(design, run, pulse = null) {
  const d = run.data, complete = run.reason === HORIZON, span = run.end - d[0].t;
  let square = 0, saturated = 0;
  for (let i = 1; i < d.length; i++) {
    const dt = d[i].t - d[i - 1].t;
    square += (dt * (d[i].applied ** 2 + d[i - 1].applied ** 2)) / 2;
    if (run.cap !== null && Math.abs(d[i - 1].command) > run.cap) saturated += dt;
  }
  const out = {
    reason: run.reason,
    end_s: run.end,
    peak_force_N: peak(d.map((r) => r.applied)),
    peak_command_N: peak(d.map((r) => r.command)),
    rms_force_N: d.every((r) => Number.isFinite(r.applied)) ? (span > 0 ? Math.sqrt(square / span) : Math.abs(d[0].applied)) : null,
    max_cart_m: maxAbs(d.map((r) => r.x[0])),
    max_angle_deg: (maxAbs(d.map((r) => r.x[1])) * 180) / Math.PI,
    final_state: [...d.at(-1).x],
    saturation_fraction: span > 0 ? saturated / span : 0,
    saturation_s: saturated,
    rise_10_90_s: null,
    settling_2pct_s: null,
    overshoot_pct: null,
    min_position_m: d.reduce((m, r) => Math.min(m, r.x[0]), Infinity),
    recovered: false,
  };
  const ref = run.reference;
  if (ref) {
    const y = d.map((r) => r.x[0] / ref);
    const crossing = (level) => {
      const i = y.findIndex((v) => v >= level);
      if (i < 0) return null;
      if (i === 0) return d[0].t;
      return d[i - 1].t + ((level - y[i - 1]) * (d[i].t - d[i - 1].t)) / (y[i] - y[i - 1]);
    };
    const a = crossing(0.1), b = crossing(0.9);
    out.rise_10_90_s = a === null || b === null ? null : b - a;
    out.overshoot_pct = Math.max(0, (y.reduce((m, v) => Math.max(m, v), -Infinity) - 1) * 100);
    if (complete) {
      const last = y.findLastIndex((v) => Math.abs(v - 1) > 0.02);
      if (last < 0) out.settling_2pct_s = 0;
      else if (last + 1 < d.length) out.settling_2pct_s = d[last + 1].t;
    }
  }
  const inside = d.map((r) => r.x.every((v, i) => Math.abs(v - (i === 0 ? ref : 0)) <= design.bands[i]));
  const window = design.recovery_window_s;
  if (complete && run.end >= window) {
    out.recovered = d.every((r, i) => r.t < run.end - window - 1e-9 || inside[i]);
  }
  if (pulse) {
    out.recovery_after_s = null;
    out.disturbance_outcome = disturbanceOutcome(run, pulse, out.recovered);
    const stop = pulse.start + pulse.duration;
    if (out.disturbance_outcome === 'not applied') out.recovered = false;
    if (out.disturbance_outcome === 'recovered') {
      const last = d.findLastIndex((r, i) => !inside[i] && r.t >= stop);
      out.recovery_after_s = (last < 0 ? stop : d[last + 1].t) - stop;
    }
  }
  if (!complete) out.status = run.reason;
  else if (ref) out.status = out.settling_2pct_s === null ? 'not settled by horizon' : 'position settled';
  else if (out.disturbance_outcome === 'not applied') out.status = 'push not applied';
  else out.status = out.recovered ? 'recovered' : 'not recovered by horizon';
  return out;
}
