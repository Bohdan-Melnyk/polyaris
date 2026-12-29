"""Builds Monster1 (goat-skulled faun) from concepts-art/monsters/Monster1.jpeg.

Usage:
    blender --background --factory-startup --python tools/blender/monster1.py -- [--preview DIR] [--no-export]

The skeleton layout and vertex weights live here; the animation clips live in monster1_anim.py.

All coordinates are measured in concept-image pixels:
    side = distance from the body centre line (front view)
    fwd  = distance toward the face (side view)
    v    = image row (GROUND_V is the floor)
The model faces Blender +Y, which becomes Godot -Z after glTF export.

Torso, head and arms are modelled upright, then bent into the hunched stance by the pose_* functions.
"""

import math
import os
import random
import struct
import sys
import zlib

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import monster1_anim

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ATLAS_PATH = os.path.join(ROOT, "assets", "textures", "atlas", "polyaris_atlas.png")
EMISSION_PATH = os.path.join(ROOT, "assets", "textures", "atlas", "polyaris_atlas_emission.png")
MODEL_PATH = os.path.join(ROOT, "assets", "models", "monsters", "monster1", "monster1.gltf")

GROUND_V = 720.0
# The human silhouette on the concept sheet is 276 px tall and stands for 1.8 m.
METERS_PER_PIXEL = 1.8 / 276.0

# 4x4 palette grid, row by row from the top-left corner.
PALETTE = [
    ("stone", "9E9584"), ("stone_dark", "5A5E52"), ("terracotta", "8A4630"), ("wood", "463428"),
    ("foliage_dark", "35422E"), ("foliage", "546243"), ("bone", "C8BFA8"), ("fur", "232224"),
    ("brass", "8C6D3F"), ("crystal", "3A6EE8"), ("skin", "4A3B36"), ("skin_red", "5C3A36"),
    ("horn", "6F6250"), ("claw", "161314"), ("eye", "F2E6B0"), ("fur_brown", "342B28"),
]
# Cells that glow; every other cell of the emission atlas is black.
EMISSION = {"eye": "FF8A1E"}
EMISSION_STRENGTH = 3.5
MAX_TRIANGLES = 3500
GRID = 4
CELL = 64


def P(side, fwd, v):
    return Vector((side, fwd, GROUND_V - v)) * METERS_PER_PIXEL


def R(pixels):
    return pixels * METERS_PER_PIXEL


def write_palette_png(path, hex_codes):
    size = GRID * CELL
    colors = [bytes.fromhex(hex_code) for hex_code in hex_codes]
    rows = bytearray()
    for y in range(size):
        rows.append(0)  # PNG filter type: none
        for x in range(size):
            rows += colors[(y // CELL) * GRID + x // CELL]

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(bytes(rows), 9)))
        f.write(chunk(b"IEND", b""))


def write_atlases():
    """The atlases are shared between assets, so existing files are never overwritten."""
    if not os.path.exists(ATLAS_PATH):
        write_palette_png(ATLAS_PATH, [code for _, code in PALETTE])
    if not os.path.exists(EMISSION_PATH):
        write_palette_png(EMISSION_PATH, [EMISSION.get(name, "000000") for name, _ in PALETTE])


# --- Pose -------------------------------------------------------------------

LEAN = math.radians(40)          # forward lean of the upper back
BEND_START_V, BEND_END_V = 405.0, 235.0
SPINE_FWD = -20.0
PELVIS_OFFSET = P(0, -20, GROUND_V + 30)   # hips move back and down
HEAD_PIVOT = P(0, 50, 186)
HEAD_POSED = P(0, 84, 236)
HEAD_PITCH = math.radians(6)     # positive lifts the muzzle


def rot_x(angle):
    """Positive swings a hanging limb forward; negative leans an upright body forward."""
    return Matrix.Rotation(angle, 3, "X")


def smooth(value, start, end):
    t = min(max((value - start) / (end - start), 0.0), 1.0)
    return t * t * (3 - 2 * t)


def pose_torso(p):
    """Bends the spine along a circular arc, so rings keep their size."""
    base = P(0, SPINE_FWD, BEND_START_V)
    arc = P(0, SPINE_FWD, BEND_END_V).z - base.z
    height = p.z - base.z
    if height <= 0:
        return p + PELVIS_OFFSET
    radius = arc / LEAN
    angle = min(height, arc) / radius
    spine = base + Vector((0, radius * (1 - math.cos(angle)), radius * math.sin(angle)))
    beyond = max(height - arc, 0.0)
    return spine + rot_x(-angle) @ Vector((p.x, p.y - base.y, beyond)) + PELVIS_OFFSET


