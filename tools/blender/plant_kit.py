"""Shared parts of the Blender scripts for plants: trunks, crowns of leaf strokes, export with LODs.

A crown is made of clumps. Every clump has a dark core and loose strokes around it, as if painted with a brush.
Near models have two materials (bark, leaves). Far models have only the leaf one: every surface is a draw call.
Vertex color: RGB is the shade, alpha is how much the wind moves the point (shaders/foliage.gdshader).
"""

import math
import os

import bpy
from mathutils import Vector

from polyaris_kit import MODELS_DIR, UP, Builder, create_material, create_object, rng

# (row, column) in the atlas, see tools/atlas/polyaris_atlas_v2.py.
WOOD, BARK_LIGHT = (0, 3), (4, 7)
FOLIAGE_DARK, FOLIAGE, LEAF_OLIVE, MOSS = (1, 0), (1, 1), (5, 1), (5, 4)

BARK, LEAVES = 0, 1
LEAF_GAIN = 1.75             # "gain" in assets/models/plants/plant_leaves.tres
NORMAL_LAYER = "PlantNormal"


class PlantBuilder(Builder):
    def __init__(self, one_surface=False):
        super().__init__()
        self.one_surface = one_surface
        self.normal = self.bm.loops.layers.float_vector.new(NORMAL_LAYER)

    def add(self, points, colors, normals, cell, strokes, material):
        """Adds a face as it is. normals=None gives a flat facet."""
        face = self.bm.faces.new([self.bm.verts.new(p) for p in points])
        face.normal_update()
        face.material_index = material
        for i, loop in enumerate(face.loops):
            loop[self.color] = colors[i]
            loop[self.normal] = normals[i] if normals else face.normal
        self.map_face(face, cell, Vector(strokes))

    def limb(self, path, radii, sides, cell, tints=(0.95, 0.6), roots=0.0):
        """A trunk or a branch along the path. roots spreads the first two rings into root ridges."""
        path = [Vector(p) for p in path]
        gain = LEAF_GAIN if self.one_surface else 1.0
        turn = rng.uniform(0, math.tau)
        rings, shades = [], []
        for i, point in enumerate(path):
            axis = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = axis.cross(Vector((0.31, 0.95, 0.0))).normalized()
            other = axis.cross(side)
            ring = []
            for k in range(sides):
                angle = turn + k * math.tau / sides
                ridge = 1.0 + roots * (k % 2) * (1.0 if i == 0 else 0.6 if i == 1 else 0.0)
                radius = radii[i] * ridge * rng.uniform(0.94, 1.06)
                ring.append(point + (side * math.cos(angle) + other * math.sin(angle)) * radius)
            rings.append(ring)
            t = i / (len(path) - 1)
            shades.append((tints[0] + (tints[1] - tints[0]) * t) / gain)
        for i in range(len(path) - 1):
            center = (path[i] + path[i + 1]) / 2
            for k in range(sides):
                j = (k + 1) % sides
                points = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
                # Facets differ a little, so a thick trunk does not look like a smooth pipe.
                facet = rng.uniform(0.84, 1.0)
                colors = [(s * facet, s * facet, s * facet, 0.0) for s in (shades[i], shades[i], shades[i + 1], shades[i + 1])]
                outward = sum(points, Vector()) / 4 - center
                if (points[1] - points[0]).cross(points[2] - points[0]).dot(outward) < 0:
                    points, colors = points[::-1], colors[::-1]
                self.add(points, colors, None, cell, path[i + 1] - path[i], LEAVES if self.one_surface else BARK)


def direction():
    z, angle = rng.uniform(-1, 1), rng.uniform(0, math.tau)
    r = math.sqrt(1 - z * z)
    return Vector((r * math.cos(angle), r * math.sin(angle), z))


def scaled(a, b):
    return Vector((a[0] * b[0], a[1] * b[1], a[2] * b[2]))


