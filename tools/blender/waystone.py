"""Builds the waystone: a small roadside shrine with a mana crystal.

Usage:
    blender --background --factory-startup --python tools/blender/waystone.py
"""

import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polyaris_kit import (CRYSTAL, LIMESTONE, MANA_VEIN, MASONRY, ROCK_GREY, ROOF_TILE, STONE_DARK, TERRACOTTA, WALNUT,
                          Builder, box_mesh, dark_core, export_model, rng, stone)

MAX_TRIANGLES = 450
TILES = (TERRACOTTA, TERRACOTTA, TERRACOTTA, ROOF_TILE, WALNUT)


def corner_outline(x, y, sx, sy, cut):
    """A block from (x, y) out to the corner (sx, sy), with the outer corner knocked off."""
    return [(x, y), (sx, y), (sx, sy - math.copysign(cut, sy)), (sx - math.copysign(cut, sx), sy), (x, sy)]


def build_base(b):
    w, d = 0.52, 0.43
    outline = [(-w, -d), (w, -d),
               (w, d - 0.10), (w - 0.09, d), (-w + 0.07, d), (-w, d - 0.06)]
    # The foundation goes below the ground, so there is no gap on a slope.
    stone(b, outline, -0.35, 0.15, STONE_DARK, top=True, bevel=0.04)

    # Three courses of corner stones; the joints shift from course to course.
    z = 0.15
    for course, height in enumerate((0.27, 0.22, 0.25)):
        split_x = (0.12, -0.13, 0.07)[course]
        split_y = (-0.08, 0.10, -0.04)[course]
        for sx in (-1, 1):
            for sy in (-1, 1):
                outline = corner_outline(split_x + sx * 0.006, split_y + sy * 0.006,
                                         sx * (0.41 + rng.uniform(-0.018, 0.018)),
                                         sy * (0.32 + rng.uniform(-0.018, 0.018)), rng.uniform(0.03, 0.06))
                stone(b, outline, z, z + height, rng.choice(MASONRY), hidden=(0, 4), top=course == 2,
                      moss=(course, sx, sy) in ((0, -1, 1), (1, 1, -1), (0, 1, -1)))
        z += height

    dark_core(b, 0.36, 0.27, 0.15, z - 0.03)
    return z


def build_niche(b, z):
    bottom = z
    for height in (0.25, 0.23):
        for s in (-1, 1):
            outer, inner = s * (0.40 + rng.uniform(-0.015, 0.015)), s * (0.19 + rng.uniform(-0.012, 0.012))
            front = 0.31 + rng.uniform(-0.012, 0.012)
            stone(b, [(inner, -0.06), (outer, -0.06), (outer, front), (inner, front)], z, z + height,
                  rng.choice(MASONRY), hidden=(0,))
        w, back = 0.40 + rng.uniform(-0.012, 0.012), -0.31 + rng.uniform(-0.012, 0.012)
        stone(b, [(-w, back), (w, back), (w, -0.06), (-w, -0.06)], z, z + height, rng.choice(MASONRY), hidden=(2,))
        z += height
    # The wall behind the crystal stays in the dark.
    b.face([(-0.36, -0.055, bottom), (0.36, -0.055, bottom), (0.36, -0.055, z), (-0.36, -0.055, z)],
           (0.45, 0.45, 0.15, 0.15), STONE_DARK, (0, -0.3, z), (1, 0, 0))
    # Lintel slab.
    w, d = 0.50, 0.38
    stone(b, [(-w, -d), (w, -d), (w, d), (-w, d)], z, z + 0.12, LIMESTONE, bevel=0.02)
    return z + 0.12


def crystal(b, base, lean, height, radius, cell, tip_cell):
    base, axis = Vector(base), Vector((*lean, 1)).normalized()
    ring = [Vector((math.cos(a), math.sin(a), 0)) * radius for a in (0.3, 1.87, 3.44, 5.01)]
    low = [base + p * 0.75 for p in ring]
    high = [base + p + axis * height * 0.68 for p in ring]
    tip = base + axis * height
    center = base + axis * height * 0.4
    for i in range(4):
        j = (i + 1) % 4
        b.face((low[i], low[j], high[j], high[i]), (0.45, 0.45, 1, 1), cell, center, axis)
        b.face((high[i], high[j], tip), (1, 1, 1), tip_cell, center, axis)


