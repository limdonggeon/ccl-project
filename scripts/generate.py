"""Deterministic, row-major binary inputs for the current CCL implementations."""
from random import Random
from pathlib import Path


def generate(size, density, seed):
    if size <= 0 or not 0 <= density <= 1:
        raise ValueError("invalid size or density")
    rng = Random(seed)
    return [int(rng.random() < density) for _ in range(size * size)]


def cases(cfg, root):
    if cfg["patterns"]:
        w, h = 13, 11
        for name, fn in [
            ("empty", lambda x, y: 0),
            ("solid", lambda x, y: 1),
            ("corner", lambda x, y: x == 12 and y == 10),
            ("diagonal", lambda x, y: x == y),
            ("checker", lambda x, y: (x + y) % 2),
            ("columns", lambda x, y: x in (0, 12)),
            ("u_bridge", lambda x, y: x in (0, 12) or y == 10),
            ("comb", lambda x, y: x % 2 == 0 or y == 7),
            ("separated", lambda x, y: y != 5),
        ]:
            yield name, w, h, [int(fn(x, y)) for y in range(h) for x in range(w)]
        yield "max_width", 256, 11, [int(i % 256 == 255) for i in range(256 * 11)]
    for size in cfg["sizes"]:
        for density in cfg["densities"]:
            yield f"random_{size}_{density}", size, size, generate(size, density, cfg["seed"])
    if cfg["samples"]:
        from PIL import Image
        for i in (1, 2, 3):
            path = Path(root) / "datasets" / "sample" / f"sample_image{i}.gif"
            with Image.open(path) as image:
                w, h = image.size
                yield path.name, w, h, [int(v > 127) for v in image.convert("L").tobytes()]
