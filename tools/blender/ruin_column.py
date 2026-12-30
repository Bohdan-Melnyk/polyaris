"""Builds the ruin column: a 3 m high column of worn drums on a square plinth, with a chipped capital.

Usage:
    blender --background --factory-startup --python tools/blender/ruin_column.py

As high as ruin_wall, so it can stand in a row with walls or carry a beam. The origin is the center of the base.
The column has no front: turn it to any angle to show another side.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Vector
from polyaris_kit import (COURSES, FOUNDATION, LIMESTONE, MOSS, ROCK_GREY, STONE, STONE_DARK, Builder, box_mesh,
                          export_model, rng, stone)

MAX_TRIANGLES = 450
SIDES = 10
HEIGHT = sum(COURSES)
PLINTH_HALF, PLINTH_TOP = 0.48, 0.22
SHAFT_LOW, SHAFT_HIGH = 0.39, 2.50
RADIUS_LOW, RADIUS_HIGH = 0.36, 0.30         # the shaft gets thinner towards the top
ABACUS_HALF, ABACUS_LOW = 0.46, HEIGHT - 0.25
BEVEL = 0.035                # the worn edge of a drum
# Top z, shift from the axis, cell. The last drum is not shifted, it carries the capital.
DRUMS = ((0.98, (0.0, 0.0), LIMESTONE),
         (1.46, (0.022, -0.012), ROCK_GREY),
         (2.04, (-0.015, 0.020), LIMESTONE),
         (SHAFT_HIGH, (0.0, 0.0), STONE))
# (drum, side): how much of the upper edge is knocked off there.
CHIPS = {(0, 2): 0.07, (0, 3): 0.10, (2, 6): 0.09, (2, 7): 0.05, (1, 9): 0.05}
# Drum, first side, how far the moss hangs down at every corner.
MOSS_PATCHES = ((3, 1, (0.02, 0.36, 0.03)), (1, 6, (0.03, 0.28, 0.02)))


def ring(radius, z, turn=0.0, shift=(0.0, 0.0)):
    angles = [turn + 2 * math.pi * i / SIDES for i in range(SIDES)]
    return [Vector((shift[0] + radius * math.cos(a), shift[1] + radius * math.sin(a), z)) for a in angles]


def band(b, low, high, low_tint, high_tint, cell, strokes):
    """The faces between two rings, brushed at the same angle all around."""
    center = (sum(low, Vector()) + sum(high, Vector())) / (2 * SIDES)
    for i in range(SIDES):
        j = (i + 1) % SIDES
        side = rng.uniform(0.94, 1.06)
        course = (low[j] - low[i]).normalized() * strokes + Vector((0, 0, 1))
        b.face((low[i], low[j], high[j], high[i]), [min(t * side, 1) for t in (low_tint,) * 2 + (high_tint,) * 2],
               cell, center, course)


def build_base(b):
    """The square plinth and the round, swollen foot of the shaft."""
    w = PLINTH_HALF
    stone(b, [(-w, -w), (w, -w), (w, w), (-w, w)], -FOUNDATION, PLINTH_TOP, STONE_DARK, top=True, moss=True, bevel=0.04,
          square=True)
    low, middle, high = ring(0.42, PLINTH_TOP - 0.01), ring(0.455, 0.30), ring(0.34, 0.40)
    band(b, low, middle, 0.25, 0.62, LIMESTONE, 0.8)
    band(b, middle, high, 0.72, 0.42, LIMESTONE, 0.8)


def shaft_radius(z):
    return RADIUS_LOW + (RADIUS_HIGH - RADIUS_LOW) * (z - SHAFT_LOW) / (SHAFT_HIGH - SHAFT_LOW)


def build_drum(b, index, z0):
    """One stone of the shaft. Both edges are worn, so the joints are dark grooves."""
    z1, shift, cell = DRUMS[index]
    turn, strokes = rng.uniform(0, 0.5), rng.uniform(-0.7, 0.7)
    tint = rng.uniform(0.74, 0.88) * (0.75 + 0.25 * min(z0 / 1.3, 1.0))     # darker near the ground
    r0, r1 = shaft_radius(z0), shaft_radius(z1)
    foot, low = ring(r0 - BEVEL, z0, turn, shift), ring(r0, z0 + BEVEL, turn, shift)
    high, rim = ring(r1, z1 - BEVEL, turn, shift), ring(r1 - BEVEL, z1, turn, shift)
    axis = Vector((*shift, 0))
    for side in range(SIDES):
        chip = CHIPS.get((index, side), 0.0)
        outward = (Vector((high[side].x, high[side].y, 0)) - axis).normalized()
        high[side] -= outward * (chip * 0.6 + rng.uniform(0, 0.012)) + Vector((0, 0, chip * 1.3))
        rim[side] -= outward * chip * 0.6
    band(b, foot, low, tint * 0.25, tint * 0.55, cell, strokes)
    band(b, low, high, tint * 0.6, tint, cell, strokes)
    band(b, high, rim, min(tint * 1.2, 1), tint * 0.5, cell, strokes)
    # The drums are shifted, so a sliver of the flat faces shows.
    inside = axis + Vector((0, 0, (z0 + z1) / 2))
    if index > 0:
        b.face(foot, (tint * 0.2,) * SIDES, cell, inside, (1, 0, 0))
    if index < len(DRUMS) - 1:
        b.face(rim, (tint * 0.45,) * SIDES, cell, inside, (1, 0, 0))
    return low, high


def build_moss(b, low, high, first, lengths):
    """A ragged patch that hangs from the upper edge of a drum and bends around it."""
    axis = sum(high, Vector()) / SIDES
    for i in range(len(lengths) - 1):
        side, following = (first + i) % SIDES, (first + i + 1) % SIDES

        def at(t, down):
            top, bottom = high[side].lerp(high[following], t), low[side].lerp(low[following], t)
            point = top + (bottom - top).normalized() * down
            return point + (Vector((point.x, point.y, 0)) - Vector((axis.x, axis.y, 0))).normalized() * 0.014

        start, end = lengths[i], lengths[i + 1]
        points = [(0, -0.005), (1, -0.005), (1, end), (0.72, (start + end) * 0.34), (0.42, (start + end) * 0.72),
                  (0.22, (start + end) * 0.36), (0, start)]
        b.face([at(*p) for p in points], [0.95 - 0.9 * down for _, down in points], MOSS, (axis.x, axis.y, high[side].z),
               (0, 0, 1))


def build_capital(b):
    """A flared bell and a square slab with one corner broken off."""
    foot, neck, bell = (ring(r, z) for r, z in ((RADIUS_HIGH - BEVEL, SHAFT_HIGH - 0.01), (0.325, SHAFT_HIGH + 0.05),
                                                (0.44, ABACUS_LOW)))
    band(b, foot, neck, 0.2, 0.62, LIMESTONE, 0.4)
    band(b, neck, bell, 0.74, 0.42, LIMESTONE, 0.4)
    w = ABACUS_HALF
    outline = [(-w, -w), (w, -w), (w, w - 0.26), (w - 0.17, w), (-w, w)]
    stone(b, outline, ABACUS_LOW, HEIGHT, LIMESTONE, top=True, moss=True, bevel=0.04, square=True)
    b.face([(*p, ABACUS_LOW) for p in outline], (0.28,) * len(outline), LIMESTONE, (0, 0, HEIGHT), (1, 0, 0))


def build_model():
    b = Builder()
    build_base(b)
    z, edges = SHAFT_LOW, []
    for index, drum in enumerate(DRUMS):
        edges.append(build_drum(b, index, z))
        z = drum[0]
    build_capital(b)
    for drum, first, lengths in MOSS_PATCHES:
        build_moss(b, *edges[drum], first, lengths)
    return b.bm


def build_collision():
    """Three closed solids: plinth, shaft, capital."""
    bm = box_mesh(2 * PLINTH_HALF, 2 * PLINTH_HALF, -FOUNDATION, PLINTH_TOP)
    parts = [box_mesh(2 * ABACUS_HALF, 2 * ABACUS_HALF, ABACUS_LOW, HEIGHT), bmesh.new()]
    low, high = ([parts[1].verts.new(p) for p in ring(RADIUS_LOW, z)] for z in (PLINTH_TOP, ABACUS_LOW))
    parts[1].faces.new(low[::-1])
    parts[1].faces.new(high)
    for i in range(SIDES):
        j = (i + 1) % SIDES
        parts[1].faces.new((low[i], low[j], high[j], high[i]))
    for part in parts:
        verts = {v: bm.verts.new(v.co) for v in part.verts}
        for face in part.faces:
            bm.faces.new([verts[v] for v in face.verts])
        part.free()
    return bm


rng.seed(1511)
export_model("RuinColumn", "modules", build_model(), build_collision(), MAX_TRIANGLES)
