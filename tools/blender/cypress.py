"""Builds the Italian cypress: a short bare trunk and a narrow dark column made of upright tufts.

The silhouette follows concepts-art/general/village.jpeg, the leaves and the bark are those of the oak (plant_kit.py).
It is the darkest of the trees: a landmark along roads and on hilltops, readable from far away.

Usage:
    blender --background --factory-startup --python tools/blender/cypress.py
"""

import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_kit import FOLIAGE_DARK, UP, Crown, PlantBuilder, export_plant

MAX_TRIANGLES = (1200, 450, 100)
SUN_TINT, DEEP_TINT = (0.60, 0.60, 0.26), (0.17, 0.24, 0.16)
BARK_TINT = (0.27, 0.25, 0.25)

TRUNK = [((0, 0, -0.5), 0.30), ((0.01, 0, 0.06), 0.23), ((0.03, 0.01, 0.5), 0.17), ((0.0, 0.0, 1.3), 0.14)]

# The column, bottom to top.
COLUMN = [
    ((0.00, 0.00, 2.60), (0.54, 0.52, 1.95)),
    ((0.03, 0.02, 5.00), (0.52, 0.52, 2.30)),
    ((-0.01, 0.02, 7.50), (0.36, 0.36, 2.10)),
    ((0.01, 0.01, 9.10), (0.17, 0.17, 1.30)),
]
# Tufts that stand out from it at different heights, so the outline is uneven like a flame.
TUFTS = [
    ((0.32, 0.08, 1.85), (0.34, 0.32, 1.05)),
    ((-0.26, 0.24, 2.40), (0.34, 0.32, 1.25)),
    ((-0.08, -0.36, 3.00), (0.34, 0.32, 1.30)),
    ((0.28, 0.26, 4.10), (0.32, 0.32, 1.35)),
    ((-0.36, -0.08, 4.70), (0.30, 0.32, 1.35)),
    ((0.25, -0.25, 5.80), (0.28, 0.28, 1.30)),
    ((-0.12, 0.26, 6.80), (0.24, 0.24, 1.20)),
]
CLUMPS = COLUMN + TUFTS

FAR_CLUMPS = [
    ((0.00, 0.00, 2.80), (0.76, 0.76, 2.20)),
    ((0.02, 0.00, 5.50), (0.68, 0.68, 2.70)),
    ((0.02, 0.00, 8.20), (0.34, 0.34, 2.00)),
]


class Column(Crown):
    def light_normal(self, point, outward):
        """Lit around a vertical axis: from the middle of so tall a crown the lower half would face the ground."""
        around = Vector((point.x, point.y, 0.0))
        return (outward * 0.45 + around.normalized() * 0.6 + UP * 0.3).normalized()


def crown(clumps):
    return Column(clumps, SUN_TINT, DEEP_TINT, dark=FOLIAGE_DARK)


def card_sizes(clumps, size):
    """Smaller cards on thin clumps keep the tip sharp."""
    return [size * min(1.0, 0.12 + 1.7 * half.x) for half in (Vector(s) for _, s in clumps)]


def near():
    b = PlantBuilder(BARK_TINT)
    b.bark([p for p, _ in TRUNK], [r for _, r in TRUNK], 7, roots=0.5)
    crown(CLUMPS).cores(b, 0.72, 0.6, fine=True)
    crown(CLUMPS).cards(b, 465, card_sizes(CLUMPS, 0.86), edge_share=0.40, upright=2.2, stretch=1.45)
    return b


def middle():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    picked = [TRUNK[i] for i in (0, 2, 3)]
    b.bark([p for p, _ in picked], (0.26, 0.17, 0.14), 4)
    crown(CLUMPS).cores(b, 0.85, 0.65)
    crown(CLUMPS).cards(b, 172, card_sizes(CLUMPS, 1.10), edge_share=0.35, upright=2.4, stretch=1.6)
    return b


def far():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    b.bark((TRUNK[0][0], TRUNK[3][0]), (0.26, 0.15), 3)
    crown(FAR_CLUMPS).cores(b, 1.0, 0.7)
    crown(FAR_CLUMPS).cards(b, 34, card_sizes(FAR_CLUMPS, 1.15), edge_share=0.25, upright=3.0, stretch=2.0)
    return b


export_plant("Cypress", [near(), middle(), far()], MAX_TRIANGLES)
