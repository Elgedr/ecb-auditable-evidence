"""Tests for checks/account_counts.py: the split of each Account into its three
parts and the families, on invented text; and, once the PDF is in
criteria/sources/, a run on it.

Run: python -m pytest checks/test_account_counts.py
"""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import account_counts as ac  # noqa: E402

PDF = HERE.parent / "criteria" / "sources" / "ecb_accounts_derivation6.pdf"
DATES = ["26-27 October 2022", "1-2 February 2023", "3-4 May 2023", "26-27 July 2023",
         "25-26 October 2023", "24-25 January 2024"]


def invented_account(date: str) -> list[str]:
    """Two pages of one invented Account, with a page line on each page."""
    return [
        f"Account of the monetary policy meeting of the Governing Council held on {date}\n"
        f"1. Review of financial, economic and monetary developments\n"
        f"Invented review text in section 1 where some members would not count.\n"
        f"2. Governing Council’s discussion and monetary policy decisions\n"
        f"Economic, monetary and financial analyses\n"
        f"It was argued that wages were rising. Some members noted that M3 growth\n"
        f"03/09/2026, 23:47 Meeting of {date}\n"
        f"https://www.ecb.europa.eu/press/accounts/2024/html/ecb.mg000000~0000000000.en.html 1/2\n",
        f"was weak.\n"
        f"It was recalled that fragmentation risks had receded. Many members agreed.\n"
        f"Monetary policy stance and policy considerations\n"
        f"Most members saw a stronger euro. Financial stability was not at risk.\n"
        f"Monetary policy decisions and communication\n"
        f"A few members expressed a preference for maintaining rates. One member dissented.\n"
        f"Taking into account the foregoing discussion, the Governing Council decided.\n"
        f"03/09/2026, 23:47 Meeting of {date}\n"
        f"https://www.ecb.europa.eu/press/accounts/2024/html/ecb.mg000000~0000000000.en.html 2/2\n",
    ]


@pytest.fixture
def accounts():
    pages = [p for d in DATES for p in invented_account(d)]
    return ac.accounts_from_pages(pages)


def test_six_accounts_in_date_order_with_three_parts(accounts):
    assert [a.date for a in accounts] == DATES
    a = accounts[0]
    assert a.parts["review"].startswith("Economic, monetary and financial analyses")
    assert a.parts["review"].endswith("Many members agreed.")
    assert a.parts["stance"] == "Most members saw a stronger euro. Financial stability was not at risk."
    assert a.parts["decisions"].endswith("One member dissented.")


def test_page_lines_section_one_and_headings_are_not_counted(accounts):
    text = " ".join(accounts[0].parts.values())
    assert "Meeting of" not in text and "ecb.europa.eu" not in text
    assert "Some members noted that M3 growth was weak." in text   # joined across the page
    assert "Governing Council's discussion" not in text
    assert "section 1" not in text and "Taking into account" not in text


@pytest.mark.parametrize("family, part, expected", [
    ("wages", "review", 1),
    ("attribution_4", "review", 1),          # it was argued; not "it was recalled"
    ("attribution_wide", "review", 2),       # argued and recalled
    ("members_4", "review", 1),              # some members; not "many members"
    ("members_wide", "review", 2),           # some and many
    ("members_4", "stance", 1),              # most members
    ("members_4", "decisions", 1),           # a few members
    ("aggregates", "review", 1),
    ("fragmentation", "review", 1),
    ("financial_stability", "stance", 1),
    ("euro_value", "stance", 1),
    ("dissent", "decisions", 2),             # preference for maintaining; dissented
])
def test_families(accounts, family, part, expected):
    fam = next(f for f in ac.FAMILIES if f.name == family)
    assert len(ac.matching_sentences(accounts[0].parts[part], fam)) == expected


def test_a_missing_heading_stops_the_run():
    pages = [p.replace("Monetary policy stance and policy considerations", "Invented")
             for d in DATES for p in invented_account(d)]
    with pytest.raises(ValueError, match="stance|review"):
        ac.accounts_from_pages(pages)


