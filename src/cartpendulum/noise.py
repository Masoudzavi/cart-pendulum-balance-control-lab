"""Seeded Gaussian noise implemented identically in Python and JavaScript."""
import math

MASK = 0xFFFFFFFF


def mulberry32(seed: int):
    state = seed & MASK

    def next_uniform():
        nonlocal state
        state = (state + 0x6D2B79F5) & MASK
        t = state
        t = ((t ^ (t >> 15)) * (t | 1)) & MASK
        t ^= (t + ((t ^ (t >> 7)) * (t | 61))) & MASK
        return ((t ^ (t >> 14)) & MASK) / 4294967296

    return next_uniform


def gaussian(seed: int):
    uniform = mulberry32(seed)

    def next_normal():
        radius = math.sqrt(-2 * math.log(1 - uniform()))
        return radius * math.cos(2 * math.pi * uniform())

    return next_normal
