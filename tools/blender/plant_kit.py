"""Shared parts of the Blender scripts for plants: trunks, crowns of leaf cards, export with LODs.

A crown is made of clumps. Every clump has a dark core and square cards around it, cut out by
assets/textures/foliage/leaf_cards.png (UVMap: atlas, Mask: leaves). The normals of the cards come from the
volume of the crown, so it is lit softly and does not look spiky. Bark stays faceted.
Near models have two materials (bark, leaves). Far models have only the leaf one: every surface is a draw call.
Vertex color: RGB is the shade, alpha is how much the wind moves the point (shaders/leaf_cards.gdshader).
"""

import math
import os

import bpy
from mathutils import Vector

from polyaris_kit import GRID, MARGIN, MODELS_DIR, UP, Builder, create_material, create_object, rng

# (row, column) in the atlas, see tools/atlas/polyaris_atlas_v2.py.
WOOD, BARK_LIGHT = (0, 3), (4, 7)
FOLIAGE_DARK, FOLIAGE, LEAF_OLIVE, MOSS = (1, 0), (1, 1), (5, 1), (5, 4)

BARK, LEAVES = 0, 1
LEAF_GAIN = 2.6              # "gain" in assets/models/plants/plant_leaves.tres
NORMAL_LAYER = "PlantNormal"

SPRAYS = ((0.0, 0.5), (0.5, 0.5), (0.0, 0.0))       # lower left corners of the tiles in leaf_cards.png
DENSE = (0.5, 0.0)
WHITE = (0.99, 0.01)         # the white corner of the dense tile


class PlantBuilder(Builder):
    """bark_tint colors the atlas cell bark_cell. mask holds the leaf UVs of the next face, None means no cut-out."""

    def __init__(self, bark_tint, bark_cell=BARK_LIGHT, one_surface=False):
        super().__init__()
        self.bark_tint, self.bark_cell = Vector(bark_tint), bark_cell
        self.one_surface = one_surface
        self.normal = self.bm.loops.layers.float_vector.new(NORMAL_LAYER)
        self.leaf_uv = self.bm.loops.layers.uv.new("Mask")
        self.mask = None

    def add(self, points, colors, normals, cell, strokes, material):
        """Adds a face as it is. normals=None gives a flat facet."""
        face = self.bm.faces.new([self.bm.verts.new(p) for p in points])
        face.normal_update()
        face.material_index = material
        for i, loop in enumerate(face.loops):
            loop[self.color] = colors[i]
            loop[self.normal] = normals[i] if normals else face.normal
        self.map_face(face, cell, Vector(strokes))

    def map_face(self, face, cell, strokes):
        super().map_face(face, cell, strokes)
        for i, loop in enumerate(face.loops):
            loop[self.leaf_uv].uv = self.mask[i] if self.mask else WHITE

    def bark(self, path, radii, sides, tints=(1.0, 0.7), roots=0.0):
        """A trunk or a branch. Strokes run on from ring to ring (mirrored at the rings), so no seam is visible."""
        path = [Vector(p) for p in path]
        gain = LEAF_GAIN if self.one_surface else 1.0
        turn = rng.uniform(0, math.tau)
        facets = [rng.uniform(0.8, 1.0) for _ in range(sides)]
        uneven = [rng.uniform(0.9, 1.1) for _ in range(sides)]
        rings, shades = [], []
        side = (path[1] - path[0]).cross(Vector((0.31, 0.95, 0.0))).normalized()
        for i, point in enumerate(path):
            axis = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            side = (side - axis * side.dot(axis)).normalized()      # carried along, so the limb does not twist
            other = axis.cross(side)
            ring = []
            for k in range(sides):
                angle = turn + k * math.tau / sides
                ridge = 1.0 + roots * (k % 2) * (1.0 if i == 0 else 0.6 if i == 1 else 0.15 if i == 2 else 0.0)
                radius = radii[i] * ridge * uneven[k] * rng.uniform(0.97, 1.03)
                ring.append(point + (side * math.cos(angle) + other * math.sin(angle)) * radius)
            rings.append(ring)
            shades.append((tints[0] + (tints[1] - tints[0]) * i / (len(path) - 1)) / gain)
        half = (sides + 1) // 2
        self.mask = None
        for i in range(len(path) - 1):
            for k in range(sides):
                j = (k + 1) % sides
                points = [rings[i][k], rings[i][j], rings[i + 1][j], rings[i + 1][k]]
                colors = [(*(self.bark_tint * s * facets[k]), 0.0) for s in (shades[i], shades[i], shades[i + 1], shades[i + 1])]
                self.add(points, colors, None, self.bark_cell, path[i + 1] - path[i],
                         LEAVES if self.one_surface else BARK)
                # Its own UV instead of the random one: around the limb and back, up the ring and down the next.
                self.bm.faces.ensure_lookup_table()
                u = [1 - abs(1 - c / half) for c in (k, k + 1, k + 1, k)]
                v = [(i + d) % 2 for d in (0, 0, 1, 1)]
                for loop, a, c in zip(self.bm.faces[-1].loops, u, v):
                    a, c = (MARGIN + t * (1 - 2 * MARGIN) for t in (a, c))
                    loop[self.uv].uv = ((self.bark_cell[1] + a) / GRID, 1 - (self.bark_cell[0] + 1 - c) / GRID)


def direction():
    z, angle = rng.uniform(-1, 1), rng.uniform(0, math.tau)
    r = math.sqrt(1 - z * z)
    return Vector((r * math.cos(angle), r * math.sin(angle), z))


def scaled(a, b):
    return Vector((a[0] * b[0], a[1] * b[1], a[2] * b[2]))


