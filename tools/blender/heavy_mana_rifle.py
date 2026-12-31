"""Builds the heavy mana rifle: a first-person weapon with a separate magazine and a Muzzle point.

Usage:
    blender --background --factory-startup --python tools/blender/heavy_mana_rifle.py

Every shape is written in "drawing" units: (along, side, down). They are pixels of the side view in
concepts-art/weapons/mana-rifle-common.jpeg, enlarged three times, with the muzzle to the right.
side is the distance from the middle plane, positive to the shooter's right.
The model origin is the grip of the right hand; the barrel points along Blender +Y (Godot -Z).
"""

import math
import os
import sys

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from polyaris_kit import (BRASS, CRYSTAL, GRID, LEATHER, MANA_VEIN, MARGIN, STEEL, STEEL_LIGHT, WALNUT, Builder,
                          export_model, rng)

MAX_TRIANGLES = 3500
CELL_METERS = 0.24           # the weapon is seen from half a meter, so the strokes are finer than on ruins
SCALE = 1.10 / 1697          # the rifle is 1.10 m long and 1697 units in the drawing
GRIP = (600, 0, 290)
BORE = 105                   # height of the barrel axis
MUZZLE = (1727, 0, BORE)
MAGAZINE = (882, 0, 214)     # where the magazine enters the receiver

AO_RAYS = 48
AO_DISTANCE = 0.045

ALONG, SIDE, DOWN = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))


def to_model(p):
    return Vector((p[1], p[0] - GRIP[0], GRIP[2] - p[2])) * SCALE


# --- Faces ---------------------------------------------------------------------------------------------

def add_face(b, points, cell, tint, strokes=None, uvs=None):
    """points are in drawing units and already wound the right way."""
    face = b.bm.faces.new([b.bm.verts.new(to_model(p)) for p in points])
    face.normal_update()
    for loop in face.loops:
        loop[b.color] = (tint, tint, tint, 1.0)
    if uvs is None:
        b.map_face(face, cell, to_model(Vector(strokes) + Vector(GRIP)).normalized())
        return
    for loop, (u, v) in zip(face.loops, uvs):
        u, v = (MARGIN + t * (1.0 - 2 * MARGIN) for t in (u, v))
        loop[b.uv].uv = ((cell[1] + u) / GRID, 1.0 - (cell[0] + 1 - v) / GRID)


def per_segment(value, count):
    return value if isinstance(value, list) else [value] * count


def loft(b, rings, cells, tints=0.9, caps=(True, True), cap_strokes=DOWN, cap_cell=None):
    """Skin over rings of equal length. The brush strokes run from ring to ring without a seam.

    cells and tints may be lists with one value per segment. cap_cell is the color of the flat ends.
    """
    rings = [[Vector(p) for p in ring] for ring in rings]
    count, segments = len(rings[0]), len(rings) - 1
    cells, tints = per_segment(cells, segments), per_segment(tints, segments)
    around, along = [0.0], [0.0]
    for j in range(count):
        around.append(around[-1] + max((r[(j + 1) % count] - r[j]).length for r in rings) * SCALE)
    for i in range(segments):
        along.append(along[-1] + sum((q - p).length for p, q in zip(rings[i], rings[i + 1])) / count * SCALE)
    scale = 1.0 / max(b.cell_meters, around[-1], along[-1])
    shift_u, shift_v = rng.uniform(0, 1 - around[-1] * scale), rng.uniform(0, 1 - along[-1] * scale)

    faces = []
    for i in range(segments):
        for j in range(count):
            k = (j + 1) % count
            uvs = [(around[u] * scale + shift_u, along[v] * scale + shift_v)
                   for u, v in ((j, i), (j + 1, i), (j + 1, i + 1), (j, i + 1))]
            faces.append(([rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]], cells[i], tints[i], uvs))
    if caps[0]:
        faces.append((rings[0][::-1], cap_cell or cells[0], tints[0], None))
    if caps[1]:
        faces.append((rings[-1], cap_cell or cells[-1], tints[-1], None))

    # The winding is the same for the whole part, so the sign of its volume tells if it is inside out.
    middle = sum((p for r in rings for p in r), Vector()) / (count * len(rings))
    volume = 0.0
    for points, *_ in faces:
        for i in range(1, len(points) - 1):
            volume += (to_model(points[0]) - to_model(middle)).dot(
                (to_model(points[i]) - to_model(middle)).cross(to_model(points[i + 1]) - to_model(middle)))
    for points, cell, tint, uvs in faces:
        if volume < 0:
            points, uvs = points[::-1], uvs and uvs[::-1]
        add_face(b, points, cell, tint, cap_strokes, uvs)


