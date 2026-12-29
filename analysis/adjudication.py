"""The adjudication sheet and its check (DESIGN.md §4.10).

The sheet has one row per discrepancy between the model's main run and the gold
standard at the eight gold meetings. The rows are shuffled, and the two codings
appear as A and B in random order, with no document, meeting or arm label; the
key is kept apart. For each row the adjudicator records whether A departs from
the codebook, B departs, both are defensible, or both depart.

The check validates the filled sheet against the key, maps A and B back to the
arms and reports the counts per category and criterion. It also gives F1
against the adjudicated reference, as a sensitivity figure only.
"""

from __future__ import annotations

import csv
import dataclasses
import hashlib
import json
import random
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional, Sequence

from claims.trees import CRITERIA

from . import config
from . import rq1
from .evidence import Claim, Evidence
from .match import shared

SHEET = Path("coding") / "adjudication" / "adjudication_sheet.xlsx"
KEY = Path("work") / "adjudication_key.csv"
OUT = Path("analysis") / "adjudication"
LOGGED = "rq1_scored"

TYPES = ("miss", "model_only", "criterion_error", "direction_error", "attribution_error")
SHOWN_TYPE = {"miss": "claim in one coding only", "model_only": "claim in one coding only",
              "criterion_error": "criterion", "direction_error": "direction", "attribution_error": "attribution"}
CHOICES = ("A departs", "B departs", "both defensible (codebook gap)", "both depart")
MODEL_DEPARTS, GOLD_DEPARTS, BOTH_DEFENSIBLE, BOTH_DEPART = ("model departs", "gold departs",
                                                             "both defensible", "both depart")
CATEGORIES = (MODEL_DEPARTS, GOLD_DEPARTS, BOTH_DEFENSIBLE, BOTH_DEPART)
COLUMNS = ("row", "differs in", "headline", "window", "A span", "A criterion", "A direction", "A attribution",
           "B span", "B criterion", "B direction", "B attribution", "decision", "note")
SHOWN = COLUMNS[:12]
KEY_FIELDS = ("row", "document_id", "meeting_id", "type", "criterion", "a_arm", "gold_index", "model_index",
              "shown_sha256")
WINDOW = 1               # sentences shown before and after the claims, as context_window (codebook §2.2)


@dataclass
class Discrepancy:
    type: str
    gold: Optional[Claim]
    model: Optional[Claim]

    @property
    def document_id(self) -> str:
        return (self.gold or self.model).document_id

    @property
    def meeting_id(self) -> str:
        return (self.gold or self.model).meeting_id

    @property
    def criterion(self) -> str:
        """The gold claim's criterion; the model's for a model-only claim (as the typology counts them)."""
        return (self.gold or self.model).criterion

    def first(self) -> int:
        return min(c.first for c in (self.gold, self.model) if c)

    def last(self) -> int:
        return max(c.last for c in (self.gold, self.model) if c)


def discrepancies(gold: Evidence, model: Evidence, criteria: Sequence[str]) -> list[Discrepancy]:
    """Every discrepancy of the RQ1 pairing, in document and sentence order."""
    res = rq1.score(gold, model, tuple(criteria))
    m = res.matching
    out = [Discrepancy("miss", a, None) for a in m.misses]
    out += [Discrepancy("model_only", None, b) for b in m.compared_only]
    out += [Discrepancy("criterion_error", a, b) for a, b in m.criterion_errors]
    for a, b in m.pairs:
        if a.criterion != "other" and a.direction != b.direction:
            out.append(Discrepancy("direction_error", a, b))
        if a.attribution_type != b.attribution_type:
            out.append(Discrepancy("attribution_error", a, b))
    return sorted(out, key=lambda x: (x.document_id, x.first(), x.last(), TYPES.index(x.type), x.criterion))


def _span(c: Optional[Claim]) -> str:
    if c is None:
        return "no claim"
    return f"S{c.first}" + (f"–S{c.last}" if c.last > c.first else "")


def _coding(c: Optional[Claim]) -> list[str]:
    if c is None:
        return ["no claim", "", "", ""]
    return [_span(c), c.criterion, c.direction or "", c.attribution_type]


def window(record: dict, first: int, last: int) -> str:
    """The sentences first − 1 .. last + 1 of a coding text, numbered as in the view."""
    sentences = record["sentences"]
    lo, hi = max(1, first - WINDOW), min(len(sentences), last + WINDOW)
    return "\n".join(f"S{s['n']}  {s['text']}" for s in sentences[lo - 1:hi])


