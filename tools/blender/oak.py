"""Builds the oak: a thick forked trunk with root ridges and a round crown of soft leafy clumps.

The look follows concepts-art/toussaint: cloud-like crowns, warm yellow-green tops, dark green undersides.
Leaves are cards cut out by assets/textures/foliage/leaf_cards.png (UVMap: atlas, Mask: leaves).
The normals of the cards come from the volume of the crown, so it is lit softly and does not look spiky.

Usage:
    blender --background --factory-startup --python tools/blender/oak.py
"""

import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from plant_kit import BARK, BARK_LIGHT, FOLIAGE, LEAVES, MOSS, Crown, PlantBuilder, direction, export_plant, scaled
from polyaris_kit import GRID, MARGIN, UP, rng

MAX_TRIANGLES = (1200, 450, 100)
LEAF_GAIN = 2.6              # "gain" in assets/models/plants/plant_leaves.tres
SUN_TINT, DEEP_TINT = Vector((1.0, 0.79, 0.30)), Vector((0.27, 0.34, 0.17))
BARK_TINT = Vector((0.25, 0.26, 0.31))      # turns the tan bark grey-brown

SPRAYS = ((0.0, 0.5), (0.5, 0.5), (0.0, 0.0))       # lower left corners of the tiles in leaf_cards.png
DENSE = (0.5, 0.0)
WHITE = (0.99, 0.01)         # the white corner of the dense tile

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


class LeafBuilder(PlantBuilder):
    """Adds the second UV layer with the cut-out leaves. mask is set before a face is added."""

    def __init__(self, one_surface=False):
        super().__init__(one_surface)
        self.leaf_uv = self.bm.loops.layers.uv.new("Mask")
        self.mask = None

    def map_face(self, face, cell, strokes):
        super().map_face(face, cell, strokes)
        for i, loop in enumerate(face.loops):
            loop[self.leaf_uv].uv = self.mask[i] if self.mask else WHITE

    def bark(self, path, radii, sides, tints=(1.0, 0.7), roots=0.0):
        """A trunk or a branch. Strokes run on from ring to ring (mirrored at the rings), so no seam is visible."""
        path = [Vector(p) for p in path]
        gain = LEAF_GAIN if self.one_surface else 1.0
        turn = rng.uniform(0, math.tau)
        facets = [rng.uniform(0.8, 1.0) for _ in range(sides)]
        uneven = [rng.uniform(0.9, 1.1) for _ in range(sides)]
        rings, shades = [], []
        side = (path[1] - path[0]).cross(Vector((0.31, 0.95, 0.0))).normalized()
        for i, point in enumerate(path):
            axis = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = (side - axis * side.dot(axis)).normalized()      # carried along, so the limb does not twist
            other = axis.cross(side)
            ring = []
            for k in range(sides):
                angle = turn + k * math.tau / sides
                ridge = 1.0 + roots * (k % 2) * (1.0 if i == 0 else 0.6 if i == 1 else 0.15 if i == 2 else 0.0)
                radius = radii[i] * ridge * uneven[k] * rng.uniform(0.97, 1.03)
                ring.append(point + (side * math.cos(angle) + other * math.sin(angle)) * radius)
            rings.append(ring)
            shades.append((tints[0] + (tints[1] - tints[0]) * i / (len(path) - 1)) / gain)
        half = (sides + 1) // 2
        self.mask = None
        for i in range(len(path) - 1):
            for k in range(sides):
                j = (k + 1) % sides
                points = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
                colors = [(*(BARK_TINT * s * facets[k]), 0.0) for s in (shades[i], shades[i], shades[i + 1], shades[i + 1])]
                self.add(points, colors, None, BARK_LIGHT, path[i + 1] - path[i], LEAVES if self.one_surface else BARK)
                # Its own UV instead of the random one: around the limb and back, up the ring and down the next.
                self.bm.faces.ensure_lookup_table()
                u = [1 - abs(1 - c / half) for c in (k, k + 1, k + 1, k)]
                v = [(i + d) % 2 for d in (0, 0, 1, 1)]
                for loop, a, c in zip(self.bm.faces[-1].loops, u, v):
                    a, c = (MARGIN + t * (1 - 2 * MARGIN) for t in (a, c))
                    loop[self.uv].uv = ((BARK_LIGHT[1] + a) / GRID, 1 - (BARK_LIGHT[0] + 1 - c) / GRID)