def decal(b, outline, side, cell, tint, strokes=ALONG):
    """A flat patch just above a side of the weapon. outline is (along, down); the sign of side picks the side."""
    points = [(a, side, d) for a, d in outline]
    if signed_area(outline) * side > 0:
        points.reverse()
    add_face(b, points, cell, tint, strokes)


# --- Cross-sections and outlines -------------------------------------------------------------------------

def box_ring(along, top, bottom, half, cut):
    """A rectangle with cut corners, seen along the barrel."""
    right = [(half - cut, bottom), (half, bottom - cut), (half, top + cut), (half - cut, top)]
    return [Vector((along, s, d)) for s, d in right + [(-s, d) for s, d in right[::-1]]]


def round_ring(along, top, bottom, half, count=10, square=0.75, lean=0.0):
    """An oval; square below 1 makes it boxier. lean tilts the ring along the barrel."""
    ring = []
    for i in range(count):
        angle = 2 * math.pi * (i + 0.5) / count
        s, d = (math.copysign(abs(f(angle)) ** square, f(angle)) for f in (math.sin, math.cos))
        ring.append(Vector((along + lean * d * (bottom - top) / 2, half * s, (top + bottom) / 2 + d * (bottom - top) / 2)))
    return ring


def mirrored_ring(along, right):
    """A ring from its right half, listed from the bottom to the top as (side, down)."""
    return [Vector((along, s, d)) for s, d in right] + [Vector((along, -s, d)) for s, d in right[::-1]]


def moved(ring, along):
    return [Vector((along, p.y, p.z)) for p in ring]


def grown(ring, amount):
    """The ring made larger (or smaller) by amount on every side, in its own plane."""
    middle = sum(ring, Vector()) / len(ring)
    extent = [max(abs(p[i] - middle[i]) for p in ring) for i in range(3)]
    return [Vector([middle[i] + (p[i] - middle[i]) * (1 + amount / extent[i] if extent[i] > 1 else 1)
                    for i in range(3)]) for p in ring]


def signed_area(outline):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(outline, outline[1:] + outline[:1])) / 2


def inset(outline, amount):
    turn = math.copysign(1, signed_area(outline))
    result = []
    for i, p in enumerate(outline):
        p, before, after = Vector(p), Vector(outline[i - 1]), Vector(outline[(i + 1) % len(outline)])
        d0, d1 = (p - before).normalized(), (after - p).normalized()
        n0, n1 = Vector((-d0.y, d0.x)) * turn, Vector((-d1.y, d1.x)) * turn
        miter = (n0 + n1).normalized()
        result.append(tuple(p + miter * amount / max(miter.dot(n0), 0.5)))
    return result