def _sha(cells: Sequence[str]) -> str:
    return hashlib.sha256(json.dumps(list(cells), ensure_ascii=False).encode("utf-8")).hexdigest()


def build(gold: Evidence, model: Evidence, criteria: Sequence[str], records: Mapping[str, dict],
          seed: int = config.SEED_ADJUDICATION) -> tuple[list[list[str]], list[dict]]:
    """The sheet rows (no identifiers) and the key."""
    found = discrepancies(gold, model, criteria)
    rng = random.Random(seed)
    rng.shuffle(found)
    gold_index = {id(c): i for i, c in enumerate(gold.claims)}
    model_index = {id(c): i for i, c in enumerate(model.claims)}
    rows, key = [], []
    for n, d in enumerate(found, 1):
        a_is_gold = rng.random() < 0.5
        a, b = (d.gold, d.model) if a_is_gold else (d.model, d.gold)
        record = records[d.document_id]
        shown = [str(n), SHOWN_TYPE[d.type], record["headline"], window(record, d.first(), d.last()),
                 *_coding(a), *_coding(b)]
        rows.append(shown + ["", ""])
        key.append({"row": n, "document_id": d.document_id, "meeting_id": d.meeting_id, "type": d.type,
                    "criterion": d.criterion, "a_arm": "gold" if a_is_gold else "model",
                    "gold_index": gold_index[id(d.gold)] if d.gold else "",
                    "model_index": model_index[id(d.model)] if d.model else "", "shown_sha256": _sha(shown)})
    return rows, key


IDENTIFYING = ("doc_", "urn:")


