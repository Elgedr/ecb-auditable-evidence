"""The direction trees of decision_trees/trees_v1.0.md, read for
path_consistent (codebook §2.2).

A tree_path names each node traversed and the branch taken, as
node.position - the branch's row number in that node's table, from 1:
"L1.2 > L2b.1" (codebook §2.1). The parse is strict: every criterion's L1
table, every node an L1 row points to, and exactly one target (a node or a
label) in each row, or it fails rather than guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

TREES = Path(__file__).resolve().parent.parent / "decision_trees" / "trees_v1.0.md"
TREES_VERSION = "1.0"

LABELS = ("hike_supporting", "leaning_hike", "neutral", "leaning_cut", "cut_supporting",
          "no_direction")
CRITERIA = ("A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8",
            "B1", "B3", "B4", "B5", "B6", "C1", "C2")

CRITERION_HEAD = re.compile(r"^## ([ABC]\d)\s+`\w+`")
NODE_HEAD = re.compile(r"^### (L1|L2[a-z]) - ")
NODE_REF = re.compile(r"\b(L2[a-z])\b")
LABEL_REF = re.compile(r"\b(" + "|".join(LABELS) + r")\b")
STEP = re.compile(r"^(L1|L2[a-z])\.(\d+)$")


class TreeError(ValueError):
    pass


@dataclass(frozen=True)
class Branch:
    text: str           # the branch cell, as written
    to_node: str | None
    label: str | None


def _cells(line: str) -> list[str]:
    if "\\|" in line:
        raise TreeError(f"escaped pipe in a table row: {line!r}")
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _target(cell: str, where: str) -> tuple[str | None, str | None]:
    nodes, labels = set(NODE_REF.findall(cell)), set(LABEL_REF.findall(cell))
    if len(nodes) + len(labels) != 1:
        raise TreeError(f"{where}: the target cell {cell!r} names {sorted(nodes | labels) or 'nothing'}")
    return (nodes.pop(), None) if nodes else (None, labels.pop())


def parse(text: str) -> dict[str, dict[str, list[Branch]]]:
    """{criterion: {node: [Branch, ...]}}, the branches in row order."""
    trees: dict[str, dict[str, list[Branch]]] = {}
    crit = node = None
    header: list[str] | None = None
    for line in text.splitlines():
        if m := CRITERION_HEAD.match(line):
            crit, node, header = m.group(1), None, None
            if crit in trees:
                raise TreeError(f"{crit} appears twice")
            trees[crit] = {}
        elif line.startswith("## "):
            crit, node, header = None, None, None
        elif crit and (m := NODE_HEAD.match(line)):
            node, header = m.group(1), None
            if node in trees[crit]:
                raise TreeError(f"{crit} {node} appears twice")
            trees[crit][node] = []
        elif crit and node and line.lstrip().startswith("|"):
            cells = _cells(line)
            if header is None:
                header = cells
                if header[0] != "Branch" or not ({"→", "Label"} & set(header)):
                    raise TreeError(f"{crit} {node}: unexpected table header {header}")
                continue
            if set("".join(cells)) <= set("-: "):
                continue                                    # the separator row
            if len(cells) != len(header):
                raise TreeError(f"{crit} {node}: row has {len(cells)} cells, header {len(header)}")
            col = header.index("→") if "→" in header else header.index("Label")
            where = f"{crit} {node}.{len(trees[crit][node]) + 1}"
            to_node, label = _target(cells[col], where)
            trees[crit][node].append(Branch(cells[0], to_node, label))
        elif line.startswith("### "):
            node, header = None, None
    _check(trees)
    return trees


def _check(trees: dict[str, dict[str, list[Branch]]]) -> None:
    if tuple(trees) != CRITERIA:
        raise TreeError(f"criteria {list(trees)}, expected {list(CRITERIA)}")
    for crit, nodes in trees.items():
        if "L1" not in nodes:
            raise TreeError(f"{crit}: no L1 table")
        for node, branches in nodes.items():
            if not branches:
                raise TreeError(f"{crit} {node}: empty table")
            for b in branches:
                if b.to_node and b.to_node not in nodes:
                    raise TreeError(f"{crit} {node}: points to {b.to_node}, which has no table")
                if b.to_node and node != "L1":
                    raise TreeError(f"{crit} {node}: an L2 row points to another node")
        pointed = {b.to_node for b in nodes["L1"] if b.to_node}
        unused = set(nodes) - pointed - {"L1"}
        if unused:
            raise TreeError(f"{crit}: {sorted(unused)} not reached from L1")


def load(path: Path = TREES) -> dict[str, dict[str, list[Branch]]]:
    return parse(path.read_text(encoding="utf-8"))


def follow(trees, criterion: str, tree_path: str) -> tuple[str | None, str | None]:
    """(terminal label, problem). The problem is "invalid ..." for a path
    that names a node or row the tree does not have (an error in the
    sheet), or says why a well-formed path does not reach a label."""
    nodes = trees[criterion]
    steps = [s.strip() for s in tree_path.split(">")]
    expected = "L1"
    for i, step in enumerate(steps):
        m = STEP.match(step)
        if not m:
            return None, f"invalid step {step!r} (write node.position, e.g. L1.2 > L2b.1)"
        node, pos = m.group(1), int(m.group(2))
        if node not in nodes:
            return None, f"invalid node {node}: {criterion} has {', '.join(nodes)}"
        if not 1 <= pos <= len(nodes[node]):
            return None, f"invalid position {step}: {criterion} {node} has {len(nodes[node])} rows"
        if node != expected:
            return None, f"{step} does not follow: the path is at {expected}"
        b = nodes[node][pos - 1]
        if b.label:
            if i != len(steps) - 1:
                return None, f"{step} ends at {b.label}; the path goes on"
            return b.label, None
        expected = b.to_node
    return None, f"the path stops at {expected}, before a label"


def all_paths(tree: dict[str, list[Branch]]) -> list[str]:
    """Every complete path of one criterion's tree, as written in tree_path."""
    out = []
    for i, b in enumerate(tree["L1"], start=1):
        if b.label:
            out.append(f"L1.{i}")
        else:
            out += [f"L1.{i} > {b.to_node}.{j}" for j in range(1, len(tree[b.to_node]) + 1)]
    return out


def path_choices(trees) -> list[str]:
    """Every complete path of any criterion, sorted, for a tree_path
    dropdown. Whether a path exists for the row's criterion, and where it
    leads, is checked by claims check (path_consistent)."""
    def key(p):
        return [(s.split(".")[0], int(s.split(".")[1])) for s in p.split(" > ")]
    return sorted({p for t in trees.values() for p in all_paths(t)}, key=key)
