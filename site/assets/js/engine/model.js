// Exact coupled mechanics. SI units; state [p, theta, v, omega]; theta = 0 upright, CCW positive.
export function derived(p) {
  return { ...p, Mt: p.M + p.m, Jt: p.J + p.m * p.l * p.l, h: p.m * p.l };
}

export function rhs(x, force, p) {
  const { Mt, Jt, h, c, gamma, g } = p;
  const q = x[1], v = x[2], w = x[3];
  const co = Math.cos(q), si = Math.sin(q);
  const det = Mt * Jt - (h * co) ** 2;
  const f = force - c * v - h * si * w * w;
  const k = h * g * si - gamma * w;
  return [v, w, (Jt * f + h * co * k) / det, (h * co * f + Mt * k) / det];
}

export function energy(x, p) {
  const [, q, v, w] = x;
  return 0.5 * p.Mt * v * v - p.h * Math.cos(q) * v * w + 0.5 * p.Jt * w * w + p.h * p.g * Math.cos(q);
}

export function controlForce(controller, x, reference = 0) {
  if (controller.kind === 'state') {
    const K = controller.K;
    return controller.kr * reference - (K[0] * x[0] + K[1] * x[1] + K[2] * x[2] + K[3] * x[3]);
  }
  const p = derived(controller.design_plant);
  const [, q, v, w] = x;
  const co = Math.cos(q), si = Math.sin(q);
  if (Math.abs(co) < 1e-6) throw new RangeError('angle decoupling singularity: cos(theta) = 0');
  const det = p.Mt * p.Jt - (p.h * co) ** 2;
  const target = -(controller.wn ** 2) * q - 2 * controller.zeta * controller.wn * w;
  return (det * target - p.Mt * (p.h * p.g * si - p.gamma * w)) / (p.h * co) + p.c * v + p.h * si * w * w;
}
