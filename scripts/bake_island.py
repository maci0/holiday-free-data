# /// script
# requires-python = ">=3.12"
# dependencies = ["numba", "numpy", "pillow", "scipy"]
# ///
"""Erode the resort island and store it as a 16-bit height map in centimetres above -100 m.

Run ``uv run scripts/bake_island.py``. The film scenes read the result and never import this file.
Row 0 is north. The map spans SPAN metres with the island centred, and the resort bay faces south.
"""

from pathlib import Path

import numpy as np
from numba import njit
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, zoom

OUT = Path(__file__).resolve().parents[1] / "art/film-assets/aircraft/island_height.png"
SPAN = 4200.
SIZE = 1536


def fractal(shape: int, cells: float, octaves: int, seed: int, gain: float = .5) -> np.ndarray:
    """Smooth value noise in roughly -1..1; ``cells`` is the coarsest feature count across the map."""
    rng = np.random.default_rng(seed)
    total, weight, amount = np.zeros((shape, shape)), 0., 1.
    for _ in range(octaves):
        n = round(cells) + 3
        layer = zoom(rng.normal(size=(n, n)), shape / (n - 3), order=3)[:shape, :shape]
        total += amount * layer
        weight += amount
        amount, cells = amount * gain, cells * 2
    return total / weight / .75


@njit(cache=True)
def carve(h, uplift, land, dx, dt, k, m, creep, steps, seed):
    """Implicit stream-power erosion (Braun and Willett) with the sea as base level.

    creep is hillslope diffusion in square metres a step. It rounds the ridges and sets how far apart valleys form.
    """
    rows, cols = h.shape
    n = rows * cols
    np.random.seed(seed)
    receiver = np.empty(n, np.int64)
    length = np.empty(n)
    for _ in range(steps):
        for i in range(n):
            r, c = i // cols, i % cols
            receiver[i], length[i] = i, dx
            if not land[r, c]:
                continue
            best = 0.
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    a, b = r + dr, c + dc
                    if a < 0 or b < 0 or a >= rows or b >= cols:
                        continue
                    d = dx * (1.41421356 if dr and dc else 1.)
                    # Jitter breaks the eight-way grid pattern in the valleys.
                    slope = (h[r, c] - h[a, b]) / d * (1 + .35 * np.random.random())
                    if slope > best:
                        best, receiver[i], length[i] = slope, a * cols + b, d
        order = np.argsort(h.ravel())
        area = np.full(n, dx * dx)
        for j in range(n - 1, -1, -1):
            i = order[j]
            if receiver[i] != i:
                area[receiver[i]] += area[i]
        flat = h.ravel()
        for j in range(n):
            i = order[j]
            r, c = i // cols, i % cols
            if not land[r, c]:
                continue
            f = k * area[i] ** m * dt / length[i] if receiver[i] != i else 0.
            flat[i] = (flat[i] + dt * uplift[r, c] + f * flat[receiver[i]]) / (1 + f)
        h = flat.reshape(rows, cols).copy()
        for r in range(1, rows - 1):
            for c in range(1, cols - 1):
                if land[r, c]:
                    around = flat[(r - 1) * cols + c] + flat[(r + 1) * cols + c] + flat[r * cols + c - 1] + flat[r * cols + c + 1]
                    h[r, c] += creep / (dx * dx) * (around - 4 * flat[r * cols + c])
    return h