def test_another_number_of_accounts_stops_the_run():
    with pytest.raises(ValueError, match="Expected 6 Accounts"):
        ac.accounts_from_pages([p for d in DATES[:5] for p in invented_account(d)])


@pytest.mark.skipif(not PDF.exists(), reason="criteria/sources/ecb_accounts_derivation6.pdf not added yet")
def test_the_pdf_gives_six_accounts_with_three_parts():
    accounts = ac.load_accounts(PDF)
    assert len(accounts) == 6
    assert all(a.parts[p] for a in accounts for p in ac.PARTS)
    assert "Meeting of" not in " ".join(a.parts[p] for a in accounts for p in ac.PARTS)


@pytest.mark.skipif(not (HERE / "account_counts_2026-11-08.csv").exists(),
                    reason="no committed report yet")
def test_a_rerun_reproduces_the_committed_csv_byte_for_byte(tmp_path):
    ac.run(PDF, tmp_path / "out")
    assert (tmp_path / "out.csv").read_bytes() == (HERE / "account_counts_2026-11-08.csv").read_bytes()


def test_an_account_without_the_closing_paragraph_ends_at_the_next_sentence():
    pages = [p for d in DATES for p in invented_account(d)]
    pages[1] = pages[1].replace(
        "Taking into account the foregoing discussion, the Governing Council decided.",
        "The members of the Governing Council subsequently finalised the monetary policy statement.")
    accounts = ac.accounts_from_pages(pages)
    assert accounts[0].parts["decisions"].endswith("One member dissented.")


def test_b3_marks_are_exactly_the_two_hand_marked_sentences():
    marked = [s for s in (
        "It was also noted that financial market fragmentation had not reappeared since then.",
        "In addition, markets were currently functioning smoothly and fragmentation concerns were limited.",
        "Concern was expressed about the fragmentation of the global trading system.",
        "A more fragmented global economy posed upside risks.") if ac.b3_marked(s)]
    assert len(marked) == 2 and all("trading" not in m and "economy" not in m for m in marked)


@pytest.mark.skipif(not PDF.exists(), reason="criteria/sources/ecb_accounts_derivation6.pdf not added yet")
def test_the_report_marks_exactly_two_fragmentation_sentences(tmp_path):
    ac.run(PDF, tmp_path / "out")
    lines = (tmp_path / "out.md").read_text().splitlines()
    marked = [l for l in lines if l.startswith("- [x]")]
    assert len(marked) == 2
    assert any("financial market fragmentation had not reappeared" in l for l in marked)
    assert any("fragmentation concerns were limited" in l for l in marked)
    assert sum(l.startswith("- [ ]") for l in lines) == 9


@pytest.mark.skipif(not PDF.exists(), reason="criteria/sources/ecb_accounts_derivation6.pdf not added yet")
def test_policy_path_counts():
    fam = next(f for f in ac.FAMILIES if f.name == "policy_path")
    accounts = ac.load_accounts(PDF)
    per = {p: [len(ac.matching_sentences(a.parts[p], fam)) for a in accounts] for p in ac.PARTS}
    assert per["review"] == [0] * 6
    assert per["stance"] == [0, 0, 0, 3, 0, 0]          # 5-6 June 2024 only
    assert per["decisions"] == [2, 1, 2, 1, 2, 6]


def test_policy_path_on_invented_text():
    fam = next(f for f in ac.FAMILIES if f.name == "policy_path")
    for s in ("The approach remained data-dependent.", "Decisions were taken meeting by meeting.",
              "There was no pre-commitment to a particular rate path.", "It did not follow a pre-set path.",
              "It was not on a predetermined rate path."):
        assert ac.matching_sentences(s, fam) == [s]
    assert ac.matching_sentences("The data were dependable and the meeting ended.", fam) == []
