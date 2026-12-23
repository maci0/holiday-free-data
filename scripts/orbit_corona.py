"""Trace the solar magnetic field and bake its white-light corona for the eclipse.

    uv run --no-project --with numpy --with pillow python scripts/orbit_corona.py

Electrons follow the field, so thousands of field lines projected on the sky give the streamers,
arches and polar plumes. The map is relative brightness with the mean radial fall-off removed;
shaders/eclipse.osl restores that from the Baumbach formula.
"""

from pathlib import Path

import numpy as np
from PIL import Image

OUTPUT = Path(__file__).resolve().parents[1] / "art/film-assets/orbit/corona.png"
SIZE = 2048
REACH = 4.5  # solar radii from the centre to the edge of the map
SOURCE_SURFACE = 2.1  # beyond this radius the wind draws the field out radially


def sphere(rng: np.random.Generator, count: int) -> np.ndarray:
    points = rng.normal(size=(count, 3))
    return points / np.linalg.norm(points, axis=1, keepdims=True)


def poles(rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Buried charges: a tilted dipole, broad uneven regions, two active belts and weak network."""
    places, charges = [np.array([(.14, .10, .47), (-.14, -.10, -.47)])], [np.array([1.25, -1.25])]
    broad = rng.normal(0, .27, 14)
    places.append(.62 * sphere(rng, 14))
    charges.append(broad - broad.mean())
    for _ in range(9):
        lat = np.radians(rng.choice((-1, 1)) * rng.uniform(9, 32))
        lon, gap = rng.uniform(0, 2 * np.pi), rng.uniform(.10, .24)
        strength = rng.uniform(.05, .22) * rng.choice((-1, 1))
        for side in (-1, 1):
            turn = lon + side * gap / 2
            places.append(.90 * np.array([[np.cos(lat) * np.cos(turn), np.cos(lat) * np.sin(turn), np.sin(lat)]]))
            charges.append(np.array([side * strength]))
    network = rng.normal(0, .018, 90)
    places.append(.93 * sphere(rng, 90))
    charges.append(network - network.mean())
    return np.concatenate(places).astype(np.float32), np.concatenate(charges).astype(np.float32)


def direction(at: np.ndarray, places: np.ndarray, charges: np.ndarray) -> np.ndarray:
    field = np.zeros_like(at)
    for place, charge in zip(places, charges, strict=True):
        away = at - place
        field += charge * away / (np.einsum("ij,ij->i", away, away) ** 1.5)[:, None]
    field /= np.linalg.norm(field, axis=1, keepdims=True) + 1e-9
    radius = np.linalg.norm(at, axis=1, keepdims=True)
    radial = at / radius
    outward = np.sign(np.einsum("ij,ij->i", field, radial))[:, None]
    blend = np.clip((radius - 1.35) / (SOURCE_SURFACE - 1.35), 0, 1)
    blend = blend * blend * (3 - 2 * blend)
    mixed = field * (1 - blend) + radial * outward * blend
    return mixed / (np.linalg.norm(mixed, axis=1, keepdims=True) + 1e-9)


def trace(seed: int, count: int) -> np.ndarray:
    """Splat one batch of field lines on the plane of the sky."""
    rng = np.random.default_rng(seed)
    places, charges = poles(np.random.default_rng(20))
    at = (1.004 * sphere(rng, count)).astype(np.float32)
    # Neighbouring footpoints share density, which gathers threads into visible bundles.
    knots = sphere(np.random.default_rng(5), 1400).astype(np.float32)
    level = np.random.default_rng(6).lognormal(0, .85, 1400).astype(np.float32)
    weight = level[np.argmax(at @ knots.T, axis=1)] * rng.lognormal(0, .55, count).astype(np.float32)
    heading = direction(at, places, charges)
    sense = np.sign(np.einsum("ij,ij->i", heading, at))[:, None]
    heading *= sense
    foot, stride = at.copy(), rng.uniform(.6, 1.1, (count, 1)).astype(np.float32)
    cells, shares = [], []
    for _ in range(1000):
        radius = np.linalg.norm(at, axis=1)
        alive = (radius > 1) & (radius < REACH * 1.45) & (weight > 0)
        if not alive.any():
            break
        at, weight, sense, heading = at[alive], weight[alive], sense[alive], heading[alive]
        foot, stride = foot[alive], stride[alive]
        step = .0060 * stride * radius[alive, None]
        # The last heading predicts the midpoint, so each step needs one field evaluation.
        ahead = sense * direction(at + .5 * step * heading, places, charges)
        # A line that reverses has met the current sheet between opposite polarities and ends there.
        weight = weight * (np.einsum("ij,ij->i", ahead, heading) > .3)
        heading = ahead
        at = at + step * heading
        u, v = (at[:, 0] / REACH + 1) * SIZE / 2 - .5, (1 - at[:, 2] / REACH) * SIZE / 2 - .5
        x, y = np.floor(u).astype(np.int32), np.floor(v).astype(np.int32)
        inside = (x >= 0) & (y >= 0) & (x < SIZE - 1) & (y < SIZE - 1)
        cell, fu, fv = (y * SIZE + x)[inside], (u - x)[inside], (v - y)[inside]
        # Thomson scattering favours electrons near the plane of the sky.
        across = at[inside, 1] / np.linalg.norm(at[inside], axis=1)
        # Lines swept far sideways border a helmet streamer, where the plasma is densest.
        swept = 1 - np.einsum("ij,ij->i", foot, at)[inside] / np.linalg.norm(at[inside], axis=1)
        power = weight[inside] * step[inside, 0] * (1 - .55 * across * across) * (.22 + 4.5 * swept)
        cells += [cell, cell + 1, cell + SIZE, cell + SIZE + 1]
        shares += [power * (1 - fu) * (1 - fv), power * fu * (1 - fv), power * (1 - fu) * fv, power * fu * fv]
    total = np.bincount(np.concatenate(cells), np.concatenate(shares), SIZE * SIZE)
    return total.reshape(SIZE, SIZE)


def smooth(image: np.ndarray, sigma: float) -> np.ndarray:
    """Gaussian blur through the Fourier domain."""
    f = np.fft.fftfreq(SIZE)
    filter_ = np.exp(-2 * (np.pi * sigma) ** 2 * (f[:, None] ** 2 + np.fft.rfftfreq(SIZE)[None] ** 2))
    return np.fft.irfft2(np.fft.rfft2(image) * filter_, (SIZE, SIZE))


def flatten(image: np.ndarray) -> np.ndarray:
    """Divide by the mean at each distance from the limb and compress what remains."""
    # Fewer lines cross each pixel far out, so the map softens with distance.
    axis = (np.arange(SIZE) + .5) / SIZE * 2 * REACH - REACH
    radius = np.hypot(axis[None], axis[:, None])
    near, far = smooth(image, .7), smooth(image, 2.6)
    blend = np.clip((radius - 1.2) / 2.6, 0, 1)
    image = near * (1 - blend) + far * blend
    bins = np.minimum((radius * 90).astype(int), 90 * 7)
    total = np.bincount(bins.ravel(), image.ravel())
    mean = total / np.maximum(np.bincount(bins.ravel()), 1)
    mean = np.convolve(np.pad(mean, 6, "edge"), np.ones(13) / 13, "valid")
    relative = image / (np.interp(radius * 90, np.arange(len(mean)) + .5, mean) + 1e-9)
    detail = relative / (smooth(relative, 12) + .10)
    return np.clip(np.maximum(relative, 0) ** .72 * np.maximum(detail, 0) ** .45 * .30, 0, 1)


def main() -> None:
    image = sum(trace(seed, 5000) for seed in range(14))
    Image.fromarray((flatten(np.asarray(image)) * 65535).astype(np.uint16)).save(OUTPUT)


if __name__ == "__main__":
    main()
