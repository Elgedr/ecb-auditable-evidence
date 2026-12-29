"""Regression test for checks/statement_counts.py (counts reported in thesis section 4.5).

Run: python -m pytest checks/test_statement_counts.py
"""
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import statement_counts as sc  # noqa: E402

PDF = HERE.parent / "criteria" / "sources" / "ecb_statements_sample13.pdf"

# family: (statements with a match, distinct sentences, raw matches in whole document)
EXPECTED = {
    "wages": (13, 45, 60),
    "euro_value": (3, 4, 4),
    "geopolitics": (12, 27, 28),
    "trade_or_tariffs": (6, 16, 17),
    "tariffs": (3, 5, 5),
    "fiscal": (12, 17, 18),
    "fiscal_to_policy": (4, 4, 4),
    "financial_stability": (1, 2, 2),
    "monetary_aggregates": (6, 6, 8),
    "transmission": (12, 45, 125),
    "fragmentation": (4, 4, 4),
    "tpi": (0, 0, 13),
    "policy_path": (13, 21, 110),
}


@pytest.fixture(scope="module")
def docs():
    return sc.load_documents(PDF)


def test_thirteen_documents_in_date_order(docs):
    assert [d.date for d in docs] == sc.EXPECTED_DATES


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_counts(docs, name):
    fam = next(f for f in sc.FAMILIES if f.name == name)
    per_doc = [sc.matching_sentences(d.statement, fam) for d in docs]
    n_docs = sum(bool(s) for s in per_doc)
    distinct = sum(len(s) for s in per_doc)
    raw_all = sum(sc.raw_count(d.statement, fam) + sc.raw_count(d.release, fam) for d in docs)
    assert (n_docs, distinct, raw_all) == EXPECTED[name]


def test_quote_outside_sample(docs):
    q = sc.QUOTES[1].lower()
    assert not any(q in (d.statement + " " + d.release).lower() for d in docs)


def test_a_rerun_reproduces_the_committed_csv_byte_for_byte(tmp_path):
    """LF line endings, so the re-run matches the CSV in the repository (and its SHA-256)."""
    sc.run(PDF, tmp_path / "out")
    committed = HERE / "statement_counts_2026-11-08.csv"
    assert (tmp_path / "out.csv").read_bytes() == committed.read_bytes()