def capsule(p0, p1, radius):
    """A long rounded slot from p0 to p1 as rows (left, right), from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1)
    axis = (p1 - p0).normalized()
    across = Vector((-axis.y, axis.x))
    rows = [(p0, -1, 0.35), (p0, -0.7, 0.75), (p0, 0, 1), (p1, 0, 1), (p1, 0.7, 0.75), (p1, 1, 0.35)]
    return [(p + axis * t * radius - across * w * radius, p + axis * t * radius + across * w * radius)
            for p, t, w in rows]


def capsule_outline(rows):
    return [tuple(left) for left, _ in rows] + [tuple(right) for _, right in rows[::-1]]


# --- Parts -------------------------------------------------------------------------------------------------

def bar(b, ring, start, end, cell, edge=STEEL_LIGHT, bevel=4, tint=0.9, caps=(True, True)):
    """The same cross-section from start to end, with worn edges at both ends."""
    rings = [moved(grown(ring, -bevel), start), moved(ring, start + bevel),
             moved(ring, end - bevel), moved(grown(ring, -bevel), end)]
    loft(b, rings, [edge, cell, edge], tint, caps, cap_cell=cell)


def slab(b, outline, low, high, cell, edge=STEEL_LIGHT, bevel=3, tint=0.9, caps=(True, True)):
    """A side outline (along, down) with thickness from low to high.

    A side without a cap is hidden and gets no worn edge. bevel=0 leaves the edges out, for tiny parts.
    """
    levels, cells = [(low, outline), (high, outline)], [cell]
    if bevel and caps[0]:
        levels[0:1] = [(low, inset(outline, bevel)), (low + bevel, outline)]
        cells = [edge] + cells
    if bevel and caps[1]:
        levels[-1:] = [(high - bevel, outline), (high, inset(outline, bevel))]
        cells = cells + [edge]
    rings = [[(a, side, d) for a, d in points] for side, points in levels]
    loft(b, rings, cells, tint, caps, cap_strokes=ALONG, cap_cell=cell)


def side_plate(b, outline, side, thickness, cell, edge=STEEL_LIGHT, bevel=2, tint=0.9):
    """A plate that lies on one side of the weapon."""
    if side > 0:
        slab(b, outline, side - 1, side + thickness, cell, edge, bevel, tint, (False, True))
    else:
        slab(b, outline, side - thickness, side + 1, cell, edge, bevel, tint, (True, False))


def rod(b, path, radii, cells, sides=8, reference=SIDE, tints=0.9, caps=(True, True), flat=None):
    """A round rod along a path. flat=(half width, half thickness) makes a strap instead."""
    path = [Vector(p) for p in path]
    radii = radii if isinstance(radii, list) else [radii] * len(path)
    rings = []
    for i, p in enumerate(path):
        tangent = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        if tangent.length < 0.01:
            tangent = path[-1] - path[0]
        if not flat and tangent.dot(path[-1] - path[0]) < 0:
            tangent.negate()    # a path that steps back into a hole must not twist its rings
        tangent.normalize()
        across = (reference - tangent * reference.dot(tangent)).normalized()
        up = tangent.cross(across)
        if flat:
            section = [(flat[0] * s, flat[1] * t) for s, t in ((1, 1), (1, -1), (-1, -1), (-1, 1))]
        else:
            angles = [2 * math.pi * (k + 0.5) / sides for k in range(sides)]
            section = [(radii[i] * math.cos(a), radii[i] * math.sin(a)) for a in angles]
        rings.append([p + across * s + up * t for s, t in section])
    loft(b, rings, cells, tints, caps)


def screw(b, along, down, side, radius=6, height=3, cell=STEEL_LIGHT):
    out = math.copysign(1, side)
    rod(b, [(along, side - out, down), (along, side + out * height, down)], [radius, radius * 0.75], cell, sides=5,
        reference=ALONG, caps=(False, True))


def wrap(b, ring, top, bottom, width, cell, thickness=5):
    """A band around a ring. top and bottom are its positions along the barrel, so it can lie at an angle."""
    low, high = min(p.z for p in ring), max(p.z for p in ring)

    def at(shift, amount):
        result = []
        for p in grown(ring, amount):
            t = (p.z - low) / (high - low)
            result.append(Vector((top + (bottom - top) * t + shift, p.y, p.z)))
        return result

    half = width / 2
    rings = [at(-half, -3), at(-half + 2, thickness), at(half - 2, thickness), at(half, -3)]
    loft(b, rings, cell, [0.6, 0.95, 0.6], (False, False))


def swivel(b, along, top, bottom, side_half=11):
    """A sling loop that hangs across the weapon."""
    loop = [(along, -side_half * 0.5, top), (along, -side_half, top + 9), (along, -side_half, bottom - 5),
            (along, -side_half * 0.5, bottom), (along, side_half * 0.5, bottom), (along, side_half, bottom - 5),
            (along, side_half, top + 9), (along, side_half * 0.5, top)]
    rod(b, loop, 3.2, STEEL_LIGHT, sides=3, reference=ALONG, tints=0.7, caps=(False, False))


def build_stock(b):
    sections = [(48, 173, 390, 38), (140, 163, 364, 41), (250, 155, 325, 40), (345, 149, 288, 36),
                (382, 152, 277, 33), (412, 166, 287, 31), (438, 165, 280, 30), (468, 156, 248, 30),
                (505, 142, 222, 31), (550, 130, 213, 34)]
    loft(b, [round_ring(a, t, d, h, lean=0.06 if a < 60 else 0) for a, t, d, h in sections], WALNUT, 0.95,
         caps=(False, False))
    # Butt plate.
    rings = [round_ring(a, 173 + g, 391 - g, 40 - g, lean=0.06) for a, g in ((33, 7), (38, 0), (50, 0))]
    loft(b, rings, [STEEL_LIGHT, STEEL], 0.85, (True, False))
    swivel(b, 183, 344, 390)
    # A dent in the wood, like in the concept.
    decal(b, [(196, 196), (204, 205), (224, 236), (216, 232), (203, 214)], 41.6, WALNUT, 0.4)


def build_grip(b):
    # (back, height at the back, front, height at the front, half width)
    sections = [(570, 214, 664, 214, 22), (580, 240, 660, 246, 22), (572, 268, 650, 278, 24), (551, 308, 634, 320, 25),
                (536, 348, 619, 362, 26), (529, 374, 613, 400, 26), (536, 385, 605, 410, 19)]
    rings = []
    for back, back_down, front, front_down, half in sections:
        ring = []
        for i in range(10):
            angle = 2 * math.pi * (i + 0.5) / 10
            s, t = (math.copysign(abs(f(angle)) ** 0.75, f(angle)) for f in (math.sin, math.cos))
            t = (t + 1) / 2
            ring.append((back + (front - back) * t, half * s, back_down + (front_down - back_down) * t))
        rings.append(ring)
    loft(b, rings, WALNUT, 0.95, (False, True), cap_strokes=ALONG)
    for side in (-1, 1):
        screw(b, 586, 325, side * 24.5, 6, 3)


def build_receiver(b):
    body = [(545, 129), (982, 129), (982, 194), (808, 220), (795, 215), (548, 215)]
    slab(b, body, -38, 38, STEEL, bevel=4)
    bar(b, box_ring(0, 126, 218, 41, 6), 540, 566, STEEL, bevel=3)

    # Upper cover, the front block, and the bolt between them.
    dome = mirrored_ring(0, [(35, 130), (35, 104), (25, 87), (10, 80)])
    bar(b, dome, 574, 802, STEEL, bevel=5)
    bar(b, grown(dome, -4), 562, 580, STEEL, bevel=4)
    bar(b, mirrored_ring(0, [(41, 134), (41, 98), (29, 80), (12, 74)]), 934, 985, STEEL, bevel=5)
    loft(b, [box_ring(a, 113, 134, 35, 4) for a in (798, 938)], STEEL, caps=(False, False))
    rod(b, [(798, 0, 105), (938, 0, 105)], 22, STEEL_LIGHT, sides=10, caps=(False, False))
    rod(b, [(566, 0, 104), (548, 0, 104), (543, 0, 104)], [15, 15, 11], [STEEL, STEEL_LIGHT], caps=(False, True))

    # Magazine well: raised sides and a flange.
    for side in (-38, 38):
        side_plate(b, [(818, 136), (974, 136), (974, 183), (818, 206)], side, 4, STEEL)
    slab(b, [(804, 212), (988, 184), (988, 193), (804, 222)], -45, 45, STEEL, bevel=3)

    # Trigger, its guard and the magazine catch.
    slab(b, [(762, 212), (806, 212), (803, 244), (791, 252), (771, 245)], -15, 15, STEEL)
    slab(b, [(784, 248), (798, 248), (794, 286), (785, 287), (781, 266)], -8, 8, STEEL, bevel=0)
    slab(b, [(686, 212), (706, 212), (701, 238), (711, 263), (703, 267), (690, 246)], -5, 5, STEEL, bevel=0)
    guard = [(666, 0, 212), (668, 0, 262), (684, 0, 277), (738, 0, 278), (757, 0, 264), (766, 0, 238), (776, 0, 228)]
    rod(b, guard, 1, BRASS, flat=(10, 3), tints=0.95)

    # Right side: the long lever, and the handle of the bolt.
    lever = [(648, 157), (660, 148), (684, 146), (716, 133), (782, 151), (826, 152), (826, 164), (782, 165),
             (700, 170), (672, 177), (652, 173)]
    side_plate(b, lever, 38, 6, STEEL_LIGHT, tint=0.75)
    screw(b, 662, 162, 44, 8, 4)
    rod(b, [(905, 16, 104), (906, 52, 108), (911, 66, 113), (914, 70, 115), (918, 82, 119), (919, 86, 120)],
        [6, 6, 6, 9, 9, 5], STEEL_LIGHT, sides=6, reference=ALONG, caps=(False, True))

    # Left side: slot of the bolt, power dial, safety, and a tab over the magazine well.
    decal(b, [(612, 113), (616, 109), (772, 109), (772, 117), (616, 117)], -35.7, STEEL, 0.2)
    side_plate(b, [(728, 138), (782, 140), (791, 149), (782, 158), (728, 162)], -38, 4, BRASS, BRASS)
    screw(b, 779, 149, -42, 5, 3)
    dial = [(735, -40, 150), (735, -52, 150), (735, -52, 150), (735, -56, 150), (735, -56, 150), (735, -54, 150)]
    rod(b, dial, [26, 26, 24, 22, 19, 18], BRASS, sides=12, reference=ALONG, tints=[0.55, 0.95, 0.95, 0.7, 0.8],
        caps=(False, True))
    decal(b, [(733, 151), (747, 134), (750, 136), (737, 153)], -54.6, STEEL, 0.4)
    screw(b, 735, 150, -54, 5, 4)
    rod(b, [(643, -37, 154), (643, -43, 154), (643, -45, 154)], [13, 13, 10], [STEEL, STEEL_LIGHT], sides=7,
        reference=ALONG, caps=(False, True))
    side_plate(b, [(650, 149), (650, 159), (606, 158), (606, 150)], -44, 5, STEEL_LIGHT)
    side_plate(b, [(770, 188), (775, 181), (864, 172), (870, 178), (865, 186), (775, 197)], -41, 5, STEEL_LIGHT, tint=0.75)
    screw(b, 780, 189, -46, 5, 3)

    for along, down, side in ((553, 146, 1), (553, 196, 1), (576, 142, 1), (622, 175, 1), (690, 194, 1), (786, 188, 1),
                              (553, 146, -1), (553, 196, -1), (580, 142, -1), (690, 188, -1), (964, 174, -1)):
        level = 41 if along < 566 else 42 if 818 < along else 38
        screw(b, along, down, side * level, 6 if along > 560 else 5)
    screw(b, 962, 174, 42, 7)


def build_mana_tube(b):
    """The glowing tube on the left that feeds mana from the magazine into the chamber."""
    side = -52
    rod(b, [(958, side, 151), (886, side, 148), (862, side, 143), (828, side, 126)], 6.5, MANA_VEIN, sides=6,
        tints=1.0, caps=(False, False))
    front = [(1024, side + 3, 152), (1019, side, 152), (980, side, 152), (980, side, 152), (956, side, 151), (953, side, 151)]
    rod(b, front, [8, 13, 13, 10, 10, 8], BRASS, sides=7, tints=[0.9, 0.85, 0.95, 0.9, 0.95])
    rear = [(832, side, 128), (829, side, 126), (814, side, 119), (814, side, 119), (782, side + 2, 112), (778, side + 3, 111)]
    rod(b, rear, [7, 10, 10, 12.5, 12.5, 9], BRASS, sides=7, tints=[0.9, 0.85, 0.95, 0.9, 0.95])
    # Brackets hold the fittings on the receiver and the fore-end.
    for along, down in ((1004, 152), (796, 115)):
        rod(b, [(along, -32, down), (along, side, down)], 8, BRASS, sides=6, reference=ALONG, tints=0.6,
            caps=(False, False))


def build_front(b):
    # Barrel: thick at the chamber, thin at the muzzle, with a dark bore.
    path = [(980, 27), (996, 27), (1000, 20), (1090, 20), (1090, 23), (1104, 23), (1104, 16), (1652, 15)]
    cells = [STEEL, STEEL_LIGHT, STEEL, STEEL, STEEL_LIGHT, STEEL, STEEL]
    rod(b, [(a, 0, BORE) for a, _ in path], [r for _, r in path], cells, sides=8, caps=(False, False))
    path = [(1648, 16), (1650, 21), (1692, 21), (1695, 17), (1722, 17), (1727, 14), (1727, 8), (1700, 8)]
    cells = [STEEL_LIGHT, STEEL, STEEL_LIGHT, STEEL, STEEL_LIGHT, STEEL_LIGHT, STEEL]
    rod(b, [(a, 0, BORE) for a, _ in path], [r for _, r in path], cells, sides=8,
        tints=[0.9, 0.9, 0.9, 0.9, 0.95, 0.8, 0.15], caps=(False, True))

    # Fore-end and the wooden cover over the barrel.
    fore = [(970, 119, 196, 39), (1075, 119, 198, 39), (1175, 119, 186, 39), (1310, 119, 176, 34), (1510, 119, 170, 31)]
    loft(b, [box_ring(a, t, d, h, 13 if t < 200 else 0) for a, t, d, h in fore], WALNUT, 0.95, (False, False))
    cover = [(1097, 82, 34), (1103, 76, 37), (1200, 76, 36), (1346, 79, 32), (1354, 84, 28)]
    loft(b, [mirrored_ring(a, [(h, 124), (h, t + 22), (h - 11, t + 7), (h - 24, t)]) for a, t, h in cover], WALNUT, 0.95)
    for side in (-1, 1):
        rows = capsule((1052, 146), (1156, 146), 11)
        decal(b, capsule_outline(rows), side * 39.5, WALNUT, 0.32)
        decal(b, [(1110, 117), (1165, 112), (1196, 114), (1196, 118), (1110, 120)], side * 37.4, WALNUT, 0.25)

    # Leather wrap, crossed like in the concept.
    around = mirrored_ring(0, [(24, 184), (38, 170), (40, 126), (36, 92), (13, 75)])
    wrap(b, around, 1222, 1218, 32, LEATHER, 3)
    wrap(b, around, 1238, 1272, 28, LEATHER, 6)
    wrap(b, around, 1280, 1236, 24, LEATHER, 9)

    # Brass bands, the sling loop and the cleaning rod.
    wrap(b, mirrored_ring(0, [(22, 177), (34, 164), (35, 124), (32, 95), (10, 79)]), 1326, 1326, 24, BRASS, 5)
    swivel(b, 1326, 180, 223, 13)
    wrap(b, mirrored_ring(0, [(20, 170), (31, 158), (31, 122), (17, 98), (8, 89)]), 1522, 1522, 42, BRASS, 5)
    loft(b, [mirrored_ring(a, [(20, 170), (31, 158), (31, 124), (17, 119)]) for a in (1500, 1537)], STEEL, 0.6, (False, True))
    slab(b, [(1504, 170), (1528, 170), (1526, 184), (1516, 190), (1506, 184)], -9, 9, BRASS, bevel=0)
    for side in (-1, 1):
        screw(b, 1522, 142, side * 36, 6, 3, BRASS)
    rod(b, [(1534, 0, 147), (1584, 0, 147), (1584, 0, 147), (1608, 0, 147), (1611, 0, 147)], [6, 6, 10, 10, 7],
        [STEEL, STEEL, STEEL_LIGHT, STEEL_LIGHT], sides=5, caps=(False, True))


def build_sights(b):
    """The rear notch, the front post and the eye line on one line, 53 units high."""
    base = [(638, 82), (640, 72), (700, 70), (732, 74), (738, 82)]
    slab(b, base, -19, 19, STEEL, bevel=0)
    ear = [(640, 74), (641, 54), (649, 45), (664, 45), (674, 56), (700, 66), (730, 72), (730, 76), (640, 76)]
    for side in (-1, 1):
        low, high = sorted((side * 13, side * 20))
        slab(b, ear, low, high, STEEL, bevel=2)
        screw(b, 657, 58, side * 20, 6, 3)
        low, high = sorted((side * 4, side * 14))
        slab(b, [(652, 76), (652, 53), (660, 53), (660, 76)], low, high, STEEL, bevel=0)
    slab(b, [(650, 76), (650, 63), (662, 63), (662, 76)], -5, 5, STEEL, bevel=0)

    # The small folded sight in front of the receiver.
    slab(b, [(1022, 88), (1026, 80), (1056, 77), (1080, 74), (1080, 88)], -14, 14, STEEL, bevel=0)
    for side in (-1, 1):
        low, high = sorted((side * 9, side * 15))
        slab(b, [(1050, 82), (1058, 70), (1070, 66), (1080, 72), (1080, 84)], low, high, STEEL, bevel=0)

    # Front sight: two ears protect a thin post.
    slab(b, [(1652, 92), (1656, 80), (1692, 80), (1694, 92)], -15, 15, STEEL, bevel=0)
    for side in (-1, 1):
        low, high = sorted((side * 9, side * 15))
        slab(b, [(1657, 84), (1663, 68), (1667, 44), (1688, 44), (1694, 66), (1692, 84)], low, high, STEEL, bevel=0)
    slab(b, [(1674, 84), (1674, 53), (1681, 53), (1681, 84)], -2.5, 2.5, STEEL_LIGHT, bevel=0)


def build_magazine(b):
    def cross(back, front, half, cut):
        """A section across the magazine between a back and a front point (along, down)."""
        back, front = Vector(back), Vector(front)
        step = (front - back).normalized() * cut
        corners = [(back, half - cut), (back + step, half), (front - step, half), (front, half - cut)]
        return [Vector((p.x, s, p.y)) for p, s in corners] + [Vector((p.x, -s, p.y)) for p, s in corners[::-1]]

    # The magazine bends forward: back and front edges from the top to the bottom.
    edges = [((812, 212), (949, 190)), ((815, 262), (956, 240)), ((823, 322), (965, 299)), ((834, 382), (976, 355)),
             ((845, 432), (985, 400))]

    def at(t, back, front):
        """A point inside the magazine: t from the top to the bottom, across from the back (0) to the front (1)."""
        i = min(int(t * 4), 3)
        f = t * 4 - i
        low, high = (Vector(edges[i][k]).lerp(Vector(edges[i + 1][k]), f) for k in (0, 1))
        return tuple(low.lerp(high, back)), tuple(low.lerp(high, front))

    loft(b, [cross(back, front, 27, 7) for back, front in edges], STEEL, 0.9, (False, False))
    # A thicker shell in front, brass corners on it, and the brass foot.
    loft(b, [cross(*at(t, 0.76, 1.02), 30, 7) for t in (0, 0.25, 0.5, 0.75, 1)], STEEL, 1.0, (False, False))
    for start, end in ((0.02, 0.17), (0.84, 1.0)):
        rings = [cross(*at(t, 0.74 + g, 1.045 - g), 33 - g * 60, 7) for t, g in
                 ((start, 0.02), (start + 0.012, 0), (end - 0.012, 0), (end, 0.02))]
        loft(b, rings, BRASS, 0.95)
        t = (start + end) / 2 + 0.01
        for side in (-1, 1):
            screw(b, *at(t, 0.84, 1)[0], side * 33, 5, 3, BRASS)
    foot = [cross((back[0] - g, back[1] + d), (front[0] + g, front[1] + d), 32 + g, 6)
            for (back, front), g, d in ((edges[-1], 0, -6), (edges[-1], 3, -3), (edges[-1], 3, 6), (edges[-1], -1, 10))]
    loft(b, foot, BRASS, [0.95, 0.85, 0.95], cap_strokes=ALONG)

    top, bottom = Vector(at(0.13, 0.46, 1)[0]), Vector(at(0.87, 0.46, 1)[0])
    outer, inner = capsule(top, bottom, 19), capsule(top, bottom, 12)
    for side in (-1, 1):
        # Pressed grooves on both sides of the window.
        for across in (0.12, 0.70):
            left = [at(t, across, across + 0.035) for t in (0.10, 0.5, 0.92)]
            decal(b, [p for p, _ in left] + [q for _, q in left[::-1]], side * 27.6, STEEL, 0.25, DOWN)
        # Brass frame around the window.
        rings = [[(a, side * level, d) for a, d in capsule_outline(rows)]
                 for rows, level in ((outer, 26), (outer, 30), (inner, 31.5), (inner, 27))]
        loft(b, rings, BRASS, [0.7, 0.95, 0.5], (False, False))
        # Mana behind the glass: an empty top, a thin dark blue surface, and a bright glow below.
        surface, glow = ([p.lerp(q, t) for p, q in zip(inner[2], inner[3])] for t in (0.05, 0.10))
        for rows, cell, tint in ((inner[:3] + [surface], STEEL, 0.3), ([surface, glow], CRYSTAL, 1.0),
                                 ([glow] + inner[3:], MANA_VEIN, 1.0)):
            decal(b, capsule_outline(rows), side * 27.8, cell, tint, DOWN)


# --- Shading and export ------------------------------------------------------------------------------------

def shade(builders):
    """Darkens the vertex colors where other parts are close (ambient occlusion) and on the undersides."""
    vertices, polygons = [], []
    for b in builders:
        for face in b.bm.faces:
            polygons.append(range(len(vertices), len(vertices) + len(face.verts)))
            vertices += [v.co.copy() for v in face.verts]
    tree = BVHTree.FromPolygons(vertices, polygons)
    # Even directions on a sphere (Fibonacci spiral), so the result is always the same.
    rays = []
    for i in range(AO_RAYS):
        z = 1 - 2 * (i + 0.5) / AO_RAYS
        turn = i * math.pi * (3 - math.sqrt(5))
        rays.append(Vector((math.cos(turn) * math.sqrt(1 - z * z), math.sin(turn) * math.sqrt(1 - z * z), z)))
    for b in builders:
        for face in b.bm.faces:
            middle = face.calc_center_median()
            facing = 0.86 + 0.14 * face.normal.z
            for loop in face.loops:
                start = loop.vert.co.lerp(middle, 0.12) + face.normal * 0.0004
                total = open_sky = 0.0
                for ray in rays:
                    weight = ray.dot(face.normal)
                    if weight <= 0.05:
                        continue
                    total += weight
                    distance = tree.ray_cast(start, ray, AO_DISTANCE)[3]
                    open_sky += weight * (1.0 if distance is None else 0.6 * distance / AO_DISTANCE)
                tint = loop[b.color][0] * facing * (0.35 + 0.65 * open_sky / total)
                loop[b.color] = (tint, tint, tint, 1.0)


def build_model():
    """Returns the bmesh of the rifle and the bmesh of its magazine."""
    rifle, magazine = Builder(CELL_METERS), Builder(CELL_METERS)
    for part in (build_stock, build_grip, build_receiver, build_mana_tube, build_front, build_sights):
        part(rifle)
    build_magazine(magazine)
    shade((rifle, magazine))
    return rifle.bm, magazine.bm


if __name__ == "__main__":
    rifle_bm, magazine_bm = build_model()
    export_model("HeavyManaRifle", "weapons", rifle_bm, None, MAX_TRIANGLES,
                 parts={"Magazine": (magazine_bm, to_model(MAGAZINE))}, markers={"Muzzle": to_model(MUZZLE)})
