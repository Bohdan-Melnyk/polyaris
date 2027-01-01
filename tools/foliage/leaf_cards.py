"""Paints the leaf texture for plant cards: three round sprays of leaves and one dense tile without holes.

RGB is only the shade of a leaf (the color comes from the atlas and the vertex color), alpha is the cut-out.
Layout (2x2): spray, spray / spray, dense. The dense tile has a white corner for trunks that share the material.

Usage:
    python tools/foliage/leaf_cards.py
"""

import math
import os
import random

from PIL import Image, ImageDraw

TILE = 512
SCALE = 3                    # drawn larger, then reduced: smooth edges
LEAF = 0.062                 # half length of a leaf, share of the tile
WHITE_CORNER = 24            # pixels

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PATH = os.path.join(ROOT, "assets", "textures", "foliage", "leaf_cards.png")

rng = random.Random(1507)


def leaf(draw, x, y, angle, half, shade):
    """A rounded leaf, one half a little lighter, like two strokes of a brush."""
    size = TILE * SCALE
    wide = half * rng.uniform(0.52, 0.7)
    for side, light in ((-1, 0.86), (1, 1.0)):
        points = []
        for i in range(13):
            t = i / 12
            belly = math.sin(math.pi * t ** 0.8) ** 0.8 * wide * side
            along = (t * 2 - 1) * half
            points.append(((x + along * math.cos(angle) - belly * math.sin(angle)) * size,
                           (y + along * math.sin(angle) + belly * math.cos(angle)) * size))
        v = min(shade * light, 1.0)
        draw.polygon(points, fill=(round(255 * v), round(255 * min(v * 1.01, 1.0)), round(255 * v * 0.88), 255))


def spray():
    image = Image.new("RGBA", (TILE * SCALE,) * 2, (140, 142, 120, 0))
    draw = ImageDraw.Draw(image)
    bumps = [(rng.uniform(0, math.tau), rng.uniform(0.015, 0.035)) for _ in range(3)]
    count = 270
    for i in range(count):
        # From the dark back leaves to the light front ones.
        depth = i / (count - 1)
        angle = i * 2.39996 + rng.uniform(-0.3, 0.3)
        reach = 0.37 + sum(size * math.cos((n + 2) * angle + turn) for n, (turn, size) in enumerate(bumps))
        r = reach * rng.random() ** 0.55
        x, y = 0.5 + r * math.cos(angle), 0.5 + r * math.sin(angle)
        half = LEAF * rng.uniform(0.62, 1.0)
        leaf(draw, x, y, angle + rng.gauss(0, 0.75), half, 0.58 + 0.42 * depth + rng.uniform(-0.1, 0.1))
    return image


def dense():
    image = Image.new("RGBA", (TILE * SCALE,) * 2, (110, 112, 95, 255))
    draw = ImageDraw.Draw(image)
    for i in range(1100):
        leaf(draw, rng.random(), rng.random(), rng.uniform(0, math.tau), LEAF * rng.uniform(0.7, 1.0),
             0.72 + 0.28 * i / 1100 + rng.uniform(-0.1, 0.1))
    side = WHITE_CORNER * SCALE
    draw.rectangle((TILE * SCALE - side, TILE * SCALE - side, TILE * SCALE, TILE * SCALE), fill=(255, 255, 255, 255))
    return image


sheet = Image.new("RGBA", (TILE * 2, TILE * 2))
for n, tile in enumerate((spray(), spray(), spray(), dense())):
    # Resize without premultiplied dark fringes: every layer on its own.
    channels = [c.resize((TILE, TILE), Image.LANCZOS) for c in tile.split()]
    sheet.paste(Image.merge("RGBA", channels), ((n % 2) * TILE, (n // 2) * TILE))
os.makedirs(os.path.dirname(PATH), exist_ok=True)
sheet.save(PATH, optimize=True)
alpha = sheet.crop((0, 0, TILE, TILE)).getchannel("A")
print(f"TEXTURE {sheet.size} leaves cover {sum(alpha.histogram()[128:]) / TILE ** 2:.0%} of a tile, edge box {alpha.getbbox()}")
