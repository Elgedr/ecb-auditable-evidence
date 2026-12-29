"""Tests of view.py and verify.py on invented coding texts, written here.
No corpus text and no API call."""

import json

import pytest

from claims import check as chk
from claims import trees as tree_mod
from extraction import schema, verify, view
from registry import coding_text

TREES = tree_mod.load(chk.TREES_V11)
DOC = "doc_0123456789"
# (paragraph, text); a heading has text in capitals and is not numbered
PARAGRAPHS = [
    [(0, "Invented: inflation slowed to 2.1% in the invented month.")],
    [(1, "INVENTED HEADING")],
    [(2, "The invented official said: “We are not in a hurry.”"),
     (2, "Rates would stay where they are for now.")],
    [(3, "Invented analysts expect a cut in the invented month."),
     (3, "Invented closing sentence.")],
]


def make_record(paragraphs=PARAGRAPHS, headline="Invented headline about rates"):
    items = [x for p in paragraphs for x in p]
    sentences = [coding_text.Sentence(p, t) for p, t in items if not t.isupper()]
    headings = [(p, t) for p, t in items if t.isupper()]
    return {"document_id": DOC, "headline": headline,
            "sentences": [{"n": i, "paragraph": s.paragraph, "text": s.text}
                          for i, s in enumerate(sentences, 1)],
            "headings": [{"paragraph": p, "text": t} for p, t in headings],
            "sha256": coding_text.coding_text_sha256(headline, coding_text.view_items(sentences, headings))}


RECORD = make_record()
TEXTS = [s["text"] for s in RECORD["sentences"]]


def path_to(criterion, label=None):
    """The first complete path of a criterion, and the label it leads to."""
    for p in tree_mod.all_paths(TREES[criterion]):
        got, _ = tree_mod.follow(TREES, criterion, p)
        if label is None or got == label:
            return p, got
    raise LookupError


def claim(span, criterion="A1", path=None, raw=None, **kw):
    """A model claim: path is a node.row path, sent as its named option;
    raw is sent as it is."""
    if raw is not None:
        option = raw
    elif criterion == "other":
        option = ""
    else:
        option = schema.option(criterion, path or path_to(criterion)[0])
    return {"verbatim_span": span, "criterion": criterion, "tree_path": option,
            "attribution_type": "journalist", "forced_branch": False, **kw}


def run(*claims, exclusions=()):
    return verify.verify(RECORD, {"claims": list(claims), "exclusions": list(exclusions)})


# --- view ------------------------------------------------------------------------

def test_the_user_message_is_the_coders_view_unchanged():
    msg = view.user_message(RECORD)
    assert msg == coding_text.view(RECORD)
    assert "S1  Invented: inflation" in msg and "[context] INVENTED HEADING" in msg
    assert msg.startswith(f"Document {DOC}\n")


@pytest.mark.parametrize("change", [
    lambda r: r["sentences"][1].update(text=r["sentences"][1]["text"] + " "),
    lambda r: r.update(headline="Another invented headline"),
    lambda r: r["headings"][0].update(paragraph=3),
    lambda r: r["sentences"][0].update(n=2),
])
def test_a_record_whose_hash_does_not_match_is_refused(change):
    rec = json.loads(json.dumps(RECORD))
    change(rec)
    with pytest.raises(view.CodingTextChanged):
        view.user_message(rec)
    with pytest.raises(view.CodingTextChanged):
        verify.verify(rec, {"claims": [], "exclusions": []})


def test_a_registered_hash_that_differs_is_refused():
    assert view.user_message(RECORD, RECORD["sha256"])
    with pytest.raises(view.CodingTextChanged, match="registered"):
        view.user_message(RECORD, "0" * 64)


# --- spans -----------------------------------------------------------------------

def test_a_span_copied_with_its_label_is_rejected():
    for span in (f"S3 {TEXTS[2]}", f"S3  {TEXTS[2]}"):
        [c] = run(claim(span)).claims
        assert c["span_verified"] is False
        assert (c["sentence_first"], c["sentence_last"], c["context_window"]) == (None, None, "")


def test_a_two_sentence_span_joined_by_one_space_matches():
    [c] = run(claim(f"{TEXTS[1]} {TEXTS[2]}")).claims
    assert c["span_verified"] is True and c["span_matches"] == 1
    assert (c["sentence_first"], c["sentence_last"]) == (2, 3)
    assert json.loads(c["context_window"]) == [TEXTS[0], TEXTS[3]]


