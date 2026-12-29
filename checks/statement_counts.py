"""Term counts in the thirteen ECB monetary policy statements used to derive the criteria.

The script counts the distinct sentences that match fixed patterns (exchange
rate, external environment, wages, fiscal policy, financial stability, monetary
aggregates) in the press-conference text of each statement. The patterns are
listed in FAMILIES below.

    python checks/statement_counts.py \\
        --pdf criteria/sources/ecb_statements_sample13.pdf \\
        --out checks/statement_counts_2026-11-08

Writes a Markdown report and a CSV of counts. ECB texts may be reproduced with
the source named.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pypdf

EXPECTED_DATES = [
    "8 September 2022", "2 February 2023", "4 May 2023", "27 July 2023",
    "26 October 2023", "25 January 2024", "11 April 2024", "18 July 2024",
    "17 October 2024", "30 January 2025", "24 July 2025", "18 December 2025",
    "19 March 2026",
]

HEADER_RE = re.compile(
    r"Combined monetary policy decisions and statement (\d{1,2} [A-Z][a-z]+ \d{4})")
STATEMENT_START_RE = re.compile(r"Monetary policy statement Press conference")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")


@dataclass(frozen=True)
class Family:
    name: str
    patterns: tuple[str, ...]  # all must match the same sentence
    covers: str
    draft_figure: str  # what the draft or Word file states, for comparison
    show_previous: bool = False  # print the preceding sentence in the listing

    def compiled(self) -> list[re.Pattern[str]]:
        return [re.compile(p, re.IGNORECASE) for p in self.patterns]


FAMILIES: list[Family] = [
    Family("wages", (r"\bwages?\b",),
           "wage, wages (also wage growth, wage tracker, wage-setting)",
           "draft and Word: 60"),
    Family("euro_value",
           (r"\b(?:depreciation|appreciation)\s+of\s+the\s+euro\b"
            r"|\b(?:stronger|weaker)\s+euro\b|\bexchange\s+rates?\b",),
           "the euro's external value: depreciation/appreciation of the euro, "
           "stronger/weaker euro, exchange rate",
           "draft and Word: 42"),
    Family("euro_other", (r"\beuro\b(?!\s+area)",),
           "every 'euro' not followed by 'area' (control list for euro_value)",
           "-"),
    Family("geopolitics", (r"\bgeopolitic\w*",),
           "geopolitical, geopolitics", "draft and Word: 28"),
    Family("trade_tensions", (r"\btrade\s+(?:tensions?|disputes?|polic\w*|frictions?)",),
           "trade tensions, disputes, policy/policies, frictions",
           "draft: 17 together with tariffs"),
    Family("tariffs", (r"\btariffs?\b",), "tariff, tariffs",
           "Word: 5, all in 2025-26"),
    Family("trade_or_tariffs",
           (r"\btrade\s+(?:tensions?|disputes?|polic\w*|frictions?)|\btariffs?\b",),
           "either of the two families above (each sentence once)",
           "draft: 17"),
    Family("fiscal", (r"\bfiscal\b",), "every use of 'fiscal'",
           "draft: 6; Word: 18"),
    Family("fiscal_to_policy",
           (r"stronger monetary policy response|even tighter monetary policy",),
           "sentences saying government measures would call for a tighter "
           "monetary policy", "draft: 'in every case as contextual reference'",
           show_previous=True),
    Family("fiscal_to_inflation",
           (r"\bfiscal\b|support measures|(?:defence|infrastructure|public|government)\s+"
            r"(?:and infrastructure\s+)?spending",
            r"inflation"),
           "sentences linking fiscal measures or public spending to inflation",
           "-"),
    Family("financial_stability", (r"\bfinancial stability\b",),
           "financial stability", "draft and Word: 2"),
    Family("monetary_aggregates",
           (r"\bM3\b|\bbroad money\b|\bmoney growth\b|\bmonetary aggregates?\b",),
           "M3, broad money, money growth, monetary aggregates",
           "draft: 'duly reported in the monetary policy statements'"),
    Family("transmission", (r"\btransmi\w*",), "transmission, transmitted, transmitting",
           "derivation record: 71"),
    Family("fragmentation", (r"\bfragment\w*",), "fragment, fragmentation, fragmented",
           "derivation record: 14, with the TPI"),
    Family("tpi", (r"Transmission Protection Instrument",), "the TPI by name",
           "derivation record: 14, with fragmentation"),
    Family("policy_path", (r"data[- ]dependen\w*|meeting[- ]by[- ]meeting|pre-?commit\w*|pre-?set\s+(?:rate\s+)?path|pre-?determined\s+(?:rate\s+)?path|particular\s+rate\s+path",),
           "data-dependent, meeting-by-meeting, pre-commitment, pre-set or predetermined "
           "(rate) path, particular rate path", "-"),
]

# Quotations used in thesis section 4.5: where (if anywhere) do they occur?
QUOTES = [
    "The depreciation of the euro has also added to the build-up of inflationary pressures",
    "the outlook is still uncertain, owing particularly to ongoing global trade disputes "
    "and geopolitical tensions",
    "Macroprudential policy remains the first line of defence against the build-up of "
    "financial vulnerabilities",
]


@dataclass
class Document:
    date: str
    release: str
    statement: str

    @property
    def sort_key(self) -> datetime:
        return datetime.strptime(self.date, "%d %B %Y")


def normalise(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"(\w)-\s+(\w)", r"\1-\2", text)  # hyphen at a line break
    return re.sub(r"\s+", " ", text).strip()


def load_documents(pdf_path: Path) -> list[Document]:
    reader = pypdf.PdfReader(str(pdf_path))
    text = normalise("\n".join(page.extract_text() or "" for page in reader.pages))
    headers = list(HEADER_RE.finditer(text))
    docs: list[Document] = []
    for i, m in enumerate(headers):
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        body = text[m.start():end]
        split = STATEMENT_START_RE.search(body)
        if split is None:
            raise ValueError(f"No 'Monetary policy statement' part in {m.group(1)}")
        docs.append(Document(m.group(1), body[:split.start()], body[split.start():]))
    found = sorted(d.date for d in docs)
    if found != sorted(EXPECTED_DATES):
        raise ValueError(f"Unexpected documents: {found}")
    return sorted(docs, key=lambda d: d.sort_key)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]


def matching_sentences(text: str, fam: Family) -> list[tuple[str, str]]:
    """Distinct matching sentences, in first-occurrence order, with the sentence before."""
    pats = fam.compiled()
    seen: dict[str, str] = {}
    sents = sentences(text)
    for i, s in enumerate(sents):
        if all(p.search(s) for p in pats):
            seen.setdefault(s, sents[i - 1] if i else "")
    return [(prev, s) for s, prev in seen.items()]


def raw_count(text: str, fam: Family) -> int:
    if len(fam.patterns) > 1:  # co-occurrence family: count sentences, not matches
        pats = fam.compiled()
        return sum(all(p.search(s) for p in pats) for s in sentences(text))
    return len(fam.compiled()[0].findall(text))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def run(pdf: Path, out: Path) -> None:
    docs = load_documents(pdf)
    rows = []
    summary = []
    listings: dict[str, list[tuple[str, str, str]]] = {f.name: [] for f in FAMILIES}
    for fam in FAMILIES:
        n_docs = distinct = raw_stmt = raw_all = 0
        for d in docs:
            sents = matching_sentences(d.statement, fam)
            rs, rr = raw_count(d.statement, fam), raw_count(d.release, fam)
            rows.append({"statement": d.date, "family": fam.name,
                         "distinct_sentences": len(sents), "raw_statement": rs,
                         "raw_release": rr, "raw_whole_document": rs + rr})
            n_docs += bool(sents)
            distinct += len(sents)
            raw_stmt += rs
            raw_all += rs + rr
            listings[fam.name].extend((d.date, prev, s) for prev, s in sents)
        summary.append((fam, n_docs, distinct, raw_stmt, raw_all))

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    md: list[str] = []
    md.append("# Term counts in the 13 sample monetary policy statements\n")
    md.append(f"- Script: `checks/statement_counts.py`; pypdf {pypdf.__version__}; "
              f"Python {sys.version.split()[0]}")
    md.append(f"- Input: `{pdf.name}`, SHA-256 `{sha256(pdf)}`")
    md.append("- Unit: the monetary policy statement (press-conference text). "
              "'Distinct sentences' removes the repeats between opening and conclusion. "
              "'Whole document' adds the press release, as the earlier counts did.\n")
    md.append("## Summary\n")
    md.append("| Family | Covers | Statements (of 13) | Distinct sentences | "
              "Raw, statement | Raw, whole document | Earlier figure |")
    md.append("|---|---|---|---|---|---|---|")
    for fam, n_docs, distinct, raw_stmt, raw_all in summary:
        md.append(f"| {fam.name} | {fam.covers} | {n_docs} | {distinct} | {raw_stmt} | "
                  f"{raw_all} | {fam.draft_figure} |")
    md.append("\n## Distinct sentences per statement\n")
    md.append("| Statement | " + " | ".join(f.name for f in FAMILIES) + " |")
    md.append("|---" * (len(FAMILIES) + 1) + "|")
    for d in docs:
        cells = [str(next(r["distinct_sentences"] for r in rows
                          if r["statement"] == d.date and r["family"] == f.name))
                 for f in FAMILIES]
        md.append(f"| {d.date} | " + " | ".join(cells) + " |")
    md.append("\n## Quotations used in section 4.5\n")
    for q in QUOTES:
        where = [d.date for d in docs
                 if normalise(q).lower() in (d.statement + " " + d.release).lower()]
        md.append(f"- \"{q}\": {', '.join(where) if where else 'NOT in the 13 statements'}")
    md.append("\n## Matching sentences (statement part, distinct)\n")
    for fam in FAMILIES:
        md.append(f"### {fam.name} ({len(listings[fam.name])})\n")
        md.append("Patterns: " + " AND ".join(f"`{p}`" for p in fam.patterns) + "\n")
        for date, prev, s in listings[fam.name]:
            before = f" [previous sentence: {prev}]" if fam.show_previous else ""
            md.append(f"- {date}: {s}{before}")
        md.append("")
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True,
                    help="output path without extension")
    args = ap.parse_args()
    run(args.pdf, args.out)


if __name__ == "__main__":
    main()
