"""Builds the low ruin arch: a 4 x 3 m module, two grid cells long, with a round passage.

Usage:
    blender --background --factory-startup --python tools/blender/ruin_arch.py

Same height, courses and flat ends as ruin_wall. The origin is the center of the passage, on the ground.
The passage is 2.5 m wide and 2.55 m high: the player walks through, monster1 (4.16 m) has to crouch.
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from mathutils import Vector
from polyaris_kit import (CORE_INSET, COURSES, FOUNDATION, LIMESTONE, MASONRY, ROCK_GREY, STONE, STONE_DARK, WALL_DEPTH,
                          WALL_LENGTH, Builder, export_model, hanging_moss, rng, split_row, stone)

MAX_TRIANGLES = 450
GAP = 0.008                  # half of a joint
WEDGE_GAP = 0.003            # the arch edges stick out past the dark core, so wide joints would show the sky
HALF = WALL_LENGTH           # the module is two cells long
TOPS = [sum(COURSES[:i + 1]) for i in range(len(COURSES))]
RADIUS = 1.25                # of the passage
SPRING = 2                   # the arch starts on top of this course
SPRING_Z = TOPS[SPRING]
RING = 0.36                  # height of the arch stones
WEDGES = 11
SUNK_WEDGE = 7               # sits deeper than its neighbours
# Where the courses beside the arch end. The end is always hidden behind the arch stones.
SPANDRELS = {3: 1.42, 4: 1.29, 5: 0.98}
# Side, x, foot z, width, length.
MOSS_PATCHES = ((1, -1.52, TOPS[5], 0.62, 0.50), (-1, 1.45, TOPS[5], 0.66, 0.46))


def damp(z):
    return 0.68 + 0.30 * min(z / 1.3, 1.0)      # the foot of the wall is darker


def through_stone(b, left, right, z0, z1, hidden=(), proud=0.0, **options):
    """A stone as deep as the wall. Edges: 0 back, 1 right, 2 front, 3 left."""
    back, front = (s * (WALL_DEPTH / 2 + proud + rng.uniform(-0.03, 0.02)) for s in (-1, 1))
    options = {"bevel": rng.uniform(0.03, 0.05), "shade": damp(z0), "moss": rng.random() < 0.2} | options
    stone(b, [(left, back), (right, back), (right, front), (left, front)], z0, z1, rng.choice(MASONRY),
          hidden=hidden, square=True, **options)


def build_pier(b, side):
    """Three courses under the arch. The top stone sticks out and carries the arch."""
    inner, outer = sorted((side * RADIUS, side * HALF))
    w, d = 0.05, WALL_DEPTH / 2 + 0.07
    slab = sorted((side * (RADIUS - w), side * (HALF - 0.002)))
    stone(b, [(slab[0], -d), (slab[1], -d), (slab[1], d), (slab[0], d)], -FOUNDATION, 0.13, STONE_DARK, top=True,
          moss=True, bevel=0.045, square=True)
    for index in range(SPRING + 1):
        z0, z1 = TOPS[index] - COURSES[index], TOPS[index]
        top = index == SPRING
        through_stone(b, inner, outer, z0, z1, proud=0.05 if top else 0.0, top=top)


def build_spandrel(b, side):
    """One stone per course between the arch and the module end."""
    for index, end in SPANDRELS.items():
        left, right = sorted((side * end, side * HALF))
        # Only the module end can be seen from the side.
        through_stone(b, left, right, TOPS[index] - COURSES[index], TOPS[index], {3 if side > 0 else 1})


def build_crown(b):
    """The top course runs over the arch, worn down towards the ends."""
    drops = (0.12, 0.0, 0.03, 0.08)
    last = len(drops) - 1
    joints = split_row(-HALF, HALF, len(drops))
    for i, drop in enumerate(drops):
        hidden = ({3} if i > 0 else set()) | ({1} if i < last else set())
        through_stone(b, joints[i] + GAP * (i > 0), joints[i + 1] - GAP * (i < last), TOPS[-2], TOPS[-1] - drop, hidden,
                      top=True, moss=i in (0, 2), shade=0.98)


def on_arch(radius, angle, y=0.0):
    return Vector((radius * math.cos(angle), y, SPRING_Z + radius * math.sin(angle)))


def build_arch(b, angles):
    """Wedge stones through the whole wall. Their faces stick out of it and slope back at the outer edge."""
    for i in range(WEDGES):
        gap = WEDGE_GAP / RADIUS
        a0, a1 = angles[i] + gap * (i > 0), angles[i + 1] - gap * (i < WEDGES - 1)
        middle = (a0 + a1) / 2
        out = 0.012 if i == SUNK_WEDGE else rng.uniform(0.045, 0.07)
        outer = RADIUS + RING + rng.uniform(-0.03, 0.03)
        cell = rng.choice((LIMESTONE, LIMESTONE, ROCK_GREY, STONE))
        tint = rng.uniform(0.68, 0.90)
        center, strokes = on_arch(RADIUS + RING / 2, middle), on_arch(1, middle) - on_arch(0, middle)
        for side in (-1, 1):
            y, sunk = side * (WALL_DEPTH / 2 + out), side * (WALL_DEPTH / 2 - 0.04)
            b.face([on_arch(RADIUS, a0, y), on_arch(RADIUS, a1, y), on_arch(outer, a1, y), on_arch(outer, a0, y)],
                   (tint * 0.6, tint * 0.6, tint, tint), cell, center, strokes)
            b.face([on_arch(outer, a0, y), on_arch(outer, a1, y), on_arch(outer + 0.04, a1, sunk),
                    on_arch(outer + 0.04, a0, sunk)], (min(tint * 1.25, 1),) * 2 + (tint * 0.45,) * 2, cell, center,
                   strokes)
        d = WALL_DEPTH / 2 + out
        b.face([on_arch(RADIUS, a0, -d), on_arch(RADIUS, a1, -d), on_arch(RADIUS, a1, d), on_arch(RADIUS, a0, d)],
               (tint * 0.5,) * 4, cell, center, (0, 1, 0))


def profile(angles, inset=0.0, tear=0.0, low=0.0, high=TOPS[-1]):
    """The outline of the wall in the XZ plane, counterclockwise from the lower left corner.

    inset moves the module ends inwards, tear widens the passage.
    """
    arch = [on_arch(RADIUS + tear, angle) for angle in reversed(angles)]
    return ([(-HALF + inset, low), (-RADIUS - tear, low)] + [(p.x, p.z) for p in arch]
            + [(RADIUS + tear, low), (HALF - inset, low), (HALF - inset, high), (-HALF + inset, high)])


def build_core(b, angles):
    """The dark inside of the wall, so light does not shine through the joints."""
    points, d = profile(angles, CORE_INSET, 0.015, 0.0, TOPS[-2] + 0.2), WALL_DEPTH / 2 - 0.09
    for y in (-d, d):
        b.face([(x, y, z) for x, z in points], (0.15,) * len(points), STONE_DARK, (0, 0, 0.5), (1, 0, 1))
    for i in range(len(points)):
        (x0, z0), (x1, z1) = points[i], points[(i + 1) % len(points)]
        if z0 == z1:
            continue                            # under the ground or inside the crown
        # The outline is counterclockwise, so this point is always on its inner side.
        inner = ((x0 + x1) / 2 - (z1 - z0), 0, (z0 + z1) / 2 + (x1 - x0))
        b.face([(x0, -d, z0), (x1, -d, z1), (x1, d, z1), (x0, d, z0)], (0.15,) * 4, STONE_DARK, inner, (1, 1, 0))


def build_model(angles):
    b = Builder()
    for side in (-1, 1):
        build_pier(b, side)
        build_spandrel(b, side)
    build_crown(b)
    build_arch(b, angles)
    build_core(b, angles)
    for side, x, z, width, length in MOSS_PATCHES:
        hanging_moss(b, side, x, z - 0.005, width, length)
    return b.bm


def build_collision(angles):
    """The outline with the passage as a closed solid."""
    bm = bmesh.new()
    points, d = profile(angles, low=-FOUNDATION), WALL_DEPTH / 2
    front, back = ([bm.verts.new((x, y, z)) for x, z in points] for y in (-d, d))
    bm.faces.new(front)
    bm.faces.new(back[::-1])
    for i in range(len(points)):
        j = (i + 1) % len(points)
        bm.faces.new((front[j], front[i], back[i], back[j]))
    return bm


rng.seed(1510)
wedge_angles = split_row(0.0, math.pi, WEDGES)
export_model("RuinArch", "modules", build_model(wedge_angles), build_collision(wedge_angles), MAX_TRIANGLES)