def test_curly_against_straight_quotes_match_and_part_of_a_sentence_is_rejected():
    straight = TEXTS[1].replace("“", '"').replace("”", '"')
    assert straight != TEXTS[1]
    [c] = run(claim(straight)).claims
    assert c["span_verified"] is True and c["sentence_first"] == 2
    [part] = run(claim("We are not in a hurry.")).claims
    assert part["span_verified"] is False


def test_exclusions_get_the_span_fields():
    [e] = run(exclusions=[{"verbatim_span": TEXTS[3], "reason": chk.GOLD_REASONS[0]}]).exclusions
    assert e["span_verified"] is True and (e["sentence_first"], e["sentence_last"]) == (4, 4)
    assert json.loads(e["context_window"]) == [TEXTS[2], TEXTS[4]]
    assert "path_consistent" not in e


# --- the same claims through the hand arm -------------------------------------------

def test_the_hand_check_and_verify_agree():
    c1, l1 = path_to("A1")
    c2, l2 = path_to("C1")
    wrong = next(d for d in chk.DIRECTION_VALUE if d != l2)
    hand = [("S1", "A1", c1, l1), ("S2-S3", "C1", c2, wrong), ("S5", "other", "", ""),
            ("S4", "B1", *path_to("B1"))]
    rows = [{"sheet_row": i, "document_id": DOC, "sentences": s, "criterion": crit,
             "tree_path": p, "direction": d, "attribution_type": "journalist",
             "forced_branch": "", "q19": "", "note": "invented" if crit == "other" else ""}
            for i, (s, crit, p, d) in enumerate(hand, 2)]
    rep = chk.check(rows, [DOC], {DOC: {"source": "Reuters", "published_at": "", "meeting_id": "",
                                        "in_quiet_period": False, "coding_text_sha256": RECORD["sha256"]}},
                    {DOC: RECORD}, TREES, profile=chk.GOLD)
    assert rep.errors == []
    model = run(*[claim(r["verbatim_span"], r["criterion"], r["tree_path"] or None)
                  for r in rep.rows]).claims
    assert len(model) == len(rep.rows) == 4
    keys = ("sentence_first", "sentence_last", "span_start", "span_end", "span_verified",
            "span_matches", "context_window", "tree_path", "criterion")
    for h, m in zip(rep.rows, model):
        assert {k: h[k] for k in keys} == {k: m[k] for k in keys}
    # the hand row whose label disagrees stays false; the model arm takes the path's label
    assert [h["path_consistent"] for h in rep.rows] == [True, False, "", True]
    assert [m["path_consistent"] for m in model] == [True, True, "", True]
    assert [m["direction"] for m in model] == [l1, l2, "", path_to("B1")[1]]
    for i in (0, 2, 3):
        assert model[i]["direction_value"] == rep.rows[i]["direction_value"]


def test_direction_is_the_label_of_the_chosen_path():
    for crit in ("A2", "B4", "C2"):
        for path in tree_mod.all_paths(TREES[crit]):
            label, _ = tree_mod.follow(TREES, crit, path)
            [c] = run(claim(TEXTS[0], crit, path)).claims
            assert (c["tree_path"], c["direction"], c["path_consistent"]) == (path, label, True)
            assert c["direction_value"] == chk.DIRECTION_VALUE[label]
            assert c["tree_option"] == schema.option(crit, path)
    [o] = run(claim(TEXTS[0], "other")).claims
    assert (o["tree_path"], o["direction"], o["path_consistent"], o["direction_value"]) == ("", "", "", "")


# --- schema ----------------------------------------------------------------------

def test_a_response_that_fails_the_schema_is_a_failed_document():
    good = run(claim(TEXTS[0]))
    bad = [verify.verify(RECORD, r) for r in (
        {"claims": [claim(TEXTS[0], "B2", raw="L1.1")], "exclusions": []},
        {"claims": [claim(TEXTS[0], note="free text")], "exclusions": []},
        {"claims": [claim(TEXTS[0], "A1", raw="L1.1 > L2a.1")], "exclusions": []},
        {"claims": [claim(TEXTS[0], direction="neutral")], "exclusions": []},
        {"claims": []},
        {"claims": [], "exclusions": [{"verbatim_span": TEXTS[3], "reason": "Reuters"}]})]
    assert not good.failed and all(b.failed for b in bad)
    assert all(b.claims == [] and b.exclusions == [] for b in bad)
    n = verify.counts([good, *bad])
    assert (n["documents"], n["schema_failures"], n["claims"], n["claims_span_verified"]) == (7, 6, 1, 1)
