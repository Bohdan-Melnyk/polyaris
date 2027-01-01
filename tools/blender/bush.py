"""Builds the bush: a low uneven dome of leafy clumps on a few thin stems, leaves down to the ground.

The silhouette follows the dark shrubs of concepts-art/terrain/meadows .jpeg, the leaves are those of the oak
(plant_kit.py). There are about 14 thousand of them in the world, so even the near model has one surface.

Usage:
    blender --background --factory-startup --python tools/blender/bush.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_kit import Crown, PlantBuilder, export_plant

MAX_TRIANGLES = (380, 130, 50)
SUN_TINT, DEEP_TINT = (0.84, 0.74, 0.30), (0.22, 0.29, 0.16)      # between the oak and the cypress
BARK_TINT = (0.25, 0.26, 0.31)

# The stems start below the ground: on a steep slope the lower side of the bush hangs over it.
STEMS = [
    [(0.03, 0.02, -0.40), (0.12, 0.05, 0.13), (0.42, 0.16, 0.48)],
    [(-0.03, 0.04, -0.40), (-0.14, 0.10, 0.16), (-0.40, 0.23, 0.52)],
    [(0.00, -0.04, -0.40), (0.02, -0.13, 0.14), (0.09, -0.39, 0.43)],
]

CLUMPS = [
    ((0.09, -0.02, 0.70), (0.49, 0.45, 0.44)),
    ((0.54, 0.17, 0.38), (0.40, 0.38, 0.37)),
    ((-0.43, 0.21, 0.50), (0.40, 0.38, 0.40)),
    ((0.12, -0.50, 0.37), (0.42, 0.35, 0.37)),
    ((0.02, 0.54, 0.28), (0.37, 0.31, 0.31)),
    ((-0.54, -0.33, 0.23), (0.33, 0.31, 0.30)),
]

FAR_CLUMPS = [
    ((0.17, -0.07, 0.50), (0.74, 0.71, 0.56)),
    ((-0.45, 0.09, 0.38), (0.50, 0.62, 0.48)),
]


class Dome(Crown):
    def paint(self, point, up, shade, sway):
        """The wind moves the top; the leaves at the ground stay in place."""
        height = min(max((point.z - self.low) / (self.high - self.low), 0.0), 1.0)
        return super().paint(point, up, shade, sway * (0.15 + 0.6 * height))


def crown(clumps):
    return Dome(clumps, SUN_TINT, DEEP_TINT)


def near():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    for path in STEMS:
        b.bark(path, (0.050, 0.036, 0.016), 3, tints=(0.95, 0.70))
    crown(CLUMPS).cores(b, 0.55, 0.80)      # coarse and deep inside: the cards should cover them from every side
    crown(CLUMPS).cards(b, 148, 0.60, edge_share=0.3, upright=0.3, stretch=1.1)
    return b


def middle():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    crown(CLUMPS).cores(b, 0.75, 0.80)
    crown(CLUMPS).cards(b, 41, 0.80, edge_share=0.25, upright=0.3, stretch=1.1)
    return b


def far():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    crown(FAR_CLUMPS).cores(b, 0.90, 0.80)
    crown(FAR_CLUMPS).cards(b, 17, 0.85, edge_share=0.25, upright=0.3, stretch=1.1)
    return b


export_plant("Bush", [near(), middle(), far()], MAX_TRIANGLES)
