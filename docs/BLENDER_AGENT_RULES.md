# Polyaris — Blender Agent Rules (Valheim + Godot 4.8)

## Hard Limits (Anti-Token-Drain)
- 1 prompt = 1 asset only. Never batch biomes or full scenes.
- Max 2 edit/export iterations per asset. If blocked, report exact error and stop.
- NO subdivision surface modifiers, NO cloth/hair/fluid simulations, NO procedural node-heavy baking loops.
- Always apply Scale & Rotation before export. Origin at (0,0,0) bottom-center (ground contact).
- Forward axis compatible with Godot glTF 2.0 export; 1 material slot (`mat_polyaris_atlas`) pointing to the shared palette/atlas image.

## Aesthetic
- Low-poly Valheim-inspired faceted silhouettes + UV mapping onto the shared atlas (no per-object 4K PBR sets).
- Target triangle budgets:
  - Props / foliage cards: 80–150 tris
  - Modular architecture / trees / bridges: 250–450 tris
  - FPS viewmodel/weapon: 1500–3500 tris
  - Monsters (each): 1500–3500 tris

## Atlas Mapping Zones
- Stone / ruins: #9E9584, #5A5E52
- Terracotta / roofs: #8A4630
- Wood / bark: #463428
- Foliage: #35422E, #546243
- Bone / horns: #C8BFA8, dark fur: #232224
- Weapon metal / crystal: #8C6D3F, #3A6EE8