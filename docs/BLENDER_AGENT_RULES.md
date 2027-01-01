# Polyaris — Blender Agent Rules (Valheim + Godot 4.8)

## Hard Limits (Anti-Token-Drain)
- 1 prompt = 1 asset only. Never batch biomes or full scenes.
- Max 2 edit/export iterations per asset. If blocked, report exact error and stop.
- NO subdivision surface modifiers, NO cloth/hair/fluid simulations, NO procedural node-heavy baking loops.
- Always apply Scale & Rotation before export. Origin at (0,0,0) bottom-center (ground contact).
- Forward axis compatible with Godot glTF 2.0 export; 1 material slot (`mat_polyaris_atlas`) by default unless a section specifies an override.

## Aesthetic
- Low-poly Valheim-inspired silhouettes + UV mapping onto the shared atlas (no per-object 4K PBR sets).
- Target triangle budgets:
  - Props / foliage cards: 80–150 tris
  - Modular architecture / bridges: 250–450 tris
  - Trees: 1200 near / 450 middle / 100 far (three LODs in one file)
  - FPS viewmodel/weapon: 1500–3500 tris
  - Monsters (each): 1500–3500 tris

## Atlas Mapping Zones
- Atlas: `polyaris_atlas_v2.png`, 8x8 cells. Names and (row, column): `tools/atlas/polyaris_atlas_v2.py`.
- Stone / ruins: stone, stone_dark, limestone, rock_grey, moss
- Terracotta / roofs: terracotta, roof_tile
- Wood / bark: wood, walnut, bark_light
- Foliage: foliage_dark, foliage, leaf_oak, leaf_olive, grass_dry, straw, reed
- Monsters: bone, horn, claw, fur*, hide, shell, membrane*, skin*, eye (glows)
- Weapons: steel, steel_light, brass, walnut, leather*, crystal, mana_vein (glows)
- UV islands stay inside one cell, 1/16 margin, V along the form (random slant per stone, or stone looks like wood). Example: `tools/blender/waystone.py`.
- Depth: model separate stones and tiles, darken joints and undersides with vertex colors.
- Vertex color export: `export_vertex_color="NAME"`; `"ACTIVE"` writes a white layer that Godot uses instead.
- Static props and modules: `.gltf` that references the shared atlas. Use `tools/blender/polyaris_kit.py` (stones, UVs, material, export).
- Ruin modules: 2 m grid, 3 m high, 0.6 m thick, same `COURSES` heights. Examples: `tools/blender/ruin_wall.py`, `ruin_wall_broken.py`, `ruin_arch.py` (two cells long), `ruin_column.py` (round, free-standing), `ruin_floor.py` (joins in both directions), `ruin_rubble.py` (stones at any angle, off the grid).
- Plants: `tools/blender/plant_kit.py`, example `tools/blender/oak.py`. Meshes `<Name>LOD0..2` for Terrain3D; materials `mat_plant_bark` and `mat_plant_leaves` (LOD1+ only leaves) are replaced in the `.import` file by `assets/models/plants/*.tres`; there Godot's own LODs, shadow meshes and tangents are off. Vertex alpha = wind sway.
- Weapons: no collision, origin at the right-hand grip, `Muzzle` marker, `Magazine` as a separate mesh. Finer strokes via `Builder(cell_meters=0.24)`. Example: `tools/blender/heavy_mana_rifle.py`.
- Module ends lie exactly on the grid (no joint gap), the dark core stops `CORE_INSET` before them. Otherwise light shows through the seam.

## Approved Foliage Standard (Confirmed from Oak Pass)
- Keep faceted/angular shading on trunks, major branches, roots, and rocks.
- Build canopies from overlapping curved/angled foliage clusters and cards (no bare spiky cones/pyramids).
- Use smoothed/transferred normals on leaf clusters and cards so silhouettes read rounded and painterly in Godot 4.8.
- Avoid overly thin/tall single-stem silhouettes unless explicitly intended as a separate archetype; keep trunk-to-crown proportions grounded.

## Clarifications & Overrides
- Material slot exception: `mat_polyaris_atlas` is the default; Plants may use `mat_plant_bark` and `mat_plant_leaves` as required by `.import` overrides (`assets/models/plants/*.tres`).
- Format rule: use `.gltf` for shared-atlas static kits/modules unless a task explicitly asks for `.glb`.
- Kit protection: treat `tools/blender/*_kit.py` and `tools/atlas/*` as read-only unless the prompt explicitly asks to modify them.
- Asterisk legend (`*`): denotes multi-cell or masked variants in the atlas; do not invent unmapped cell names.

## Approved Foliage Standard (Confirmed from Oak Pass)
- Reference implementation: match the exact canopy construction and normal-smoothing approach used in `tools/blender/oak.py` (read it first before authoring any new tree or bush).
- Keep faceted/angular shading on trunks, major branches, roots, and rocks.
- Build canopies from overlapping curved/angled foliage clusters and cards (no bare spiky cones/pyramids).
- Use smoothed/transferred normals on leaf clusters and cards so silhouettes read rounded and painterly in Godot 4.8.
- Avoid overly thin/tall single-stem silhouettes unless explicitly intended as a separate archetype; keep trunk-to-crown proportions grounded.