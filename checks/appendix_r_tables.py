"""The decision-model tables of Appendix 4, read from the stored RQ2 results only
(analysis/v3/rq2/rq2.json); no new analysis.

For the eight gold meetings, rungs 2 and 3: the rank acceptabilities, the
result with equal weights and the central weights. A central weight vector
resting on fewer than 500 draws is marked and not interpreted.

    python3 checks/appendix_r_tables.py

Writes CSV and Markdown files with three decimals. Numbers only: no document is
read.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import sys
from pathlib import Path

VERSION = "v3"
ALTERNATIVES = ("cut", "hold", "hike")
RUNGS = (("2", "rung2"), ("3", "rung3"))
MIN_DRAWS = 500                   # §6.3: a central weight vector under 500 draws is not interpreted
TOLERANCE = 1e-6
UNDER = "under 500 draws"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(root: Path) -> dict:
    """rq2.json, as the last rq2_run entry of this version logged it."""
    folder = root / "analysis" / VERSION / "rq2"
    entries = [json.loads(line) for line in (root / "registry" / "registry_log.jsonl").read_text(
        encoding="utf-8").splitlines() if line.strip()]
    runs = [e for e in entries if e.get("action") == "rq2_run" and e.get("version") == VERSION]
    if not runs:
        sys.exit(f"no rq2_run entry for {VERSION}")
    if _sha(folder / "manifest.json") != runs[-1]["manifest_sha256"] or \
            _sha(folder / "rq2.json") != runs[-1]["result_sha256"]:
        sys.exit("rq2.json or its manifest differs from the rq2_run entry")
    return json.loads((folder / "rq2.json").read_text(encoding="utf-8"))


def f3(x) -> str:
    return "" if x is None else f"{x:.3f}"


def tables(j: dict) -> dict[str, tuple[list[str], list[list[str]]]]:
    rows = j["summary"]["rows"]
    meetings = [r["meeting_id"] for r in rows]
    modal = {(r["meeting_id"], rung): r[f"modal_{rung}"] for r in rows for rung, _ in RUNGS}
    criteria = None
    rank, equal, central = [], [], []
    for m in meetings:
        for rung, key in RUNGS:
            d = j[key][m]
            ra = d["rank_acceptability"]
            for k in range(3):
                total = sum(ra[a][k] for a in ALTERNATIVES)
                if abs(total - 1) > TOLERANCE:
                    sys.exit(f"{m}, rung {rung}: rank {k + 1} sums to {total}, not 1")
            rank.append([m, rung, *(f3(ra[a][k]) for a in ALTERNATIVES for k in range(3)), f3(d["tie_share"])])
            eq = d["equal_weights"]
            top = max(eq.values())
            equal.append([m, rung, *(f3(eq[a]) for a in ALTERNATIVES),
                          "|".join(a for a in ALTERNATIVES if eq[a] >= top - TOLERANCE)])
            for a in modal[(m, rung)].split("|"):
                draws, vector = d["central_draws"][a], d["central_weights"][a]
                if (draws < MIN_DRAWS) != bool(d["central_flagged"][a]):
                    sys.exit(f"{m}, rung {rung}, {a}: the stored flag disagrees with {draws} draws")
                if vector is not None:
                    criteria = criteria or list(vector)
                if draws < MIN_DRAWS or vector is None:
                    central.append([m, rung, a, f"{draws:.1f}", UNDER])
                else:
                    central.append([m, rung, a, f"{draws:.1f}", *(f3(vector[c]) for c in criteria)])
    width = 4 + len(criteria or [])
    central = [r + [""] * (width - len(r)) if r[4] == UNDER else r for r in central]
    return {
        "rank_acceptabilities": (["meeting", "rung", *(f"{a}_rank{k}" for a in ALTERNATIVES for k in (1, 2, 3)),
                                  "tie_share"], rank),
        "equal_weights": (["meeting", "rung", *(f"{a}_first_rank_share" for a in ALTERNATIVES), "first"], equal),
        "central_weights": (["meeting", "rung", "modal", "draws", *(criteria or [])], central),
    }


def markdown(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for r in rows:
        if r[4:5] == [UNDER]:
            r = r[:4] + [UNDER] + [""] * (len(header) - 5)
        lines.append("| " + " | ".join(r) + " |")
    return "\n".join(lines) + "\n"


def main() -> int:
    root = Path(os.environ.get("THESIS_DATA") or Path.home() / "thesis-data").expanduser()
    out = root / "analysis" / VERSION / "appendix_r"
    out.mkdir(parents=True, exist_ok=True)
    for name, (header, rows) in tables(load(root)).items():
        with open(out / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(header)
            w.writerows(rows)
        (out / f"{name}.md").write_text(markdown(header, rows), encoding="utf-8")
        print(f"{name}  {out / (name + '.csv')}  {_sha(out / (name + '.csv'))}")
        print(f"{name}  {out / (name + '.md')}  {_sha(out / (name + '.md'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
