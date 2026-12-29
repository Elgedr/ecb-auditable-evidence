"""Tests of the output schema and the prompt builder. No API call and no
corpus text: the claims below are invented."""

import json

import jsonschema
import pytest

from claims import trees as tree_mod
from claims.check import TREES_V11
from claims.sheet import ATTRIBUTIONS, GOLD_REASONS
from extraction import prompt, schema

TREES = tree_mod.load(TREES_V11)
SCHEMA = schema.build()


def claim(criterion, tree_path, **kw):
    return {"verbatim_span": "Invented sentence.", "criterion": criterion, "tree_path": tree_path,
            "attribution_type": "journalist", "forced_branch": False, **kw}


def opt(criterion, path):
    return schema.option(criterion, path)


def valid(*claims, exclusions=()):
    try:
        jsonschema.validate({"claims": list(claims), "exclusions": list(exclusions)}, SCHEMA)
        return True
    except jsonschema.ValidationError:
        return False


# --- schema --------------------------------------------------------------------

def test_every_option_maps_back_to_exactly_one_path_and_ends_with_its_label():
    n = 0
    for crit, tree in TREES.items():
        opts = schema.options(tree)
        assert len(opts) == len(set(opts)) == len(tree_mod.all_paths(tree))       # unique
        assert sorted(opts.values()) == sorted(tree_mod.all_paths(tree))          # one each
        for o, path in opts.items():
            label, problem = tree_mod.follow(TREES, crit, path)
            assert problem is None and o.endswith(f" → {label}")
            assert [s.split(" ", 1)[0] for s in o.rsplit(" → ", 1)[0].split(" > ")] == path.split(" > ")
            assert schema.path_of(crit, o) == path and schema.option(crit, path) == o
            assert valid(claim(crit, o)), (crit, o)
            n += 1
    assert n == sum(len(tree_mod.all_paths(t)) for t in TREES.values()) > 0


def test_options_name_the_branches():
    assert opt("A1", "L1.2 > L2b.5") == "L1.2 Below target > L2b.5 None stated → leaning_cut"
    assert opt("A1", "L1.5") == "L1.5 No state asserted → no_direction"
    assert opt("A1", "L1.4 > L2d.2") == "L1.4 Path asserted as uncertain or two-sided > L2d.2 Leans below target → leaning_cut"


@pytest.mark.parametrize("path", ["L1.99", "L1.1 > L2z.1", "L1.2 > L2b.1", "", "l1.1",
                                  "L1.2 Below target > L2b.5 None stated → leaning_hike",
                                  "L1.2 Below target > L2b.5 None stated"])
def test_an_invented_invalid_path_is_rejected(path):
    assert path not in schema.options(TREES["A1"])
    assert not valid(claim("A1", path))


def test_a_path_of_another_criterion_is_rejected():
    a1 = set(schema.options(TREES["A1"]))
    foreign = next(o for o in schema.options(TREES["C2"]) if o not in a1)
    assert not valid(claim("A1", foreign))


def test_the_model_returns_no_direction():
    o = next(iter(schema.options(TREES["A1"])))
    assert not valid(claim("A1", o, direction="neutral"))


def test_b2_is_absent():
    assert not valid(claim("B2", "L1.1"))
    crits = [v["properties"]["criterion"]["enum"] for v in SCHEMA["properties"]["claims"]["items"]["anyOf"]]
    assert ["B2"] not in crits
    assert [c[0] for c in crits] == [*TREES, "other"]
    assert len(crits) == 16


def test_other_takes_only_an_empty_path():
    assert valid(claim("other", ""))
    assert not valid(claim("other", next(iter(schema.options(TREES["A1"])))))
    assert not valid(claim("A1", ""))


def test_closed_lists_and_strictness():
    o = next(iter(schema.options(TREES["B1"])))
    assert valid(claim("B1", o, attribution_type=ATTRIBUTIONS[0]))
    assert not valid(claim("B1", o, attribution_type="unknown"))
    assert not valid(claim("B1", o, note="free text"))
    assert not valid(claim("B1", o, forced_branch="yes"))
    c = claim("B1", o)
    del c["attribution_type"]
    assert not valid(c)
    for reason in GOLD_REASONS:
        assert valid(exclusions=[{"verbatim_span": "Invented.", "reason": reason}])
    assert len(GOLD_REASONS) == 4
    assert not valid(exclusions=[{"verbatim_span": "Invented.", "reason": "Reuters"}])
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"claims": []}, SCHEMA)


