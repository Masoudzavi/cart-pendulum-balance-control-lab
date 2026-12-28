// Pole placement computed in the browser, with the checks shown beside it. Single input, four states.
// tests/js/design.test.mjs compares every function with values computed by SciPy.

export const multiply = (a, b) => a.map((row) => b[0].map((_, j) => row.reduce((s, v, k) => s + v * b[k][j], 0)));
const identity = (n) => Array.from({ length: n }, (_, i) => Array.from({ length: n }, (_, j) => +(i === j)));
const combine = (a, b, f = 1) => a.map((row, i) => row.map((v, j) => v + f * b[i][j]));

export function solve(matrix, vector) {
  const rows = matrix.map((r, i) => [...r, vector[i]]), n = rows.length;
  for (let col = 0; col < n; col++) {
    let pivot = col;
    for (let r = col + 1; r < n; r++) if (Math.abs(rows[r][col]) > Math.abs(rows[pivot][col])) pivot = r;
    [rows[col], rows[pivot]] = [rows[pivot], rows[col]];
    if (rows[col][col] === 0) throw new RangeError('singular system');
    for (let r = 0; r < n; r++) {
      if (r === col) continue;
      const f = rows[r][col] / rows[col][col];
      for (let k = col; k <= n; k++) rows[r][k] -= f * rows[col][k];
    }
  }
  return rows.map((r, i) => r[n] / r[i]);
}

export function stateSpace(p) {
  const Mt = p.M + p.m, Jt = p.J + p.m * p.l ** 2, h = p.m * p.l, mu = Mt * Jt - h * h;
  return {
    A: [[0, 0, 1, 0], [0, 0, 0, 1], [0, (h * h * p.g) / mu, (-p.c * Jt) / mu, (-p.gamma * h) / mu], [0, (Mt * h * p.g) / mu, (-p.c * h) / mu, (-p.gamma * Mt) / mu]],
    B: [0, 0, Jt / mu, h / mu],
  };
}

// Monic coefficients, highest power first, of the polynomial with these roots (complex pairs included).
export function polynomial(roots) {
  let c = [[1, 0]];
  for (const [re, im] of roots) {
    const next = [...c, [0, 0]];
    for (let i = 1; i < next.length; i++) {
      const [a, b] = c[i - 1];
      next[i] = [next[i][0] - (a * re - b * im), next[i][1] - (a * im + b * re)];
    }
    c = next;
  }
  return c.map((v) => v[0]);
}

// Ackermann: K = [0 0 0 1] C^-1 phi(A), with C the controllability matrix.
export function ackermann(A, B, poles) {
  const columns = [B];
  for (let i = 1; i < 4; i++) columns.push(A.map((row) => row.reduce((s, v, k) => s + v * columns[i - 1][k], 0)));
  const coefficients = polynomial(poles);
  let phi = identity(4);
  for (let i = 1; i <= 4; i++) phi = combine(multiply(A, phi), identity(4), coefficients[i]);
  // the last row of C^-1 solves C^T y = [0 0 0 1]
  const y = solve(columns, [0, 0, 0, 1]);
  return phi[0].map((_, j) => y.reduce((s, v, i) => s + v * phi[i][j], 0));
}

export const closedLoop = (A, B, K) => A.map((row, i) => row.map((v, j) => v - B[i] * K[j]));

export function characteristic(M) {
  const c = [1];
  let N = identity(M.length);
  for (let k = 1; k <= M.length; k++) {
    const AN = multiply(M, N);
    c.push(-AN.reduce((s, row, i) => s + row[i], 0) / k);
    N = combine(AN, identity(M.length), c[k]);
  }
  return c;
}

