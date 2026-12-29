"""The derived fields of the model arm (DESIGN.md §5), computed with the hand
arm's functions, so both arms are checked alike.

A response is first validated against the schema; a response that fails is a
failed document, and none of its items is kept. Each claim's span is then
verified (codebook §2.5), and its direction is the label of the path it chose.
A claim whose span does not verify is kept and marked; it is never repaired.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from functools import cache

import jsonschema

from claims import span as spans
from claims import trees as tree_mod
from claims.check import DIRECTION_VALUE, TREES_V11

from . import schema as schema_mod
from .view import check_record


@cache
def _schema() -> dict:
    return json.loads(schema_mod.SCHEMA_FILE.read_text(encoding="utf-8"))


@cache
def _trees():
    return tree_mod.load(TREES_V11)


@dataclass
class Verified:
    document_id: str
    claims: list[dict] = field(default_factory=list)
    exclusions: list[dict] = field(default_factory=list)
    schema_errors: list[str] = field(default_factory=list)

    @property
    def failed(self) -> bool:
        return bool(self.schema_errors)


def schema_errors(response) -> list[str]:
    validator = jsonschema.Draft202012Validator(_schema())
    return [f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}"
            for e in sorted(validator.iter_errors(response), key=lambda e: list(e.absolute_path))]


def span_fields(span: str, sentences: list[str]) -> dict:
    """As claims/check.py computes them for a hand row."""
    res = spans.verify(span, sentences)
    window = "" if not res.span_verified else json.dumps(
        [sentences[res.first - 2] if res.first > 1 else "",
         sentences[res.last] if res.last < len(sentences) else ""], ensure_ascii=False)
    return {"span_verified": res.span_verified, "sentence_first": res.first,
            "sentence_last": res.last, "span_matches": res.span_matches,
            "span_start": res.span_start, "span_end": res.span_end, "context_window": window}


def path_consistent(criterion: str, tree_path: str, direction: str, trees=None) -> bool | str:
    if criterion == "other":
        return ""
    label, _ = tree_mod.follow(trees or _trees(), criterion, tree_path)
    return label is not None and label == direction


def verify(record: dict, response, registered_sha256: str | None = None) -> Verified:
    """record: the stored coding text the model read. response: the parsed
    JSON of the model's answer."""
    check_record(record, registered_sha256)
    out = Verified(record["document_id"], schema_errors=schema_errors(response))
    if out.failed:
        return out
    sentences = [s["text"] for s in record["sentences"]]
    for c in response["claims"]:
        crit = c["criterion"]
        path = schema_mod.path_of(crit, c["tree_path"])
        direction = "" if crit == "other" else tree_mod.follow(_trees(), crit, path)[0]
        out.claims.append({
            "verbatim_span": c["verbatim_span"], "criterion": crit, "tree_path": path,
            "direction": direction, "attribution_type": c["attribution_type"],
            "forced_branch": c["forced_branch"], "tree_option": c["tree_path"],
            **span_fields(c["verbatim_span"], sentences),
            "direction_value": "" if crit == "other" else DIRECTION_VALUE[direction],
            "path_consistent": path_consistent(crit, path, direction)})
    for e in response["exclusions"]:
        out.exclusions.append({**e, **span_fields(e["verbatim_span"], sentences)})
    return out


def counts(results: list[Verified]) -> Counter:
    """Documents, schema failures, and claims and exclusions with how many
    verified, for the run's report."""
    n = Counter(documents=len(results), schema_failures=sum(r.failed for r in results))
    for r in results:
        n["claims"] += len(r.claims)
        n["claims_span_verified"] += sum(c["span_verified"] for c in r.claims)
        n["claims_path_inconsistent"] += sum(c["path_consistent"] is False for c in r.claims)
        n["exclusions"] += len(r.exclusions)
        n["exclusions_span_verified"] += sum(e["span_verified"] for e in r.exclusions)
    return n
