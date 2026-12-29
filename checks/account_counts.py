"""Term counts in the six ECB Accounts used to derive the criteria.

The script counts the sentences that match fixed patterns (wages, financial
stability, monetary aggregates, fragmentation, dissent and others) in three
parts of the Governing Council's discussion in each Account: the review, the
stance and the decisions. The patterns are listed in FAMILIES below, and every
matching sentence is listed in the report.

    python checks/account_counts.py \\
        --pdf criteria/sources/ecb_accounts_derivation6.pdf \\
        --out checks/account_counts_2026-11-08

Writes a Markdown report and a CSV of counts. ECB texts may be reproduced with
the source named.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

N_ACCOUNTS = 6
PARTS = ("review", "stance", "decisions")

ACCOUNT_START_RE = re.compile(r"Account of the monetary policy meeting", re.IGNORECASE)
# The meeting date in the title: "26-27 October 2022", "1-2 February 2023", "4 May 2023".
TITLE_DATE_RE = re.compile(r"(\d{1,2}(?:\s*[-–]\s*\d{1,2})?\s+[A-Z][a-z]+\s+\d{4})")
# The two page lines of the printed web page, at the end of every page:
# "03/09/2026, 23:47 Meeting of 13-14 December 2023" and
# "https://www.ecb.europa.eu/press/accounts/.../ecb.mg240118~57d24ff18f.en.html 2/21".
PAGE_LINE_RE = re.compile(
    r"^\s*(?:\d{2}/\d{2}/\d{4},\s*\d{1,2}:\d{2}\s+Meeting of\b.*"
    r"|https://www\.ecb\.europa\.eu/\S+\s+\d{1,3}/\d{1,3})\s*$", re.MULTILINE)
REVIEW_HEAD_RE = re.compile(r"2\.\s*Governing Council's discussion(?: and monetary policy decisions)?",
                            re.IGNORECASE)
STANCE_HEAD_RE = re.compile(r"Monetary policy stance and policy considerations", re.IGNORECASE)
DECISIONS_HEAD_RE = re.compile(r"Monetary policy decisions and communication", re.IGNORECASE)
# The decisions part ends at the closing paragraph; one Account (7-8 September
# 2022) has none, and ends at the sentence that follows it in the others.
END_RE = re.compile(r"Taking into account the foregoing discussion"
                    r"|The members of the Governing Council subsequently finalised the monetary "
                    r"policy statement", re.IGNORECASE)
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")


@dataclass(frozen=True)
class Family:
    name: str
    pattern: str
    covers: str
    tick_box: bool = False  # list each sentence with a box, marked [x] if in B3_MARKED

    def compiled(self) -> re.Pattern[str]:
        return re.compile(self.pattern, re.IGNORECASE)


_ATTRIBUTION_4 = r"argued|noted|highlighted|suggested"
_ATTRIBUTION_WIDE = (_ATTRIBUTION_4 + r"|recalled|underlined|remarked|stressed|emphasi[sz]ed"
                     r"|pointed out|observed|contended|cautioned|maintained|mentioned")
_QUANTITY_4 = r"some|a few|several|most"
_QUANTITY_WIDE = (_QUANTITY_4 + r"|many|a number of|a (?:very )?large number of|a majority of"
                  r"|all|other")

FAMILIES: list[Family] = [
    Family("wages", r"\bwages?\b", "wage, wages (also wage growth, wage-setting)"),
    Family("attribution_4", rf"\bit was (?:{_ATTRIBUTION_4})\b",
           "it was argued / noted / highlighted / suggested"),
    Family("attribution_wide", rf"\bit was (?:{_ATTRIBUTION_WIDE})\b",
           "the four, plus recalled, underlined, remarked, stressed, emphasised, pointed out, "
           "observed, contended, cautioned, maintained, mentioned"),
    Family("members_4", rf"\b(?:{_QUANTITY_4}) members\b", "some / a few / several / most members"),
    Family("members_wide", rf"\b(?:{_QUANTITY_WIDE}) members\b",
           "the four, plus many, a number of, a (very) large number of, a majority of, all, other "
           "members"),
    Family("financial_stability", r"\bfinancial stability\b", "financial stability"),
    Family("aggregates", r"\bM3\b|\bM1\b|\bbroad money\b|\bmoney growth\b|\bmonetary aggregates?\b",
           "M3, M1, broad money, money growth, monetary aggregates"),
    Family("fragmentation", r"\bfragment\w*", "fragment, fragmentation, fragmented",
           tick_box=True),
    Family("policy_path", r"data[- ]dependen\w*|meeting[- ]by[- ]meeting|pre-?commit\w*|pre-?set\s+(?:rate\s+)?path|pre-?determined\s+(?:rate\s+)?path|particular\s+rate\s+path",
           "data-dependent, meeting-by-meeting, pre-commitment, pre-set or predetermined "
           "(rate) path, particular rate path"),
    Family("dissent", r"\bdissent\w*|\bpreference for maintaining\b",
           "dissent, dissented, dissenting; preference for maintaining"),
    Family("euro_value",
           r"\b(?:depreciation|appreciation)\s+of\s+the\s+euro\b"
           r"|\b(?:stronger|weaker)\s+euro\b|\bexchange\s+rates?\b",
           "the euro's external value (as euro_value in checks/statement_counts.py)"),
]


# Fragmentation sentences marked by hand as the B3 sense (financial
# fragmentation), 08.11.2026; the other fragmentation sentences are about trade,
# supply chains or a fragmented global economy. Kept here so a re-run keeps them.
B3_MARKED = (
    "financial market fragmentation had not reappeared",
    "fragmentation concerns were limited",
)


def b3_marked(sentence: str) -> bool:
    return any(phrase in sentence for phrase in B3_MARKED)


@dataclass
class Account:
    date: str
    parts: dict[str, str] = field(default_factory=dict)

    @property
    def sort_key(self) -> datetime:
        last = re.sub(r"^\d{1,2}\s*[-–]\s*", "", self.date)
        return datetime.strptime(last, "%d %B %Y")


def normalise(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'")
    text = re.sub(r"(\w)-\s+(\w)", r"\1-\2", text)  # hyphen at a line break
    return re.sub(r"\s+", " ", text).strip()


def _between(text: str, start: re.Pattern[str], end: re.Pattern[str], what: str) -> tuple[str, int]:
    m = start.search(text)
    if m is None:
        raise ValueError(f"{what}: heading not found ({start.pattern})")
    e = end.search(text, m.end())
    if e is None:
        raise ValueError(f"{what}: end not found ({end.pattern})")
    return text[m.end():e.start()].strip(), e.start()


def split_account(text: str, date: str) -> Account:
    """The three parts of one Account's section 2, headings left out."""
    review, at = _between(text, REVIEW_HEAD_RE, STANCE_HEAD_RE, f"{date} review")
    rest = text[at:]
    stance, at2 = _between(rest, STANCE_HEAD_RE, DECISIONS_HEAD_RE, f"{date} stance")
    decisions, _ = _between(rest[at2:], DECISIONS_HEAD_RE, END_RE, f"{date} decisions")
    return Account(date, {"review": review, "stance": stance, "decisions": decisions})


