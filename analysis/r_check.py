"""The independent recomputation of the decision model with the R package smaa
(DESIGN.md §5.8).

Python writes each meeting's local priorities for every draw.
checks/smaa_r_check.R reads them with the same criterion weights and computes
the acceptabilities, ranks and central weights with smaa, and Python compares
the results. Meetings without ties must agree to 1e-9. At meetings with ties,
the figures are first recomputed under smaa's tie convention, so that the tie
rule is the only difference.

The check runs on 40 invented meetings and on the real meetings.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np

from claims.sheet import ATTRIBUTIONS, DIRECTIONS

from . import config
from . import decision as dm
from .draws import Draws, FOLDER as DRAWS_FOLDER, CSV as WEIGHTS_CSV
from .evidence import Claim

REPO = Path(__file__).resolve().parent.parent
R_SCRIPT = REPO / "checks" / "smaa_r_check.R"
# The code a report was made with: analysis-freeze refuses a report made with other code.
CODE = ("analysis/r_check.py", "analysis/decision.py", "analysis/draws.py", "analysis/config.py",
        "checks/smaa_r_check.R")


def code_sha256() -> dict[str, str]:
    return {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in CODE}
FOLDER = Path("analysis") / "r_check"
TOLERANCE = 1e-9
INVENTED_SEED = 2026
VALUE = {"hike_supporting": 2, "leaning_hike": 1, "neutral": 0, "leaning_cut": -1,
         "cut_supporting": -2, "no_direction": None}


# --- invented meetings -----------------------------------------------------------------------

def _claim(crit: str, direction: str, attr: str, s: int) -> Claim:
    return Claim("", "invented", "invented", s, s, crit, "L1.1", direction, VALUE[direction], attr)


def invented_meetings(seed: int = INVENTED_SEED) -> list[tuple[str, list[Claim]]]:
    """40 invented meetings: 5 built to tie for first in every draw, 35 at
    random (varied claim counts, attribution mixes, labels, absent and
    uninformed criteria)."""
    crits = config.CRITERION_ORDER
    tied = [
        ("tie_no_claims", []),
        ("tie_uninformed", [_claim(c, "no_direction", "journalist", i) for i, c in enumerate(crits[:6], 1)]),
        ("tie_one_leaning_hike", [_claim("A1", "leaning_hike", "external_named", 1)]),
        ("tie_balanced_criterion", [_claim("B1", d, "ecb_board_named", i) for i, d in
                                    enumerate(("hike_supporting", "neutral", "cut_supporting"), 1)]),
        ("tie_two_leaning_cut", [_claim("A2", "leaning_cut", "journalist", 1),
                                 _claim("C1", "leaning_cut", "ecb_institutional", 2)]),
    ]
    rng = np.random.default_rng(seed)
    out = list(tied)
    for m in range(35):
        k = int(rng.integers(1, 16))                       # criteria with claims; the rest absent
        chosen = rng.choice(len(crits), k, replace=False)
        lean = rng.dirichlet(np.ones(len(DIRECTIONS)))      # a label mix of this meeting
        types = rng.choice(len(ATTRIBUTIONS), int(rng.integers(1, 8)), replace=False)
        claims, s = [], 1
        for i in sorted(chosen.tolist()):
            for _ in range(int(rng.integers(1, 6))):
                claims.append(_claim(crits[i], DIRECTIONS[int(rng.choice(len(DIRECTIONS), p=lean))],
                                     ATTRIBUTIONS[int(rng.choice(types))], s))
                s += 1
        out.append((f"random_{m + 1:02d}", claims))
    return out


# --- inputs for R ----------------------------------------------------------------------------

def priorities(claims: Sequence[Claim], d: Draws) -> np.ndarray:
    """(N, 15, 3): the local priorities in every draw."""
    v = dm.local_priorities(claims, d.source_by_type(ATTRIBUTIONS)).values
    return np.broadcast_to(v, (d.n, len(config.CRITERION_ORDER), 3)).copy()


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_inputs(folder: Path, meetings: Sequence[tuple[str, np.ndarray]], draws_root: Path) -> Path:
    """meetings: (name, local priorities (N, 15, 3)). Writes each as R's
    meas array, dim c(N, 3, 15), column-major, little-endian float64."""
    inputs = folder / "inputs"
    inputs.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, (name, lp) in enumerate(meetings, 1):
        meas = np.transpose(lp, (0, 2, 1))                  # (N, alternatives, criteria)
        path = inputs / f"lp_{i:02d}.bin"
        path.write_bytes(np.asarray(meas, dtype="<f8").tobytes(order="F"))
        rows.append({"index": i, "meeting": name, "file": path.name, "n": meas.shape[0],
                     "alternatives": "|".join(dm.ALTERNATIVES), "criteria": "|".join(config.CRITERION_ORDER),
                     "sha256": _sha(path)})
    weights = draws_root / DRAWS_FOLDER / WEIGHTS_CSV
    with open(inputs / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    (inputs / "weights.txt").write_text(f"{weights}\n{_sha(weights)}\n", encoding="utf-8")
    return inputs


def run_r(folder: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["Rscript", "--vanilla", str(R_SCRIPT), str(folder / "inputs"),
                           str(folder / "r_output")], capture_output=True, text=True, check=True)


# --- the comparison --------------------------------------------------------------------------

TIE_RULE = ("smaa (src/smaa.c, smaa_rank) ranks an alternative 1 + the number of alternatives with a "
            "strictly greater value, compared exactly: tied alternatives all take the best of their "
            "ranks, so a draw tied for first counts as first for each tied alternative (first-rank "
            "acceptabilities can sum to more than one) and in each one's central weights. decision.py "
            "shares tied ranks equally (§6.3.4), within 1e-12.")


def smaa_ranks(score: np.ndarray) -> np.ndarray:
    """(N, 3) ranks 1..3 under smaa's convention."""
    return 1 + (score[:, None, :] > score[:, :, None]).sum(axis=2)