class LeafCrown(Crown):
    def __init__(self, clumps):
        super().__init__(clumps, MOSS, FOLIAGE, None)

    def paint(self, point, up, shade, sway):
        """From deep green below and inside to warm yellow-green on the tops; up is the height in the clump."""
        height = min(max((point.z - self.low) / (self.high - self.low), 0.0), 1.0)
        light = min(max(0.62 * (up * 0.5 + 0.5) + 0.38 * height, 0.0), 1.0) ** 1.15
        color = DEEP_TINT.lerp(SUN_TINT, light) * shade
        return (*(min(c, 1.0) for c in color), sway)

    def leafy_cores(self, b, reach, shade, fine=False):
        """Solid dark clumps behind the cards, so the sky does not shine through the whole crown."""
        x, y = DENSE
        b.mask = [(x + 0.03, y + 0.06), (x + 0.45, y + 0.10), (x + 0.22, y + 0.45)]
        if fine:
            self.cores(b, reach, shade)
        else:
            self.octahedrons(b, reach, shade)
        b.mask = None

    def octahedrons(self, b, reach, shade):
        """Cores for the far models: 8 triangles instead of 20, the rest of the budget goes to the leaves."""
        for center, size in self.clumps:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        corners = [Vector((sx, 0, 0)), Vector((0, sy, 0)), Vector((0, 0, sz))]
                        if sx * sy * sz < 0:
                            corners.reverse()
                        points = [center + scaled(c, size) * reach for c in corners]
                        b.add(points, [self.paint(p, c.z, shade, 0.35) for p, c in zip(points, corners)],
                              [self.light_normal(p, c) for p, c in zip(points, corners)], self.dark, UP, LEAVES)

    def cards(self, b, count, size, edge_share):
        """Square cards with a spray of leaves, two triangles each.

        Most lie on the clump and face outward; edge_share of them stand out from it and make a soft outline.
        """
        areas = [s.x * s.y + s.x * s.z + s.y * s.z for _, s in self.clumps]
        given = 0
        for i, (center, half_size) in enumerate(self.clumps):
            target = round(count * sum(areas[:i + 1]) / sum(areas))
            quota, given = target - given, target
            spin = rng.uniform(0, math.tau)
            tries = [self.spread(n, quota, spin) for n in range(quota)]
            for n, out in enumerate(tries):
                standing = (n * 0.618) % 1.0 < edge_share
                for _ in range(10):
                    root = center + scaled(out, half_size) * (rng.uniform(0.84, 1.08) if standing else rng.uniform(0.70, 0.90))
                    if not self.hidden(root, i):
                        break
                    out = direction()       # inside a neighbour: nobody would see it
                facing = direction()
                if standing:
                    facing -= out * facing.dot(out) * 0.85
                else:
                    facing = out + facing * 0.45
                facing.normalize()
                along = direction()
                along = (along - facing * along.dot(facing)).normalized()
                across = facing.cross(along)
                half = size * rng.uniform(0.38, 0.58)
                corners = [root + (along * p + across * q) * half for p, q in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
                x, y = rng.choice(SPRAYS)
                b.mask = [(x + u * 0.5, y + v * 0.5) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                shade = rng.uniform(0.84, 1.0) * (1.0 if standing else 0.94)
                colors, normals = [], []
                for corner in corners:
                    d = corner - center
                    local = Vector((d.x / half_size.x, d.y / half_size.y, d.z / half_size.z))
                    colors.append(self.paint(corner, max(min(local.z, 1.0), -1.0), shade, 0.7))
                    normals.append(self.light_normal(corner, (d.normalized() + out).normalized()))
                b.add(corners, colors, normals, self.light, along, LEAVES)
        b.mask = None

    @staticmethod
    def spread(n, count, spin):
        """Even directions on a sphere, fewer from below."""
        z = 1.0 - 1.8 * (n + 0.5) / count
        r, angle = math.sqrt(max(1 - z * z, 0.0)), spin + n * 2.39996
        return (Vector((r * math.cos(angle), r * math.sin(angle), z)) + direction() * 0.15).normalized()


def near():
    b = LeafBuilder()
    b.bark([p for p, _ in TRUNK], [r for _, r in TRUNK], 8, roots=0.6)
    for path in BRANCHES:
        b.bark(path, (0.19, 0.14, 0.10, 0.04), 5, tints=(0.95, 0.75))
    for path in INNER_BRANCHES:
        b.bark(path, (0.15, 0.10, 0.04), 4, tints=(0.85, 0.65))
    crown = LeafCrown(CLUMPS)
    crown.leafy_cores(b, 0.64, 0.5, fine=True)
    crown.cards(b, 385, 1.45, edge_share=0.5)
    return b


def middle():
    b = LeafBuilder(one_surface=True)
    picked = [TRUNK[i] for i in (0, 2, 3, 4, 6)]
    b.bark([p for p, _ in picked], [r for _, r in picked], 5)
    for path in BRANCHES:
        b.bark((path[0], path[2], path[3]), (0.18, 0.11, 0.05), 3, tints=(0.95, 0.75))
    crown = LeafCrown(CLUMPS)
    crown.leafy_cores(b, 0.85, 0.6)
    crown.cards(b, 144, 1.8, edge_share=0.4)
    return b


def far():
    b = LeafBuilder(one_surface=True)
    picked = [TRUNK[i] for i in (0, 3, 6)]
    b.bark([p for p, _ in picked], (0.45, 0.34, 0.16), 3)
    crown = LeafCrown(FAR_CLUMPS)
    crown.leafy_cores(b, 0.9, 0.7)
    crown.cards(b, 32, 2.5, edge_share=0.3)
    return b


export_plant("Oak", [near(), middle(), far()], MAX_TRIANGLES)
