"""Builds the ruin rubble: a low heap of fallen wall stones, about 2.7 x 2.2 m, on a mound of soil.

Usage:
    blender --background --factory-startup --python tools/blender/ruin_rubble.py

The origin is the center, on the ground. The heap has no front and is not tied to the grid: put it at the foot of
ruin_wall_broken or on ruin_floor, turned to any angle, and let it overlap them.
The collision is a gentle mound, not the stones: the player and monster1 walk over the heap instead of getting stuck.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Matrix, Vector
from polyaris_kit import LIMESTONE, PATH, ROCK_GREY, STONE, Builder, export_model, rng, stone

MAX_TRIANGLES = 450
MUD, FOLIAGE, GRASS_DRY = (4, 4), (1, 1), (5, 2)        # atlas cells
SIDES = 10
BURIED = 0.3                 # how deep the mound goes below the ground
# Rings from the ground up: radius along x, radius along y, z.
SOIL = ((1.12, 0.88, 0.0), (0.62, 0.46, 0.26))
SOIL_TOP = 0.36
# Lower than the tops of the stones: 24 degrees, so on a hillside the sum stays below 45, the limit for walking.
WALK = ((1.42, 1.20, 0.0), (0.50, 0.30, 0.40))

# Center, yaw in degrees, length, depth, height, how deep it sinks into the soil, extra tilt in degrees around its
# length and depth, cell, moss, broken corner.
STONES = (
    # The outer stones lie almost flat on the ground. The ring is open on one side, so it does not look laid out.
    ((-1.00, -0.12), 66, 0.62, 0.36, 0.28, 0.06, (4, -5), LIMESTONE, False, False),
    ((-0.66, 0.60), 17, 0.42, 0.30, 0.22, 0.05, (-8, 6), ROCK_GREY, True, False),
    ((0.10, 0.74), -14, 0.66, 0.36, 0.28, 0.06, (7, 4), LIMESTONE, False, True),
    ((0.80, 0.50), -52, 0.36, 0.30, 0.22, 0.05, (-5, -12), STONE, False, False),
    ((1.00, -0.10), 74, 0.50, 0.32, 0.24, 0.05, (6, 5), PATH, False, True),
    ((0.40, -0.76), 24, 0.68, 0.36, 0.28, 0.06, (9, -6), LIMESTONE, True, False),
    ((-0.50, -0.70), -41, 0.40, 0.28, 0.22, 0.05, (6, 8), STONE, False, False),
    # The upper stones lean on them.
    ((-0.50, 0.16), 50, 0.58, 0.34, 0.27, 0.08, (10, 16), PATH, False, False),
    ((0.02, 0.32), 8, 0.40, 0.32, 0.24, 0.06, (-14, -8), LIMESTONE, True, False),
    ((0.50, 0.12), -66, 0.56, 0.34, 0.27, 0.08, (9, -18), ROCK_GREY, False, True),
    ((-0.10, -0.34), -24, 0.62, 0.34, 0.28, 0.06, (16, 7), LIMESTONE, False, False),
    ((0.05, 0.00), 34, 0.50, 0.32, 0.26, 0.00, (-10, 22), LIMESTONE, False, False),
)
# Center, size. The first ones have rolled away, the others fill the gaps between the stones.
CHUNKS = (((-1.28, 0.42), 0.13), ((-0.24, 1.14), 0.09), ((1.26, 0.52), 0.11), ((1.10, -0.66), 0.14),
          ((-0.12, -1.12), 0.12), ((-1.04, -0.78), 0.10), ((-0.62, -0.32), 0.15), ((0.56, -0.34), 0.16),
          ((-0.28, 0.48), 0.12), ((0.44, 0.46), 0.13), ((0.76, 0.18), 0.12), ((-0.10, -0.74), 0.13))
# Center, number of blades, height.
WEEDS = (((-0.40, 0.72), 5, 0.24), ((0.96, -0.30), 5, 0.20), ((-0.36, -0.74), 4, 0.17))


class Tumbled:
    """Passes faces to the builder through a transform, so the upright stone() of the kit can lie at any angle."""

    def __init__(self, b, transform):
        self.b, self.transform = b, transform

    def face(self, points, tints, cell, center, strokes):
        move = self.transform
        self.b.face([move @ Vector(p) for p in points], tints, cell, move @ Vector(center),
                    move.to_3x3() @ Vector(strokes))


def soil_height(x, y):
    """The height of the mound under a point, by linear steps between its rings."""
    distance, angle = math.hypot(x, y), math.atan2(y, x)
    outer, low = math.inf, 0.0
    for rx, ry, z in SOIL:
        radius = 1 / math.hypot(math.cos(angle) / rx, math.sin(angle) / ry)
        if distance >= radius:
            return z + (low - z) * min((distance - radius) / (outer - radius), 1)
        outer, low = radius, z
    return SOIL_TOP + (low - SOIL_TOP) * distance / outer


def soil_normal(x, y, step=0.15):
    dx = (soil_height(x + step, y) - soil_height(x - step, y)) / (2 * step)
    dy = (soil_height(x, y + step) - soil_height(x, y - step)) / (2 * step)
    return Vector((-dx, -dy, 1)).normalized()


def ring(rx, ry, z, ragged=0.0):
    points = []
    for i in range(SIDES):
        angle, reach = 2 * math.pi * i / SIDES, 1 + rng.uniform(-ragged, ragged)
        points.append(Vector((rx * reach * math.cos(angle), ry * reach * math.sin(angle), z)))
    return points


def build_soil(b):
    """The mound under the stones. It fills the gaps and continues below the ground for slopes."""
    (rx, ry, z), upper = SOIL[0], SOIL[1]
    rings = [ring(rx + 0.2, ry + 0.2, -BURIED), ring(rx, ry, z, 0.13), ring(*upper, 0.10)]
    peak, tints = Vector((0, 0, SOIL_TOP)), (0.6, 0.85, 0.6)
    for low, high, dark, light in zip(rings, rings[1:], tints, tints[1:]):
        for i in range(SIDES):
            j = (i + 1) % SIDES
            b.face((low[i], low[j], high[j], high[i]), (dark, dark, light, light), MUD, (0, 0, -1), low[j] - low[i])
    for i in range(SIDES):
        b.face((rings[2][i], rings[2][(i + 1) % SIDES], peak), (tints[2],) * 3, MUD, (0, 0, -1), (1, 0.4, 0))


def build_stone(b, place, yaw, length, depth, height, sink, tilt, cell, moss, broken):
    """A dressed wall stone that lies on the mound. Its sides are slightly uneven, a broken one has lost a corner."""
    x, y = place
    lean = Vector((0, 0, 1)).rotation_difference(soil_normal(x, y)).to_matrix().to_4x4()
    turn = (Matrix.Rotation(math.radians(yaw), 4, "Z") @ Matrix.Rotation(math.radians(tilt[0]), 4, "X")
            @ Matrix.Rotation(math.radians(tilt[1]), 4, "Y"))
    transform = Matrix.Translation((x, y, soil_height(x, y) - sink)) @ lean @ turn
    w, d = length / 2, depth / 2
    outline = [(-w, -d), (w, -d), (w, d), (-w, d)]
    if broken:
        outline[2:3] = [(w, d - depth * 0.45), (w - length * 0.3, d)]
    outline = [(px + rng.uniform(-0.018, 0.018), py + rng.uniform(-0.018, 0.018)) for px, py in outline]
    # The foot goes deeper than the sink, so a tilted stone does not show its open underside.
    stone(Tumbled(b, transform), outline, -0.08, height, cell, top=True, moss=moss, bevel=rng.uniform(0.025, 0.04),
          shade=1.08, square=not broken)


def build_chunk(b, place, size):
    """A small splinter of stone."""
    turn = rng.uniform(0, math.pi)
    base = soil_height(*place) - 0.05
    low, high = [], []
    for i in range(4):
        angle = turn + math.pi * i / 2 + rng.uniform(-0.3, 0.3)
        out = Vector((math.cos(angle), math.sin(angle), 0)) * size * rng.uniform(0.85, 1.15)
        low.append(Vector((*place, base)) + out)
        high.append(Vector((*place, base + 0.05 + size * rng.uniform(0.55, 1.0))) + out * 0.62)
    center, cell, tint = (*place, base), rng.choice((LIMESTONE, ROCK_GREY, STONE)), rng.uniform(0.7, 0.85)
    for i in range(4):
        j = (i + 1) % 4
        b.face((low[i], low[j], high[j], high[i]), (tint * 0.4,) * 2 + (tint,) * 2, cell, center, (1, 0.3, 1))
    b.face(high, (tint * 1.1,) * 4, cell, center, (1, 0.5, 0))


def build_weeds(b, place, blades, height):
    turn = rng.uniform(0, 1)
    for i in range(blades):
        angle = turn + 2 * math.pi * i / blades + rng.uniform(-0.3, 0.3)
        out = Vector((math.cos(angle), math.sin(angle), 0))
        side = Vector((-out.y, out.x, 0)) * 0.018
        root = Vector((*place, soil_height(*place) - 0.01)) + out * 0.02
        tip = root + out * height * rng.uniform(0.35, 0.7) + Vector((0, 0, height * rng.uniform(0.75, 1.1)))
        b.face((root - side, root + side, tip), (0.5, 0.5, 1.0), rng.choice((FOLIAGE, FOLIAGE, GRASS_DRY)),
               root - Vector((0, 0, 1)) + out * 0.3, (0, 0, 1))


def build_model():
    b = Builder()
    build_soil(b)
    for data in STONES:
        build_stone(b, *data)
    for data in CHUNKS:
        build_chunk(b, *data)
    for data in WEEDS:
        build_weeds(b, *data)
    return b.bm


def build_collision():
    """A closed mound with a flat top. Its sides keep their slope below the ground, so there is no step on a slope."""
    bm = bmesh.new()
    (low_x, low_y, low_z), (top_x, top_y, top_z) = WALK
    deeper = BURIED / (top_z - low_z)
    skirt = (low_x + (low_x - top_x) * deeper, low_y + (low_y - top_y) * deeper, low_z - BURIED)
    rings = [[bm.verts.new(p) for p in ring(*data)] for data in (skirt, WALK[1])]
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[1])
    for i in range(SIDES):
        j = (i + 1) % SIDES
        bm.faces.new((rings[0][i], rings[0][j], rings[1][j], rings[1][i]))
    return bm


rng.seed(1513)
export_model("RuinRubble", "modules", build_model(), build_collision(), MAX_TRIANGLES)
