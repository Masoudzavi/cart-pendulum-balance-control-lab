import json
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load(name: str) -> dict:
    return json.loads((ROOT / "configs" / f"{name}.json").read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Plant:
    M: float
    m: float
    J: float
    l: float
    c: float
    gamma: float
    g: float

    def __post_init__(self):
        if min(self.M, self.m, self.l, self.g) <= 0 or min(self.J, self.c, self.gamma) < 0:
            raise ValueError("masses, length and gravity must be positive; inertia and damping non-negative")

    @property
    def Mt(self):
        return self.M + self.m

    @property
    def Jt(self):
        return self.J + self.m * self.l**2

    @property
    def h(self):
        return self.m * self.l

    @property
    def mu(self):
        return self.Mt * self.Jt - self.h**2

    def scaled(self, name: str, factor: float) -> "Plant":
        return replace(self, **{name: getattr(self, name) * factor})

    def as_dict(self):
        return {k: getattr(self, k) for k in ("M", "m", "J", "l", "c", "gamma", "g")}


def nominal() -> Plant:
    d = load("plant")
    return Plant(**{k: d[k] for k in ("M", "m", "J", "l", "c", "gamma", "g")})