def accounts_from_pages(pages: list[str]) -> list[Account]:
    """Page texts as extracted -> the Accounts, page lines removed."""
    text = normalise("\n".join(PAGE_LINE_RE.sub("", p) for p in pages))
    starts = list(ACCOUNT_START_RE.finditer(text))
    accounts = []
    for i, m in enumerate(starts):
        end = starts[i + 1].start() if i + 1 < len(starts) else len(text)
        body = text[m.start():end]
        d = TITLE_DATE_RE.search(body[:400])
        if d is None:
            raise ValueError(f"No meeting date in the title near: {body[:120]!r}")
        accounts.append(split_account(body, re.sub(r"\s*[-–]\s*", "-", d.group(1))))
    if len(accounts) != N_ACCOUNTS:
        raise ValueError(f"Expected {N_ACCOUNTS} Accounts, found {len(accounts)}: "
                         f"{[a.date for a in accounts]}")
    return sorted(accounts, key=lambda a: a.sort_key)


def load_accounts(pdf_path: Path) -> list[Account]:
    import pypdf
    reader = pypdf.PdfReader(str(pdf_path))
    return accounts_from_pages([page.extract_text() or "" for page in reader.pages])


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_SPLIT_RE.split(text) if s.strip()]


def matching_sentences(text: str, fam: Family) -> list[str]:
    """Distinct matching sentences, in first-occurrence order."""
    pat = fam.compiled()
    return list(dict.fromkeys(s for s in sentences(text) if pat.search(s)))


