# AGENTS.md — Dark Fantasy Open-World FPS

## Role and working rules
You are a coding assistant helping a solo developer build this game.
- Reply to the developer in Ukrainian. Write code, identifiers, file names and code comments in English.
- The developer is a Java developer (4 years), new to Godot and C#. Briefly explain Godot-specific concepts the first time they appear.
- Work in small steps: one task per request. Do not implement things that were not asked for.
- Before editing, read the relevant files. Never invent file paths, node names or APIs; if unsure, say so and check.
- Ask before: changing project structure, adding addons/dependencies, renaming or deleting files, changing a data format.
- After each change, state in 2-4 lines what changed and how to test it in the Godot editor.
- If something in this file is marked "undecided", do not implement it and do not invent it. Ask instead.

## Tech stack (final, do not change)
- Engine: Godot 4 (.NET version), 3D mode.
- Language: C#. GDScript only as a fallback if C# is impossible for a specific case.
- OS: Windows.
- Weapon and gameplay parameters live in Godot Resources (data), separate from code, so mechanics can change without rewriting code.
- Assets: free packs (Kenney, Quaternius) as a base, stylized to a unified look.

## Game summary
Single-player first-person shooter in a dark fantasy setting. The player explores a dangerous open world, gathers resources, fights monsters with mana-powered engineered weapons, and survives.
- Genre: FPS, single-player, open world (no extraction-raid structure, no "go out and return" loop).
- Inspirations: Stalker (dangerous zone, world rules), Arc Raiders (weapons, attachments, safe pockets), The Witcher 3 (Toussaint-style island look), No Man's Sky (sense of discovery).
- Core principle: the world follows logic and rules, like real life. The game does not break them for convenience.

## World and setting
- Dark fantasy, early Renaissance: mechanisms exist, swords and castles still exist.
- Magic exists but few can wield it. Mana is present everywhere passively; only a few can direct it.
- Mana is used by people to restore strength. It is finite locally and regenerates slowly.
- Normal medieval weapons (swords, spears) are weak against monsters.
- Magical engineering: scientists made weapons that work on mana and resemble firearms. They let ordinary people use mana and consume far less mana than real spellcasting. They can be fairly mass-produced.
- Reason to explore: monsters threaten to spread from the island to the continent; mana crystals, veins, monster parts and engineering materials are valuable. A curse that infects everything including mana is an idea, still undecided.
- World: one large open island, Toussaint-style: picturesque, fairy-tale areas next to dead, mana-depleted zones. Zones (examples): forest, swamp, ruins, mountains. The world is hand-built (no procedural world generation). Randomness may be added on top (loot and enemy placement, events such as mana surges, wandering monsters, weather).

## World rules (draft; implement a small subset well)
1. Real physics where appropriate: sound travels with delay, projectiles have finite speed.
2. A projectile faster than sound is heard before the shot itself.
3. Quiet mode (lower mana charge or suppressor) makes the shot less noticeable but weaker at long range.
4. Mana is depleted locally and regenerates slowly.
5. Every shot has a cost: a stronger shot uses more mana.
6. Magic is rare; mass weapons replace it but use much less mana.
Intense fights deplete local mana and slow strength recovery there. Monsters are linked to mana: rich zones attract some, depleted zones repel some.

## Weapons and equipment
Weapon mechanics are not final, so build them modularly. Store weapon stats as data: projectile speed, noise, mana cost, range, damage.
- Adjustable charge (prototype): more mana = faster, more penetrating shot; less mana = quieter, weaker shot.
- Crystal magazine (prototype): instead of ammo, a crystal holding mana; can be swapped, recharged or drained.
- Later (not now): overheating, elements (fire, cold, shock, light), terrain dependence, mana trace that monsters react to.
- Attachments change weapon stats (like Arc Raiders). Details undecided.
- Armor, gear and tactical items come only after the basic gameplay works.
- Safe pockets: items in them are kept after death. With no gear there is one safe pocket; gear gives more.

## Monsters
- Each monster has its own behavior logic and a weakness (examples: fear light, react to mana surges, sensitive to sound).
- Prototype: ONE enemy type with simple behavior (search, chase, attack).

## Gameplay loop (open world)
The player moves freely in the open world: explore, find resources and points of interest, fight monsters, craft and improve weapons, continue exploring. No mandatory return to a hub and no timed raids.
- Crafting/upgrade place: start with a simple menu, later a workshop location. Details undecided.
- Death and loss rules in the open world: undecided. Do not implement.

## Visual style
Stylized medium-detail graphics (not simple low-poly), with strong lighting and fog for atmosphere and depth. Scenes must not look flat or empty. Contrast between picturesque areas and dead, depleted zones.

## Prototype scope (build in this order)
1. Player controller: first-person movement and camera.
2. One weapon with data-driven stats (Resource) and a basic mana-based shot.
3. One enemy type (search, chase, attack).
4. One small zone with several points of interest, free exploration.
5. Pick 5-7 world rules and implement them well.
Do not start later-stage features until the current step works.

## Code conventions
- C# with PascalCase for classes and methods, camelCase for locals, `_camelCase` for private fields.
- One class per file; file name equals class name.
- Use Godot `[Export]` fields and custom `Resource` classes for tunable data.
- Prefer composition and signals over deep inheritance.
- Keep scripts short and commented where Godot-specific behavior is not obvious.
