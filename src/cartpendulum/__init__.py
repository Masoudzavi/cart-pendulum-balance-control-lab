"""Cart-pendulum simulation engine. SI units; state x = [p, theta, v, omega].

p and the force F are positive to the right. theta is measured counter-clockwise from the
upward vertical, so a positive theta puts the centre of mass left of the pivot.

Evidence tiers used by every dataset:
  H  historical reproduction of the original study's equations
  C  corrected linear model
  N  exact nonlinear simulation
  X  extension added after the original study
"""
MODEL_VERSION = "1.0"
METRICS_VERSION = "2"