class Crown:
    """clumps: [(center, half size)]. tint is the color of the leaves, dark and light are atlas cells."""

    def __init__(self, clumps, dark, light, tint):
        self.clumps = [(Vector(c), Vector(s)) for c, s in clumps]
        self.dark, self.light, self.tint = dark, light, tint
        self.low = min(c.z - s.z for c, s in self.clumps)
        self.high = max(c.z + s.z for c, s in self.clumps)
        total = sum(s.x * s.y for _, s in self.clumps)
        self.middle = sum((c * (s.x * s.y / total) for c, s in self.clumps), Vector())

    def paint(self, point, up, shade, sway):
        """Lighter to the sky and to the top of the tree; up is the height inside the clump, -1..1."""
        height = (point.z - self.low) / (self.high - self.low)
        light = shade * (0.5 + 0.34 * (up * 0.5 + 0.5) + 0.16 * height)
        return (*(min(c * light, 1.0) for c in self.tint), sway)

    def light_normal(self, point, outward):
        """Normals of the whole crown, not of single leaves: the tree is lit as one soft volume."""
        return (outward * 0.65 + (point - self.middle).normalized() * 0.35 + UP * 0.3).normalized()

    def hidden(self, point, own):
        for i, (center, size) in enumerate(self.clumps):
            d = point - center
            if i != own and (d.x / size.x) ** 2 + (d.y / size.y) ** 2 + (d.z / size.z) ** 2 < 0.55:
                return True
        return False

    def cores(self, b, reach, shade):
        golden = (1 + math.sqrt(5)) / 2
        corners = [Vector(p).normalized() for p in (
            (-1, golden, 0), (1, golden, 0), (-1, -golden, 0), (1, -golden, 0), (0, -1, golden), (0, 1, golden),
            (0, -1, -golden), (0, 1, -golden), (golden, 0, -1), (golden, 0, 1), (-golden, 0, -1), (-golden, 0, 1))]
        faces = ((0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2),
                 (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11),
                 (6, 2, 10), (8, 6, 7), (9, 8, 1))
        for center, size in self.clumps:
            points = [center + scaled(c, size) * reach * rng.uniform(0.9, 1.1) for c in corners]
            for face in faces:
                self_points = [points[i] for i in face]
                b.add(self_points, [self.paint(points[i], corners[i].z, shade, 0.35) for i in face],
                      [self.light_normal(points[i], corners[i]) for i in face], self.dark, UP, LEAVES)

    def strokes(self, b, count, length, width, sprigs):
        """Leaf strokes, spread by the size of the clumps. sprigs is the share of pairs of thin pointed strokes.

        Every stroke is two triangles. Broad ones lie on the clump like shingles, sprigs stick out at the edge.
        """
        weights = [s.x * s.y + s.x * s.z + s.y * s.z for _, s in self.clumps]
        quota = [count * w / sum(weights) for w in weights]
        given = 0
        for i, (center, size) in enumerate(self.clumps):
            target = round(sum(quota[:i + 1]))
            while given < target:
                given += 1
                for _ in range(12):
                    out = direction()
                    root = center + scaled(out, size) * rng.uniform(0.74, 0.96)
                    if not self.hidden(root, i):
                        break
                shade = rng.uniform(0.82, 1.06)
                cell = self.light if out.z + rng.uniform(-0.5, 0.5) > -0.05 else self.dark
                normal = self.light_normal(root, out)
                sprig = rng.random() < sprigs
                facing = (out + direction() * (0.9 if sprig else 0.5)).normalized()
                # Leaves hang: strokes run down and outward, with some disorder.
                along = out * (0.9 if sprig else 0.25) - UP * 0.35 + direction() * 0.8
                along = (along - facing * along.dot(facing)).normalized()
                across = facing.cross(along)
                half = length * rng.uniform(0.4, 0.62)
                wide = width * rng.uniform(0.4, 0.6)
                inner = self.paint(root, out.z, shade * 0.8, 0.5)
                outer = self.paint(root, out.z, shade * 1.1, 0.8)
                if sprig:
                    start = root - along * half * 0.5
                    for s in (-1, 1):
                        tip = start + along * half * rng.uniform(1.7, 2.2) + across * s * wide * rng.uniform(0.7, 1.6)
                        belly = start + along * half * 0.75 + across * s * wide * 1.5
                        b.add([start, belly, tip], [inner, outer, outer], [normal] * 3, cell, along, LEAVES)
                else:
                    # A kite with a slight fold, widest near its base.
                    fold = facing * wide * 0.35
                    belly = root - along * half * 0.2 - fold
                    b.add([root - along * half, belly + across * wide, root + along * half, belly - across * wide],
                          [inner, outer, outer, outer], [normal] * 4, cell, along, LEAVES)


def export_plant(name, builders, budgets):
    """Writes plants/<name>/<name>.gltf with the meshes <Name>LOD0, <Name>LOD1... that Terrain3D looks for."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    materials = []
    for material_name in ("mat_plant_bark", "mat_plant_leaves"):
        material = create_material()
        material.name = material_name      # Godot replaces both by name, see the .import file
        materials.append(material)

    for lod, (b, budget) in enumerate(zip(builders, budgets)):
        obj = create_object(f"{name}LOD{lod}", b.bm)
        mesh = obj.data
        if b.one_surface:
            mesh.materials.append(materials[LEAVES])
            mesh.polygons.foreach_set("material_index", [0] * len(mesh.polygons))
        else:
            for material in materials:
                mesh.materials.append(material)
        normals = [tuple(item.vector) for item in mesh.attributes[NORMAL_LAYER].data]
        mesh.attributes.remove(mesh.attributes[NORMAL_LAYER])
        mesh.normals_split_custom_set(normals)
        mesh.calc_loop_triangles()
        triangles, size = len(mesh.loop_triangles), obj.dimensions
        print(f"MODEL {obj.name} tris={triangles} surfaces={len(mesh.materials)} "
              f"size_xyz=({size.x:.2f}, {size.y:.2f}, {size.z:.2f}) m")
        if triangles > budget:
            raise RuntimeError(f"Triangle budget exceeded: {triangles} > {budget}")

    path = os.path.join(MODELS_DIR, "plants", name.lower(), name.lower() + ".gltf")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLTF_SEPARATE",
        export_keep_originals=True,
        export_vertex_color="NAME",
        export_vertex_color_name="Color",
        export_all_vertex_colors=False,
        export_yup=True,
    )
