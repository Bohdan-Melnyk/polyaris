"""Generates the oil-brush palette atlas (8x8 cells) and its emission map.

Usage:
    python tools/atlas/polyaris_atlas_v2.py

Needs Pillow and NumPy. The output is deterministic: the same script always gives the same pixels.
The first atlas (polyaris_atlas.png, 4x4) is not touched. Its 16 colors keep their order in the
top-left quarter here, so an old model moves to this atlas by multiplying its UVs by 0.5.
"""

import os

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ATLAS_DIR = os.path.join(ROOT, "assets", "textures", "atlas")
ATLAS_PATH = os.path.join(ATLAS_DIR, "polyaris_atlas_v2.png")
EMISSION_PATH = os.path.join(ATLAS_DIR, "polyaris_atlas_v2_emission.png")

GRID = 8
CELL = 256
EMISSION_CELL = 32      # flat colors, no detail to keep
STROKES = 260
SEED = 1507
RESERVED = "FF00FF"     # loud on purpose: a wrong UV is visible at once

# (row, column) of the first cell, then the colors that follow it to the right.
PALETTE = {
    # Shared colors of the first atlas, same order.
    (0, 0): [("stone", "9E9584"), ("stone_dark", "5A5E52"), ("terracotta", "8A4630"), ("wood", "463428")],
    (1, 0): [("foliage_dark", "35422E"), ("foliage", "546243"), ("bone", "C8BFA8"), ("fur", "232224")],
    (2, 0): [("brass", "8C6D3F"), ("crystal", "3A6EE8"), ("skin", "4A3B36"), ("skin_red", "5C3A36")],
    (3, 0): [("horn", "6F6250"), ("claw", "161314"), ("eye", "F2E6B0"), ("fur_brown", "342B28")],
    # Monsters, weapons, leather.
    (0, 4): [("hide", "594847"), ("shell", "7C6664"), ("membrane", "A26E62"), ("membrane_dark", "593B3B")],
    (1, 4): [("mana_vein", "4FC3E8"), ("fur_light", "AAABA5"), ("fur_grey", "6A6C67"), ("leather_dark", "392A28")],
    (2, 4): [("steel", "404346"), ("steel_light", "777F83"), ("walnut", "775039"), ("leather", "5A3E33")],
    # Landscape props.
    (4, 0): [("limestone", "8D8276"), ("rock_grey", "74777E"), ("path", "695F54"), ("dirt_road", "C0A069"),
             ("mud", "313126"), ("snow", "C7CED1"), ("roof_tile", "BC8961"), ("bark_light", "927855")],
    (5, 0): [("leaf_oak", "4E492B"), ("leaf_olive", "786F4E"), ("grass_dry", "9A8046"), ("straw", "BA9B5F"),
             ("moss", "41492C"), ("reed", "5E634A"), ("poppy", "AA2D13"), ("cornflower", "7775A2")],
}
EMISSION = {"eye": "FF8A1E", "mana_vein": "4FC3E8"}


def rgb(code):
    return np.array([int(code[i:i + 2], 16) for i in (0, 2, 4)], dtype=float)


def cells():
    """Yields (row, column, name, hex) for every used cell."""
    for (row, column), colors in PALETTE.items():
        for offset, (name, code) in enumerate(colors):
            yield row, column + offset, name, code


def paint_cell(base, rng):
    """Layers of vertical bristle strokes around the base color; the average equals the base exactly."""
    contrast = 5.0 + 0.07 * base.mean()     # dark cells still need a visible brush mark
    ys, xs = np.mgrid[0:CELL, 0:CELL].astype(float)
    cell = np.empty((CELL, CELL, 3))
    cell[:] = base

    for _ in range(STROKES):
        cx, cy = rng.uniform(-10, CELL + 10, 2)
        half_length, half_width = rng.uniform(35, 85), rng.uniform(6, 15)
        angle = rng.normal(0, 0.22)
        reach = int(half_length + half_width) + 1
        x0, x1 = max(int(cx) - reach, 0), min(int(cx) + reach, CELL)
        y0, y1 = max(int(cy) - reach, 0), min(int(cy) + reach, CELL)
        if x0 >= x1 or y0 >= y1:
            continue

        dx, dy = xs[y0:y1, x0:x1] - cx, ys[y0:y1, x0:x1] - cy
        along = (dx * np.sin(angle) + dy * np.cos(angle)) / half_length
        across = (dx * np.cos(angle) - dy * np.sin(angle)) / half_width

        # Bristles: every lane across the stroke has its own height and its own ragged end.
        lanes = rng.normal(0, 1, 14)
        lane = np.clip((across + 1) * 0.5 * 13, 0, 13).astype(int)
        ends = 1.0 - 0.10 * np.abs(lanes)[lane]
        alpha = np.clip((1 - np.abs(across)) * 4, 0, 1) * np.clip((ends - np.abs(along)) * 7, 0, 1) * 0.85

        tone = rng.normal(0, contrast)                  # lighter or darker paint
        warmth = rng.normal(0, contrast * 0.35)         # slightly warmer or colder paint
        color = base + tone + np.array([warmth, 0, -warmth])
        paint = color + (lanes[lane] * contrast * 0.30)[..., None]
        patch = cell[y0:y1, x0:x1]
        patch += (paint - patch) * alpha[..., None]

    # Clipping moves the average of very dark cells, so the correction is repeated.
    for _ in range(8):
        cell = np.clip(cell + base - cell.mean(axis=(0, 1)), 0, 255)
    return np.rint(cell).astype(np.uint8)


def build_atlas():
    atlas = np.empty((GRID * CELL, GRID * CELL, 3), dtype=np.uint8)
    atlas[:] = rgb(RESERVED)
    for row, column, _, code in cells():
        # A seed per cell: adding a color later does not repaint the other cells.
        rng = np.random.default_rng([SEED, row, column])
        atlas[row * CELL:(row + 1) * CELL, column * CELL:(column + 1) * CELL] = paint_cell(rgb(code), rng)
    return atlas


def build_emission():
    atlas = np.zeros((GRID * EMISSION_CELL, GRID * EMISSION_CELL, 3), dtype=np.uint8)
    for row, column, name, _ in cells():
        if name in EMISSION:
            size = EMISSION_CELL
            atlas[row * size:(row + 1) * size, column * size:(column + 1) * size] = rgb(EMISSION[name])
    return atlas


def check(atlas):
    """The average of every cell must match its palette color within one step per channel."""
    used = list(cells())
    assert len({(row, column) for row, column, _, _ in used}) == len(used), "two colors share a cell"
    for row, column, name, code in used:
        cell = atlas[row * CELL:(row + 1) * CELL, column * CELL:(column + 1) * CELL]
        error = np.abs(cell.mean(axis=(0, 1)) - rgb(code)).max()
        assert error <= 1.0, f"{name}: average is off by {error:.2f}"
    print(f"{len(used)} colors, {GRID * GRID - len(used)} reserved cells, averages match")


def main():
    atlas = build_atlas()
    check(atlas)
    Image.fromarray(atlas).save(ATLAS_PATH, optimize=True)
    Image.fromarray(build_emission()).save(EMISSION_PATH, optimize=True)
    print(f"Saved {ATLAS_PATH}\nSaved {EMISSION_PATH}")


if __name__ == "__main__":
    main()
