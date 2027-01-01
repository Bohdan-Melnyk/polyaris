"""Builds the flowering bush: a loose upright shrub like an oleander, pink heads of flowers over dark leaves.

Same parts and the same budget as bush.py. The atlas has no pink cell: the flowers tint the light SNOW cell
with the vertex color, and their petals are the leaves of leaf_cards.png on much smaller cards.

Usage:
    blender --background --factory-startup --python tools/blender/flowering_bush.py
"""

import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_kit import LEAVES, SPRAYS, Crown, PlantBuilder, direction, export_plant, rng, scaled

MAX_TRIANGLES = (380, 130, 50)
SUN_TINT, DEEP_TINT = (0.70, 0.68, 0.32), (0.18, 0.26, 0.17)      # darker than the bush, the pink stands out
PINK_SUN, PINK_DEEP = Vector((0.62, 0.19, 0.26)), Vector((0.32, 0.075, 0.115))
BARK_TINT = (0.27, 0.26, 0.29)
SNOW = (4, 5)

# The stems start below the ground: on a steep slope the lower side of the bush hangs over it.
STEMS = [
    [(0.05, 0.03, -0.40), (0.17, 0.08, 0.24), (0.44, 0.18, 0.78)],
    [(-0.05, 0.04, -0.40), (-0.16, 0.10, 0.26), (-0.42, 0.18, 0.84)],
    [(0.01, -0.06, -0.40), (0.05, -0.18, 0.22), (0.15, -0.45, 0.64)],
    [(0.00, 0.01, -0.40), (-0.03, 0.02, 0.30), (0.04, 0.00, 1.02)],
]

CLUMPS = [
    ((0.05, 0.00, 1.10), (0.43, 0.41, 0.40)),
    ((0.47, 0.18, 0.78), (0.39, 0.38, 0.40)),
    ((-0.46, 0.20, 0.84), (0.38, 0.36, 0.40)),
    ((0.18, -0.48, 0.64), (0.42, 0.36, 0.40)),
    ((-0.38, -0.36, 0.40), (0.43, 0.39, 0.36)),
    ((0.08, 0.46, 0.42), (0.46, 0.39, 0.37)),
]

FAR_CLUMPS = [
    ((0.10, -0.05, 0.92), (0.64, 0.62, 0.54)),
    ((-0.14, 0.04, 0.48), (0.72, 0.72, 0.42)),
]


class Shrub(Crown):
    def paint(self, point, up, shade, sway):
        """The wind moves the top; the leaves at the ground stay in place."""
        height = min(max((point.z - self.low) / (self.high - self.low), 0.0), 1.0)
        return super().paint(point, up, shade, sway * (0.25 + 0.6 * height))

    def heads(self, count):
        """Even places on the outside of the crown: each next one is the farthest from those already taken."""
        places = []
        while len(places) < 400:
            i, out = rng.randrange(len(self.clumps)), direction()
            center, half_size = self.clumps[i]
            head = center + scaled(out, half_size) * rng.uniform(1.06, 1.18)
            if out.z > -0.3 and head.z > 0.3 and not self.hidden(head, i):
                places.append((head, out, center))
        taken = [max(places, key=lambda place: place[0].z)]
        while len(taken) < count:
            taken.append(max(places, key=lambda place: min((place[0] - other[0]).length for other in taken)))
        return taken

    def flowers(self, b, count, cards, size):
        """Round heads of flowers, lit together with the leaves."""
        leaf_tints = self.sun, self.deep
        self.sun, self.deep = PINK_SUN, PINK_DEEP
        for head, out, center in self.heads(count):
            for k in range(cards):
                # The first card faces outward, the next ones cross it, so a head has volume from every side.
                facing = direction()
                facing = out + facing * 0.35 if k == 0 else facing - out * facing.dot(out) * 0.6
                facing.normalize()
                along = direction()
                along = (along - facing * along.dot(facing)).normalized()
                across = facing.cross(along)
                half = size * rng.uniform(0.42, 0.58)
                corners = [head + (along * p + across * q) * half for p, q in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
                x, y = rng.choice(SPRAYS)
                b.mask = [(x + u * 0.5, y + v * 0.5) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                shade = rng.uniform(0.85, 1.0)
                b.add(corners, [self.paint(c, out.z, shade, 0.7) for c in corners],
                      [self.light_normal(c, ((c - center).normalized() + out).normalized()) for c in corners],
                      SNOW, along, LEAVES)
        b.mask = None
        self.sun, self.deep = leaf_tints


def shrub(clumps):
    return Shrub(clumps, SUN_TINT, DEEP_TINT)


def near():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    for path in STEMS:
        b.bark(path, (0.042, 0.032, 0.016), 3, tints=(0.95, 0.70))
    crown = shrub(CLUMPS)
    crown.cores(b, 0.55, 0.80)
    crown.cards(b, 82, 0.60, edge_share=0.3, upright=0.6, stretch=1.25)
    crown.flowers(b, 30, 2, 0.40)
    return b


def middle():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    crown = shrub(CLUMPS)
    crown.cores(b, 0.72, 0.80)
    crown.cards(b, 22, 0.80, edge_share=0.25, upright=0.6, stretch=1.2)
    crown.flowers(b, 19, 1, 0.52)
    return b


def far():
    b = PlantBuilder(BARK_TINT, one_surface=True)
    crown = shrub(FAR_CLUMPS)
    crown.cores(b, 0.88, 0.80)
    crown.cards(b, 9, 0.85, edge_share=0.25, upright=0.6, stretch=1.2)
    crown.flowers(b, 8, 1, 0.72)
    return b


export_plant("FloweringBush", [near(), middle(), far()], MAX_TRIANGLES)
