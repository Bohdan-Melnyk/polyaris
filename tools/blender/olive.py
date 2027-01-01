"""Builds the olive: a short thick trunk that forks low into three limbs, and an airy silver-green crown.

The silhouette follows the olives of concepts-art/general/village.jpeg, the leaves and the bark are those of the oak
(plant_kit.py). It is the palest and the lowest of the trees: a soft grey-green spot among the dark ones.

Usage:
    blender --background --factory-startup --python tools/blender/olive.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_kit import LEAF_OLIVE, Crown, PlantBuilder, export_plant

MAX_TRIANGLES = (1200, 450, 100)
SUN_TINT, DEEP_TINT = (0.64, 0.92, 1.00), (0.16, 0.27, 0.34)      # the atlas cell is yellow-brown, this makes it silver
BARK_TINT = (0.40, 0.57, 0.95)      # pale grey

# The trunk goes on as the first limb, the other two fork from it.
TRUNK = [((0, 0, -0.5), 0.47), ((0.01, 0, 0.06), 0.41), ((0.07, 0.02, 0.40), 0.30), ((0.14, -0.01, 0.80), 0.28),
         ((0.00, 0.05, 1.20), 0.22), ((-0.38, 0.12, 1.75), 0.15), ((-0.72, 0.14, 2.35), 0.10), ((-0.95, 0.20, 3.00), 0.04)]
LIMBS = [
    [(0.14, -0.02, 0.72), (0.52, -0.22, 1.45), (0.86, -0.30, 2.05), (1.18, -0.40, 2.85)],
    [(0.03, 0.04, 1.00), (0.08, 0.50, 1.65), (0.28, 0.80, 2.25), (0.25, 1.08, 2.90)],
]
TWIGS = [
    [(-0.38, 0.12, 1.75), (-1.05, -0.12, 2.00), (-1.70, -0.38, 2.45)],
    [(0.52, -0.22, 1.45), (0.62, -0.85, 1.85), (0.90, -1.42, 2.30)],
    [(0.86, -0.30, 2.05), (1.35, 0.10, 2.10), (1.80, 0.42, 2.35)],
    [(0.08, 0.50, 1.65), (-0.35, 1.05, 1.95), (-0.72, 1.52, 2.40)],
]

CLUMPS = [
    ((0.10, -0.05, 3.82), (0.86, 0.82, 0.66)),
    ((-1.08, 0.22, 3.18), (0.88, 0.82, 0.70)),
    ((1.32, -0.44, 3.05), (0.88, 0.80, 0.66)),
    ((0.28, 1.24, 3.06), (0.82, 0.78, 0.64)),
    ((-0.05, -1.28, 3.02), (0.78, 0.74, 0.60)),
    # Low side clumps on their own twigs, with gaps to the rest of the crown.
    ((-1.90, -0.44, 2.46), (0.60, 0.56, 0.44)),
    ((2.00, 0.48, 2.36), (0.58, 0.54, 0.42)),
    ((-0.80, 1.72, 2.42), (0.56, 0.54, 0.42)),
    ((1.00, -1.62, 2.32), (0.56, 0.54, 0.42)),
]

FAR_CLUMPS = [
    ((0.05, 0.00, 3.25), (1.50, 1.60, 1.05)),
    ((1.25, 0.10, 2.80), (1.10, 1.40, 0.80)),
    ((-1.20, 0.10, 2.85), (1.10, 1.40, 0.80)),
]


def crown(clumps):
    return Crown(clumps, SUN_TINT, DEEP_TINT, light=LEAF_OLIVE, dark=LEAF_OLIVE)


def near():
    b = PlantBuilder(BARK_TINT)
    b.bark([p for p, _ in TRUNK], [r for _, r in TRUNK], 8, roots=0.7)
    for path in LIMBS:
        b.bark(path, (0.21, 0.14, 0.10, 0.04), 6, tints=(0.95, 0.75))
    for path in TWIGS:
        b.bark(path, (0.09, 0.06, 0.025), 4, tints=(0.85, 0.65))
    crown(CLUMPS).cores(b, 0.54, 0.75, fine=True)
    crown(CLUMPS).cards(b, 380, 0.80, edge_share=0.55, upright=0.7, stretch=1.35)
    return b


def middle():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    picked = [TRUNK[i] for i in (0, 2, 4, 5, 7)]
    b.bark([p for p, _ in picked], [r for _, r in picked], 5)
    for path in LIMBS:
        b.bark((path[0], path[2], path[3]), (0.20, 0.10, 0.05), 3, tints=(0.95, 0.75))
    crown(CLUMPS).cores(b, 0.78, 0.75)
    crown(CLUMPS).cards(b, 154, 1.08, edge_share=0.4, upright=0.7, stretch=1.35)
    return b


def far():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    b.bark((TRUNK[0][0], TRUNK[3][0], (0.0, 0.05, 2.7)), (0.40, 0.28, 0.14), 3)
    crown(FAR_CLUMPS).cores(b, 0.88, 0.8)
    crown(FAR_CLUMPS).cards(b, 32, 1.45, edge_share=0.3, upright=0.5, stretch=1.2)
    return b


export_plant("Olive", [near(), middle(), far()], MAX_TRIANGLES)