def ra_of(ranks: np.ndarray) -> np.ndarray:
    """(3, 3): alternative × rank, as smaa.ra."""
    return np.stack([(ranks == r).mean(axis=0) for r in (1, 2, 3)], axis=1)


def cw_of(ranks: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """(3, 15): mean weights of the draws where each alternative ranks first, as smaa.cw."""
    out = np.full((ranks.shape[1], weights.shape[1]), np.nan)
    for a in range(ranks.shape[1]):
        first = ranks[:, a] == 1
        if first.any():
            out[a] = weights[first].mean(axis=0)
    return out


@dataclass
class PythonFigures:
    scores: np.ndarray
    tied: bool                 # a tie at any rank in some draw (decision.py, within 1e-12)
    tied_first: bool           # a tie for first in some draw
    ra: np.ndarray             # decision.py, shared ranks
    cw: np.ndarray             # decision.py, share-weighted
    smaa_ranks: np.ndarray     # the same scores under smaa's convention
    smaa_ra: np.ndarray
    smaa_cw: np.ndarray


def python_figures(lp: np.ndarray, weights: np.ndarray) -> PythonFigures:
    s = dm.scores(weights, lp)
    r = dm.rank(s)
    first = r.shares[:, :, 0]
    n_first = first.sum(axis=0)
    cw = np.full((3, weights.shape[1]), np.nan)
    for a in range(3):
        if n_first[a] > 0:
            cw[a] = (first[:, a:a + 1] * weights).sum(axis=0) / n_first[a]
    sr = smaa_ranks(s)
    any_tie = bool(((r.shares > 0) & (r.shares < 1)).any())
    return PythonFigures(s, any_tie, bool(r.tie_first.any()), r.rank_acceptability, cw, sr, ra_of(sr),
                         cw_of(sr, weights))


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def read_r(out: Path, i: int, n: int) -> dict:
    stem = f"{i:02d}"
    ra = np.array([[float(r[f"rank{k}"]) for k in (1, 2, 3)] for r in _read_csv(out / "ra.csv")
                   if int(r["index"]) == i])
    cw = np.array([[np.nan if r[c].strip() == "NA" else float(r[c]) for c in config.CRITERION_ORDER]
                   for r in _read_csv(out / "cw.csv") if int(r["index"]) == i])
    values = np.frombuffer((out / f"values_{stem}.bin").read_bytes(), "<f8").reshape((n, 3), order="F")
    ranks = np.frombuffer((out / f"ranks_{stem}.bin").read_bytes(), "<i4").reshape((n, 3), order="F")
    return {"ra": ra, "cw": cw, "values": values, "ranks": ranks}


def _maxdiff(a: np.ndarray, b: np.ndarray) -> float:
    """Largest absolute difference; NA must sit in the same places in both."""
    if not np.array_equal(np.isnan(a), np.isnan(b)):
        return float("inf")
    ok = ~np.isnan(a)
    return float(np.abs(a[ok] - b[ok]).max()) if ok.any() else 0.0


def compare(name: str, lp: np.ndarray, weights: np.ndarray, r: dict) -> dict:
    py = python_figures(lp, weights)
    row = {"meeting": name, "tied": py.tied,
           "tie": "for first" if py.tied_first else ("lower ranks" if py.tied else "none"),
           "values_max_diff": float(np.abs(py.scores - r["values"]).max()),
           "ranks_equal_smaa_convention": bool(np.array_equal(py.smaa_ranks, r["ranks"])),
           "ra_max_diff": _maxdiff(py.ra, r["ra"]),
           "first_rank_max_diff": _maxdiff(py.ra[:, 0], r["ra"][:, 0]),
           "cw_max_diff": _maxdiff(py.cw, r["cw"]),
           "smaa_convention_ra_max_diff": _maxdiff(py.smaa_ra, r["ra"]),
           "smaa_convention_cw_max_diff": _maxdiff(py.smaa_cw, r["cw"]),
           "draws_tied_for_first": int((py.smaa_ranks == 1).sum(axis=1).__gt__(1).sum()),
           "smaa_first_rank_sum": float(r["ra"][:, 0].sum())}
    if py.tied:
        row["agrees"] = (row["ranks_equal_smaa_convention"]
                         and row["smaa_convention_ra_max_diff"] <= TOLERANCE
                         and row["smaa_convention_cw_max_diff"] <= TOLERANCE)
    else:
        row["agrees"] = (row["ranks_equal_smaa_convention"] and row["ra_max_diff"] <= TOLERANCE
                         and row["cw_max_diff"] <= TOLERANCE)
    return row


def weights_parse(read: np.ndarray, stored: np.ndarray) -> dict:
    """How the weights R parsed from the CSV differ from the stored draws.
    R's decimal parser is not always correctly rounded: a value may land one
    unit in the last place away (the CSV itself round-trips exactly in
    Python). Allowed: at most one unit in the last place."""
    diff = np.abs(read - stored)
    return {"values": int(stored.size), "differing": int((diff > 0).sum()),
            "max_abs": float(diff.max()), "max_ulp": float((diff / np.spacing(np.abs(stored))).max())}


def session(out: Path) -> dict:
    lines = (out / "session.txt").read_text(encoding="utf-8").splitlines()
    citation = (out / "citation.txt").read_text(encoding="utf-8")
    return {"r_version": lines[0], "smaa_version": lines[1].split()[1], "platform": lines[2].split(maxsplit=1)[1],
            "citation": citation.split("\n\n")[0].strip()}


def check(root: Path, d: Draws, meetings: Sequence[tuple[str, Sequence[Claim]]], run: str) -> dict:
    """Write the inputs, run R, compare, and write the report with SHA-256s."""
    folder = root / FOLDER / run
    lps = [(name, priorities(claims, d)) for name, claims in meetings]
    write_inputs(folder, lps, root)
    proc = run_r(folder)
    out = folder / "r_output"
    weights_read = np.frombuffer((out / "weights_read.bin").read_bytes(), "<f8").reshape(
        d.criterion_weights.shape, order="F")
    rows = [compare(name, lp, d.criterion_weights, read_r(out, i, d.n))
            for i, (name, lp) in enumerate(lps, 1)]
    untied = [r for r in rows if not r["tied"]]
    tied = [r for r in rows if r["tied"]]
    report = {
        "run": run, "meetings": len(rows), "draws": d.n, "tolerance": TOLERANCE, "code_sha256": code_sha256(),
        **session(out), "r_stdout": proc.stdout.strip(),
        "weights_parse": weights_parse(weights_read, d.criterion_weights),
        "tie_rule": TIE_RULE,
        "untied": {"meetings": len(untied), "agree": sum(r["agrees"] for r in untied),
                   "ra_max_diff": max((r["ra_max_diff"] for r in untied), default=None),
                   "cw_max_diff": max((r["cw_max_diff"] for r in untied), default=None),
                   "values_max_diff": max((r["values_max_diff"] for r in untied), default=None)},
        "tied": {"meetings": len(tied), "agree_under_smaa_convention": sum(r["agrees"] for r in tied),
                 "for_first": sum(r["tie"] == "for first" for r in tied),
                 "lower_ranks_only": sum(r["tie"] == "lower ranks" for r in tied),
                 "first_rank_max_diff_lower_ranks_only": max(
                     (r["first_rank_max_diff"] for r in tied if r["tie"] == "lower ranks"), default=None),
                 "ra_max_diff_shared_ranks": max((r["ra_max_diff"] for r in tied), default=None),
                 "smaa_convention_ra_max_diff": max((r["smaa_convention_ra_max_diff"] for r in tied), default=None),
                 "smaa_convention_cw_max_diff": max((r["smaa_convention_cw_max_diff"] for r in tied), default=None)},
        "rows": rows,
    }
    report["passed"] = (report["weights_parse"]["max_ulp"] <= 1 and all(r["agrees"] for r in rows))
    (folder / "report.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    (folder / "report.md").write_text(markdown(report), encoding="utf-8")
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.name != "SHA256SUMS")
    (folder / "SHA256SUMS").write_text("".join(f"{_sha(p)}  {p.relative_to(folder)}\n" for p in files),
                                       encoding="utf-8")
    report["sha256"] = {"report.json": _sha(folder / "report.json"), "report.md": _sha(folder / "report.md")}
    return report


def _g(x) -> str:
    return "-" if x is None else f"{x:.2e}"


def markdown(r: dict) -> str:
    u, t = r["untied"], r["tied"]
    lines = [
        f"# The smaa cross-check ({r['run']})", "",
        f"- {r['r_version']}; smaa {r['smaa_version']}; {r['platform']}",
        f"- Citation: {r['citation']}",
        f"- {r['meetings']} meetings, {r['draws']} draws; tolerance {r['tolerance']:g}",
        f"- Criterion weights as R parsed them from the CSV: {r['weights_parse']['differing']} of "
        f"{r['weights_parse']['values']} values one unit in the last place from the stored draws at most "
        f"(largest {r['weights_parse']['max_abs']:.1e}; R's decimal parser is not always correctly rounded). "
        f"The comparison uses the stored draws.",
        "", "## Meetings without ties", "",
        f"{u['agree']} of {u['meetings']} agree: largest difference in rank acceptabilities {_g(u['ra_max_diff'])}, "
        f"central weights {_g(u['cw_max_diff'])}, values {_g(u['values_max_diff'])}.",
        "", "## Meetings with ties", "", r["tie_rule"], "",
        f"With shared ranks the rank acceptabilities differ from smaa's by up to {_g(t['ra_max_diff_shared_ranks'])}. "
        f"Recomputed from decision.py's scores under smaa's convention, {t['agree_under_smaa_convention']} of "
        f"{t['meetings']} agree ({t['for_first']} tied for first, {t['lower_ranks_only']} at lower ranks only; "
        f"where only lower ranks tie, first-rank acceptabilities agree to "
        f"{_g(t['first_rank_max_diff_lower_ranks_only'])} under either rule): rank acceptabilities {_g(t['smaa_convention_ra_max_diff'])}, central weights "
        f"{_g(t['smaa_convention_cw_max_diff'])}.",
        "", "| meeting | tie | draws tied for first | smaa first-rank sum | ra diff (shared ranks) | ra diff (smaa rule) | cw diff (smaa rule) | agrees |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for x in r["rows"]:
        lines.append(f"| {x['meeting']} | {x['tie']} | {x['draws_tied_for_first']} | {x['smaa_first_rank_sum']:.4f} | "
                     f"{_g(x['ra_max_diff'])} | {_g(x['smaa_convention_ra_max_diff'])} | "
                     f"{_g(x['smaa_convention_cw_max_diff'])} | {x['agrees']} |")
    lines += ["", f"**{'PASS' if r['passed'] else 'FAIL'}**", ""]
    return "\n".join(lines)
