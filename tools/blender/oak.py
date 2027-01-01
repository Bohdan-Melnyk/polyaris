"""Builds the oak: a thick forked trunk with root ridges and a round crown of soft leafy clumps.

The look follows concepts-art/toussaint: cloud-like crowns, warm yellow-green tops, dark green undersides.
The leaf cards and the bark come from plant_kit.py.

Usage:
    blender --background --factory-startup --python tools/blender/oak.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_kit import Crown, PlantBuilder, export_plant

MAX_TRIANGLES = (1200, 450, 100)
SUN_TINT, DEEP_TINT = (1.0, 0.79, 0.30), (0.27, 0.34, 0.17)
BARK_TINT = (0.25, 0.26, 0.31)      # turns the tan bark grey-brown

TRUNK = [((0, 0, -0.5), 0.62), ((0.02, 0, 0.08), 0.50), ((0.08, 0.03, 0.6), 0.38), ((0.28, 0.08, 1.5), 0.33),
         ((0.20, -0.05, 2.5), 0.31), ((-0.08, 0.0, 3.6), 0.22), ((0.10, 0.05, 5.2), 0.10)]

CLUMPS = [
    ((0.1, 0.0, 6.35), (1.63, 1.58, 1.07)),
    ((1.75, 0.75, 5.55), (1.40, 1.30, 0.98)),
    ((-1.65, -0.6, 5.7), (1.44, 1.35, 0.98)),
    ((0.45, -1.85, 5.25), (1.44, 1.21, 0.93)),
    ((-0.5, 1.85, 5.35), (1.44, 1.26, 0.93)),
    # Low side clumps on their own branches, with gaps to the rest of the crown.
    ((2.65, -0.75, 4.35), (1.07, 1.02, 0.70)),
    ((-2.7, 0.7, 4.45), (1.07, 1.02, 0.73)),
    ((1.35, 2.45, 4.1), (0.98, 0.93, 0.63)),
    ((-1.45, -2.45, 4.2), (1.02, 0.93, 0.65)),
]

BRANCHES = [
    [(0.22, 0.0, 2.2), (1.10, -0.25, 3.0), (1.85, -0.55, 3.5), (2.6, -0.75, 4.3)],
    [(0.10, 0.0, 2.6), (-0.95, 0.15, 3.3), (-1.8, 0.45, 3.75), (-2.6, 0.7, 4.4)],
    [(0.05, 0.05, 2.85), (0.45, 1.0, 3.2), (0.85, 1.7, 3.5), (1.35, 2.4, 4.05)],
    [(0.05, -0.05, 2.95), (-0.3, -0.95, 3.35), (-0.8, -1.7, 3.65), (-1.4, -2.4, 4.15)],
]
INNER_BRANCHES = [
    [(-0.05, 0.0, 3.3), (0.8, 0.3, 4.3), (1.7, 0.7, 5.4)],
    [(-0.08, 0.0, 3.5), (-0.8, -0.2, 4.5), (-1.6, -0.5, 5.5)],
]

FAR_CLUMPS = [
    ((0.05, 0.0, 5.75), (2.5, 2.5, 1.65)),
    ((1.9, 0.7, 4.85), (1.75, 2.3, 1.25)),
    ((-1.9, -0.7, 4.95), (1.75, 2.3, 1.25)),
]


def near():
    b = PlantBuilder(BARK_TINT)
    b.bark([p for p, _ in TRUNK], [r for _, r in TRUNK], 8, roots=0.6)
    for path in BRANCHES:
        b.bark(path, (0.19, 0.14, 0.10, 0.04), 5, tints=(0.95, 0.75))
    for path in INNER_BRANCHES:
        b.bark(path, (0.15, 0.10, 0.04), 4, tints=(0.85, 0.65))
    crown = Crown(CLUMPS, SUN_TINT, DEEP_TINT)
    crown.cores(b, 0.64, 0.5, fine=True)
    crown.cards(b, 385, 1.45, edge_share=0.5)
    return b


def middle():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    picked = [TRUNK[i] for i in (0, 2, 3, 4, 6)]
    b.bark([p for p, _ in picked], [r for _, r in picked], 5)
    for path in BRANCHES:
        b.bark((path[0], path[2], path[3]), (0.18, 0.11, 0.05), 3, tints=(0.95, 0.75))
    crown = Crown(CLUMPS, SUN_TINT, DEEP_TINT)
    crown.cores(b, 0.85, 0.6)
    crown.cards(b, 144, 1.8, edge_share=0.4)
    return b


def far():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    picked = [TRUNK[i] for i in (0, 3, 6)]
    b.bark([p for p, _ in picked], (0.45, 0.34, 0.16), 3)
    crown = Crown(FAR_CLUMPS, SUN_TINT, DEEP_TINT)
    crown.cores(b, 0.9, 0.7)
    crown.cards(b, 32, 2.5, edge_share=0.3)
    return b


export_plant("Oak", [near(), middle(), far()], MAX_TRIANGLES)
