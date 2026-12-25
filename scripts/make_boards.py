"""Procedurally generate original board textures (no third-party artwork).

Each board is a 1024px WebP of the full 8x8 grid. Re-run with:
  backend/.venv/bin/python scripts/make_boards.py
"""
from pathlib import Path
import numpy as np
from PIL import Image

OUT = Path(__file__).resolve().parent.parent / "frontend/public/boards"
N, SQ = 1024, 128


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def noise(shape, cells, rng):
    """Smooth value noise; cells=(rows, cols) sets the feature size."""
    g = rng.random((cells[0] + 1, cells[1] + 1))
    y = np.linspace(0, cells[0], shape[0], endpoint=False)
    x = np.linspace(0, cells[1], shape[1], endpoint=False)
    yi, xi = y.astype(int), x.astype(int)
    fy, fx = y - yi, x - xi
    fy, fx = (fy * fy * (3 - 2 * fy))[:, None], (fx * fx * (3 - 2 * fx))[None, :]
    a, b = g[yi][:, xi], g[yi][:, xi + 1]
    c, d = g[yi + 1][:, xi], g[yi + 1][:, xi + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def wood(rng, vertical):
    """One square of wood grain in [-1, 1]."""
    s = (SQ, SQ)
    warp = noise(s, (2, 3), rng) * 1.4 + noise(s, (1, 9), rng) * .5
    x = np.linspace(0, 1, SQ)[None, :]
    rings = np.sin((x * rng.uniform(3, 6) + warp + rng.random() * 9) * 2 * np.pi)
    fibre = noise(s, (3, 64), rng) * 2 - 1
    pores = -(noise(s, (10, 100), rng) > .86).astype(float)
    t = .42 * rings + .45 * fibre + .35 * pores + rng.uniform(-.35, .35)
    return t if vertical else t.T


def marble(rng, _):
    s = (SQ, SQ)
    t = sum(noise(s, (2 ** k, 2 ** k), rng) / 2 ** k for k in range(1, 6))
    y, x = np.mgrid[0:1:SQ * 1j, 0:1:SQ * 1j]
    vein = np.abs(np.sin((x * rng.uniform(-1, 1) + y + t * 2.2) * np.pi * 1.6))
    return -np.exp(-vein * 14) * 1.5 + (t - .5) * .9


def stone(rng, _):
    s = (SQ, SQ)
    return (noise(s, (64, 64), rng) - .5) * 1.1 + (noise(s, (6, 6), rng) - .5) * .8


def linen(rng, _):
    s = (SQ, SQ)
    return (noise(s, (4, 100), rng) - .5) + (noise(s, (100, 4), rng) - .5)


BOARDS = {  # name: (light, dark, texture, strength)
    "walnut": ("#e3c69a", "#8a5a3a", wood, 11), "maple": ("#f0dcb6", "#c08c56", wood, 9),
    "rosewood": ("#dfb990", "#6f3328", wood, 10), "ebony": ("#cdb592", "#43342c", wood, 9),
    "marble": ("#eceae4", "#7d8a86", marble, 15), "verde": ("#e6e8dc", "#3f6b57", marble, 14),
    "slate": ("#b9c1c7", "#5b6873", stone, 13), "sandstone": ("#ead9bd", "#b98d67", stone, 12),
    "canvas": ("#e8e4d8", "#7291a8", linen, 13),
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for i, (name, (light, dark, tex, k)) in enumerate(BOARDS.items()):
        rng = np.random.default_rng(100 + i)
        img = np.zeros((N, N, 3))
        for r in range(8):
            for c in range(8):
                is_light = (r + c) % 2 == 0
                t = tex(rng, is_light)[:, :, None] * k
                sq = hexc(light if is_light else dark) + t * (np.array([1, .92, .8]) if tex is wood else 1)
                sq[0, :] += 7; sq[:, 0] += 5; sq[-1, :] -= 9; sq[:, -1] -= 7  # hairline bevel
                img[r * SQ:(r + 1) * SQ, c * SQ:(c + 1) * SQ] = sq
        Image.fromarray(img.clip(0, 255).astype("uint8")).save(OUT / f"{name}.webp", quality=86, method=6)
        print(name, (OUT / f"{name}.webp").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
