"""Shared parts of the Blender scripts for static props and modules: stones, UVs, material, export.

Models use polyaris_atlas_v2.png. Depth comes from separate stones and from vertex colors:
joints and undersides are painted darker. Godot multiplies the atlas by the vertex color on its own.
Models face Blender +Y, which becomes Godot -Z after glTF export.
"""

import math
import os
import random

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MODELS_DIR = os.path.join(ROOT, "assets", "models")
ATLAS_DIR = os.path.join(ROOT, "assets", "textures", "atlas")
ATLAS_PATH = os.path.join(ATLAS_DIR, "polyaris_atlas_v2.png")
EMISSION_PATH = os.path.join(ATLAS_DIR, "polyaris_atlas_v2_emission.png")

GRID = 8
MARGIN = 1.0 / 16.0          # of the cell width, kept free on every side
CELL_METERS = 1.2            # size on the model that fills the usable part of a cell
EMISSION_STRENGTH = 0.8

# (row, column) in the atlas, see tools/atlas/polyaris_atlas_v2.py.
STONE, STONE_DARK, TERRACOTTA = (0, 0), (0, 1), (0, 2)
MANA_VEIN, CRYSTAL, WALNUT = (1, 4), (2, 1), (2, 6)
BRASS, STEEL, STEEL_LIGHT, LEATHER = (2, 0), (2, 4), (2, 5), (2, 7)
LIMESTONE, ROCK_GREY, PATH, ROOF_TILE = (4, 0), (4, 1), (4, 2), (4, 6)
MOSS = (5, 4)

MASONRY = (LIMESTONE, LIMESTONE, LIMESTONE, ROCK_GREY, STONE, PATH)
UP = Vector((0, 0, 1))

# Ruin modules: 2 m grid, 3 m high. Every wall module uses the same courses, so stones line up.
WALL_LENGTH = 2.0
WALL_DEPTH = 0.6
FOUNDATION = 0.6             # below the ground, so there is no gap on a slope
CORE_INSET = 0.005           # the dark cores of two modules almost touch, so a seam does not let light through
COURSES = (0.46, 0.40, 0.44, 0.38, 0.46, 0.42, 0.44)

rng = random.Random(1507)


class Builder:
    def __init__(self, cell_meters=CELL_METERS):
        self.cell_meters = cell_meters      # smaller for things seen up close: finer brush strokes
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.color = self.bm.loops.layers.float_color.new("Color")

    def face(self, points, tints, cell, center, strokes):
        """Adds a face that looks away from center. Brush strokes follow the strokes direction."""
        points = [Vector(p) for p in points]
        normal = (points[1] - points[0]).cross(points[2] - points[0])
        middle = sum(points, Vector()) / len(points)
        if normal.dot(middle - Vector(center)) < 0:
            points, tints = points[::-1], list(tints)[::-1]
        face = self.bm.faces.new([self.bm.verts.new(p) for p in points])
        face.normal_update()
        for loop, tint in zip(face.loops, tints):
            loop[self.color] = (tint, tint, tint, 1.0)
        self.map_face(face, cell, Vector(strokes))

    def map_face(self, face, cell, strokes):
        """Planar projection into one cell with a random shift and mirror, so stones do not repeat."""
        along = strokes - face.normal * strokes.dot(face.normal)
        if along.length < 0.2:
            along = face.normal.orthogonal()
        along.normalize()
        across = along.cross(face.normal)
        points = [(loop.vert.co.dot(across), loop.vert.co.dot(along)) for loop in face.loops]
        low = [min(p[i] for p in points) for i in (0, 1)]
        size = [max(p[i] for p in points) - low[i] for i in (0, 1)]
        scale = 1.0 / max(self.cell_meters, *size)
        shift = [rng.uniform(0, 1.0 - size[i] * scale) for i in (0, 1)]
        mirror = rng.random() < 0.5
        for loop, point in zip(face.loops, points):
            u, v = ((point[i] - low[i]) * scale + shift[i] for i in (0, 1))
            u = MARGIN + (1.0 - u if mirror else u) * (1.0 - 2 * MARGIN)
            v = MARGIN + v * (1.0 - 2 * MARGIN)
            loop[self.uv].uv = ((cell[1] + u) / GRID, 1.0 - (cell[0] + 1 - v) / GRID)


def stone(b, outline, z0, z1, cell, hidden=(), top=False, moss=False, bevel=0.028, shade=1.0,
          square=False):
    """A stone from a convex outline: walls, a worn upper edge, and a darker foot.

    hidden lists the outline edges that touch other stones and get no faces.
    square keeps the worn edge equally wide on long rectangular stones.
    """
    middle = sum((Vector(p) for p in outline), Vector((0, 0))) / len(outline)
    center = (middle.x, middle.y, (z0 + z1) / 2)
    tint = rng.uniform(0.62, 0.86) * shade
    foot = [Vector((*p, z0)) for p in outline]
    edge = [Vector((*p, z1 - bevel * rng.uniform(0.7, 1.4))) for p in outline]
    rim = []
    for p in outline:
        inward = middle - Vector(p)
        if square:
            shift = Vector([math.copysign(bevel * 1.5, d) for d in inward])
        else:
            shift = inward.normalized() * bevel * 1.5
        rim.append(Vector((*(Vector(p) + shift), z1)))
    count = len(outline)
    slant = UP * rng.uniform(-0.9, 0.9)     # every stone is brushed at its own angle
    for i in range(count):
        j = (i + 1) % count
        if i in hidden:
            continue
        course = (foot[j] - foot[i]).normalized() + slant
        b.face((foot[i], foot[j], edge[j], edge[i]), (tint * 0.38, tint * 0.38, tint, tint), cell, center, course)
        worn = MOSS if moss else cell
        b.face((edge[i], edge[j], rim[j], rim[i]), (min(tint * 1.25, 1),) * 2 + (tint * 0.8,) * 2,
               worn, center, course)
    if top:
        b.face(rim, (tint * 0.8,) * count, MOSS if moss else cell, center, (1, 0.3, 0))


