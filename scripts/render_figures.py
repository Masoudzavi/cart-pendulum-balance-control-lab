"""Draws the sixteen gallery figures from the model and the stored runs.

Each figure is written as a dark SVG, a light SVG, a 2x PNG and a CSV of the plotted numbers.
Usage: python scripts/render_figures.py [output-folder]
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cartpendulum import experiments as E  # noqa: E402
from cartpendulum import labdata, linear, model  # noqa: E402
from cartpendulum.config import nominal  # noqa: E402
from cartpendulum.simulation import simulate  # noqa: E402

DATA = ROOT / "site" / "data"
P = nominal()
A, B = linear.state_space(P)
THEMES = {
    "dark": dict(bg="#0b1524", text="#eef4fc", muted="#a9bad0", line="#293a50", s=["#338ced", "#e76624", "#00a888"], bad="#ff917f"),
    "light": dict(bg="#ffffff", text="#152638", muted="#4e6278", line="#bdcddd", s=["#1f74d6", "#c94f0a", "#00876d"], bad="#b02e1f"),
}


def read(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def runs(study):
    return {r["label"]: r for r in read(study)["runs"]}


def thin(x, *ys, limit=500):
    """Keeps extremes of every series in each interval, so peaks and stop points survive."""
    x, ys = np.asarray(x), [np.asarray(y) for y in ys]
    if len(x) <= limit:
        return (x, *ys)
    keep = {0, len(x) - 1}
    edges = np.linspace(0, len(x), limit // 3).astype(int)
    for a, b in zip(edges[:-1], edges[1:]):
        for y in ys:
            if b > a:
                keep |= {a + int(np.argmin(y[a:b])), a + int(np.argmax(y[a:b]))}
    index = sorted(keep)
    return (x[index], *[y[index] for y in ys])


class Plot:
    """A figure in one theme that also remembers every number it drew."""

    def __init__(self, theme, rows=1, cols=1, height=3.9):
        self.c = c = THEMES[theme]
        plt.rcParams.update({
            "figure.facecolor": c["bg"], "axes.facecolor": c["bg"], "savefig.facecolor": c["bg"], "text.color": c["text"],
            "axes.labelcolor": c["muted"], "axes.edgecolor": c["line"], "xtick.color": c["muted"], "ytick.color": c["muted"],
            "grid.color": c["line"], "axes.grid": True, "axes.spines.top": False, "axes.spines.right": False,
            "font.size": 10.5, "axes.titlesize": 11, "legend.frameon": False, "svg.fonttype": "none",
            "svg.hashsalt": "balance-control-lab", "lines.linewidth": 2, "font.family": "sans-serif",
            "font.sans-serif": ["Segoe UI", "DejaVu Sans"],
        })
        self.fig, axes = plt.subplots(rows, cols, figsize=(9, height), squeeze=False, layout="constrained")
        self.ax = axes.ravel()
        self.rows = []
        self.runs = []

    def simulated(self, label, config):
        """Records a simulation made for this figure, with the identifier of its configuration."""
        self.runs.append({"label": label, "run_id": E.run_id_of(config), "config": config})

    def line(self, ax, x, y, label, color=0, dash=False, **kw):
        x, y = thin(x, y)
        ax.plot(x, y, color=self.c["s"][color] if isinstance(color, int) else color, ls="--" if dash else "-", label=label, **kw)
        self.rows += [[ax.get_title() or ax.get_ylabel(), label, f"{a:.7g}", f"{b:.7g}"] for a, b in zip(x, y)]

    def points(self, ax, x, y, label, color=0, marker="o"):
        ax.plot(x, y, marker, color=self.c["s"][color], ms=8, mew=2, mfc="none" if marker != "x" else self.c["s"][color], label=label)
        self.rows += [[ax.get_title() or ax.get_ylabel(), label, f"{a:.7g}", f"{b:.7g}"] for a, b in zip(x, y)]

    def axis(self, i, title, x, y):
        ax = self.ax[i]
        ax.set_title(title, loc="left")
        ax.set_xlabel(x)
        ax.set_ylabel(y)
        return ax


def linear_run(x0, horizon, force=0.0, reference=0.0, matrices=(A, B), K=None, kr=0.0, step=0.01):
    a, b = matrices
    Ad, Bd = linear.discretize(a - (0 if K is None else np.outer(b, K)), b * (force if K is None else kr * reference), step)
    t = np.arange(int(round(horizon / step)) + 1) * step
    x = np.zeros((len(t), 4))
    x[0] = x0
    for i in range(1, len(t)):
        x[i] = Ad @ x[i - 1] + Bd
    return t, x


def open_loop(x0, horizon, plant=P, force=0.0):
    law = E.controllers.StateFeedback("free", (0, 0, 0, 0), 1.0)
    return simulate(law, x0=x0, reference=force, horizon=horizon, plant=plant)


# --- the figures -----------------------------------------------------------------------------

def fig01(g):
    ax = g.ax[0]
    ax.set_aspect("equal")
    ax.axis("off")
    c, theta = g.c, np.deg2rad(18)
    ax.plot([-3.2, 3.2], [0, 0], color=c["line"], lw=3)
    ax.add_patch(plt.Rectangle((-0.6, 0.12), 1.2, 0.5, color=c["s"][0]))
    for wx in (-0.38, 0.38):
        ax.add_patch(plt.Circle((wx, 0.1), 0.1, color=c["muted"]))
    pivot = np.array([0, 0.62])
    com = pivot + 1.6 * np.array([-np.sin(theta), np.cos(theta)])
    tip = pivot + 2.3 * np.array([-np.sin(theta), np.cos(theta)])
    ax.plot(*zip(pivot, tip), color=c["text"], lw=5, solid_capstyle="round")
    ax.add_patch(plt.Circle(com, 0.14, color=c["s"][1], zorder=3))
    ax.plot([0, 0], [0.62, 3.1], color=c["muted"], ls=":", lw=1.5)
    arc = np.linspace(np.pi / 2, np.pi / 2 + theta, 30)
    ax.plot(1.1 * np.cos(arc), 0.62 + 1.1 * np.sin(arc), color=c["s"][2])
    ax.annotate("", (1.9, 0.37), (0.65, 0.37), arrowprops=dict(arrowstyle="->", color=c["s"][2], lw=2.5))
    for x, y, text in ((1.3, 0.5, "F > 0"), (-0.33, 2.3, "θ > 0"), (com[0] - 0.95, com[1], "m, J at l"), (0.7, 0.15, "M"),
                       (0.08, 2.95, "upright"), (-3.1, -0.3, "p = 0"), (2.2, -0.3, "p > 0 →")):
        ax.text(x, y, text, color=c["text"])
    ax.set_xlim(-3.3, 3.3)
    ax.set_ylim(-0.45, 3.2)
    g.rows += [["geometry", "centre of mass", f"{com[0]:.4f}", f"{com[1]:.4f}"]]


def fig02(g):
    ax = g.axis(0, "Released from 30°, no force", "time (s)", "energy minus start (J)")
    for i, (label, factor) in enumerate((("no damping", 0.0), ("1000 × nominal damping", 1000.0))):
        plant = P.scaled("c", factor).scaled("gamma", factor)
        tr = open_loop([0, np.deg2rad(30), 0, 0], 6.0, plant)
        energy = np.array([model.energy(x, plant) for x in tr.x])
        g.simulated(label, {"plant": plant.as_dict(), "x0": tr.x[0].tolist(), "force_N": 0.0, "horizon_s": 6.0, "solver": E.SOLVER})
        g.line(ax, tr.t, energy - energy[0], label, i)
    ax.legend()


def fig03(g):
    Ah, _ = linear.historical_state_space(P)
    ax = g.axis(0, "Cross-damping entries of A", "", "value (×10⁻³)")
    names = ["A(3,4)", "A(4,3)"]
    for i, (label, M) in enumerate((("historical", Ah), ("corrected", A))):
        values = [M[2, 3] * 1000, M[3, 2] * 1000]
        ax.bar(np.arange(2) + (i - 0.5) * 0.38, values, 0.34, color=g.c["s"][i], label=label)
        g.rows += [["A entries ×1000", label, n, f"{v:.7g}"] for n, v in zip(names, values)]
    ax.set_xticks([0, 1], names)
    ax.axhline(0, color=g.c["muted"], lw=1)
    ax.legend()
    ax = g.axis(1, "Slow open-loop pole", "", "1/s (×10⁻³)")
    for i, (label, M) in enumerate((("historical", Ah), ("corrected", A))):
        slow = sorted(np.linalg.eigvals(M).real)[1] * 1000
        ax.bar(i, slow, 0.6, color=g.c["s"][i])
        ax.text(i, slow / 2, f"{slow:.2f}", ha="center", color="#ffffff", fontweight="bold")
        g.rows.append(["slow pole ×1000", label, str(i), f"{slow:.7g}"])
    ax.set_xticks([0, 1], ["historical", "corrected"])


def fig04(g):
    q = np.linspace(-60, 60, 241)
    exact = np.array([model.rhs([0, np.deg2rad(v), 0, 0], 0.0, P)[3] for v in q])
    local = A[3, 1] * np.deg2rad(q)
    ax = g.axis(0, "θ̈ with no force", "θ (deg)", "rad/s²")
    g.line(ax, q, exact, "exact", 0)
    g.line(ax, q, local, "linear", 1, dash=True)
    ax.legend()
    ax = g.axis(1, "Linear minus exact", "θ (deg)", "rad/s²")
    g.line(ax, q, local - exact, "error", 0)


def fig05(g):
    ax = g.axis(0, "Released from rest, no force", "time (s)", "|θ| (deg)")
    for i, angle in enumerate((1.0, 0.1)):
        tr = open_loop([0, np.deg2rad(angle), 0, 0], 2.2)
        t, x = linear_run([0, np.deg2rad(angle), 0, 0], 2.2)
        g.simulated(f"{angle} deg", {"plant": P.as_dict(), "x0": tr.x[0].tolist(), "force_N": 0.0, "horizon_s": 2.2, "solver": E.SOLVER})
        g.line(ax, tr.t, np.abs(np.rad2deg(tr.x[:, 1])), f"exact, {angle}°", i)
        g.line(ax, t, np.abs(np.rad2deg(x[:, 1])), f"linear, {angle}°", i, dash=True)
    ax.set_yscale("log")
    ax.legend(ncols=2)


def fig06(g):
    data = labdata.build()["tf"]
    for i, (name, title) in enumerate((("position", "Cart position / force"), ("angle", "Pole angle / force"))):
        ax = g.axis(i, title, "real part (1/s)", "imaginary part (1/s)")
        g.points(ax, [p[0] for p in data[name]["poles"]], [p[1] for p in data[name]["poles"]], "poles", 1, "x")
        g.points(ax, [z[0] for z in data[name]["zeros"]], [z[1] for z in data[name]["zeros"]], "zeros", 0)
        ax.set_xlim(-3.4, 3.4)
        ax.set_ylim(-1, 1)
        ax.axvline(0, color=g.c["muted"], lw=1)
        ax.legend(loc="upper left")


def fig07(g):
    w = np.logspace(-4, 2, 600)
    h = linear.frequency_response(P, w)
    ax = g.axis(0, "Magnitude, position / force", "frequency (rad/s)", "dB")
    g.line(ax, w, 20 * np.log10(np.abs(h)), "magnitude", 0)
    ax.set_xscale("log")
    ax = g.axis(1, "Phase", "frequency (rad/s)", "deg")
    phase = np.rad2deg(np.unwrap(np.angle(h)))
    phase -= 360 * np.round((phase[0] + 90) / 360)
    g.line(ax, w, phase, "phase", 0)
    ax.set_xscale("log")
    for ax_ in g.ax:
        for x, name in ((0.00111, "slow pole"), (2.087, "zeros")):
            ax_.axvline(x, color=g.c["muted"], lw=1, ls=":")
            ax_.text(x * 1.2, ax_.get_ylim()[1], name, va="top", color=g.c["muted"], fontsize=9)


def fig08(g):
    ax = g.axis(0, "First 4 s of a 1 m step", "time (s)", "cart position (m)")
    u = g.axis(1, "Force", "time (s)", "F (N)")
    for i, name in enumerate(("PP", "LQR R=0.01")):
        tr, record = E.execute(name, {"reference": 1.0, "horizon": 4.0})
        g.runs.append({"label": name, "run_id": record["run_id"], "config": {k: v for k, v in record.items() if k not in ("run_id", "metrics", "estimation_rms")}})
        g.line(ax, tr.t, tr.x[:, 0], name, i, dash=bool(i))
        g.line(u, tr.t, tr.applied, name, i, dash=bool(i))
    ax.axhline(0, color=g.c["muted"], lw=1)
    ax.legend()


def fig09(g):
    ax = g.axis(0, "1 m step, nonlinear plant, five fixed designs", "time (s)", "cart position (m)")
    styles = [(0, False), (1, False), (2, False), (2, True), (1, True)]
    for (label, r), (color, dash) in zip([(k, v) for k, v in runs("benchmark").items() if k.startswith("N ")], styles):
        g.line(ax, r["trace"]["t_s"], r["trace"]["p_m"], label[2:], color, dash=dash)
    ax.axhline(1, color=g.c["muted"], lw=1, ls=":")
    ax.legend(ncols=3, loc="lower right")


def fig10(g):
    ax = g.axis(0, "Peak force against 2 % settling time", "settling time (s)", "peak force (N)")
    for label, r in runs("benchmark").items():
        if label.startswith("N "):
            m, name = r["metrics"], label[2:]
            g.points(ax, [m["settling_2pct_s"]], [m["peak_force_N"]], name, 1 if name == "PP" else 0, "x" if name == "PP" else "o")
            offset = {"LQR R=0.09": (-30, 10), "LQR R=0.1": (8, -14)}.get(name, (9, 4))
            ax.annotate(name, (m["settling_2pct_s"], m["peak_force_N"]), textcoords="offset points", xytext=offset, color=g.c["text"], fontsize=9.5)
    ax.set_xlim(20, 62)
    ax.set_ylim(0, 5.8)
    u = g.axis(1, "RMS force over 70 s", "", "N")
    names = [(k[2:], v["metrics"]["rms_force_N"]) for k, v in runs("benchmark").items() if k.startswith("N ")]
    u.barh([n for n, _ in names], [v for _, v in names], color=g.c["s"][0])
    u.invert_yaxis()
    g.rows += [["RMS force", n, n, f"{v:.7g}"] for n, v in names]


def fig11(g):
    law = E.design()["LQR R=0.01"]
    for i, angle in enumerate((2.0, 15.0)):
        ax = g.axis(i, f"LQR R=0.01 from {angle:g}°", "time (s)", "cart position (m)")
        x0 = [0, np.deg2rad(angle), 0, 0]
        tr = simulate(law, x0=x0, reference=0.0, horizon=20)
        t, x = linear_run(x0, 20, K=np.array(law.K))
        g.simulated(f"{angle:g} deg", {"plant": P.as_dict(), "controller": law.as_dict(), "x0": x0, "horizon_s": 20.0, "solver": E.SOLVER})
        g.line(ax, tr.t, tr.x[:, 0], "nonlinear", 0)
        g.line(ax, t, x[:, 0], "linear", 1, dash=True)
        ax.legend()


def fig12(g):
    data = runs("stress")
    names = ["PP", "LQR R=0.01", "LQR R=0.1"]
    g.fig.set_size_inches(9, 3.4)
    for i, name in enumerate(names):
        ax = g.axis(i, name, "force limit (N)", "initial angle (deg)" if i == 0 else "")
        ax.grid(False)
        for row, angle in enumerate((2, 5, 10)):
            for col, cap in enumerate((10, 50, 100, 200)):
                m = data[f"{name} | {angle} deg | {cap} N"]["metrics"]
                ok = m["status"] == "recovered"
                word = "recovered" if ok else m["reason"].split()[0]
                text = word if ok else f"{word}\n{m['end_s']:.1f} s"
                ax.add_patch(plt.Rectangle((col + 0.04, row + 0.04), 0.92, 0.92, fill=False, lw=2.2,
                                           ec=g.c["s"][2] if ok else g.c["bad"], ls="-" if ok else "--"))
                ax.text(col + 0.5, row + 0.5, text, ha="center", va="center", fontsize=8.5)
                g.rows.append([name, f"{angle} deg", str(cap), text.replace("\n", " ")])
        ax.set_xlim(0, 4)
        ax.set_ylim(0, 3)
        ax.set_xticks(np.arange(4) + 0.5, [10, 50, 100, 200])
        ax.set_yticks(np.arange(3) + 0.5, [2, 5, 10])


def fig13(g):
    data = runs("stress")
    cases = [("PP | 5 deg | 100 N", "PP, 100 N", 0), ("LQR R=0.1 | 5 deg | 100 N", "LQR 0.1, 100 N", 1), ("LQR R=0.1 | 5 deg | 200 N", "LQR 0.1, 200 N", 2)]
    g.fig.set_size_inches(9, 4)
    ax = g.axis(0, "From 5°, first 12 s", "time (s)", "cart position (m)")
    u = g.axis(1, "Applied force", "time (s)", "F (N)")
    for key, label, color in cases:
        tr = data[key]["trace"]
        t = np.array(tr["t_s"])
        show = t <= 12
        g.line(ax, t[show], np.array(tr["p_m"])[show], label, color)
        g.line(u, t[show], np.array(tr["applied_N"])[show], label, color)
        if data[key]["metrics"]["reason"] != "horizon":
            ax.plot(t[-1], tr["p_m"][-1], "X", color=g.c["s"][color], ms=10)
    for y in (-2.5, 2.5):
        ax.axhline(y, color=g.c["bad"], ls="--", lw=1.5)
    ax.legend()


def fig14(g):
    cfg = E.load("scenarios")["estimation"]
    base = E._estimation_base()
    tr, record = E.execute(cfg["controller"], {**base, "horizon": 20.0, "observer": E.estimation_options(),
                                               "pulse": {"start": 8.0, "duration": 0.5, "force": 50.0}}, "X")
    g.runs.append({"label": "noisy observer with push", "run_id": record["run_id"], "config": {k: v for k, v in record.items() if k not in ("run_id", "metrics", "estimation_rms")}})
    g.fig.set_size_inches(9, 5.6)
    for i, (title, unit, k, scale) in enumerate((("Cart position", "m", 0, 1), ("Pole angle", "deg", 1, 180 / np.pi), ("Cart velocity (not measured)", "m/s", 2, 1))):
        ax = g.axis(i, title, "time (s)", unit)
        g.line(ax, tr.t, tr.x[:, k] * scale, "true", 0)
        g.line(ax, tr.t, tr.estimate[:, k] * scale, "estimate", 1, dash=True)
    ax.legend()
    ax = g.axis(3, "Angle estimation error", "time (s)", "deg")
    g.line(ax, tr.t, np.rad2deg(tr.x[:, 1] - tr.estimate[:, 1]), "true − estimate", 0)


def fig15(g):
    r = np.linspace(0, 4, 801)
    for i, (title, factor) in enumerate((("Without damping", 0.0), ("1000 × nominal damping", 1000.0))):
        plant = P.scaled("gamma", factor)
        real, imag = [], []
        for value in r:
            z = linear.output_zeros(float(value), plant)
            # at r = Jt/h the quadratic term vanishes: one zero, or none without damping
            z = np.sort_complex(z) if len(z) == 2 else np.full(2, np.nan + 0j)
            real.append(z.real)
            imag.append(np.abs(z.imag))
        real = np.clip(np.array(real), -12, 12)
        ax = g.axis(i, title, "output height r (m)", "zeros (1/s)")
        g.line(ax, r, real[:, 0], "real part, first", 0)
        g.line(ax, r, real[:, 1], "real part, second", 1)
        g.line(ax, r, np.clip(np.array(imag)[:, 1], 0, 12), "imaginary part", 2, dash=True)
        ax.axvline(P.Jt / P.h, color=g.c["muted"], ls=":", lw=1.2)
        ax.set_ylim(-13, 13)
    g.ax[0].legend(fontsize=9, loc="lower left")


def fig16(g):
    tr, record = E.execute("Angle-only", {"x0": [0, 0.2, 0, 0], "horizon": 10.0})
    g.runs.append({"label": "angle-only", "run_id": record["run_id"], "config": {k: v for k, v in record.items() if k not in ("run_id", "metrics", "estimation_rms")}})
    g.fig.set_size_inches(9, 5.6)
    for i, (title, unit, values) in enumerate((("Pole angle", "rad", tr.x[:, 1]), ("Cart position", "m", tr.x[:, 0]),
                                               ("Cart velocity", "m/s", tr.x[:, 2]), ("Force", "N", tr.applied))):
        ax = g.axis(i, title, "time (s)", unit)
        g.line(ax, tr.t, values, "angle-only law", 0)
    for y in (-2.5, 2.5):
        g.ax[1].axhline(y, color=g.c["bad"], ls="--", lw=1.5)
    g.ax[1].text(0.2, -6.5, "±2.5 m rail", color=g.c["bad"], fontsize=9)


def ids(study, *labels):
    data = runs(study)
    return [data[label]["run_id"] for label in labels]


def catalogue():
    bench = [k for k in runs("benchmark") if k.startswith("N ")]
    stress = list(runs("stress"))
    pick = ["PP | 5 deg | 100 N", "LQR R=0.1 | 5 deg | 100 N", "LQR R=0.1 | 5 deg | 200 N"]
    nominal_text = "Nominal plant M=10, m=80, J=100, l=1, c=0.1, γ=0.01, g=9.8."
    # id, function, layout, title, caption, limitation, alt, tier, run ids, data files
    return [
        ("fig01", fig01, (1, 1), "The system and its signs", f"Force and position positive to the right, angle counter-clockwise from upright. {nominal_text}", "A schematic, not a drawing of built hardware; sizes are not to scale.", "Cart with a pole leaning left, showing the positive directions of force, angle and position.", "C", [], []),
        ("fig02", fig02, (1, 1), "Energy and dissipation", "Without damping the energy of the free plant is constant; with damping it can only fall. Damping is exaggerated 1000 times to be visible.", "Tests the equations against themselves, not against a physical system.", "Energy against time: flat without damping, decreasing with damping.", "N", [], []),
        ("fig03", fig03, (1, 2), "Historical against corrected matrix", "The original scripts had positive cross-damping terms. The correct ones are negative; the slow open-loop pole changes accordingly.", "The effect on the closed-loop results of this plant is small.", "Bars showing the two matrix entries with opposite signs and two different slow poles.", "H", [], []),
        ("fig04", fig04, (1, 2), "Where the linear model holds", "Angular acceleration with no force, rates zero.", "One instant only; errors accumulate along a trajectory.", "Exact and linear angular acceleration diverging beyond about 20 degrees.", "N", [], []),
        ("fig05", fig05, (1, 1), "Growth of a small lean", "Exponential growth at the unstable pole until the pole has fallen far.", "A doubling time is a local property of the upright point.", "Straight lines on a logarithmic scale that bend as the angle becomes large.", "N", [], []),
        ("fig06", fig06, (1, 2), "Poles and zeros", "The angle output loses the pole at the origin: it cannot show the cart position.", "Linear corrected model about upright.", "Pole-zero maps for position and angle transfer functions.", "C", [], ["lab.json"]),
        ("fig07", fig07, (1, 2), "Frequency response", "The zero at +2.09 is mirrored by one at −2.09, which cancels its phase. The phase falls at very low frequency because of the integrator and the slow pole.", "Open loop and unstable: no margin should be read from it.", "Magnitude and phase of the position transfer function against frequency.", "C", [], []),
        ("fig08", fig08, (1, 2), "Inverse response", "To move the cart right, both designs first push left.", "Shows the closed loop for one step size.", "Cart position dipping below zero before rising, with the force that causes it.", "N", [], []),
        ("fig09", fig09, (1, 1), "One step, five designs", f"1 m reference, zero initial state, 70 s, no limits. {nominal_text}", "Ideal continuous full-state feedback.", "Five step responses of the cart position.", "N", ids("benchmark", *bench), ["benchmark.json"]),
        ("fig10", fig10, (1, 2), "Effort and speed", "Faster settling costs force, for these weights and this step.", "RMS force is not energy, and peak force is not an actuator specification.", "Scatter of peak force against settling time, and bars of RMS force.", "N", ids("benchmark", *bench), ["benchmark.csv"]),
        ("fig11", fig11, (1, 2), "Linear against nonlinear closed loop", "Close agreement from 2°, visible difference from 15°.", "No force or rail limits.", "Two pairs of cart trajectories, nearly identical for the small lean.", "N", [], []),
        ("fig12", fig12, (1, 3), "Outcomes under limits", "±2.5 m rail, ±30° boundary, 70 s. Solid border: recovered. Dashed: stopped at a limit, with the time.", "36 samples; nothing is implied between or beyond them, and no basin of attraction.", "Three grids of outcomes by initial angle and force limit.", "N", ids("stress", *stress), ["stress.json", "stress.csv"]),
        ("fig13", fig13, (1, 2), "Failure and recovery", "PP runs out of rail without saturating; LQR 0.1 saturates and fails at 100 N and recovers at 200 N. A cross marks the exact stop.", "Three cases from one initial angle.", "Cart position and force for two failing runs and one recovering run.", "N", ids("stress", *pick), ["stress.json"]),
        ("fig14", fig14, (2, 2), "Estimator under noise and a push", "Position and angle sensors with seeded noise (2 mm, 0.1°), predictor observer at 100 Hz, 50 N push at 8 s, LQR R=0.1.", "Simulated sensors; one noise seed; not a Kalman filter.", "True and estimated position, angle and velocity, and the angle error.", "X", [], ["estimation.json"]),
        ("fig15", fig15, (1, 2), "Zeros of a virtual output", "Output y = p − r sin θ. At r = 2.25 m (dotted) the leading coefficient vanishes. Values are clipped at ±12.", "Above 2.25 m damping leaves a small positive real part.", "Zero locations against output height, without and with damping.", "C", [], []),
        ("fig16", fig16, (2, 2), "The angle-only paradox", "From 0.2 rad the angle converges exactly while the cart leaves at growing distance. Unlimited force and track.", "With a ±2.5 m rail the run ends early; see the stored bounded runs.", "Angle settling to zero while cart position and velocity do not.", "N", ids("angle_only", "ideal unlimited"), ["angle_only.json"]),
    ]


# figure -> (equations on the reference page, how the numbers are produced)
PROVENANCE = {
    "fig01": (["motion"], "Schematic drawn from the sign convention; no computation."),
    "fig02": (["motion", "energy"], "DOP853 integration of the unforced plant, energy evaluated from each state."),
    "fig03": (["linear"], "Matrix entries and eigenvalues of the historical and corrected A, computed directly."),
    "fig04": (["motion", "linear"], "Right-hand side of E1 and of the linear model evaluated on a grid of angles."),
    "fig05": (["motion", "linear"], "DOP853 integration of E1 against the exact discretisation of the linear model."),
    "fig06": (["transfer"], "Roots of the transfer-function polynomials."),
    "fig07": (["transfer"], "Position transfer function evaluated on the imaginary axis; phase unwrapped."),
    "fig08": (["motion", "feedback", "lqr"], "DOP853 integration of the closed loop for a 1 m step."),
    "fig09": (["motion", "feedback", "lqr"], "Stored benchmark runs."),
    "fig10": (["feedback", "lqr"], "Metrics of the stored benchmark runs."),
    "fig11": (["motion", "linear", "feedback"], "DOP853 closed loop against the exact discretisation of the linear closed loop."),
    "fig12": (["motion", "limits"], "Outcomes of the stored constraint runs."),
    "fig13": (["motion", "limits"], "Traces of three stored constraint runs."),
    "fig14": (["motion", "observer", "limits"], "DOP853 integration with a sampled observer and seeded noise."),
    "fig15": (["output"], "Roots of the numerator of E9 for each height."),
    "fig16": (["motion", "angle"], "DOP853 integration of E1 under the law of E10."),
}


def provenance(key, figure_runs, run_ids, data, csv_path) -> dict:
    equations, method = PROVENANCE[key]
    digest = hashlib.sha256(csv_path.read_bytes()).hexdigest()
    return {"figure": key, "equations": [f"eq-{name}" for name in equations], "method": method,
            "script": f"scripts/render_figures.py:{key}", "plant": nominal().as_dict(),
            "plotted_data": {"file": csv_path.name, "sha256": digest},
            "simulations": figure_runs, "stored_run_ids": run_ids, "datasets": data}


def render(folder: Path) -> list:
    folder.mkdir(parents=True, exist_ok=True)
    listing = []
    for key, draw, (rows, cols), title, caption, limitation, alt, tier, run_ids, data in catalogue():
        figure_runs = []
        for theme in THEMES:
            g = Plot(theme, rows, cols)
            draw(g)
            path = folder / f"{key}-{theme}.svg"
            g.fig.savefig(path, metadata={"Date": None, "Creator": None})
            path.write_text("\n".join(line.rstrip() for line in path.read_text(encoding="utf-8").splitlines()) + "\n", encoding="utf-8", newline="\n")
            if theme == "dark":
                g.fig.savefig(folder / f"{key}.png", dpi=170, metadata={"Software": None})
                width, height = (int(v * 100) for v in g.fig.get_size_inches())
                with (folder / f"{key}.csv").open("w", encoding="utf-8", newline="") as handle:
                    writer = csv.writer(handle, lineterminator="\n")
                    writer.writerow(["panel", "series", "x", "y"])
                    writer.writerows(g.rows)
                figure_runs = g.runs
            plt.close(g.fig)
        record = provenance(key, figure_runs, run_ids, data, folder / f"{key}.csv")
        (folder / f"{key}.provenance.json").write_text(json.dumps(record, indent=1, default=float) + "\n", encoding="utf-8", newline="\n")
        listing.append({"equations": record["equations"], "method": record["method"],
                        "dataset_id": f"data-{record['plotted_data']['sha256'][:12]}",
                        "simulation_ids": [r["run_id"] for r in figure_runs], "id": key, "title": title, "caption": caption, "limitation": limitation, "alt": alt, "tier": tier,
                        "run_ids": run_ids if len(run_ids) <= 6 else [*run_ids[:6], f"and {len(run_ids) - 6} more in the data file"],
                        "data": data, "width": width, "height": height})
    (folder / "figures.json").write_text(json.dumps(listing, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return listing


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site" / "assets" / "figures"
    print(f"{len(render(out))} figures")