def build_roof(b, z):
    half, rise, depth = 0.50, 0.34, 0.41
    ridge = Vector((0, 0, z + rise))
    # Gable stones and the dark underside.
    for y in (-0.33, 0.33):
        b.face([(-0.5, y, z), (0.5, y, z), (0, y, z + rise)], (0.75, 0.75, 0.3), LIMESTONE, (0, 0, z), (1, 0, 0))
    for s in (-1, 1):
        eave = Vector((s * (half + 0.05), 0, z - 0.03))
        down = eave - ridge
        normal = Vector((down.z * -s, 0, down.x * s)).normalized()
        deck = [ridge + Vector((0, y, 0)) for y in (-depth, depth)] + [eave + Vector((0, y, 0)) for y in (depth, -depth)]
        b.face(deck, (0.12,) * 4, WALNUT, ridge + normal, down)

        # Two overlapping rows of half-round tiles.
        width = 2 * depth / 3
        for start, end, lift in ((0.44, 1.08, 0.0), (0.0, 0.56, 0.035)):
            for column in range(3):
                y = -depth + width * (column + 0.5)
                tint = rng.uniform(0.6, 0.9)
                cell = rng.choice(TILES)
                reach = end + rng.uniform(-0.03, 0.03)
                rows = []
                for t, grow in ((start, 0.88), (reach, 1.06)):
                    at = ridge + down * t + normal * lift + Vector((0, y, 0))
                    rows.append([at + Vector((0, side * width * 0.5 * grow, 0)) + normal * up
                                 for side, up in ((-1, 0.0), (-0.55, 0.075), (0.55, 0.075), (1, 0.0))])
                top, low = rows
                center = ridge + down * (start + end) / 2 + Vector((0, y, 0)) + normal * (lift - 0.1)
                for i in range(3):
                    shade = (0.5, 1.0) if i == 1 else (0.3, 0.62)
                    b.face((top[i], top[i + 1], low[i + 1], low[i]),
                           (tint * shade[0],) * 2 + (tint * shade[1],) * 2, cell, center, down)
                b.face(low, (0.10, 0.2, 0.2, 0.10), cell, ridge, (0, 1, 0))
    # Ridge tile.
    profile = ((-0.11, 0.015), (-0.055, 0.10), (0.055, 0.10), (0.11, 0.015))
    ends = [[ridge + Vector((x, y, up)) for x, up in profile] for y in (-depth - 0.03, depth + 0.03)]
    for i in range(3):
        b.face((ends[0][i], ends[0][i + 1], ends[1][i + 1], ends[1][i]), (0.85 if i == 1 else 0.6,) * 4,
               TERRACOTTA, ridge, (0, 1, 0))
    for end in ends:
        b.face(end, (0.25, 0.5, 0.5, 0.25), TERRACOTTA, ridge, (1, 0, 0))


def build_model():
    b = Builder()
    sill = build_base(b)
    crystal(b, (0.0, 0.10, sill - 0.02), (0.06, 0.05), 0.40, 0.075, CRYSTAL, MANA_VEIN)
    crystal(b, (0.09, 0.15, sill - 0.02), (0.35, 0.15), 0.20, 0.045, MANA_VEIN, MANA_VEIN)
    build_roof(b, build_niche(b, sill))
    # Fallen stones at the foot.
    stone(b, [(0.51, 0.08), (0.72, 0.04), (0.76, 0.24), (0.51, 0.29)], -0.2, 0.12, LIMESTONE, hidden=(3,),
          top=True, bevel=0.05)
    stone(b, [(-0.70, 0.08), (-0.51, 0.12), (-0.51, 0.30), (-0.73, 0.26)], -0.2, 0.09, ROCK_GREY, hidden=(1,),
          top=True, moss=True, bevel=0.04)
    return b.bm


export_model("Waystone", "props", build_model(), box_mesh(0.94, 0.76, -0.2, 1.8), MAX_TRIANGLES)