def raw_count(text: str, fam: Family) -> int:
    return len(fam.compiled().findall(text))


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def run(pdf: Path, out: Path) -> None:
    import pypdf
    accounts = load_accounts(pdf)
    rows = []
    listings: dict[str, list[tuple[str, str, str]]] = {f.name: [] for f in FAMILIES}
    for fam in FAMILIES:
        for a in accounts:
            for part in PARTS:
                sents = matching_sentences(a.parts[part], fam)
                rows.append({"account": a.date, "part": part, "family": fam.name,
                             "distinct_sentences": len(sents),
                             "raw": raw_count(a.parts[part], fam)})
                listings[fam.name].extend((a.date, part, s) for s in sents)

    out.parent.mkdir(parents=True, exist_ok=True)
    with out.with_suffix(".csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    def total(fam, key, part=None):
        return sum(r[key] for r in rows if r["family"] == fam.name and (part is None or r["part"] == part))

    md: list[str] = []
    md.append(f"# Term counts in the {N_ACCOUNTS} derivation Accounts\n")
    md.append(f"- Script: `checks/account_counts.py`; pypdf {pypdf.__version__}; "
              f"Python {sys.version.split()[0]}")
    md.append(f"- Input: `{pdf.name}`, SHA-256 `{sha256(pdf)}`")
    md.append("- Accounts: " + ", ".join(a.date for a in accounts))
    md.append("- Parts of section 2: review (to 'Monetary policy stance and policy "
              "considerations'), stance (to 'Monetary policy decisions and communication'), "
              "decisions (to 'Taking into account the foregoing discussion', or where an "
              "Account has no such paragraph to 'The members of the Governing Council "
              "subsequently finalised the monetary policy statement'); headings and the two "
              "page lines of each printed page removed. 'Distinct sentences' counts each "
              "sentence once per part.\n")
    md.append("## Summary\n")
    md.append(f"| Family | Covers | Accounts (of {N_ACCOUNTS}) | Distinct, review | "
              "Distinct, stance | Distinct, decisions | Distinct, all | Raw, all |")
    md.append("|---|---|---|---|---|---|---|---|")
    for fam in FAMILIES:
        n_acc = sum(any(r["distinct_sentences"] for r in rows
                        if r["family"] == fam.name and r["account"] == a.date) for a in accounts)
        md.append(f"| {fam.name} | {fam.covers} | {n_acc} | "
                  + " | ".join(str(total(fam, "distinct_sentences", p)) for p in PARTS)
                  + f" | {total(fam, 'distinct_sentences')} | {total(fam, 'raw')} |")
    md.append("\n## Distinct sentences and raw matches per Account and part\n")
    md.append("| Account | Part | " + " | ".join(f.name for f in FAMILIES) + " |")
    md.append("|---|---" + "|---" * len(FAMILIES) + "|")
    for a in accounts:
        for part in PARTS:
            cells = []
            for fam in FAMILIES:
                r = next(r for r in rows if r["account"] == a.date and r["part"] == part
                         and r["family"] == fam.name)
                cells.append(f"{r['distinct_sentences']} ({r['raw']})")
            md.append(f"| {a.date} | {part} | " + " | ".join(cells) + " |")
    md.append("\nEach cell: distinct sentences (raw matches).\n")
    md.append("## Matching sentences (distinct, per part)\n")
    for fam in FAMILIES:
        md.append(f"### {fam.name} ({len(listings[fam.name])})\n")
        md.append(f"Pattern: `{fam.pattern}`\n")
        if fam.tick_box:
            md.append("Mark [x] where the sentence uses the B3 sense.\n")
        for date, part, s in listings[fam.name]:
            box = ("[x] " if b3_marked(s) else "[ ] ") if fam.tick_box else ""
            md.append(f"- {box}{date}, {part}: {s}")
        md.append("")
    out.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pdf", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True, help="output path without extension")
    args = ap.parse_args()
    run(args.pdf, args.out)


if __name__ == "__main__":
    main()