def test_every_object_is_strict_and_fields_in_order():
    def objects(node):
        if isinstance(node, dict):
            if node.get("type") == "object":
                yield node
            for v in node.values():
                yield from objects(v)
        elif isinstance(node, list):
            for v in node:
                yield from objects(v)
    for obj in objects(SCHEMA):
        assert obj["additionalProperties"] is False
        assert obj["required"] == list(obj["properties"])
    assert list(SCHEMA["properties"]) == ["claims", "exclusions"]
    for v in SCHEMA["properties"]["claims"]["items"]["anyOf"]:
        assert list(v["properties"]) == ["verbatim_span", "criterion", "tree_path",
                                         "attribution_type", "forced_branch"]


# OpenAI's limits on strict structured-output schemas, as found on 14.11.2026:
# 120,000 characters for all property names, definition names, enum and const
# values (developers.openai.com structured-outputs guide, "Supported schemas",
# as quoted by search; the section did not render); 5,000
# object properties, 10 levels of nesting and 1,000 enum values (as listed by
# docs.dottxt.ai/providers-comparison, verified 26.02.2026). The older, lower
# figures (100 properties, 5 levels, 500 enum values) are met as well. Enum
# values may hold no double quote or line feed (community.openai.com, 19.11.2025).
LIMITS = {"total_chars": 120_000, "properties": 100, "depth": 5, "enum_values": 500}


def test_the_schema_stays_within_the_providers_limits():
    st = schema.stats(SCHEMA)
    for key, limit in LIMITS.items():
        assert st[key] <= limit, (key, st[key], limit)
    assert st["longest_enum_values"] <= 250        # the per-enum length rule applies above 250
    for e in schema.enums(SCHEMA):
        assert not any('"' in v or "\n" in v for v in e)


def test_the_written_schema_is_the_built_one():
    assert schema.SCHEMA_FILE.read_text(encoding="utf-8") == schema.dumps(SCHEMA)
    assert json.loads(schema.SCHEMA_FILE.read_text(encoding="utf-8")) == SCHEMA


# --- prompt --------------------------------------------------------------------

def test_prompt_hash_is_stable_and_holds_the_frozen_files_byte_for_byte():
    a, b = prompt.build(), prompt.build()
    assert a.sha256 == b.sha256 and a.text == b.text
    data = a.text.encode("utf-8")
    parts = [prompt.WRAPPER.read_bytes()] + [p.read_bytes() for p, _, _ in prompt.FROZEN]
    assert data == prompt.SEPARATOR.join(parts)
    assert data.startswith(parts[0])
    for part in parts[1:]:
        assert part in data


def _copies(tmp_path):
    out = []
    for path, key, digest in prompt.FROZEN:
        copy = tmp_path / path.name
        copy.write_bytes(path.read_bytes())
        out.append((copy, key, digest))
    return out


@pytest.mark.parametrize("i", range(3))
def test_a_one_byte_change_to_a_frozen_file_is_refused(tmp_path, i):
    frozen = _copies(tmp_path)
    assert prompt.build(frozen=frozen).sha256 == prompt.build().sha256
    data = bytearray(frozen[i][0].read_bytes())
    data[len(data) // 2] ^= 0x01
    frozen[i][0].write_bytes(bytes(data))
    with pytest.raises(prompt.FrozenFileChanged, match=frozen[i][0].name):
        prompt.build(frozen=frozen)


def test_the_codebook_freeze_entry_is_checked_when_given():
    entry = {"action": "codebook_freeze", "at_utc": "2026-11-11T18:54:24Z",
             **{key: digest for _, key, digest in prompt.FROZEN}}
    assert prompt.build(log_entries=[entry]).sha256 == prompt.build().sha256
    with pytest.raises(prompt.FrozenFileChanged, match="no codebook_freeze"):
        prompt.build(log_entries=[])
    with pytest.raises(prompt.FrozenFileChanged, match="codebook_freeze, 2026"):
        prompt.build(log_entries=[{**entry, "trees_sha256": "0" * 64}])


def test_a_changed_wrapper_changes_the_hash(tmp_path):
    w = tmp_path / "wrapper.md"
    w.write_bytes(prompt.WRAPPER.read_bytes() + b" ")
    assert prompt.build(wrapper=w).sha256 != prompt.build().sha256
