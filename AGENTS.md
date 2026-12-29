# AGENTS.md — Polyaris

> Markers: `DRAFT` = proposed, not yet confirmed by the developer. Treat as a working assumption, do not build large systems on it without asking.
> Longer documents live in `docs/`. Read them only when the task needs them (see section 9).

## 1. Project Overview
- **Title:** Polyaris
- **Genre:** Dark fantasy FPS, single-player, **open world**.
- **Setting:** Mediterranean / Tuscan landscape (vineyards, stone walls, olive trees, cypresses, hilltop villa), early Renaissance.
- **Mood:** Warm, sunlit pastoral daytime vs oppressive nocturnal fog and horror (Stalker-like tension).
- **Inspirations:** Stalker (tension, anomaly zones, world rules), Arc Raiders (varied weapons with attachments, energy weapons, gear-dependent carry), Witcher 3 Toussaint (pastoral look), Arma Reforger Everon (island scale, long-term).
- **Stack:** Godot 4.8 (.NET), C#, VS Code / Cline.
- **Role:** Solo developer. Prioritize maintainability, performance and clean modular code over over-engineering. The developer comes from Java/web, so explain Godot-specific idioms briefly when they differ from Java habits.

## 2. World & Lore (short)
- **Mana** permeates the world. People restore strength from it. It is **locally depletable** and regenerates slowly.
- **Magic is rare:** everyone breathes mana passively, but very few can direct it.
- **Magical Engineering:** scholars build firearm-like weapons powered by mana that let ordinary people direct it. Such weapons use far less mana than free casting and can be relatively mass-produced.
- **Era weapons** (swords, spears) are weak against monsters; this is why engineering exists.
- **Monsters** are tied to mana (some drawn to rich zones, some repelled by depleted ones). They have behavior and weaknesses (light, mana surges, sound).
- **Why the player fights:** monsters spread inland if not stopped; the source may be a curse that infects the land or the mana itself. `DRAFT`
- **World rules** (the game must not break them for convenience):
  1. Real-world logic applies where it makes sense: sound travels with delay, projectiles have finite speed.
  2. A supersonic projectile is heard before the shot itself.
  3. Quiet modes (low charge, suppressor) reduce detectability and effective range.
  4. Every shot costs mana; stronger shots cost more.
  5. Intense fighting depletes mana in the area. `DRAFT`
- Full lore: `docs/WORLD.md`.

## 3. Glossary (use these names in code)
| Concept | Code name | Notes |
| --- | --- | --- |
| Mana | `Mana` | resource, local depletion |
| Weapon definition | `WeaponData` | `Resource`, balance lives here |
| Weapon attachment | `AttachmentData` | modifies weapon stats `DRAFT` |
| Enemy definition | `EnemyData` | `Resource` |
| Mana crystal (ammo source) | `ManaCrystal` | `DRAFT` |
| Safe pocket | `SafePocket` | status unclear after the switch to open world, ask before building |

## 4. Visual Direction (Style Lock)
- **Detail level:** medium. Must have visual depth; flat, empty, detail-free scenes are unwanted.
- **Daytime:** painterly / oil-brush look. Broad brushwork feel, cohesive muted-warm palette, clean silhouettes for dark creatures against bright hills.
- **Night / weather:** muted dark minimalism ("shadows and fog"). Heavy atmospheric fog, reduced visibility, high contrast for magic impulses, lanterns, enemy eyes.
- **Budget:** low-to-moderate polygon counts are intentional. Foliage and props (vineyards, trees, rocks, walls) are modular, suited for `MultiMeshInstance3D` and distance LOD (`VisibilityRange`).

## 5. Architecture & Coding Rules (Godot 4.8 C#)
- **Data-driven:** configurable entities are Godot `Resource` classes (`WeaponData`, `EnemyData`, ...). No balance numbers hardcoded in controllers.
- **Node lookup:** use groups (`"player"`, `"enemy"`) via `GetTree().GetFirstNodeInGroup(...)`, not relative paths.
- **Decoupling:** enemy AI, projectiles and world systems must work inside streamed/chunked regions. Use signals or events, not hard references across systems.
- **Scale:** use distance-based activation/throttling for anything that exists in large numbers. Clean up with `QueueFree()`.
- **Code style:** minimal, readable C# in Godot 4 conventions. No unnecessary abstractions or singletons. External dependencies and addons only after asking.
- **Logging:** warnings and errors only where useful; no per-frame spam in `_Process` / `_PhysicsProcess`.
- **Performance:** no LINQ and no allocations in hot paths (`_Process`, `_PhysicsProcess`, per-bullet or per-enemy updates). Cache `StringName` for input actions and group names.

