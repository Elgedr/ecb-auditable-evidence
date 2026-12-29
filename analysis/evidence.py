"""Claim and exclusion rows of either arm as one record type (DESIGN.md §3).

Both arms write the codebook §2.4 columns. Rows whose span did not verify are
left out of every analysis and counted per criterion. Exclusions are kept for
the typology (DESIGN.md §4.4).
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

SENTENCES = re.compile(r"^S(\d+)(?:-S(\d+))?$")
TRUE = ("true", "True", "TRUE", "1", "yes")


@dataclass(frozen=True)
class Claim:
    claim_id: str
    document_id: str
    meeting_id: str
    first: int
    last: int
    criterion: str
    tree_path: str
    direction: str                  # empty for other
    direction_value: Optional[int]  # None for no_direction and other
    attribution_type: str
    forced_branch: bool = False
    in_quiet_period: bool = False
    coder: str = ""
    run_id: str = ""
    run_type: str = ""

    @property
    def sentences(self) -> range:
        return range(self.first, self.last + 1)


@dataclass(frozen=True)
class Exclusion:
    document_id: str
    meeting_id: str
    first: int
    last: int
    reason: str
    q19: bool = False

    @property
    def sentences(self) -> range:
        return range(self.first, self.last + 1)


@dataclass
class Evidence:
    """One arm's claims (and exclusions) on one document set."""
    name: str
    claims: list[Claim] = field(default_factory=list)
    exclusions: list[Exclusion] = field(default_factory=list)
    unverified: Counter = field(default_factory=Counter)             # criterion -> rows left out
    unverified_exclusions: int = 0

    def documents(self) -> set[str]:
        return {c.document_id for c in self.claims} | {e.document_id for e in self.exclusions}


def _bool(v) -> bool:
    return v is True or str(v).strip() in TRUE


def _range(row: dict) -> tuple[int, int]:
    first, last = row.get("sentence_first"), row.get("sentence_last")
    if first not in (None, "") and last not in (None, ""):
        return int(first), int(last)
    m = SENTENCES.match(str(row.get("sentences", "")).strip())
    if m is None:
        raise ValueError(f"no sentence range in row {row.get('claim_id') or row.get('document_id')!r}")
    a = int(m.group(1))
    return a, int(m.group(2) or a)


def _verified(row: dict) -> bool:
    # hand exclusion rows carry no span_verified: they are sentence numbers, checked by claims check
    return "span_verified" not in row or _bool(row["span_verified"])


def claim(row: dict) -> Claim:
    first, last = _range(row)
    dv = row.get("direction_value")
    return Claim(
        claim_id=str(row.get("claim_id", "")), document_id=row["document_id"],
        meeting_id=row.get("meeting_id", ""), first=first, last=last,
        criterion=row["criterion"], tree_path=row.get("tree_path", "") or "",
        direction=row.get("direction", "") or "",
        direction_value=None if dv in (None, "") else int(dv),
        attribution_type=row["attribution_type"], forced_branch=_bool(row.get("forced_branch", "")),
        in_quiet_period=_bool(row.get("in_quiet_period", "")), coder=row.get("coder", ""),
        run_id=row.get("run_id", ""), run_type=row.get("run_type", ""))


def exclusion(row: dict) -> Exclusion:
    first, last = _range(row)
    return Exclusion(document_id=row["document_id"], meeting_id=row.get("meeting_id", ""),
                     first=first, last=last, reason=row["reason"], q19=_bool(row.get("q19", "")))


def from_rows(name: str, claim_rows: Iterable[dict], exclusion_rows: Iterable[dict] = (),
              documents: Optional[set[str]] = None) -> Evidence:
    """documents: keep only these (the document set of DESIGN.md §3)."""
    ev = Evidence(name)
    for r in claim_rows:
        if documents is not None and r["document_id"] not in documents:
            continue
        if _verified(r):
            ev.claims.append(claim(r))
        else:
            ev.unverified[r["criterion"]] += 1
    for r in exclusion_rows:
        if documents is not None and r["document_id"] not in documents:
            continue
        if _verified(r):
            ev.exclusions.append(exclusion(r))
        else:
            ev.unverified_exclusions += 1
    return ev


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(name: str, claims_csv: Path, exclusions_csv: Optional[Path] = None,
         documents: Optional[set[str]] = None) -> Evidence:
    return from_rows(name, read_csv(claims_csv),
                     read_csv(exclusions_csv) if exclusions_csv else (), documents)