def pose_head(p):
    return HEAD_POSED + rot_x(HEAD_PITCH) @ (p - HEAD_PIVOT)


def pose_arm(side):
    shoulder = P(side * 80, -6, 246)
    elbow = P(side * 103, -18, 354)
    wrist = P(side * 112, 16, 446)
    shoulder_posed = pose_torso(shoulder)
    spread = Matrix.Rotation(math.radians(-9) * side, 3, "Y")

    def pose(p):
        v = GROUND_V - p.z / METERS_PER_PIXEL
        p = wrist + rot_x(math.radians(-14) * smooth(v, 436, 456)) @ (p - wrist)
        p = elbow + rot_x(math.radians(36) * smooth(v, 336, 370)) @ (p - elbow)
        return shoulder_posed + spread @ rot_x(math.radians(-12)) @ (p - shoulder)

    return pose


# --- Skin weights -----------------------------------------------------------

def blend(value, first, *joints):
    """Walks down a bone chain; each joint is (bone, start, end) and fades in between start and end."""
    weights = {first: 1.0}
    for bone, start, end in joints:
        t = smooth(value, start, end)
        weights = {name: w * (1 - t) for name, w in weights.items()}
        weights[bone] = t
    return {name: w for name, w in weights.items() if w > 0.001}


def row_of(p):
    return GROUND_V - p.z / METERS_PER_PIXEL


def rigid(bone):
    return lambda p: {bone: 1.0}


def torso_weights(p):
    return blend(row_of(p), "Hips", ("Spine", 405, 365), ("Chest", 345, 295))


def neck_weights(p):
    start, end = neck_ends()
    axis = end - start
    return blend((p - start).dot(axis) / axis.length_squared, "Chest", ("Neck", 0.0, 0.4), ("Head", 0.6, 1.0))


def arm_weights(side):
    suffix = "_R" if side > 0 else "_L"

    def weights(p):
        v = row_of(p)
        along = abs(p.x) / METERS_PER_PIXEL + v - 242  # distance along the shoulder curve
        if v < 320:
            return blend(along, "Shoulder" + suffix, ("UpperArm" + suffix, 75, 125))
        return blend(v, "UpperArm" + suffix, ("LowerArm" + suffix, 340, 370), ("Hand" + suffix, 436, 458),
                     ("Fingers" + suffix, 480, 494))

    return weights


def leg_weights(side):
    suffix = "_R" if side > 0 else "_L"
    return lambda p: blend(row_of(p), "Thigh" + suffix, ("Shin" + suffix, 510, 542), ("Cannon" + suffix, 587, 619),
                           ("Hoof" + suffix, 676, 690))


def tail_weights(p):
    return blend(row_of(p), "Tail1", ("Tail2", 432, 456), ("Tail3", 518, 558), ("Tail4", 604, 636))


