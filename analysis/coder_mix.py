"""The optional coder-mix check (DESIGN.md §5.7).

At each fully double-coded meeting, the decision model runs on 1,000 codings
that mix the two human coders. Where their claims differ, one coder's claims
are taken at random, block by block; a block is the sentences joined by
overlapping claims. Everything else is as in rung 2.

Reported per meeting: the spread of the realised decision's acceptability over
the mixes, the share of mixes whose modal decision differs from rung 2, and
where rungs 2b and 3 fall in that spread.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import Mapping, Optional, Sequence

import numpy as np

from . import config
from . import decision as dm
from .draws import Draws
from .evidence import Claim
from .variants import modal


def _key(c: Claim) -> tuple:
    return (c.first, c.last, c.criterion, c.direction, c.attribution_type)


def blocks(author: Sequence[Claim], second: Sequence[Claim]) -> list[tuple[list[Claim], list[Claim]]]:
    """(author's claims, second coder's claims) per block, in document and sentence order."""
    out = []
    by_doc = defaultdict(list)
    for who, claims in ((0, author), (1, second)):
        for c in claims:
            by_doc[c.document_id].append((c.first, c.last, who, c))
    for doc in sorted(by_doc):
        items = sorted(by_doc[doc], key=lambda x: (x[0], x[1]))
        current, end = None, 0
        for first, last, who, c in items:
            if current is None or first > end:
                current = ([], [])
                out.append(current)
                end = last
            end = max(end, last)
            current[who].append(c)
    return out


def differs(block: tuple[list[Claim], list[Claim]]) -> bool:
    return Counter(map(_key, block[0])) != Counter(map(_key, block[1]))


def mixes(author: Sequence[Claim], second: Sequence[Claim], n: int, rng: np.random.Generator):
    """n mixed codings; and the number of blocks that differ."""
    bs = blocks(author, second)
    same = [c for b in bs if not differs(b) for c in b[0]]
    diff = [b for b in bs if differs(b)]
    choices = rng.integers(0, 2, size=(n, len(diff)))
    return [same + [c for b, who in zip(diff, row) for c in b[who]] for row in choices], len(diff)


def _share_at_or_below(values: np.ndarray, x: Optional[float]) -> Optional[float]:
    return None if x is None else float((values <= x + 1e-12).mean())


def run(meetings: Mapping[str, dict], d: Draws, n: int = config.CODER_MIXES,
        seed: int = config.SEED_CODER_MIX) -> dict:
    """meetings: meeting -> {"author": claims, "second": claims, "realised": decision,
    "rung3": acceptabilities or None}. Rungs 2 and 2b are the author's and the
    second coder's codings."""
    rng = np.random.default_rng(seed)
    out = {}
    for m in sorted(meetings):
        x = meetings[m]
        r = x["realised"]
        rung2 = dm.acceptability(x["author"], d)
        rung2b = dm.acceptability(x["second"], d)
        coded, n_diff = mixes(x["author"], x["second"], n, rng)
        accs = [dm.acceptability(c, d) for c in coded]
        values = np.array([a[r] for a in accs])
        rung3 = x.get("rung3")
        out[m] = {"mixes": n, "blocks_differing": n_diff,
                  "p05": float(np.percentile(values, 5)), "p95": float(np.percentile(values, 95)),
                  "share_modal_differs": float(np.mean([modal(a) != modal(rung2) for a in accs])),
                  "rung2": rung2[r], "rung2b": rung2b[r], "rung3": rung3[r] if rung3 else None,
                  "rung2b_percentile": _share_at_or_below(values, rung2b[r]),
                  "rung3_percentile": _share_at_or_below(values, rung3[r] if rung3 else None)}
    return {"seed": seed, "mixes": n, "meetings": out}
