"""The random draws of the decision model, made once (DESIGN.md §5.2, D5, D7).

Every meeting, evidence set and check reads the same 10,000 draws from numpy's
default generator, with fixed seeds: the criterion weights (a flat Dirichlet,
and the hypercube and level-by-level variants), the source weights (a sorted
Dirichlet) and the leaning values (uniform).

The draws are stored in analysis/draws/ in the data folder, with the SHA-256 of
each array's content. `python -m analysis.cli draws` writes them once and
refuses if they exist.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import config

FOLDER = Path("analysis") / "draws"
NPZ, CSV, MANIFEST, SUMS = "draws.npz", "criterion_weights.csv", "manifest.json", "SHA256SUMS"
ARRAYS = ("criterion_weights", "hypercube", "level_by_level", "source_weights", "leaning")


@dataclass
class Draws:
    criterion_weights: np.ndarray     # (N, 15), config.CRITERION_ORDER
    hypercube: np.ndarray             # (N, 15)
    level_by_level: np.ndarray        # (N, 15)
    source_weights: np.ndarray        # (N, 7), by rank: column 0 is rank 1
    leaning: np.ndarray               # (N,)

    @property
    def n(self) -> int:
        return len(self.criterion_weights)

    def source_by_type(self, types: tuple[str, ...]) -> np.ndarray:
        """(N, len(types)): the source weight of each type, by its rank."""
        return self.source_weights[:, [config.SOURCE_RANK.index(t) for t in types]]


def generate(n: int = config.N_DRAWS) -> Draws:
    k = len(config.CRITERION_ORDER)
    criterion = np.random.default_rng(config.SEED_CRITERION_WEIGHTS).dirichlet(np.ones(k), n)
    hypercube = np.random.default_rng(config.SEED_CRITERION_WEIGHTS).random((n, k))

    g = np.random.default_rng(config.SEED_CRITERION_WEIGHTS)
    pillars = g.dirichlet(np.ones(len(config.PILLARS)), n)
    level = np.empty((n, k))
    for p, (name, members) in enumerate(config.PILLARS.items()):
        within = g.dirichlet(np.ones(len(members)), n)
        for j, crit in enumerate(members):
            level[:, config.CRITERION_ORDER.index(crit)] = pillars[:, p] * within[:, j]

    source = np.random.default_rng(config.SEED_SOURCE_WEIGHTS).dirichlet(np.ones(len(config.SOURCE_RANK)), n)
    source = -np.sort(-source, axis=1)
    leaning = np.random.default_rng(config.SEED_LEANING).random(n)
    return Draws(criterion, hypercube, level, source, leaning)


def rank_order_centroid(k: int) -> np.ndarray:
    """(1/k) Σ_{j=r..k} 1/j for rank r: the expected sorted flat-Dirichlet weights."""
    return np.array([sum(1 / j for j in range(r, k + 1)) / k for r in range(1, k + 1)])


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def content_hashes(d: Draws) -> dict[str, dict]:
    """Per array: the SHA-256 of its raw bytes (C order, little-endian), dtype and shape."""
    out = {}
    for a in ARRAYS:
        x = np.ascontiguousarray(getattr(d, a), dtype="<f8")
        out[a] = {"sha256": hashlib.sha256(x.tobytes()).hexdigest(), "dtype": "float64 (<f8)",
                  "shape": list(x.shape)}
    return out


def add_content_hashes(root: Path) -> dict[str, dict]:
    """Record the content hashes in an existing manifest (draws made before
    they were recorded); the data files are not touched."""
    path = root / FOLDER / MANIFEST
    manifest = json.loads(path.read_text(encoding="utf-8"))
    hashes = content_hashes(load(root))
    if "arrays" in manifest and manifest["arrays"] != hashes:
        raise ValueError("the manifest's content hashes differ from the stored arrays")
    manifest["arrays"] = hashes
    path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return hashes


def write(root: Path, d: Draws, provenance: dict) -> dict[str, str]:
    """Write the files once; refuse if any exists. Returns their SHA-256."""
    folder = root / FOLDER
    paths = [folder / x for x in (NPZ, CSV, MANIFEST, SUMS)]
    existing = [p.name for p in paths if p.exists()]
    if existing:
        raise FileExistsError(f"the draws exist ({', '.join(existing)}): they are made once, never regenerated")
    folder.mkdir(parents=True, exist_ok=True)
    np.savez(folder / NPZ, **{a: getattr(d, a) for a in ARRAYS})
    with open(folder / CSV, "w", encoding="utf-8", newline="") as fh:
        fh.write(",".join(config.CRITERION_ORDER) + "\n")
        for row in d.criterion_weights:
            fh.write(",".join(repr(float(x)) for x in row) + "\n")
    digests = {NPZ: sha256(folder / NPZ), CSV: sha256(folder / CSV)}
    manifest = {"n": d.n, "generator": "numpy.random.default_rng (PCG64)", "numpy": np.__version__,
                "seeds": {"criterion_weights": config.SEED_CRITERION_WEIGHTS,
                          "hypercube": config.SEED_CRITERION_WEIGHTS,
                          "level_by_level": config.SEED_CRITERION_WEIGHTS,
                          "source_weights": config.SEED_SOURCE_WEIGHTS, "leaning": config.SEED_LEANING},
                "criterion_order": list(config.CRITERION_ORDER),
                "pillars": {k: list(v) for k, v in config.PILLARS.items()},
                "source_weights": "by rank, column 0 = rank 1", "sha256": digests,
                "arrays": content_hashes(d), **provenance}
    (folder / MANIFEST).write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    (folder / SUMS).write_text("".join(f"{h}  {name}\n" for name, h in digests.items()), encoding="utf-8")
    return digests


def load(root: Path) -> Draws:
    """The stored draws, refused if a file differs from its SHA-256."""
    folder = root / FOLDER
    for line in (folder / SUMS).read_text(encoding="utf-8").splitlines():
        digest, name = line.split(maxsplit=1)
        if sha256(folder / name) != digest:
            raise ValueError(f"{name} differs from its SHA-256")
    with np.load(folder / NPZ) as z:
        d = Draws(**{a: z[a] for a in ARRAYS})
    manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    if "arrays" in manifest and manifest["arrays"] != content_hashes(d):
        raise ValueError("an array differs from its content hash in the manifest")
    return d