class Builder:
    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.weigh = None   # function (point before posing) -> {bone: weight}
        self.weights = []   # parallel to bm.verts

    def vert(self, p, anchor=None):
        """anchor: point whose weights are used, so that small parts stay rigid."""
        self.weights.append(self.weigh(p if anchor is None else anchor))
        return self.bm.verts.new(p)

    def pose(self, function, build, *args):
        """Runs build(self, *args) and moves only the vertices it created."""
        first = len(self.bm.verts)
        build(self, *args)
        for vert in list(self.bm.verts)[first:]:
            vert.co = function(vert.co.copy())

    def paint(self, face, color):
        index = next(i for i, (name, _) in enumerate(PALETTE) if name == color)
        u = (index % GRID + 0.5) / GRID
        v = 1.0 - (index // GRID + 0.5) / GRID
        count = len(face.loops)
        for i, loop in enumerate(face.loops):
            angle = math.tau * i / count
            loop[self.uv].uv = (u + math.cos(angle) * 0.02, v + math.sin(angle) * 0.02)

    def solid(self, rings, colors):
        """Bridges rings of equal size; a ring with a single point closes the end as a fan.

        colors is one name or a function (segment_index, side_index) -> name.
        """
        pick = colors if callable(colors) else (lambda s, i: colors)
        verts = [[self.vert(p) for p in ring] for ring in rings]
        faces = []
        for s in range(len(verts) - 1):
            a, b = verts[s], verts[s + 1]
            n = max(len(a), len(b))
            for i in range(n):
                j = (i + 1) % n
                if len(a) == 1:
                    quad = (a[0], b[j], b[i])
                elif len(b) == 1:
                    quad = (a[i], a[j], b[0])
                else:
                    quad = (a[i], a[j], b[j], b[i])
                face = self.bm.faces.new(quad)
                self.paint(face, pick(s, i))
                faces.append(face)
        for end, seg in ((verts[0], 0), (verts[-1], len(verts) - 2)):
            if len(end) > 2:
                face = self.bm.faces.new(end)
                self.paint(face, pick(seg, 0))
                faces.append(face)
        bmesh.ops.recalc_face_normals(self.bm, faces=faces)

    def tube(self, path, sides, colors, tip_start=False, tip_end=False, bulk=1.0):
        """path: list of (point, radius) or (point, radius_x, radius_depth)."""
        points = [entry[0] for entry in path]
        rings = []
        previous_x = Vector((1, 0, 0))
        for k, entry in enumerate(path):
            point = entry[0]
            rx = R(entry[1]) * bulk
            ry = R(entry[2] if len(entry) > 2 else entry[1]) * bulk
            tangent = (points[min(k + 1, len(points) - 1)] - points[max(k - 1, 0)]).normalized()
            x_axis = previous_x - tangent * previous_x.dot(tangent)
            if x_axis.length < 1e-4:
                x_axis = tangent.orthogonal()
            x_axis.normalize()
            previous_x = x_axis
            y_axis = tangent.cross(x_axis)
            rings.append([
                point + x_axis * math.cos(math.tau * i / sides) * rx + y_axis * math.sin(math.tau * i / sides) * ry
                for i in range(sides)
            ])
        if tip_start:
            rings[0] = [points[0]]
        if tip_end:
            rings[-1] = [points[-1]]
        self.solid(rings, colors)

    def spike(self, base, direction, length, width, color):
        """Three-sided fur tuft / claw / knob. Its open base is buried in the body."""
        direction = direction.normalized()
        a = direction.orthogonal().normalized()
        b = direction.cross(a)
        ring = [base + (a * math.cos(math.tau * i / 3) + b * math.sin(math.tau * i / 3)) * R(width) for i in range(3)]
        verts = [self.vert(p, base) for p in ring]
        tip = self.vert(base + direction * R(length), base)
        for i in range(3):
            face = self.bm.faces.new((verts[i], verts[(i + 1) % 3], tip))
            face.normal_update()
            if face.normal.dot(face.calc_center_median() - (base + direction * R(length) * 0.3)) < 0:
                face.normal_flip()
            self.paint(face, color)


# (v, fwd of ring centre, half width, half depth)
TORSO = [
    (425, -30, 18, 20),
    (398, -30, 44, 33),
    (368, -22, 37, 27),
    (335, -12, 33, 23),
    (305, -4, 48, 37),
    (275, 0, 68, 49),
    (245, -6, 79, 50),
    (222, -4, 65, 40),
    (206, 8, 30, 25),
]
TORSO_SIDES = 12


def torso_at(v):
    for low, high in zip(TORSO, TORSO[1:]):
        if high[0] <= v <= low[0]:
            t = (low[0] - v) / (low[0] - high[0])
            return [low[i] + (high[i] - low[i]) * t for i in range(4)]
    return list(TORSO[0] if v > TORSO[0][0] else TORSO[-1])


def torso_point(v, degrees, lift=0.0):
    """Point on the torso surface; 0 degrees = +side, 90 = front, 270 = back."""
    _, fwd, width, depth = torso_at(v)
    a = math.radians(degrees)
    return P(math.cos(a) * (width + lift), fwd + math.sin(a) * (depth + lift), v)


def build_torso(b):
    b.weigh = torso_weights
    rings = [[torso_point(row[0], 360.0 * i / TORSO_SIDES) for i in range(TORSO_SIDES)] for row in TORSO]

    def color(segment, i):
        if segment < 2:
            return "fur"
        if 7 <= i <= 10:  # back
            return "fur_brown"
        return "skin"

    b.solid(rings, color)

    # Ribs.
    for side_start, side_end in ((76, -5), (104, 185)):
        for k in range(4):
            v = 272 + k * 14
            path = []
            for n, radius in enumerate((2.0, 4.2, 3.8, 1.5)):
                t = n / 3.0
                angle = side_start + (side_end - side_start) * t
                path.append((torso_point(v - 16 * t, angle, -0.5), radius))
            b.tube(path, 4, "skin_red" if k % 2 else "skin")

    # Pectorals and shoulder blades.
    for s in (-1, 1):
        b.tube([(P(s * 6, 36, 256), 3), (P(s * 30, 38, 254), 19, 9), (P(s * 62, 12, 240), 8)], 6, "skin")
        b.tube([(P(s * 12, -42, 232), 3), (P(s * 34, -46, 248), 17, 7), (P(s * 30, -40, 292), 3)], 5, "skin")

        # Collar bones.
        b.tube([(P(s * 8, 31, 228), 2.5), (P(s * 38, 30, 224), 4.5), (P(s * 72, 6, 230), 3)], 4, "skin_red")

    # Spine knobs.
    for k in range(11):
        v = 226 + k * 16
        _, fwd, _, depth = torso_at(v)
        b.spike(P(0, fwd - depth + 3, v), Vector((0, -1, 0.45)), 16, 6, "horn" if k < 9 else "skin")


def neck_ends():
    return pose_torso(P(0, -8, 236)), pose_head(P(0, 58, 184))


def build_neck(b):
    """Built directly in posed space: it joins the bent torso to the head."""
    b.weigh = neck_weights
    start, end = neck_ends()
    middle = (start + end) / 2 + P(0, 0, GROUND_V - 6)
    b.tube([(start, 40, 38), (middle, 31, 31), (end, 21, 22)], 8, "fur")
    rng = random.Random(5)
    for row in range(3):
        for k in range(5):
            a = math.radians(-20 + 220 * k / 4 + rng.uniform(-10, 10))
            t = 0.2 + 0.28 * row
            radius = R(38 - 16 * t)
            out = Vector((math.cos(a), 0, math.sin(a)))
            base = start.lerp(end, t) + out * radius * 0.9
            b.spike(base, out * 0.6 + Vector((0, -0.8, 0.1)), rng.uniform(28, 42), 10, "fur" if (k + row) % 3 else "fur_brown")


def build_head(b):
    b.weigh = rigid("Head")

    # Skull: (fwd, centre row, half width, half height), from the back of the head to the muzzle.
    profile = [
        (44, 182, 14, 16),
        (58, 178, 29, 25),
        (76, 180, 32, 26),
        (90, 193, 22, 21),
        (103, 215, 13, 17),
        (115, 238, 10, 13),
        (123, 256, 9, 8),
    ]
    rings = []
    for fwd, v, w, h in profile:
        rings.append([
            P(x * w, fwd + 0.55 * z * h, v - 0.82 * z * h)
            for x, z in ((1, 0), (0.75, 0.75), (0, 1), (-0.75, 0.75), (-1, 0), (-0.65, -0.7), (0, -0.85), (0.65, -0.7))
        ])
    b.solid(rings, "bone")

    # Lower jaw.
    b.weigh = rigid("Jaw")
    b.tube([(P(0, 58, 205), 17, 9), (P(0, 86, 228), 10, 6), (P(0, 108, 258), 5, 4)], 6, "bone")
    b.weigh = rigid("Head")

    # Nasal ridge.
    b.tube([(P(0, 101, 178), 3), (P(0, 112, 202), 4), (P(0, 121, 228), 2)], 4, "bone")

    for s in (-1, 1):
        # Angry brow (inner end lower), cheekbone, dark eye socket, glowing eye, nostril.
        b.tube([(P(s * 5, 104, 185), 4), (P(s * 20, 100, 177), 6.5), (P(s * 35, 78, 171), 3)], 5, "bone")
        b.tube([(P(s * 32, 64, 190), 3), (P(s * 28, 86, 203), 5), (P(s * 13, 103, 216), 2.5)], 4, "bone")
        b.tube([(P(s * 13, 80, 190), 3), (P(s * 19, 92, 190), 11, 9), (P(s * 20, 94, 190), 9, 7.5)], 6, "claw")
        b.tube([(P(s * 19, 92, 190), 1), (P(s * 20.5, 95, 190), 6, 4.2), (P(s * 21.5, 98, 190), 1)], 6, "eye",
               tip_start=True, tip_end=True)
        b.spike(P(s * 5, 127, 250), Vector((s * 0.3, 0.2, -1)), 8, 3.5, "claw")

        # Teeth.
        for k in range(3):
            b.spike(P(s * (8 - k), 98 + k * 9, 224 + k * 13), Vector((0, 0.1, -1)), 8, 2.2, "bone")

        # Ears.
        b.tube([(P(s * 26, 60, 184), 9, 5), (P(s * 46, 56, 180), 11, 4), (P(s * 66, 50, 188), 1)], 5,
               lambda seg, i: "skin_red" if i in (0, 1) else "fur_brown", tip_end=True)

        build_horn(b, s)

    # Mane framing the skull and goat beard.
    rng = random.Random(7)
    for k in range(26):
        a = math.radians(-35 + 250 * k / 25)
        base = P(math.cos(a) * 26, 50 + rng.uniform(-6, 6), 190 - math.sin(a) * 24)
        direction = Vector((math.cos(a) * 0.9, -0.7, math.sin(a) * 0.6 - 0.35))
        b.spike(base, direction, rng.uniform(24, 40), 9, "fur" if k % 3 else "fur_brown")
    b.weigh = rigid("Jaw")
    for k in range(9):
        x = (k - 4) * 4.5
        b.spike(P(x * 0.8, 80 - abs(x) * 0.6, 217), Vector((x * 0.012, 0.05, -1)), rng.uniform(32, 56) - abs(x), 6, "fur")


def build_horn(b, s):
    # Control points (side, fwd, v, radius): up and forward, then swept back, tips flaring out.
    control = [
        (14, 76, 166, 13.0),
        (30, 98, 132, 11.5),
        (37, 100, 96, 9.8),
        (30, 80, 68, 7.8),
        (33, 50, 48, 5.4),
        (52, 18, 34, 0.0),
    ]
    path = []
    for k, (side, fwd, v, radius) in enumerate(control[:-1]):
        nside, nfwd, nv, nradius = control[k + 1]
        for step in range(4):
            t = step / 4.0
            ridge = 1.12 if step % 2 == 0 else 0.86
            path.append((P(s * (side + (nside - side) * t), fwd + (nfwd - fwd) * t, v + (nv - v) * t),
                         (radius + (nradius - radius) * t) * ridge))
    side, fwd, v, _ = control[-1]
    path.append((P(s * side, fwd, v), 0.0))
    b.tube(path, 6, lambda seg, i: "wood" if seg % 4 == 1 else "horn", tip_end=True)


def build_arm(b, s):
    b.weigh = arm_weights(s)
    b.tube([
        (P(s * 54, -6, 242), 15),
        (P(s * 70, -6, 241), 19, 20),
        (P(s * 85, -7, 258), 20, 21),
        (P(s * 92, -10, 285), 15, 17),
        (P(s * 103, -18, 342), 10, 11),
        (P(s * 106, -10, 368), 15, 14),
        (P(s * 110, 6, 408), 11, 10),
        (P(s * 112, 16, 446), 7, 8),
    ], 8, lambda seg, i: "skin_red" if seg >= 6 else "skin", bulk=1.18)
    b.spike(P(s * 103, -24, 344), Vector((s * 0.2, -1, -0.3)), 16, 8, "skin")
    b.tube([(P(s * 84, 6, 268), 5), (P(s * 93, 6, 298), 10, 8), (P(s * 100, -6, 332), 4)], 5, "skin")  # biceps
    rng = random.Random(31 + s)
    for k in range(9):  # forearm fur
        base = P(s * (107 + rng.uniform(-4, 9)), -20 + k * 2.6, 352 + k * 8)
        b.spike(base, Vector((s * 0.35, -0.7, -0.8)), rng.uniform(20, 32), 6.5, "fur" if k % 3 else "fur_brown")

    # Palm, flat side facing forward-inward.
    b.tube([(P(s * 112, 16, 442), 8, 8), (P(s * 114, 20, 462), 17, 8), (P(s * 113, 23, 482), 16, 6)], 7, "skin_red")

    # Fingers: (side offset at knuckle, knuckle row, tip offset, tip row).
    for offset, v, tip_offset, tip_v in ((-13, 478, -17, 515), (-4, 482, -6, 526), (5, 482, 7, 523), (13, 477, 19, 508)):
        x = 113 + offset
        end = P(s * (113 + tip_offset), 34, tip_v)
        middle = P(s * (113 + (offset + tip_offset) * 0.55), 38, v + (tip_v - v) * 0.36)
        lower = P(s * (113 + (offset + tip_offset * 2) / 3), 42, v + (tip_v - v) * 0.7)
        b.tube([(P(s * x, 23, v), 5.4), (middle, 5.0), (lower, 3.8), (end, 3.0)], 4, "skin_red")
        b.spike(end, Vector((-s * 0.15, -0.45, -1)), 20, 3.8, "claw")

    # Thumb.
    b.weigh = rigid("Hand_R" if s > 0 else "Hand_L")
    thumb_end = P(s * 90, 38, 484)
    b.tube([(P(s * 106, 22, 456), 7), (P(s * 94, 34, 468), 5), (thumb_end, 3)], 4, "skin_red")
    b.spike(thumb_end, Vector((-s * 0.1, 0.2, -1)), 14, 3.4, "claw")


# (side, fwd, v, half width, half depth), hip to fetlock, already in the crouched stance.
LEG = [
    (24, -50, 413, 24, 26),
    (41, -34, 456, 27, 31),
    (57, 0, 496, 19, 23),
    (66, 24, 526, 14, 16),
    (67, -6, 564, 13, 15),
    (66, -43, 603, 9, 11),
    (70, -22, 650, 7.5, 8.5),
    (74, -4, 686, 10, 11),
]
LEG_BULK = 1.16


def leg_at(v):
    for high, low in zip(LEG, LEG[1:]):
        if high[2] <= v <= low[2]:
            t = (v - high[2]) / (low[2] - high[2])
            return [high[i] + (low[i] - high[i]) * t for i in range(5)]
    return list(LEG[0] if v < LEG[0][2] else LEG[-1])


def build_leg(b, s):
    b.weigh = leg_weights(s)
    b.tube([(P(s * side, fwd, v), rx, ry) for side, fwd, v, rx, ry in LEG], 9,
           lambda seg, i: "fur" if (i + seg) % 4 else "fur_brown", bulk=LEG_BULK)
    b.tube([(P(s * 65, 30, 508), 6), (P(s * 67, 38, 526), 9, 6), (P(s * 67, 22, 546), 4)], 5, "fur_brown")  # kneecap

    # Cloven hoof: two toes.
    b.weigh = rigid("Hoof_R" if s > 0 else "Hoof_L")
    for toe in (-1, 1):
        x = 75 + toe * 8
        b.tube([(P(s * (74 + toe * 4), -4, 682), 7.5), (P(s * x, 4, 704), 9, 11), (P(s * (x + toe * 2), 10, 720), 10, 16)],
               6, "claw")

    b.weigh = leg_weights(s)
    rng = random.Random(21 + s)
    # Thigh and shin fur.
    for v, length in ((433, 32), (463, 34), (490, 30), (516, 24), (556, 22), (600, 28), (664, 20)):
        for k in range(7):
            a = math.tau * (k + rng.uniform(-0.25, 0.25)) / 7
            side, fwd, row, rx, ry = leg_at(v + rng.uniform(-10, 10))
            base = P(s * (side + math.cos(a) * rx * LEG_BULK * 0.9), fwd + math.sin(a) * ry * LEG_BULK * 0.9, row)
            direction = Vector((s * math.cos(a) * 0.45, math.sin(a) * 0.45, -1))
            b.spike(base, direction, length * rng.uniform(0.75, 1.2), 6.5, "fur" if k % 3 else "fur_brown")


def build_fur(b):
    b.weigh = torso_weights
    rng = random.Random(3)
    # Shaggy mane over the neck and upper back.
    for row, (v, spread, count) in enumerate(((208, 55, 7), (225, 70, 9), (243, 62, 8), (263, 42, 6), (283, 22, 4))):
        for k in range(count):
            angle = 270 - spread + 2 * spread * k / (count - 1) + rng.uniform(-6, 6)
            base = torso_point(v + rng.uniform(-6, 6), angle, -3)
            a = math.radians(angle)
            direction = Vector((math.cos(a) * 0.55, math.sin(a) * 0.55, -0.55 if row > 1 else 0.15))
            b.spike(base, direction, rng.uniform(26, 44), 10, "fur" if (k + row) % 3 else "fur_brown")
    # Waist fur hanging over the hips.
    for row, v in enumerate((378, 402)):
        for k in range(14):
            angle = 360 * (k + 0.5 * row) / 14
            if row == 0 and 60 < angle < 120:  # bare lower belly
                continue
            a = math.radians(angle)
            direction = Vector((math.cos(a) * 0.3, math.sin(a) * 0.3, -1))
            b.spike(torso_point(v + rng.uniform(-6, 6), angle, -3), direction, rng.uniform(26, 42), 9,
                    "fur" if k % 3 else "fur_brown")


TAIL = [
    (P(0, -72, 420), 9),
    (P(2, -98, 444), 6.5),
    (P(6, -112, 488), 5),
    (P(12, -107, 538), 4.2),
    (P(20, -100, 584), 3.6),
    (P(30, -110, 622), 3.2),
    (P(42, -132, 644), 2.6),
]


def build_tail(b):
    b.weigh = tail_weights
    b.tube(TAIL, 5, "skin")
    b.weigh = rigid("Tail4")
    rng = random.Random(11)
    for k in range(14):
        base = P(42 + rng.uniform(-3, 3), -131 + rng.uniform(-3, 3), 642 + rng.uniform(-6, 4))
        direction = Vector((rng.uniform(0.0, 0.8), rng.uniform(-0.8, 0.0), rng.uniform(-1.0, -0.4)))
        b.spike(base, direction, rng.uniform(26, 48), 4.5, "fur_brown" if k % 2 else "horn")


def skeleton_layout():
    """List of (bone, parent, head, tail) in the modelled stance, parents first."""
    spine = pose_torso(P(0, -26, 380))
    chest = pose_torso(P(0, -12, 320))
    neck = neck_ends()[0]
    bones = [
        ("Root", None, Vector((0, 0, 0)), P(0, 40, GROUND_V)),
        ("Hips", "Root", pose_torso(P(0, -30, 404)), spine),
        ("Spine", "Hips", spine, chest),
        ("Chest", "Spine", chest, neck),
        ("Neck", "Chest", neck, HEAD_POSED),
        ("Head", "Neck", HEAD_POSED, pose_head(P(0, 123, 256))),
        ("Jaw", "Head", pose_head(P(0, 56, 203)), pose_head(P(0, 108, 258))),
    ]
    for s, suffix in ((1, "_R"), (-1, "_L")):
        arm = pose_arm(s)
        shoulder, elbow, wrist = arm(P(s * 80, -6, 246)), arm(P(s * 103, -18, 354)), arm(P(s * 112, 16, 446))
        knuckles, fingertips = arm(P(s * 113, 23, 480)), arm(P(s * 113, 34, 524))
        hip, knee, hock, fetlock = P(s * 34, -44, 426), P(s * 66, 24, 526), P(s * 66, -43, 603), P(s * 74, -4, 686)
        bones += [
            ("Shoulder" + suffix, "Chest", pose_torso(P(s * 38, -6, 240)), shoulder),
            ("UpperArm" + suffix, "Shoulder" + suffix, shoulder, elbow),
            ("LowerArm" + suffix, "UpperArm" + suffix, elbow, wrist),
            ("Hand" + suffix, "LowerArm" + suffix, wrist, knuckles),
            ("Fingers" + suffix, "Hand" + suffix, knuckles, fingertips),
            ("Thigh" + suffix, "Hips", hip, knee),
            ("Shin" + suffix, "Thigh" + suffix, knee, hock),
            ("Cannon" + suffix, "Shin" + suffix, hock, fetlock),
            ("Hoof" + suffix, "Cannon" + suffix, fetlock, P(s * 75, 25, 720)),
        ]
    joints = [TAIL[i][0] for i in (0, 1, 3, 5, 6)]
    for k in range(4):
        bones.append((f"Tail{k + 1}", f"Tail{k}" if k else "Hips", joints[k], joints[k + 1]))
    return bones


def create_armature(layout, ground_offset):
    data = bpy.data.armatures.new("Monster1_Rig")
    rig = bpy.data.objects.new("Monster1_Rig", data)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in layout:
        bone = data.edit_bones.new(name)
        lift = Vector((0, 0, ground_offset if parent else 0.0))  # Root stays on the origin
        bone.head, bone.tail = head + lift, tail + lift
        bone.parent = data.edit_bones[parent] if parent else None
        bone.use_deform = parent is not None
    bpy.ops.object.mode_set(mode="OBJECT")
    return rig


def bind(obj, rig, weights):
    groups = {bone.name: obj.vertex_groups.new(name=bone.name) for bone in rig.data.bones if bone.use_deform}
    for index, vertex_weights in enumerate(weights):
        for bone, weight in vertex_weights.items():
            groups[bone].add((index,), weight, "REPLACE")
    obj.parent = rig
    obj.modifiers.new("Armature", "ARMATURE").object = rig


def create_material():
    material = bpy.data.materials.new("mat_polyaris_atlas")
    material.use_nodes = True
    nodes = material.node_tree.nodes
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = 0.9
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(ATLAS_PATH)
    texture.interpolation = "Closest"
    material.node_tree.links.new(texture.outputs["Color"], shader.inputs["Base Color"])
    emission = nodes.new("ShaderNodeTexImage")
    emission.image = bpy.data.images.load(EMISSION_PATH)
    emission.interpolation = "Closest"
    material.node_tree.links.new(emission.outputs["Color"], shader.inputs["Emission Color"])
    shader.inputs["Emission Strength"].default_value = EMISSION_STRENGTH
    return material


def build_model():
    write_atlases()
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)

    b = Builder()
    b.pose(pose_torso, build_torso)
    b.pose(pose_torso, build_fur)
    build_neck(b)
    b.pose(pose_head, build_head)
    for s in (-1, 1):
        b.pose(pose_arm(s), build_arm, s)
        build_leg(b, s)
    build_tail(b)

    # Put the lowest vertex exactly on the ground.
    lowest = min(v.co.z for v in b.bm.verts)
    for vert in b.bm.verts:
        vert.co.z -= lowest

    mesh = bpy.data.meshes.new("Monster1")
    b.bm.to_mesh(mesh)
    assert len(b.weights) == len(mesh.vertices)
    b.bm.free()
    mesh.materials.append(create_material())
    obj = bpy.data.objects.new("Monster1", mesh)  # identity transform: scale and rotation already applied
    bpy.context.collection.objects.link(obj)

    mesh.calc_loop_triangles()
    size = obj.dimensions
    print(f"MONSTER1 tris={len(mesh.loop_triangles)} size_xyz=({size.x:.2f}, {size.y:.2f}, {size.z:.2f}) m")
    if len(mesh.loop_triangles) > MAX_TRIANGLES:
        raise RuntimeError(f"Triangle budget exceeded: {len(mesh.loop_triangles)} > {MAX_TRIANGLES}")
    rig = create_armature(skeleton_layout(), -lowest)
    bind(obj, rig, b.weights)
    return obj, rig