class Crown:
    """clumps: [(center, half size)]. The tints go from sun (tops) to deep (undersides); light and dark are atlas cells."""

    def __init__(self, clumps, sun, deep, light=FOLIAGE, dark=MOSS):
        self.clumps = [(Vector(c), Vector(s)) for c, s in clumps]
        self.sun, self.deep = Vector(sun), Vector(deep)
        self.light, self.dark = light, dark
        self.low = min(c.z - s.z for c, s in self.clumps)
        self.high = max(c.z + s.z for c, s in self.clumps)
        total = sum(s.x * s.y for _, s in self.clumps)
        self.middle = sum((c * (s.x * s.y / total) for c, s in self.clumps), Vector())

    def paint(self, point, up, shade, sway):
        """From deep green below and inside to warm yellow-green on the tops; up is the height in the clump."""
        height = min(max((point.z - self.low) / (self.high - self.low), 0.0), 1.0)
        light = min(max(0.62 * (up * 0.5 + 0.5) + 0.38 * height, 0.0), 1.0) ** 1.15
        color = self.deep.lerp(self.sun, light) * shade
        return (*(min(c, 1.0) for c in color), sway)

    def light_normal(self, point, outward):
        """Normals of the whole crown, not of single leaves: the tree is lit as one soft volume."""
        return (outward * 0.65 + (point - self.middle).normalized() * 0.35 + UP * 0.3).normalized()

    def hidden(self, point, own):
        for i, (center, size) in enumerate(self.clumps):
            d = point - center
            if i != own and (d.x / size.x) ** 2 + (d.y / size.y) ** 2 + (d.z / size.z) ** 2 < 0.55:
                return True
        return False

    def cores(self, b, reach, shade, fine=False):
        """Solid dark clumps behind the cards, so the sky does not shine through the whole crown."""
        x, y = DENSE
        b.mask = [(x + 0.03, y + 0.06), (x + 0.45, y + 0.10), (x + 0.22, y + 0.45)]
        if fine:
            self.icosahedrons(b, reach, shade)
        else:
            self.octahedrons(b, reach, shade)
        b.mask = None

    def icosahedrons(self, b, reach, shade):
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

    def octahedrons(self, b, reach, shade):
        """Cores for the far models: 8 triangles instead of 20, the rest of the budget goes to the leaves."""
        for center, size in self.clumps:
            for sx in (-1, 1):
                for sy in (-1, 1):
                    for sz in (-1, 1):
                        corners = [Vector((sx, 0, 0)), Vector((0, sy, 0)), Vector((0, 0, sz))]
                        if sx * sy * sz < 0:
                            corners.reverse()
                        points = [center + scaled(c, size) * reach for c in corners]
                        b.add(points, [self.paint(p, c.z, shade, 0.35) for p, c in zip(points, corners)],
                              [self.light_normal(p, c) for p, c in zip(points, corners)], self.dark, UP, LEAVES)

    def cards(self, b, count, size, edge_share, upright=0.0, stretch=1.0):
        """Square cards with a spray of leaves, two triangles each.

        Most lie on the clump and face outward; edge_share of them stand out from it and make a soft outline.
        size is one number or a list with one per clump. upright turns the cards toward the vertical,
        stretch makes them longer in that direction.
        """
        sizes = size if isinstance(size, list) else [size] * len(self.clumps)
        areas = [s.x * s.y + s.x * s.z + s.y * s.z for _, s in self.clumps]
        given = 0
        for i, (center, half_size) in enumerate(self.clumps):
            target = round(count * sum(areas[:i + 1]) / sum(areas))
            quota, given = target - given, target
            spin = rng.uniform(0, math.tau)
            tries = [self.spread(n, quota, spin) for n in range(quota)]
            for n, out in enumerate(tries):
                standing = (n * 0.618) % 1.0 < edge_share
                for _ in range(10):
                    root = center + scaled(out, half_size) * (rng.uniform(0.84, 1.08) if standing else rng.uniform(0.70, 0.90))
                    if not self.hidden(root, i):
                        break
                    out = direction()       # inside a neighbour: nobody would see it
                facing = direction()
                if standing:
                    facing -= out * facing.dot(out) * 0.85
                else:
                    facing = out + facing * 0.45
                facing.z /= 1.0 + upright       # a card that faces the sky cannot stand upright
                facing.normalize()
                along = direction() + UP * upright
                along = (along - facing * along.dot(facing)).normalized()
                across = facing.cross(along)
                half = sizes[i] * rng.uniform(0.38, 0.58)
                corners = [root + (along * (p * stretch) + across * q) * half for p, q in ((-1, -1), (-1, 1), (1, 1), (1, -1))]
                x, y = rng.choice(SPRAYS)
                b.mask = [(x + u * 0.5, y + v * 0.5) for u, v in ((0, 0), (1, 0), (1, 1), (0, 1))]
                shade = rng.uniform(0.84, 1.0) * (1.0 if standing else 0.94)
                colors, normals = [], []
                for corner in corners:
                    d = corner - center
                    local = Vector((d.x / half_size.x, d.y / half_size.y, d.z / half_size.z))
                    colors.append(self.paint(corner, max(min(local.z, 1.0), -1.0), shade, 0.7))
                    normals.append(self.light_normal(corner, (d.normalized() + out).normalized()))
                b.add(corners, colors, normals, self.light, along, LEAVES)
        b.mask = None

    @staticmethod
    def spread(n, count, spin):
        """Even directions on a sphere, fewer from below."""
        z = 1.0 - 1.8 * (n + 0.5) / count
        r, angle = math.sqrt(max(1 - z * z, 0.0)), spin + n * 2.39996
        return (Vector((r * math.cos(angle), r * math.sin(angle), z)) + direction() * 0.15).normalized()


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