def split_row(left, right, count):
    """Joint positions along one face, uneven like hand-laid stones."""
    step = (right - left) / count
    inner = [left + step * i + rng.uniform(-0.22, 0.22) * step for i in range(1, count)]
    return [left] + inner + [right]


def hanging_moss(b, side, x, z, width, length):
    """A ragged patch that hangs over the stones."""
    y = side * (WALL_DEPTH / 2 + 0.05)
    points = [(-0.5, 0.0), (0.5, 0.0), (0.46, -0.32), (0.30, -0.72), (0.20, -0.38), (0.02, -1.0), (-0.14, -0.45),
              (-0.32, -0.66), (-0.45, -0.25)]
    b.face([(x + px * width, y, z + pz * length) for px, pz in points], [0.95 + 0.5 * pz for _, pz in points],
           MOSS, (x, 0, z - length / 3), (0, 0, 1))


def dark_core(b, w, d, low, high):
    """A dark box behind the stones, so light does not shine through the joints."""
    corners = [(-w, -d), (w, -d), (w, d), (-w, d)]
    for i in range(4):
        p, q = corners[i], corners[(i + 1) % 4]
        b.face([(*p, low), (*q, low), (*q, high), (*p, high)], (0.15,) * 4, STONE_DARK, (0, 0, 0.5), (1, 1, 0))
    b.face([(*p, high) for p in corners], (0.15,) * 4, STONE_DARK, (0, 0, 0), (1, 0, 0))


def box_mesh(width, depth, low, high):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for vert in bm.verts:
        vert.co = Vector((vert.co.x * width, vert.co.y * depth, vert.co.z * (high - low) + (low + high) / 2))
    return bm


def create_object(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)  # identity transform: scale and rotation already applied
    bpy.context.collection.objects.link(obj)
    return obj


def create_material():
    material = bpy.data.materials.new("mat_polyaris_atlas")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    shader = next(n for n in nodes if n.type == "BSDF_PRINCIPLED")
    shader.inputs["Roughness"].default_value = 0.9
    shader.inputs["Emission Strength"].default_value = EMISSION_STRENGTH
    for path, socket in ((ATLAS_PATH, "Base Color"), (EMISSION_PATH, "Emission Color")):
        texture = nodes.new("ShaderNodeTexImage")
        texture.image = bpy.data.images.load(path)
        texture.interpolation = "Closest"
        links.new(texture.outputs["Color"], shader.inputs[socket])
    return material


def export_model(name, folder, bm, collision, max_triangles, parts=None, markers=None):
    """Writes <folder>/<file>/<file>.gltf, where file is the name in snake_case.

    collision may be None. parts {name: (bmesh, origin)} become child meshes that can move on their own,
    markers {name: position} become empty child nodes. The triangle budget covers the model and its parts.
    """
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)

    model = create_object(name, bm)
    meshes = [model]
    for part_name, (part_bm, origin) in (parts or {}).items():
        bmesh.ops.translate(part_bm, verts=part_bm.verts, vec=-Vector(origin))
        part = create_object(part_name, part_bm)
        part.location, part.parent = origin, model
        meshes.append(part)
    for marker_name, position in (markers or {}).items():
        marker = bpy.data.objects.new(marker_name, None)
        marker.location, marker.parent = position, model
        bpy.context.collection.objects.link(marker)

    material = create_material()
    triangles = 0
    for obj in meshes:
        obj.data.materials.append(material)
        obj.data.calc_loop_triangles()
        triangles += len(obj.data.loop_triangles)
    size = model.dimensions
    print(f"MODEL {name} tris={triangles} size_xyz=({size.x:.2f}, {size.y:.2f}, {size.z:.2f}) m")
    if triangles > max_triangles:
        raise RuntimeError(f"Triangle budget exceeded: {triangles} > {max_triangles}")

    # Godot turns a "-colonly" mesh into a static body with a collision shape.
    if collision is not None:
        create_object(name + "-colonly", collision)

    file_name = "".join("_" + c.lower() if c.isupper() else c for c in name).lstrip("_")
    path = os.path.join(MODELS_DIR, folder, file_name, file_name + ".gltf")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLTF_SEPARATE",
        export_keep_originals=True,  # reference the shared atlas instead of copying it
        export_vertex_color="NAME",     # "ACTIVE" writes a white layer first, and Godot reads only that one
        export_vertex_color_name="Color",
        export_all_vertex_colors=False,
        export_yup=True,
    )
