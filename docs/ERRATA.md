# Corrections to the original study

The project starts from an earlier university control study of the same system. Its MATLAB files
and report are not published. The points below are what changed and why.

## Damping signs

The original scripts use positive cross-damping terms in the linear state matrix. Linearising the
equations of motion gives negative ones. The textbook's publisher lists
[an erratum for the same matrix](https://www.cds.caltech.edu/~murray/FBS/Errata:_In_Example_6.7,_the_A_matrix_has_an_error_in_the_(3,4)_entry.html)
(Åström and Murray, Example 6.7).

The closed-loop conclusions barely change: the pole placement peak force for a 1 m step is 3.581 N
with the historical model and gains, and 3.573 N with the corrected ones. This is a correction of
the model, not a different result.

## Statements the computations do not support

| Original statement | Computed here |
|---|---|
| Pole placement overshoot of 1–2 % | 4.91 % |
| Pole placement settling in 30–35 s | 24.56 s |
| LQR with R = 0.01 settles faster than pole placement | it is slower: 25.26 s against 24.56 s |

## Angle-only study

The original integrates the target angle equation instead of the coupled plant, so the cart motion
it implies is not shown. Its force expression equals `m·p̈`: it is a cart acceleration command
multiplied by the pendulum mass, labelled as a force. Applied correctly, the law stabilises the
angle while the cart drifts away.

## A reading of the constraint cases

Pole placement at 5° and 100 N fails because the track is too short, not because the force is too
small: it never saturates, and its largest command is 86 N. LQR with R = 0.1 at 5° and 100 N does
saturate and reaches the rail at 5.21 s; with 200 N it recovers.
