"""The recovery criterion, restated here. Nothing is imported from the project."""
import numpy as np


def stayed_inside(times, states, bands, window=2.0):
    """Recovery as specified: every sample of the last `window` seconds of physical time is inside the bands.

    The window is measured on the clock, not in samples, so it does not depend on how densely a run was
    sampled. A run shorter than the window has not recovered.
    """
    times, states = np.asarray(times, float), np.asarray(states, float)
    if times[-1] - times[0] < window - 1e-9:
        return False
    return bool(np.all(np.abs(states[times >= times[-1] - window - 1e-9]) <= bands))
