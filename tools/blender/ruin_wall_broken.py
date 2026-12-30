"""Builds the broken ruin wall: a 2 x 3 m module that steps down from a full end to two courses.

Usage:
    blender --background --factory-startup --python tools/blender/ruin_wall_broken.py

Same grid, courses and origin as ruin_wall. The -X end is whole and joins ruin_wall, the +X end
is 0.86 m high. Turned by 180 degrees, the wall falls the other way.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh
from polyaris_kit import (CORE_INSET, COURSES, FOUNDATION, MASONRY, ROCK_GREY, STONE_DARK, WALL_DEPTH, WALL_LENGTH, Builder,
                          export_model, hanging_moss, rng, split_row, stone)

MAX_TRIANGLES = 450
GAP = 0.008                  # half of a joint
HALF = WALL_LENGTH / 2
STONE_LENGTH = 0.58          # average, as in ruin_wall
# Where each course breaks off, for the back and the front face. HALF means it is whole.
ENDS = ((HALF, HALF), (HALF, HALF), (0.80, 0.62), (0.16, 0.30), (0.10, 0.22), (-0.46, -0.34), (-0.56, -0.64))
TOPS = [sum(COURSES[:i + 1]) for i in range(len(COURSES))]
# Side, x, course whose foot it hangs from, width, length.
MOSS_PATCHES = ((1, -0.62, 6, 0.56, 0.44), (1, 0.72, 2, 0.46, 0.34),
                (-1, -0.55, 5, 0.60, 0.46), (-1, 0.55, 2, 0.50, 0.32))


def build_course(b, index, z0, z1):
    damp = 0.68 + 0.30 * min(z0 / 1.3, 1.0)     # the foot of the wall is darker
    for side in (-1, 1):
        end, above = ENDS[index][side > 0], ENDS[index + 1][side > 0]
        whole = end == HALF
        count = max(1, round((end + HALF) / STONE_LENGTH))
        if whole:
            count = 3 + (index + (side > 0)) % 2
        joints = split_row(-HALF, end, count)
        for i in range(count):
            # No gap at the whole ends: they touch the next module.
            left, right = joints[i] + GAP * (i > 0), joints[i + 1] - GAP * (i < count - 1 or not whole)
            face, inside = side * (WALL_DEPTH / 2 + rng.uniform(-0.03, 0.02)), side * GAP
            torn = i == count - 1 and not whole
            skew = rng.uniform(-0.05, 0.05) if torn else 0.0
            # Edges: 0 face, 1 right, 2 inside, 3 left.
            hidden = ({2} if not torn else set()) | ({3} if i > 0 else set()) | ({1} if i < count - 1 else set())
            bare = right > above                # nothing lies on this stone, or only on a part of it
            stone(b, [(left, face), (right + skew, face), (right - skew, inside), (left, inside)], z0, z1,
                  rng.choice(MASONRY), hidden=hidden, top=bare, moss=rng.random() < (0.55 if bare else 0.2),
                  bevel=rng.uniform(0.03, 0.05), shade=damp, square=True)


def build_crown(b, z0, z1):
    """What is left of the top course: one stone as deep as the wall."""
    d = WALL_DEPTH / 2
    stone(b, [(-HALF, -d), (ENDS[-1][0], -d + 0.02), (ENDS[-1][1], d), (-HALF, d - 0.02)],
          z0, z1 - 0.06, ROCK_GREY, top=True, moss=True, bevel=0.05, shade=0.98, square=True)


def profile(inset=0.0, tear=0.0, drop=0.0):
    """The stepped outline of the wall in the XZ plane, counterclockwise from the lower left corner.

    inset moves the module ends inwards, tear the broken ends, drop the tops.
    """
    points = [(-HALF + inset, -FOUNDATION), (HALF - inset, -FOUNDATION)]
    x = HALF - inset
    for index, ends in enumerate(ENDS):
        if min(ends) < HALF:
            z = TOPS[index - 1] - drop
            points += [(x, z), (min(ends) - tear, z)]
            x = min(ends) - tear
    return points + [(x, TOPS[-1] - drop), (-HALF + inset, TOPS[-1] - drop)]


def build_core(b):
    """The dark inside of the wall, so light does not shine through the joints."""
    points, d = profile(CORE_INSET, 0.07, 0.09), WALL_DEPTH / 2 - 0.09
    for y in (-d, d):
        b.face([(x, y, z) for x, z in points], (0.15,) * len(points), STONE_DARK, (0, 0, 0.5), (1, 0, 1))
    for i in range(1, len(points)):             # the bottom is under the ground
        (x0, z0), (x1, z1) = points[i], points[(i + 1) % len(points)]
        # The outline is counterclockwise, so this point is always on its inner side.
        inner = ((x0 + x1) / 2 - (z1 - z0), 0, (z0 + z1) / 2 + (x1 - x0))
        b.face([(x0, -d, z0), (x1, -d, z1), (x1, d, z1), (x0, d, z0)], (0.15,) * 4, STONE_DARK, inner, (1, 1, 0))


def loose_stone(b):
    """A fallen stone that lies askew on the middle step."""
    z = TOPS[2] - 0.01
    stone(b, [(0.38, -0.02), (0.74, 0.10), (0.66, 0.34), (0.30, 0.22)], z, z + 0.24, rng.choice(MASONRY),
          top=True, bevel=0.025, shade=0.95)


def build_model():
    b = Builder()
    w, d = HALF - 0.002, WALL_DEPTH / 2 + 0.07
    stone(b, [(-w, -d), (w, -d), (w, d), (-w, d)], -FOUNDATION, 0.13, STONE_DARK, top=True, moss=True, bevel=0.045,
          square=True)
    for index in range(len(COURSES) - 1):
        build_course(b, index, TOPS[index] - COURSES[index], TOPS[index])
    build_crown(b, TOPS[-2], TOPS[-1])
    build_core(b)
    loose_stone(b)
    for side, x, course, width, length in MOSS_PATCHES:
        hanging_moss(b, side, x, TOPS[course - 1] - 0.005, width, length)
    return b.bm


def build_collision():
    """The stepped outline as a closed solid."""
    bm = bmesh.new()
    points, d = profile(), WALL_DEPTH / 2
    front, back = ([bm.verts.new((x, y, z)) for x, z in points] for y in (-d, d))
    bm.faces.new(front)
    bm.faces.new(back[::-1])
    for i in range(len(points)):
        j = (i + 1) % len(points)
        bm.faces.new((front[j], front[i], back[i], back[j]))
    return bm


rng.seed(1509)
export_model("RuinWallBroken", "modules", build_model(), build_collision(), MAX_TRIANGLES)
