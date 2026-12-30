"""Builds the ruin floor: one 2 x 2 m module of worn paving slabs with moss, weeds and a missing stone.

Usage:
    blender --background --factory-startup --python tools/blender/ruin_floor.py

The origin is the center, on the ground. The sides lie on the 2 m grid, so modules join in both directions.
Turn neighbours by 90, 180 or 270 degrees, so the pattern does not repeat.
The slabs are lower than the foot of ruin_wall (0.13 m), so walls, arches and columns stand on top of the floor.
"""

import math
import os
import sys

import bmesh

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector
from polyaris_kit import (FOUNDATION, LIMESTONE, MOSS, PATH, ROCK_GREY, STONE, STONE_DARK, WALL_LENGTH, Builder,
                          export_model, rng)

MAX_TRIANGLES = 450
MUD, FOLIAGE, GRASS_DRY = (4, 4), (1, 1), (5, 2)        # atlas cells
HALF = WALL_LENGTH / 2
UNIT = WALL_LENGTH / 8       # the slabs are laid out on an 8 x 8 grid
BED = 0.015                  # the soil in the joints, just above the ground
WALK = 0.06                  # collision height: low enough to step on, and monster1 still fits under ruin_arch
# Collision only: a ramp around the cell, so its edge does not stop a player who walks uphill. A neighbour hides it.
RAMP_WIDTH = 0.24
RAMP_DROP = 0.072            # 17 degrees, ends just below the ground
BEVEL = 0.018
CRACK_GAP = 0.004            # from the middle of the crack to each side

# Corners on the 8 x 8 grid, top z, slope along x and y, cell. The square (5, 5)-(6, 6) has lost its stone.
SLABS = (((0, 0, 3, 3), 0.064, (0.006, 0.004), LIMESTONE),
         ((3, 0, 6, 2), 0.058, (-0.008, 0.0), STONE),
         ((6, 0, 8, 3), 0.066, (0.0, -0.006), PATH),
         ((0, 3, 3, 5), 0.056, (0.0, 0.010), ROCK_GREY),
         ((6, 3, 8, 6), 0.060, (-0.010, 0.006), LIMESTONE),
         ((0, 5, 2, 8), 0.066, (0.008, 0.0), STONE),
         ((2, 5, 5, 8), 0.060, (0.010, -0.006), LIMESTONE),
         ((5, 6, 8, 8), 0.052, (0.0, 0.016), PATH))
# The slab (3, 2)-(6, 5) is cracked in two, and one corner has come off. Same units, counterclockwise.
CRACK = ((5.1, 2), (4.72, 2.65), (4.88, 3.1), (4.3, 3.5), (3.75, 3.6), (3, 4.2))
CRACKED = ([(3, 2), *CRACK], [(6, 2), (6, 4.3), (5.4, 5), (3, 5), *CRACK[::-1]])
CHIP = ([(6, 4.3), (6, 5), (5.4, 5)], 0.038, (0.05, 0.03), LIMESTONE)
# Center in the same units, radius along x and y in meters.
MOSS_PATCHES = ((3.0, 4.7, 0.26, 0.12), (6.05, 1.2, 0.09, 0.24), (1.1, 5.0, 0.20, 0.09), (5.2, 6.1, 0.17, 0.10),
                (2.1, 7.2, 0.08, 0.17))
# Center, number of blades, height.
WEEDS = ((5.45, 5.55, 6, 0.17), (3.0, 3.05, 4, 0.11), (6.05, 6.0, 4, 0.13))
PEBBLES = ((5.72, 5.25, 0.045), (5.25, 5.30, 0.030))


def place(x, y):
    return Vector((x * UNIT - HALF, y * UNIT - HALF))


def on_border(value):
    return abs(abs(value) - HALF) < 1e-5


def loosen(p, middle):
    """Moves a corner into its slab by a random joint width. Sides on the module border stay on it."""
    return Vector([c if on_border(c) else c + math.copysign(rng.uniform(0.007, 0.022), m - c)
                   for c, m in zip(p, middle)])


def inward(points, i, j):
    """Unit normal of the line from point i to point j. It looks into a counterclockwise outline."""
    along = points[j % len(points)] - points[i]
    return Vector((-along.y, along.x)).normalized()


def slab(b, corners, top, slope, cell, whole=None, tint=None, angle=None):
    """A paving stone: low walls, a worn light edge and a slightly tilted top.

    The pieces of a cracked stone share whole (the center of the stone), tint and angle, so they look like one stone.
    Their sides along CRACK almost touch and are not worn.
    """
    points = [place(*c) for c in corners]
    count = len(points)
    middle = sum(points, Vector((0, 0))) / count
    whole = whole or middle
    cracked = [whole != middle and c in CRACK for c in corners]
    outline = [loosen(p, middle) for p in points]
    tint = tint or rng.uniform(0.66, 0.84)
    drop = [BEVEL * rng.uniform(0.7, 1.3) for _ in points]
    shift = [(middle - p).normalized() * rng.uniform(0.028, 0.045) for p in outline]
    for i in range(count):
        if not cracked[i]:
            continue
        before, after = cracked[i - 1], cracked[(i + 1) % count]
        if before and after:
            normal = inward(points, i - 1, i + 1)
            outline[i] = points[i] + normal * CRACK_GAP
            shift[i], drop[i] = normal * 0.004, 0.005
        else:       # the crack meets the joint here: follow the crack
            j = (i + 1) % count if after else i - 1
            normal = inward(points, i, i + 1) if after else inward(points, i - 1, i)
            along = (points[j] - points[i]).normalized()
            outline[i] = points[i] + along * 0.015 + normal * CRACK_GAP
            shift[i] = along * 0.035 + normal * 0.004

    def at(p, down):
        return Vector((*p, max(top + (p - whole).dot(Vector(slope)) - down, BED + 0.004)))

    foot = [Vector((*p, BED - 0.005)) for p in outline]
    edge = [at(p, down) for p, down in zip(outline, drop)]
    rim = [at(p + s, 0) for p, s in zip(outline, shift)]
    angle = rng.uniform(0, math.pi) if angle is None else angle
    strokes = Vector((math.cos(angle), math.sin(angle), 0))
    for i in range(count):
        j = (i + 1) % count
        center = (*((points[i] + points[j]) / 2 + inward(points, i, i + 1) * 0.1), -0.1)
        worn = 0.85 if cracked[i] and cracked[j] else 1.2
        b.face((foot[i], foot[j], edge[j], edge[i]), (tint * 0.3,) * 2 + (tint * 0.7,) * 2, cell, center,
               foot[j] - foot[i])
        b.face((edge[i], edge[j], rim[j], rim[i]), (tint * 0.72,) * 2 + (min(tint * worn, 1),) * 2, cell, center,
               foot[j] - foot[i])
    b.face(rim, [tint * rng.uniform(0.86, 1.08) for _ in rim], cell, (*middle, -0.5), strokes)