def render_previews(directory):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_cavity = True
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x = 700
    scene.render.resolution_y = 900
    scene.world = bpy.data.worlds.new("preview")
    scene.world.color = (0.62, 0.62, 0.62)

    camera_data = bpy.data.cameras.new("preview")
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 5.0
    camera = bpy.data.objects.new("preview", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera

    # Angle 0 looks at the face (+Y).
    body, head = Vector((0, 0.1, 2.05)), Vector((0, 0.8, 3.2))
    for name, degrees, target, scale in (("front", 0, body, 4.6), ("side", 90, body, 4.6), ("back", 180, body, 4.6),
                                         ("three_quarter", 35, body, 4.6), ("head", 30, head, 1.9)):
        camera_data.ortho_scale = scale
        a = math.radians(degrees)
        camera.location = target + Vector((-math.sin(a), math.cos(a), 0)) * 12
        camera.rotation_euler = (target - camera.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(directory, f"monster1_{name}.png")
        bpy.ops.render.render(write_still=True)


def export(obj, rig):
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    rig.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=MODEL_PATH,
        export_format="GLTF_SEPARATE",
        export_keep_originals=True,  # reference the shared atlas instead of copying it
        use_selection=True,
        export_yup=True,
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_frame_range=False,
        export_anim_slide_to_zero=True,
    )


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    obj, rig = build_model()
    monster1_anim.create_actions(rig)
    if "--no-export" not in args:
        export(obj, rig)
    if "--preview" in args:
        monster1_anim.rest(rig)
        render_previews(args[args.index("--preview") + 1])


main()