def smoothstep(value: np.ndarray, low: float, high: float) -> np.ndarray:
    t = np.clip((value - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def shape(size: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Signed distance to the shoreline in metres, positive inland, with map coordinates."""
    axis = (np.arange(size) + .5) / size * SPAN - SPAN / 2
    x, y = np.meshgrid(axis, -axis)
    a = np.arctan2(y / 820, x / 1240)
    r = np.hypot(x / 1240, y / 820)
    edge = .98 + .10 * np.sin(2 * a + .6) + .07 * np.sin(3 * a - 1.) + .05 * np.sin(5 * a + 2)
    # Headlands and coves everywhere except along the resort beach.
    wild = smoothstep(np.abs(a + pi_half), .55, 1.05)
    edge += (fractal(size, 5, 6, 3, .55) * .20 + .10 * fractal(size, 14, 4, 6)) * wild
    # The resort bay is a shallow bite between two headlands.
    edge -= .17 * np.exp(-((a + pi_half - .08) / .46) ** 4)
    land = r < edge
    metres = SPAN / size
    return (distance_transform_edt(land) - distance_transform_edt(~land)) * metres, x, y


pi_half = np.pi / 2


def bake() -> None:
    coarse = SIZE // 2
    inland, x, y = shape(coarse)
    land = inland > 0
    # Uplift peaks along a curved crater rim north of the coastal plain.
    ridge = np.exp(-((y - 190 - 90 * np.sin(x / 420)) / 250) ** 2) * np.exp(-(np.abs(x + 90) / 900) ** 3)
    spur = np.exp(-((x - 620) / 170) ** 2 - ((y - 40) / 260) ** 2) + .8 * np.exp(-((x + 760) / 190) ** 2 - ((y - 60) / 280) ** 2)
    bay = np.exp(-((x - 60) / 640) ** 4) * smoothstep(-y, 120, 420)
    uplift = (.12 + 1.0 * ridge + .55 * spur + .10 * fractal(coarse, 9, 3, 5)) * smoothstep(inland, 0, 260) * (1 - .93 * bay)
    uplift = np.maximum(uplift, .012)
    dx = SPAN / coarse
    h = np.where(land, 2 + 6 * smoothstep(inland, 0, 200) + fractal(coarse, 40, 4, 9) * 1.5, 0.)
    h = carve(np.maximum(h, 0) * land, uplift, land, dx, 1., .0105, .46, 2.6, 190, 1)
    h *= 430 / h.max()
    h = zoom(h, 2, order=1)
    inland, x, y = shape(SIZE)
    land = inland > 0
    # A few steps on the fine grid cut the smaller gullies.
    h = np.maximum(h + fractal(SIZE, 170, 4, 12) * 2.6 * smoothstep(h, 12, 90), 0) * land
    h = carve(h, np.zeros_like(h), land, SPAN / SIZE, 1., .0040, .46, .25, 14, 2)
    h = gaussian_filter(h, .7)
    # Coastal plain and beach: sand rises about 1 in 11 to a berm, then the plain takes over.
    plain = 3.2 + 2.4 * fractal(SIZE, 26, 4, 15) * smoothstep(inland, 40, 120) + inland * .012
    bay = np.exp(-((x - 60) / 700) ** 4) * smoothstep(-y, 180, 380)
    h = np.where(land, h * (1 - bay) + bay * np.maximum(plain, .25 * h), 0)
    beach = np.clip(inland, 0, None) * .085
    h = np.where(land, np.minimum(h + .4, beach + smoothstep(inland, 18, 70) * h), 0)
    # Sea floor: sandy lagoon, coral heads, an uneven reef crest with a pass, then the drop-off.
    out = np.clip(-inland, 0, None)
    crest = 330 + 90 * fractal(SIZE, 9, 3, 21) + 120 * np.exp(-((x - 60) / 700) ** 2) * (y < 0)
    heads = smoothstep(fractal(SIZE, 90, 4, 22), .35, .8) * smoothstep(out, 25, 90)
    lagoon = 3.6 * smoothstep(out, 0, 130) + 1.2 * fractal(SIZE, 22, 4, 23) * smoothstep(out, 20, 120)
    lagoon = np.maximum(lagoon - heads * 2.4, .02 * out.clip(0, 20))
    gap = np.exp(-((x - 330 - .25 * y) / 60) ** 2) * (y < 0)
    reef = np.exp(-((out - crest) / 42) ** 2) * (1 - gap)
    depth = lagoon * (1 - reef) + reef * (.55 + .5 * np.abs(fractal(SIZE, 120, 3, 24)))
    drop = np.clip(out - crest - 35, 0, None)
    depth += 90 * (1 - np.exp(-drop / 170)) + smoothstep(drop, 0, 60) * 2.2 * np.abs(fractal(SIZE, 60, 4, 25))
    z = np.where(land, h, -np.clip(depth, .02, 99))
    print("peak", z.max(), "land km2", land.sum() * (SPAN / SIZE) ** 2 / 1e6)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.round((z + 100) * 100).astype(np.uint16)).save(OUT, optimize=True)
    print(OUT, OUT.stat().st_size)


if __name__ == "__main__":
    bake()
