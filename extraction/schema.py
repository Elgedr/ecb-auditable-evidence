"""The strict JSON output schema of the model arm (DESIGN.md §3), built from
decision_trees/trees_v1.1.md.

Each claim is one of 16 variants: one per criterion, plus `other`. In a
variant, tree_path may only take that criterion's complete paths, each written
as an option that names its branches and ends with its label:

    "L1.2 Less restriction > L2b.3 None stated → leaning_cut"

The options are built from the trees by code, never by hand. The model returns
no direction: verify.py takes the label of the chosen path, so path and
direction always agree.

    python -m extraction.schema     writes prompt/schema_v1.json, prints its SHA-256
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import cache
from pathlib import Path

from claims import trees as tree_mod
from claims.check import TREES_V11
from claims.sheet import ATTRIBUTIONS, CRITERIA_VALUES, GOLD_REASONS

SCHEMA_FILE = Path(__file__).resolve().parent / "prompt" / "schema_v1.json"
NAME = "extraction_v1"
BOLD = re.compile(r"\*\*(.+?)\*\*")
ARROW = " → "


def branch_name(branch: tree_mod.Branch) -> str:
    """The bold text of the branch cell, or the whole cell where nothing is
    bold. Refused if it could not be read back from an option."""
    bold = BOLD.findall(branch.text)
    if len(bold) > 1:
        raise tree_mod.TreeError(f"{branch.text!r}: more than one bold name")
    name = (bold[0] if bold else branch.text).strip()
    if not name or any(x in name for x in (">", "→", '"', "\n")):
        raise tree_mod.TreeError(f"{branch.text!r}: no usable branch name")
    return name


def options(tree: dict[str, list[tree_mod.Branch]]) -> dict[str, str]:
    """{option: node.row path} for one criterion's tree, in the order of
    trees.all_paths."""
    out = {}
    for path in tree_mod.all_paths(tree):
        steps, label = [], None
        for step in path.split(" > "):
            node, row = step.split(".")
            b = tree[node][int(row) - 1]
            steps.append(f"{step} {branch_name(b)}")
            label = b.label or label
        out[" > ".join(steps) + ARROW + label] = path
    return out


@cache
def _options(trees_path: Path = TREES_V11) -> dict[str, dict[str, str]]:
    return {c: options(t) for c, t in tree_mod.load(trees_path).items()}


def path_of(criterion: str, option: str) -> str:
    """The node.row path of an option ("" for other)."""
    return "" if criterion == "other" else _options()[criterion][option]


def option(criterion: str, path: str) -> str:
    """The option of a node.row path, for tests and the hand comparison."""
    return next(o for o, p in _options()[criterion].items() if p == path)


def _obj(properties: dict) -> dict:
    return {"type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False}


def _enum(values) -> dict:
    return {"type": "string", "enum": list(values)}


def claim_variant(criterion: str, paths: list[str] | None) -> dict:
    """paths None: the variant for other, with "" as its path."""
    return _obj({
        "verbatim_span": {"type": "string"},
        "criterion": _enum([criterion]),
        "tree_path": _enum(paths if paths is not None else [""]),
        "attribution_type": _enum(ATTRIBUTIONS),
        "forced_branch": {"type": "boolean"},
    })


def build(trees_path: Path = TREES_V11) -> dict:
    trees = tree_mod.load(trees_path)
    if [*trees, "other"] != list(CRITERIA_VALUES):
        raise tree_mod.TreeError(f"criteria {list(trees)} do not match the sheet's {list(CRITERIA_VALUES)}")
    variants = [claim_variant(c, list(options(t))) for c, t in trees.items()]
    variants.append(claim_variant("other", None))
    exclusion = _obj({"verbatim_span": {"type": "string"}, "reason": _enum(GOLD_REASONS)})
    return _obj({"claims": {"type": "array", "items": {"anyOf": variants}},
                 "exclusions": {"type": "array", "items": exclusion}})


def dumps(schema: dict) -> str:
    return json.dumps(schema, ensure_ascii=False, indent=2) + "\n"


def sha256(schema: dict) -> str:
    return hashlib.sha256(dumps(schema).encode("utf-8")).hexdigest()


def enums(node) -> list[list[str]]:
    """Every enum in the schema, in order."""
    if isinstance(node, dict):
        return ([node["enum"]] if "enum" in node else []) + [e for v in node.values() for e in enums(v)]
    if isinstance(node, list):
        return [e for v in node for e in enums(v)]
    return []


def _properties(node) -> list[str]:
    if isinstance(node, dict):
        own = list(node["properties"]) if isinstance(node.get("properties"), dict) else []
        return own + [p for v in node.values() for p in _properties(v)]
    if isinstance(node, list):
        return [p for v in node for p in _properties(v)]
    return []


def _depth(node, d: int = 0) -> int:
    """Object nesting depth: the root object is 1."""
    if isinstance(node, dict):
        d += node.get("type") == "object"
        return max([d] + [_depth(v, d) for v in node.values()])
    if isinstance(node, list):
        return max([d] + [_depth(v, d) for v in node])
    return d


def stats(schema: dict) -> dict:
    """Counts for the provider's limits on strict schemas."""
    found, props = enums(schema), _properties(schema)
    longest = max(found, key=len)
    return {"enums": len(found), "enum_values": sum(len(e) for e in found),
            "longest_enum_values": len(longest),
            "longest_enum_chars": sum(len(v) for v in longest),
            "longest_value_chars": max(len(v) for e in found for v in e),
            "properties": len(props), "depth": _depth(schema),
            "total_chars": sum(len(p) for p in props) + sum(len(v) for e in found for v in e)}


def main() -> None:
    schema = build()
    SCHEMA_FILE.write_text(dumps(schema), encoding="utf-8")
    print(f"{SCHEMA_FILE.name}: SHA-256 {sha256(schema)}")
    for k, v in stats(schema).items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
