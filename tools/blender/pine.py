"""Builds the umbrella pine: a tall leaning trunk, a fan of bare branches and a flat dome of dark leafy clumps.

The silhouette follows concepts-art/terrain/forest2.jpeg, the leaves and the bark are those of the oak (plant_kit.py).
The colors are colder and darker than the oak, so the pine reads as a dark shape against the sky.

Usage:
    blender --background --factory-startup --python tools/blender/pine.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_kit import FOLIAGE_DARK, Crown, PlantBuilder, export_plant

MAX_TRIANGLES = (1200, 450, 100)
SUN_TINT, DEEP_TINT = (0.66, 0.62, 0.27), (0.20, 0.27, 0.17)
BARK_TINT = (0.25, 0.22, 0.23)      # turns the tan bark into a dull grey-brown, warmer than the oak

TRUNK = [((0, 0, -0.5), 0.56), ((0.02, 0, 0.08), 0.46), ((0.10, 0.03, 0.8), 0.37), ((0.36, 0.10, 2.6), 0.32),
         ((0.46, 0.02, 4.6), 0.28), ((0.22, -0.06, 6.4), 0.23), ((0.08, 0.0, 7.7), 0.14), ((0.25, 0.0, 9.1), 0.06)]

CLUMPS = [
    ((0.25, 0.0, 9.45), (2.15, 2.05, 0.72)),
    ((2.55, 0.80, 8.90), (1.60, 1.50, 0.56)),
    ((1.00, 2.50, 8.82), (1.60, 1.50, 0.54)),
    ((-1.70, 1.85, 8.98), (1.60, 1.50, 0.56)),
    ((-2.15, -1.05, 8.85), (1.65, 1.50, 0.55)),
    ((0.55, -2.50, 8.92), (1.70, 1.50, 0.56)),
    # A lower clump on its own branch breaks the symmetry of the umbrella.
    ((2.70, -1.35, 7.75), (1.05, 1.00, 0.48)),
]

BRANCHES = [
    [(0.24, 0.0, 6.3), (1.05, 0.30, 7.35), (2.25, 0.70, 8.7)],
    [(0.20, 0.0, 6.6), (0.45, 1.05, 7.55), (0.90, 2.20, 8.6)],
    [(0.16, 0.0, 6.8), (-0.60, 0.75, 7.75), (-1.50, 1.60, 8.8)],
    [(0.22, 0.0, 6.4), (-0.75, -0.40, 7.40), (-1.85, -0.90, 8.65)],
    [(0.14, 0.0, 6.9), (0.25, -1.00, 7.80), (0.50, -2.15, 8.75)],
    [(0.36, 0.0, 5.3), (1.45, -0.65, 6.45), (2.60, -1.30, 7.65)],
]
# Dead snags on the bare trunk.
STUBS = [
    [(0.44, 0.0, 4.1), (-0.25, 0.45, 4.55)],
    [(0.44, 0.0, 4.9), (0.75, 0.75, 5.45)],
]

FAR_CLUMPS = [
    ((0.20, 0.0, 9.20), (2.50, 3.20, 0.85)),
    ((2.10, 0.20, 8.80), (1.90, 2.80, 0.65)),
    ((-1.75, 0.10, 8.80), (1.90, 2.80, 0.65)),
]


def crown(clumps):
    return Crown(clumps, SUN_TINT, DEEP_TINT, dark=FOLIAGE_DARK)


def raised(clumps):
    """Cores lie higher than the cards: a pine is seen from below, and the cards have to cover them."""
    return [((x, y, z + 0.35 * sz), (sx, sy, sz * 0.8)) for (x, y, z), (sx, sy, sz) in clumps]


def near():
    b = PlantBuilder(BARK_TINT)
    b.bark([p for p, _ in TRUNK], [r for _, r in TRUNK], 8, roots=0.4)
    for path in BRANCHES:
        b.bark(path, (0.15, 0.10, 0.04), 5, tints=(0.95, 0.7))
    for path in STUBS:
        b.bark(path, (0.07, 0.02), 3, tints=(0.8, 0.6))
    crown(raised(CLUMPS)).cores(b, 0.60, 0.85, fine=True)
    crown(CLUMPS).cards(b, 400, 1.30, edge_share=0.38)
    return b


def middle():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    picked = [TRUNK[i] for i in (0, 2, 3, 5, 7)]
    b.bark([p for p, _ in picked], [r for _, r in picked], 5)
    for path in BRANCHES:
        b.bark((path[0], path[2]), (0.14, 0.05), 3, tints=(0.95, 0.7))
    crown(raised(CLUMPS)).cores(b, 0.78, 0.8)
    crown(CLUMPS).cards(b, 156, 1.65, edge_share=0.35)
    return b


def far():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    picked = [TRUNK[i] for i in (0, 4, 7)]
    b.bark([p for p, _ in picked], (0.44, 0.29, 0.12), 3)
    crown(FAR_CLUMPS).cores(b, 0.85, 0.7)
    crown(FAR_CLUMPS).cards(b, 32, 2.1, edge_share=0.3)
    return b


export_plant("Pine", [near(), middle(), far()], MAX_TRIANGLES)