def walk_mesh():
    """Collision: a flat top on the grid, and a gentle ramp around it."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x * half, y * half, z)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
             for half, z in ((HALF, WALK), (HALF + RAMP_WIDTH, WALK - RAMP_DROP), (HALF, -FOUNDATION))]
    bm.faces.new(rings[0])
    bm.faces.new(rings[2][::-1])
    for high, low in zip(rings, rings[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((low[i], low[j], high[j], high[i]))
    return bm


def build_bed(b):
    """The soil under the slabs, and the foundation for slopes."""
    corners = [(-HALF, -HALF), (HALF, -HALF), (HALF, HALF), (-HALF, HALF)]
    for i in range(4):
        p, q = corners[i], corners[(i + 1) % 4]
        b.face([(*p, -FOUNDATION), (*q, -FOUNDATION), (*q, BED), (*p, BED)], (0.35, 0.35, 0.6, 0.6), STONE_DARK,
               (0, 0, -0.3), (1, 1, 0))
    b.face([(*p, BED) for p in corners], (0.6,) * 4, MUD, (0, 0, -1), (1, 0, 0))


def build_moss(b, x, y, wide, long):
    """A flat cushion over a joint. Its rim sinks into the slabs, so the outline is ragged."""
    middle, count = place(x, y), 8
    turn = rng.uniform(0, 1)
    rim = []
    for i in range(count):
        angle, reach = turn + 2 * math.pi * i / count, rng.uniform(0.65, 1.15)
        rim.append(Vector((middle.x + wide * reach * math.cos(angle), middle.y + long * reach * math.sin(angle), 0.046)))
    peak = Vector((*middle, 0.088))
    for i in range(count):
        tint = rng.uniform(0.85, 1.0)
        b.face((rim[i], rim[(i + 1) % count], peak), (tint * 0.7, tint * 0.7, tint), MOSS, (*middle, -0.5), (1, 0.4, 0))


def build_weeds(b, x, y, blades, height):
    middle, turn = place(x, y), rng.uniform(0, 1)
    for i in range(blades):
        angle = turn + 2 * math.pi * i / blades + rng.uniform(-0.3, 0.3)
        out = Vector((math.cos(angle), math.sin(angle), 0))
        side = Vector((-out.y, out.x, 0)) * 0.014
        root = Vector((*middle, BED)) + out * 0.02
        tip = root + out * height * rng.uniform(0.35, 0.7) + Vector((0, 0, height * rng.uniform(0.75, 1.1)))
        b.face((root - side, root + side, tip), (0.5, 0.5, 1.0), rng.choice((FOLIAGE, FOLIAGE, GRASS_DRY)),
               root - Vector((0, 0, 1)) + out * 0.3, (0, 0, 1))


def build_pebble(b, x, y, size):
    middle, turn = place(x, y), rng.uniform(0, 1)
    low, high = [], []
    for i in range(5):
        angle = turn + 2 * math.pi * i / 5
        out = Vector((math.cos(angle), math.sin(angle), 0)) * size * rng.uniform(0.8, 1.2)
        low.append(Vector((*middle, BED - 0.005)) + out)
        high.append(Vector((*middle, BED + size * rng.uniform(0.9, 1.2))) + out * 0.6)
    center = (*middle, BED)
    for i in range(5):
        j = (i + 1) % 5
        b.face((low[i], low[j], high[j], high[i]), (0.35, 0.35, 0.8, 0.8), ROCK_GREY, center, (1, 0, 1))
    b.face(high, (0.85,) * 5, ROCK_GREY, center, (1, 0, 0))


def build_model():
    b = Builder()
    build_bed(b)
    for (x0, y0, x1, y1), top, slope, cell in SLABS:
        slab(b, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], top, slope, cell)
    whole, tint, angle = place(4.5, 3.5), rng.uniform(0.7, 0.8), rng.uniform(0, math.pi)
    for corners, top in zip(CRACKED, (0.060, 0.057)):
        slab(b, corners, top, (-0.006, -0.004), LIMESTONE, whole, tint, angle)
    slab(b, *CHIP)
    for patch in MOSS_PATCHES:
        build_moss(b, *patch)
    for tuft in WEEDS:
        build_weeds(b, *tuft)
    for pebble in PEBBLES:
        build_pebble(b, *pebble)
    return b.bm


rng.seed(1512)
export_model("RuinFloor", "modules", build_model(), walk_mesh(), MAX_TRIANGLES)