// Durand-Kerner iteration for all roots of a monic polynomial.
export function roots(c) {
  const n = c.length - 1;
  const bound = 1 + Math.max(...c.slice(1).map(Math.abs));
  let z = Array.from({ length: n }, (_, i) => {
    const a = (2 * Math.PI * i) / n + 0.4;
    return [Math.min(bound, 4) * Math.cos(a), Math.min(bound, 4) * Math.sin(a)];
  });
  const mul = ([a, b], [x, y]) => [a * x - b * y, a * y + b * x];
  for (let it = 0; it < 500; it++) {
    let moved = 0;
    z = z.map((zi, i) => {
      let value = [c[0], 0];
      for (let k = 1; k <= n; k++) value = mul(value, zi), (value[0] += c[k]);
      let den = [1, 0];
      z.forEach((zj, j) => { if (j !== i) den = mul(den, [zi[0] - zj[0], zi[1] - zj[1]]); });
      const size = den[0] ** 2 + den[1] ** 2 || 1e-300;
      const step = mul(value, [den[0] / size, -den[1] / size]);
      moved = Math.max(moved, Math.hypot(...step));
      return [zi[0] - step[0], zi[1] - step[1]];
    });
    if (moved < 1e-13) break;
  }
  return z.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

export const eigenvalues = (M) => roots(characteristic(M));

// Exact zero-order-hold discretisation by scaling and squaring of the augmented matrix.
export function discretize(A, B, period) {
  const Z = [...A.map((row, i) => [...row, B[i]].map((v) => v * period)), [0, 0, 0, 0, 0]];
  const norm = Math.max(...Z.map((row) => row.reduce((s, v) => s + Math.abs(v), 0)));
  const squarings = Math.max(0, Math.ceil(Math.log2(norm / 0.5)));
  const scaled = Z.map((row) => row.map((v) => v / 2 ** squarings));
  let term = identity(5), sum = identity(5);
  for (let k = 1; k <= 14; k++) {
    term = multiply(term, scaled).map((row) => row.map((v) => v / k));
    sum = combine(sum, term);
  }
  for (let s = 0; s < squarings; s++) sum = multiply(sum, sum);
  return { Ad: sum.slice(0, 4).map((r) => r.slice(0, 4)), Bd: sum.slice(0, 4).map((r) => r[4]) };
}

// First value of x above start at which f(x) reaches zero from below, or null up to the end.
function firstCrossing(f, grid) {
  for (let i = 1; i < grid.length; i++) {
    if (f(grid[i]) >= 0) {
      let lo = grid[i - 1], hi = grid[i];
      for (let k = 0; k < 40; k++) {
        const mid = (lo + hi) / 2;
        if (f(mid) >= 0) hi = mid;
        else lo = mid;
      }
      return hi;
    }
  }
  return null;
}

// Largest factor on the pendulum mass for which the unchanged gain keeps the linear loop stable.
export function massLimit(plant, K, upper = 5) {
  const abscissa = (factor) => {
    const { A, B } = stateSpace({ ...plant, m: plant.m * factor });
    return Math.max(...eigenvalues(closedLoop(A, B, K)).map((r) => r[0]));
  };
  return firstCrossing(abscissa, Array.from({ length: 81 }, (_, i) => upper ** (i / 80)));
}

// Longest update period for which the sampled linear loop stays stable.
export function periodLimit(A, B, K, upper = 3) {
  const excess = (h) => {
    const { Ad, Bd } = discretize(A, B, h);
    return Math.max(...eigenvalues(closedLoop(Ad, Bd, K)).map((r) => Math.hypot(...r))) - 1;
  };
  return firstCrossing(excess, Array.from({ length: 151 }, (_, i) => 0.001 + ((upper - 0.001) * i) / 150));
}

export function placement(design, poles) {
  const { A, B } = design;
  const K = ackermann(A, B, poles);
  const loop = closedLoop(A, B, K);
  // unit gain from the reference to the cart position
  const kr = -1 / solve(loop, B)[0];
  const achieved = eigenvalues(loop);
  const wanted = [...poles].sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const error = Math.max(...wanted.map(([re, im]) => Math.min(...achieved.map(([x, y]) => Math.hypot(x - re, y - im)))));
  return { K, kr, achieved, requested: wanted, error };
}
