"""C6 sensitivity: the miss share under two sheets and two ways of counting.

The C6 check (protocol §7) measures the share of eligible stories that the ECB
topic tag misses. This script recomputes it for two versions of the screening
sheet, counting one record per item or one per story.

    python3 checks/c6_sensitivity.py [--reported sheet_as_reported.csv] [--edited sheet.csv]

Reads the C6 files and the registry in the data folder. The miss share and its
95% Wilson interval are computed as in news_retrieval/c6_recall.py. Counts
only; no headline, text or story ID is printed.
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "news_retrieval"))
from c6_recall import wilson         # noqa: E402

SAME_STORY_U = ("c6_ac15d821d1", "c6_156cc3ef8b")


def data_root() -> Path:
    return Path(os.environ.get("THESIS_DATA") or Path.home() / "thesis-data").expanduser()


def chain(story_id: str) -> str:
    return re.sub(r":\d+$", "", story_id)


class Union:
    def __init__(self):
        self.parent = {}

    def find(self, x):
        self.parent.setdefault(x, x)
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def join(self, a, b):
        self.parent[self.find(a)] = self.find(b)


def stories(key: dict, candidates: list[dict]) -> tuple[dict[str, str], dict]:
    """item -> story (a component), per set; and what was used."""
    by_story = {c["story_id"]: c for c in candidates}
    by_id = {c["candidate_id"]: c for c in candidates}

    def kept(c):
        seen = set()
        while c["status"] == "excluded" and c["exclusion_code"] == "E6" and c["duplicate_of"] \
                and c["candidate_id"] not in seen:
            seen.add(c["candidate_id"])
            c = by_id[c["duplicate_of"]]
        return c

    u = Union()
    info = {"T in registry": 0, "T not in registry": 0, "T E6 items": 0}
    for item, k in key.items():
        s = k["set"]
        u.join(f"item:{item}", f"{s}:chain:{chain(k['story_id'])}")
        if s == "T":
            c = by_story.get(k["story_id"])
            if c is None:
                info["T not in registry"] += 1
                continue
            info["T in registry"] += 1
            u.join(f"item:{item}", f"T:cand:{c['candidate_id']}")
            if c["chain_id"]:
                u.join(f"item:{item}", f"T:chain:{c['chain_id']}")
            k2 = kept(c)
            if k2 is not c:
                info["T E6 items"] += 1
                u.join(f"item:{item}", f"T:cand:{k2['candidate_id']}")
                u.join(f"item:{item}", f"T:chain:{k2['chain_id'] or chain(k2['story_id'])}")
    a, b = SAME_STORY_U
    if key[a]["set"] != "U" or key[b]["set"] != "U":
        raise SystemExit("the two bond reports are not both in U")
    u.join(f"item:{a}", f"item:{b}")
    return {item: u.find(f"item:{item}") for item in key}, info


def measure(key: dict, decisions: dict[str, bool], story: dict[str, str] | None) -> dict:
    out = {}
    for s in ("U", "T"):
        items = [i for i in key if key[i]["set"] == s]
        if story is None:
            out[s] = {"records": len(items), "eligible": sum(decisions[i] for i in items)}
            continue
        groups = {}
        for i in items:
            groups.setdefault(story[i], []).append(decisions[i])
        out[s] = {"records": len(groups), "eligible": sum(any(v) for v in groups.values()),
                  "mixed": sum(len(set(v)) > 1 for v in groups.values())}
    e_u, e_t = out["U"]["eligible"], out["T"]["eligible"]
    n = e_u + e_t
    out["share"] = round(e_u / n, 4) if n else None
    out["wilson"] = wilson(e_u, n)
    return out


def read_sheet(path: Path) -> dict[str, bool]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = {r["item_id"]: r["eligible"].strip().lower() for r in csv.DictReader(fh)}
    bad = [i for i, v in rows.items() if v not in ("yes", "no")]
    if bad:
        raise SystemExit(f"{path.name}: {len(bad)} items without yes or no")
    return {i: v == "yes" for i, v in rows.items()}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--reported", default="sheet_as_reported.csv")
    p.add_argument("--edited", default="sheet.csv")
    args = p.parse_args()
    c6 = data_root() / "checks" / "c6"
    with (c6 / "key.csv").open(encoding="utf-8", newline="") as fh:
        key = {r["item_id"]: r for r in csv.DictReader(fh)}
    if any(r["u_screened"] != r["u_size"] for r in key.values()):
        raise SystemExit("U was subsampled: this script does not scale")
    with (data_root() / "registry" / "candidates.csv").open(encoding="utf-8", newline="") as fh:
        candidates = list(csv.DictReader(fh))
    sheets = {"reported": read_sheet(c6 / args.reported), "edited": read_sheet(c6 / args.edited)}
    for name, d in sheets.items():
        if set(d) != set(key):
            raise SystemExit(f"the {name} sheet does not match the key")
    story, info = stories(key, candidates)
    cross = {story[i] for i in key if key[i]["set"] == "U"} & {story[i] for i in key if key[i]["set"] == "T"}
    print(f"items: U {sum(k['set'] == 'U' for k in key.values())}, T {sum(k['set'] == 'T' for k in key.values())}; "
          + ", ".join(f"{k} {v}" for k, v in info.items()) + f"; stories in both sets {len(cross)}")
    for label, sheet, per_story in (("(a) reported, per item", "reported", False),
                                    ("(b) edited, per item", "edited", False),
                                    ("(c) reported, per story", "reported", True),
                                    ("(d) edited, per story", "edited", True)):
        m = measure(key, sheets[sheet], story if per_story else None)
        unit = "stories" if per_story else "items"
        mixed = (f"; mixed decisions U {m['U']['mixed']}, T {m['T']['mixed']}" if per_story else "")
        print(f"{label}: U eligible {m['U']['eligible']} of {m['U']['records']} {unit}, "
              f"T eligible {m['T']['eligible']} of {m['T']['records']} {unit}; miss share {m['share']}; "
              f"95% Wilson {m['wilson'][0]}–{m['wilson'][1]}{mixed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