### Godot 4.8 C# pitfalls
- Scripts are `public partial class X : Node...`; the class name must match the file name.
- `[Export]` on public properties; custom resources need `[GlobalClass]`.
- Signals: `[Signal] public delegate void HitEventHandler(...)`, emit with `EmitSignal(SignalName.Hit, ...)`.
- Prefer `GetNode<T>()` / `GetNodeOrNull<T>()`; do not use GDScript-only or Godot 3 API. If unsure an API exists in 4.8, say so instead of guessing.
- Inside physics callbacks (`BodyEntered`, `AreaEntered`) change collision/monitoring state with `SetDeferred(...)` or `CallDeferred(...)`, not directly.
- Physics logic in `_PhysicsProcess`, use `delta`; do not move bodies from `_Process`.

### Collision layers `DRAFT` (verify against `project.godot` before using)
| Layer | Name |
| --- | --- |
| 1 | World |
| 2 | Player |
| 3 | Enemy |
| 4 | PlayerProjectile |
| 5 | EnemyProjectile |
| 6 | Interactable |
| 7 | Zone / Trigger |

Prefer a static `Layers` class with named constants over magic numbers.

## 6. Open World Rules `DRAFT`
- **Streaming:** world is split into chunk scenes loaded/unloaded by distance. Chunk size and load radius: to be decided with the developer.
- **Start small:** first playable area about 1x1 km on a hand-checked terrain. Do not design for the full island yet, but do not block it either (no global state tied to a single scene).
- **Terrain:** Terrain3D 1.1.0 addon (C# wrappers in `addons/terrain_3d/csharp/`). Editing guide: `docs/TERRAIN.md`.
- **Large-scale precision:** if the world grows beyond a few km, double-precision engine build may be needed. Do not solve now, but keep world positions in one place.
- **Navigation:** navmesh baked per chunk.
- **Time of day and weather:** one controller drives `WorldEnvironment`, sun and fog; other systems read from it.
- **Core loop:** exploration, combat, loot, crafting at engineering benches. The previous extraction/raid structure (death loses everything except safe pockets) is **not confirmed** for the open world. Ask before building death, save or inventory-loss logic.

## 7. Working Agreement with the AI Agent
- **Plan first** for any task touching more than ~3 files, adding a new system, or changing an existing public API: reply with a short plan and wait for approval.
- Small, local fixes: just do them.
- If requirements are ambiguous or conflict with this file, ask one concrete question instead of guessing.
- Prefer examples already in the repo (e.g. `WeaponData` + `WeaponController`) over inventing new patterns.
- After two failed attempts to fix the same error, stop and report what you tried.

### Guardrails
- **Do not** modify `.tscn`, `.tres`, `.csproj` or `project.godot` unless the prompt explicitly asks. If a change there is needed, describe the exact manual editor step.
- **Do not** run `git commit` or `git push`. Version control is manual.
- **Do not** refactor unrelated files or rename existing classes/exports without asking.
- Keep context narrow: read only files needed for the task.

## 8. Verification & Output Format
- After C# edits run `dotnet build` and confirm zero errors and no new warnings.
- Reply in **Ukrainian**. Code, identifiers and comments in English.
- Final summary: 3 to 5 lines (what changed, build status, required manual editor step).

## 9. Docs Index (read on demand)
- `SHORT_TERM.md` : where work stopped and the next step. Read it first; after each step rewrite it briefly (update this, not AGENTS.md).
- `GENERAL_PLAN.md` : overall plan and task statuses. Take next steps from here instead of scanning the project; update a status when it changes.
- `docs/WORLD.md` : lore, factions, monsters, mana rules. `DRAFT`
- `docs/DESIGN.md` : weapons, attachments, enemies, progression. `DRAFT`
- `docs/ARCHITECTURE.md` : folder map, key classes (one line each), collision layers, chunking plan. `DRAFT`
- `docs/DECISIONS.md` : short log of decisions and the reason for each. `DRAFT`
