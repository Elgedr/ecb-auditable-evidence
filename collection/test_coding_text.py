"""Tests for the coding text (D13). Run: pytest -q

Every body is invented.
"""

import pytest

from registry import coding_text as ct
from registry.story_text import parse_story

BULLETS = ('<div><ul class="tr-summaryinfo">'
           '<li class="tr-summaryitem">Invented rates held</li>'
           '<li class="tr-summaryitem">Invented outlook kept</li></ul>'
           '<p class="tr-story-p1">FRANKFURT, March 10 (Reuters) - The invented bank held rates. '
           'Its chief spoke at 10 a.m. in Frankfurt.</p>'
           '<p>A second invented paragraph. It has two sentences.</p></div>')


def test_bullets_are_left_out_and_paragraphs_kept_apart():
    sentences, _ = ct.coding_text(BULLETS)
    assert [s.text for s in sentences] == [
        "The invented bank held rates.", "Its chief spoke at 10 a.m. in Frankfurt.",
        "A second invented paragraph.", "It has two sentences."]
    assert [s.paragraph for s in sentences] == [0, 0, 1, 1]


def test_a_story_of_bullets_only_keeps_them():
    brief = ('<div><ul class="tr-summaryinfo"><li class="tr-summaryitem">Invented first point.</li>'
             '<li class="tr-summaryitem">Invented second point.</li></ul></div>')
    parsed = parse_story(brief)
    assert parsed["paragraph_is_bullet"] == [True, True]
    assert ct.coding_paragraphs(parsed) == parsed["paragraphs"]


def test_no_sentence_crosses_a_paragraph_break():
    # Without its own full stop, the first paragraph would join the second
    # if the text were split as a whole.
    html = "<div><p>Invented heading without a stop</p><p>Next invented sentence. And one more.</p></div>"
    sentences, _ = ct.coding_text(html)
    assert [(s.paragraph, s.text) for s in sentences] == [
        (0, "Invented heading without a stop"), (1, "Next invented sentence."), (1, "And one more.")]


def test_the_hash_covers_the_whole_view():
    one = [ct.Sentence(0, "A."), ct.Sentence(0, "B.")]
    two = [ct.Sentence(0, "A."), ct.Sentence(1, "B.")]
    sha = lambda h, s, heads=(): ct.coding_text_sha256(h, ct.view_items(s, list(heads)))
    assert sha("H", one) != sha("H", two)                       # paragraphs
    assert sha("H", one) != sha("Other headline", one)          # the headline
    assert sha("H", one) != sha("H", one, [(0, "A HEADING")])   # a heading
    assert sha("H", one) == sha("H", list(one)) and len(sha("H", one)) == 64
    assert ct.view_items(two, [(1, "HEAD")]) == [
        [0, "sentence", "A."], [1, "heading", "HEAD"], [1, "sentence", "B."]]
    # The payload as D13 defines it: [headline, [[paragraph, kind, text], ...]].
    import hashlib
    assert sha("H", one) == hashlib.sha256(
        '["H",[[0,"sentence","A."],[0,"sentence","B."]]]'.encode()).hexdigest()


def test_another_pysbd_version_is_refused(monkeypatch):
    import pysbd
    monkeypatch.setattr(pysbd, "__version__", "0.3.5")
    with pytest.raises(RuntimeError, match="requires 0.3.4"):
        ct.split_sentences(["Invented."])


def test_paragraph_flags_change_no_cleaned_text():
    s = parse_story(BULLETS)
    assert len(s["paragraph_is_bullet"]) == len(s["paragraphs"])
    assert " ".join(s["paragraphs"]).split() == s["body_words"]


# --- the stored coding text and its view (D13) ------------------------------------

import json

from registry.store import Registry, RegistryError

M = "2025-04-17"
BODY = ("<div><p class=\"tr-story-p1\">FRANKFURT, March 10 (Reuters) - "
        + " ".join(f"Invented sentence number {i} about rates." for i in range(30))
        + "</p><p>A closing invented paragraph.</p></div>")


