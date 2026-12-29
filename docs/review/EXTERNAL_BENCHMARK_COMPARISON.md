# External benchmark comparison

Compared on 28 December 2026 from the retrieved text of each page (cached copies of 26 December). None of
the references was operated by hand or run, their code was not executed, and their numbers are not compared
with ours: each uses a different plant or purpose.

Scale: **stronger**, **comparable**, **weaker** describe this project relative to the reference on that point.

| Reference | What it does that this project does not | What this project does that the retrieved page does not | Scientific depth | Teaching | Interaction | Reproducibility |
|---|---|---|---|---|---|---|
| [MIT Underactuated Robotics, cart-pole chapter](https://underactuated.mit.edu/acrobot.html) | energy shaping and swing-up, partial feedback linearisation in general form, acrobot and quadrotor, graduate exercises, citations to literature | browser experiments on one stated plant, limit maps, estimation and sampling studies, stored runs with identifiers | **weaker** | comparable for a first course; weaker for an advanced one | stronger | stronger for this one case |
| [Michigan CTMS, state-space page](https://ctms.engin.umich.edu/CTMS/index.php?example=InvertedPendulum&section=ControlStateSpace) | explicit design specifications up front, MATLAB commands a reader can run, a wider course (PID, root locus, frequency design, Simulink) | exact nonlinear plant under limits, live controls, constraint and mismatch studies | comparable | weaker on MATLAB workflow, stronger on limits | stronger | stronger |
| [WiredWhite PID vs LQR](https://wiredwhite.com/calcs/inverted-pendulum-simulation-pid-vs-lqr/) | freely adjustable plant parameters and LQR weights with gains recomputed (here only the closed-loop poles can be chosen), a PID comparator, timed impulses, its own checks against published CTMS values | derivations and lessons, pole placement, observer, sampling, mismatch, downloadable traces | stronger | stronger | **weaker** on plant and weight tuning, stronger on breadth of experiments | stronger |
| [Observable: stabilising the cart-pole with LQR](https://observablehq.com/@patrickmineault/stabilizing-the-cart-pole-inverse-pendulum-using-lqr) | a short, first-person narrative and editable live code cells | nonlinear limits, estimation, frequency view, tests | stronger | comparable; theirs is shorter | comparable; theirs lets the code be edited | stronger |
| [MathWorks: derive and simulate](https://www.mathworks.com/help/symbolic/derive-and-simulate-cart-pole-system.html) | symbolic derivation a reader can execute, Simulink and multibody versions | free to run without licensed software, studies and teaching around the model | comparable | stronger | stronger | stronger for readers without MATLAB; weaker for MATLAB users |
| [APMonitor inverted pendulum](https://apmonitor.com/do/index.php/Main/InvertedPendulum) | model predictive control with constraints in the optimisation, a manoeuvre problem, video | limits studied without MPC, derivations, lessons | stronger in analysis, **weaker** in constrained control | stronger | stronger | stronger |
| [Gymnasium Cart Pole](https://gymnasium.farama.org/environments/classic_control/cart_pole/) | a standard programmatic environment that others can build on | continuous dynamics, classical control, teaching | different purpose | stronger | stronger | comparable: both state termination precisely |
| [Quanser linear inverted pendulum](https://www.quanser.com/products/linear-servo-base-unit-inverted-pendulum/) | **real hardware**: motor, encoders, track, friction | nothing that substitutes for hardware | **weaker** on anything physical | — | — | — |

## Remaining weaknesses

1. No hardware, measured data, actuator dynamics, dry friction or quantisation.
2. A reader can place the poles (lesson 7) but cannot change Q, R or the plant and see a new design.
3. No constrained control (MPC), no integral action, no swing-up, no Kalman filter.
4. One plant with unusual proportions (a pendulum eight times heavier than the cart); results do not carry to
   other cart-pendulums without repeating them.
5. No independent user has worked through the lessons.
6. No verification against a third-party toolchain such as MATLAB.

No claim of being better than these references overall is made.