def write_sheet(path: Path, rows: Sequence[Sequence[str]]) -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.worksheet.datavalidation import DataValidation

    for r in rows:
        for cell in r:
            if any(x in cell for x in IDENTIFYING):
                raise ValueError("a sheet cell would hold an identifier")
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()
    ws = wb.active
    ws.title = "adjudication"
    ws.append(list(COLUMNS))
    for c in ws[1]:
        c.font = Font(bold=True)
    for r in rows:
        ws.append(list(r))
    dv = DataValidation(type="list", formula1='"' + ",".join(CHOICES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    col = COLUMNS.index("decision") + 1
    dv.add(f"{ws.cell(1, col).column_letter}2:{ws.cell(1, col).column_letter}{len(rows) + 1}")
    for row in ws.iter_rows(min_row=2):
        row[COLUMNS.index("window")].alignment = Alignment(wrap_text=True, vertical="top")
    ws.column_dimensions["D"].width = 80
    tmp = path.with_name("~" + path.name)
    wb.save(tmp)
    tmp.replace(path)


def write_key(path: Path, key: Sequence[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=KEY_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(key)


def read_sheet(path: Path) -> list[dict]:
    from openpyxl import load_workbook
    ws = load_workbook(path, read_only=True).active
    rows = list(ws.iter_rows(values_only=True))
    header = [str(x) for x in rows[0]]
    if tuple(header) != COLUMNS:
        raise ValueError("the sheet's columns have changed")
    return [{h: ("" if v is None else str(v)) for h, v in zip(header, r)} for r in rows[1:] if any(r)]


def read_key(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# --- the check -------------------------------------------------------------------------------

def validate(sheet: Sequence[dict], key: Sequence[dict]) -> list[str]:
    errors = []
    if len(sheet) != len(key):
        errors.append(f"the sheet has {len(sheet)} rows, the key {len(key)}")
    for s, k in zip(sheet, key):
        n = str(k["row"])
        if str(s["row"]) != n:
            errors.append(f"row {n}: rows reordered or removed")
            continue
        if _sha([s[c] for c in SHOWN]) != k["shown_sha256"]:
            errors.append(f"row {n}: a shown cell was changed")
        if s["decision"] not in CHOICES:
            errors.append(f"row {n}: decision {s['decision']!r} is not one of the four")
        elif s["decision"] == CHOICES[2] and not s["note"].strip():
            errors.append(f"row {n}: a codebook gap needs a note")
    return errors


def category(decision: str, a_arm: str) -> str:
    if decision == CHOICES[2]:
        return BOTH_DEFENSIBLE
    if decision == CHOICES[3]:
        return BOTH_DEPART
    departs = a_arm if decision == CHOICES[0] else ("gold" if a_arm == "model" else "model")
    return GOLD_DEPARTS if departs == "gold" else MODEL_DEPARTS


def adjudicated_reference(gold: Evidence, model: Evidence, key: Sequence[dict],
                          categories: Sequence[str]) -> Evidence:
    """The gold claims, with the model's coding taken where the gold standard
    departs or both are defensible."""
    claims: list[Optional[Claim]] = list(gold.claims)
    added = []
    for k, cat in zip(key, categories):
        if cat not in (GOLD_DEPARTS, BOTH_DEFENSIBLE):
            continue
        g = int(k["gold_index"]) if k["gold_index"] != "" else None
        b = model.claims[int(k["model_index"])] if k["model_index"] != "" else None
        if k["type"] == "miss":
            claims[g] = None
        elif k["type"] == "model_only":
            added.append(b)
        elif k["type"] == "criterion_error":
            claims[g] = b
        elif k["type"] == "direction_error" and claims[g] is not None:
            claims[g] = dataclasses.replace(claims[g], direction=b.direction, direction_value=b.direction_value,
                                            tree_path=b.tree_path)
        elif k["type"] == "attribution_error" and claims[g] is not None:
            claims[g] = dataclasses.replace(claims[g], attribution_type=b.attribution_type)
    return Evidence("adjudicated", [c for c in claims if c is not None] + added, gold.exclusions)


def second_agrees(k: dict, gold: Evidence, model: Evidence, second: Sequence[Claim]) -> str:
    """Row 83: does the second coder side with the model, the gold standard, or neither?"""
    g = gold.claims[int(k["gold_index"])] if k["gold_index"] != "" else None
    b = model.claims[int(k["model_index"])] if k["model_index"] != "" else None
    near = lambda c, crit: [s for s in second if s.document_id == c.document_id and s.criterion == crit
                            and shared(s, c) > 0]
    t = k["type"]
    if t == "miss":
        return "gold" if near(g, g.criterion) else "model"
    if t == "model_only":
        return "model" if near(b, b.criterion) else "gold"
    if t == "criterion_error":
        with_model, with_gold = bool(near(g, b.criterion) or near(b, b.criterion)), bool(near(g, g.criterion))
    else:
        field = "direction" if t == "direction_error" else "attribution_type"
        values = {getattr(s, field) for s in near(g, g.criterion)}
        with_model, with_gold = getattr(b, field) in values, getattr(g, field) in values
    return "model" if with_model and not with_gold else "gold" if with_gold and not with_model else "neither"


def check(sheet: Sequence[dict], key: Sequence[dict], gold: Evidence, model: Evidence,
          criteria: Sequence[str], second: Optional[Evidence] = None,
          double_coded: Optional[set[str]] = None) -> dict:
    errors = validate(sheet, key)
    if errors:
        return {"errors": errors}
    cats = [category(s["decision"], k["a_arm"]) for s, k in zip(sheet, key)]
    overall = Counter(cats)
    by_criterion = {c: Counter() for c in (*CRITERIA, "other")}
    by_type = {t: Counter() for t in TYPES}
    for k, cat in zip(key, cats):
        by_criterion[k["criterion"]][cat] += 1
        by_type[k["type"]][cat] += 1
    res = rq1.score(gold, model, tuple(criteria))
    adj = rq1.score(adjudicated_reference(gold, model, key, cats), model, tuple(criteria))
    out = {"errors": [], "rows": len(key),
           "overall": {c: overall[c] for c in CATEGORIES},
           "by_criterion": {crit: {c: n[c] for c in CATEGORIES} for crit, n in by_criterion.items()},
           "by_type": {t: {c: n[c] for c in CATEGORIES} for t, n in by_type.items()},
           "f1": {crit: res.per_criterion[crit].f1 for crit in CRITERIA},
           "f1_overall": res.micro.f1, "f1_adjudicated": {crit: adj.per_criterion[crit].f1 for crit in CRITERIA},
           "f1_adjudicated_overall": adj.micro.f1, "criteria": list(criteria),
           "gaps": [s["note"] for s, c in zip(sheet, cats) if c == BOTH_DEFENSIBLE]}
    if second is not None and double_coded:
        sides = {"model": Counter(), "gold": Counter(), "neither": Counter()}
        for k, cat in zip(key, cats):
            if k["document_id"] in double_coded:
                sides[second_agrees(k, gold, model, second.claims)][cat] += 1
        out["row83"] = {side: {"discrepancies": sum(n.values()), "gold_departs": n[GOLD_DEPARTS],
                               "share": n[GOLD_DEPARTS] / sum(n.values()) if n else None}
                        for side, n in sides.items()}
    return out