@pytest.fixture
def ranked(tmp_path):
    from test_registry import register
    reg = Registry.init(tmp_path)
    reg.add_query(target_meeting_id=M, method="app", query_text="ECB", date_from="2025-03-07",
                  date_to="2025-04-16", date_zone="Europe/Berlin",
                  run_at_utc="2025-11-01T10:00:00Z", hits=5, tool_version="test")
    reg.import_candidates("Q0001", [{"story_id": f"m{i}", "headline": f"Invented headline {i}",
                                     "published_at_utc": f"2025-03-1{i}T09:00:00Z"} for i in range(3)])
    register(reg, {f"m{i}": BODY for i in range(3)})
    reg.apply_screening([{"candidate_id": c.candidate_id, "doc_type": "news"} for c in reg.candidates])
    reg.rank_meeting(M)
    reg.add_documents(M)
    return reg


def test_build_stores_sentences_view_and_hash(ranked, tmp_path):
    report = ranked.build_coding_texts()
    assert report["built"] == 3
    d = Registry.load(tmp_path, check_files=True).documents[0]
    record = json.loads((tmp_path / "coding" / f"{d.document_id}.json").read_text())
    assert record["sha256"] == d.coding_text_sha256 and record["pysbd"] == "0.3.4"
    assert record["sentences"][0] == {"n": 1, "paragraph": 0, "text": "Invented sentence number 0 about rates."}
    view = (tmp_path / "coding" / "views" / f"{d.document_id}.txt").read_text()
    assert view.splitlines()[3].startswith("Invented headline")
    assert "S1  Invented sentence number 0" in view and "\n\nS31  A closing invented paragraph." in view
    assert "FRANKFURT" not in view and "2025" not in view and M not in view
    assert ranked.build_coding_texts()["already_built"] == 3        # made once


def test_a_changed_split_is_refused_and_a_tampered_file_is_caught(ranked, tmp_path, monkeypatch):
    ranked.build_coding_texts()
    from registry import coding_text as ct
    real = ct.coding_text

    def first_sentence_only(html):          # as if the split rule had changed
        sentences, headings = real(html)
        return sentences[:1], headings

    monkeypatch.setattr(ct, "coding_text", first_sentence_only)
    with pytest.raises(RegistryError, match="split is made once"):
        Registry.load(tmp_path).build_coding_texts()
    monkeypatch.setattr(ct, "coding_text", real)
    d = ranked.documents[0]
    path = tmp_path / "coding" / f"{d.document_id}.json"
    rec = json.loads(path.read_text())
    rec["sha256"] = "0" * 64
    path.write_text(json.dumps(rec))
    with pytest.raises(RegistryError, match="does not match coding_text_sha256"):
        Registry.load(tmp_path, check_files=True)


def test_the_view_command_for_the_format_check(ranked, tmp_path, capsys):
    import registry_cli
    out = tmp_path / "work" / "format_check"
    assert registry_cli.main(["--root", str(tmp_path), "coding-text", "m0", "--out", str(out)]) == 0
    assert "31 sentences" in capsys.readouterr().out
    assert len(list(out.glob("doc_*.txt"))) == 1
    with pytest.raises(SystemExit, match="inside the code repository"):
        registry_cli.main(["--root", str(tmp_path), "coding-text", "m0",
                           "--out", str(registry_cli.REPO / "collection" / "never")])


def test_only_the_given_documents_are_built(ranked, tmp_path):
    one = ranked.documents[1].document_id
    assert registry_cli_main(tmp_path, ["build-coding-texts", "--documents", one]) == 0
    loaded = Registry.load(tmp_path)
    assert [d.document_id for d in loaded.documents if d.coding_text_sha256] == [one]
    assert sorted(p.stem for p in (tmp_path / "coding" / "views").iterdir()) == [one]
    with pytest.raises(RegistryError, match="not a registered document"):
        loaded.build_coding_texts(document_ids=["doc_0000000000"])


def registry_cli_main(root, argv):
    import registry_cli
    return registry_cli.main(["--root", str(root)] + argv)
