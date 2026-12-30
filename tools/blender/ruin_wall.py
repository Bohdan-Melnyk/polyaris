"""Builds the whole ruin wall: one 2 x 3 m module, two faces of rough stones around a dark core.

Usage:
    blender --background --factory-startup --python tools/blender/ruin_wall.py

The origin is the center of the base. Both ends are flat, so modules join every 2 m,
and a module turned by 180 degrees shows its other face.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polyaris_kit import (CORE_INSET, COURSES, FOUNDATION, MASONRY, STONE_DARK, WALL_DEPTH, WALL_LENGTH, Builder, box_mesh,
                          dark_core, export_model, hanging_moss, rng, split_row, stone)

MAX_TRIANGLES = 450
GAP = 0.008                  # half of a joint
HALF = WALL_LENGTH / 2
KNOCKED_IN = {(4, 1, 1), (2, -1, 2)}        # (course, side, stone)
# Side, x, course whose foot it hangs from, width, length.
MOSS_PATCHES = ((1, -0.50, 6, 0.62, 0.46), (1, 0.60, 3, 0.44, 0.30),
                (-1, 0.35, 6, 0.70, 0.52), (-1, -0.60, 4, 0.42, 0.32))


def build_course(b, index, z0, z1):
    damp = 0.68 + 0.30 * min(z0 / 1.3, 1.0)     # the foot of the wall is darker
    for side in (-1, 1):
        # Three and four stones take turns, so vertical joints do not line up.
        joints = split_row(-HALF, HALF, 3 + (index + (side > 0)) % 2)
        last = len(joints) - 2
        for i in range(last + 1):
            # No gap at the ends: they touch the next module.
            left, right = joints[i] + GAP * (i > 0), joints[i + 1] - GAP * (i < last)
            out = rng.uniform(-0.03, 0.02)
            proud = rng.random() < 0.2
            if proud:
                out = 0.045                     # sticks out of the wall
            elif (index, side, i) in KNOCKED_IN:
                out = -0.075
            face, inside = side * (WALL_DEPTH / 2 + out), side * GAP
            # Edges: 0 face, 1 right, 2 inside, 3 left.
            hidden = {2} | ({3} if i > 0 else set()) | ({1} if i < last else set())
            stone(b, [(left, face), (right, face), (right, inside), (left, inside)], z0, z1, rng.choice(MASONRY),
                  hidden=hidden, top=proud, moss=rng.random() < (0.5 if index == 0 else 0.2),
                  bevel=rng.uniform(0.026, 0.045), shade=damp, square=True)


def build_crown(b, z0, z1):
    """The top course: stones as deep as the wall, worn down to different heights."""
    joints = split_row(-HALF, HALF, 4)
    for i, drop in enumerate((0.03, 0.15, 0.0, 0.09)):
        left, right = joints[i] + GAP * (i > 0), joints[i + 1] - GAP * (i < 3)
        back, front = (s * (WALL_DEPTH / 2 + rng.uniform(-0.03, 0.02)) for s in (-1, 1))
        stone(b, [(left, back), (right, back), (right, front), (left, front)], z0, z1 - drop, rng.choice(MASONRY),
              top=True, moss=i in (1, 3), bevel=rng.uniform(0.035, 0.055), shade=0.98, square=True)


def build_model():
    b = Builder()
    w, d = HALF - 0.002, WALL_DEPTH / 2 + 0.07
    stone(b, [(-w, -d), (w, -d), (w, d), (-w, d)], -FOUNDATION, 0.13, STONE_DARK, top=True, moss=True, bevel=0.045,
          square=True)
    z = 0.0
    for index, height in enumerate(COURSES[:-1]):
        build_course(b, index, z, z + height)
        z += height
    build_crown(b, z, z + COURSES[-1])
    dark_core(b, HALF - CORE_INSET, WALL_DEPTH / 2 - 0.09, 0.0, z + 0.2)
    for side, x, course, width, length in MOSS_PATCHES:
        hanging_moss(b, side, x, sum(COURSES[:course]) - 0.005, width, length)
    return b.bm


export_model("RuinWall", "modules", build_model(), box_mesh(WALL_LENGTH, WALL_DEPTH, -FOUNDATION, sum(COURSES)),
             MAX_TRIANGLES)
