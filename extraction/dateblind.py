"""The date-removal rule of the date-blind run (predictions row 40).

blind(record) returns a copy of a coding text in which every written date is
replaced by "[removed]", the token the gold views use. It never splits, joins
or drops a sentence, so sentence numbers stay the same. The stored record is
never changed.

Six patterns are applied in order: full dates, month and year, month and day,
quarters with a year, years, and month names used as dates. Amounts such as
"2025 million" stay, and "May" and "March" count only where they cannot be
verbs. Weekdays and relative dates ("next week") stay.

CASES holds the invented sentences the rule is tested on; date-rule-freeze runs
them before the rule is frozen.
"""

from __future__ import annotations

import copy
import hashlib
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO / "collection") not in sys.path:
    sys.path.insert(0, str(REPO / "collection"))

from registry import coding_text     # noqa: E402

TOKEN = "[removed]"
FILE = Path(__file__).resolve()

_FULL = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
         "October", "November", "December")
_ABBR = ("Sept", "Jan", "Feb", "Mar", "Apr", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MONTH = r"(?:" + "|".join(_FULL) + r"|(?:" + "|".join(_ABBR) + r")\.?)"
DAY = r"(?:3[01]|[12]\d|0?[1-9])(?:st|nd|rd|th)?"
DAYS = rf"{DAY}(?:[-–]{DAY})?"          # "14-15 June", a two-day meeting
YEAR = r"(?:199\d|20[0-3]\d)"
YY = r"(?:9\d|[0-3]\d)"
APOS = r"['’]"
NOT_NUMBER_BEFORE = r"(?<![\w.,/$€£¥-])"
NOT_NUMBER_AFTER = r"(?![\w%]|[.,]\d)"
NOT_AMOUNT = (r"(?!\s?(?:%|bps?\b|basis points?\b|points?\b|per ?cent\b|percent\b"
              r"|million\b|mln\b|billion\b|bln\b|trillion\b|tn\b|euros?\b|dollars?\b))")
CURRENCY = r"(?<![$€£¥])(?<![$€£¥] )(?<!EUR)(?<!USD)(?<!EUR )(?<!USD )"
YEAR_BEFORE = r"(?:(?<![\w.,/$€£¥-])|(?<=[A-Za-z]-))"     # "mid-2026", never "-2025" alone

PATTERNS: tuple[tuple[str, re.Pattern], ...] = (
    ("full_date", re.compile(
        rf"\b{DAYS}(?: of)? {MONTH},? {YEAR}\b"
        rf"|\b{MONTH} {DAYS},? {YEAR}\b"
        rf"|{NOT_NUMBER_BEFORE}{YEAR}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]){NOT_NUMBER_AFTER}"
        rf"|{NOT_NUMBER_BEFORE}(?:0?[1-9]|[12]\d|3[01])([/.])(?:0?[1-9]|1[0-2])\1{YEAR}{NOT_NUMBER_AFTER}")),
    ("month_year", re.compile(rf"\b{MONTH}(?: of)?,? (?:{YEAR}\b|{APOS}{YY}\b)")),
    ("month_day", re.compile(rf"\b{MONTH} {DAYS}{NOT_NUMBER_AFTER}|{NOT_NUMBER_BEFORE}\b{DAYS}(?: of)? {MONTH}(?!\w)")),
    ("quarter_year", re.compile(
        rf"\b(?:Q[1-4]|H[12])(?: |/|{APOS}|-)?(?:{YEAR}|{YY})\b|\b[1-4]Q{YY}\b|\b[12]H{YY}\b"
        rf"|\b{YEAR}(?: ?|-)(?:Q[1-4]|H[12])\b")),
    ("year", re.compile(
        rf"{CURRENCY}{YEAR_BEFORE}\b{YEAR}(?:[-/–](?:{YEAR}|{YY}))?{NOT_NUMBER_AFTER}{NOT_AMOUNT}"
        rf"|(?<![\w'’]){APOS}{YY}(?![\w%]|[.,]\d){NOT_AMOUNT}")),
    ("month", re.compile(
        r"\b(?:January|February|April|June|July|August|September|October|November|December)\b"
        r"|\b(?:Sept|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)(?=\.)"
        r"|(?<!^)(?<!^[\"“‘'(])\bMarch\b"
        rf"|\bMarch(?={APOS}s\b| meeting\b)"
        r"|(?P<keep>\b(?i:in|since|by|until|from|before|after|through|early|late|mid|last|next|this|of)[ -])May\b"
        rf"|\bMay(?={APOS}s\b| meeting\b)")),
    # "May" in a list next to a month already removed, either side
    ("month", re.compile(
        r"(?P<keep>\[removed\](?:, | and | or | to |-|–|/))May\b"
        r"|\bMay(?=(?:, | and | or | to |-|–|/)\[removed\])")),
)
NAMES = tuple(dict.fromkeys(name for name, _ in PATTERNS))


def _sub(pattern: re.Pattern, text: str) -> tuple[str, int]:
    """Replace each match by the token; the word kept before "May" (in, by
    ...) stays."""
    return pattern.subn(lambda m: (m.groupdict().get("keep") or "") + TOKEN, text)


def blind_text(text: str) -> tuple[str, dict[str, int]]:
    counts = dict.fromkeys(NAMES, 0)
    for name, pattern in PATTERNS:
        while True:                 # until stable: "May, May and June" needs two passes
            text, n = _sub(pattern, text)
            counts[name] += n
            if not n or name != "month":
                break
    return text, counts


def blind(record: dict) -> tuple[dict, dict[str, int]]:
    """A new record with every written date removed, and the counts by
    pattern. Sentence numbers, paragraphs and headings keep their places."""
    out = copy.deepcopy(record)
    total = dict.fromkeys(NAMES, 0)

    def apply(text):
        new, n = blind_text(text)
        for k, v in n.items():
            total[k] += v
        return new
    out["headline"] = apply(record["headline"])
    for s in out["sentences"]:
        s["text"] = apply(s["text"])
    for h in out["headings"]:
        h["text"] = apply(h["text"])
    sentences = [coding_text.Sentence(s["paragraph"], s["text"]) for s in out["sentences"]]
    headings = [(h["paragraph"], h["text"]) for h in out["headings"]]
    out["original_sha256"] = record["sha256"]
    out["sha256"] = coding_text.coding_text_sha256(out["headline"], coding_text.view_items(sentences, headings))
    out["date_blind"] = {"rule_sha256": sha256(), "removed": total}
    return out, total


def sha256() -> str:
    return hashlib.sha256(FILE.read_bytes()).hexdigest()


# Invented sentences, and what each must become. R stands for the token.
R = TOKEN
CASES: tuple[tuple[str, str], ...] = (
    # 1 full dates
    ("The invented board met on 14 June 2025 to discuss rates.", f"The invented board met on {R} to discuss rates."),
    ("It met on June 14, 2025, in Frankfurt.", f"It met on {R}, in Frankfurt."),
    ("The 14th of June 2025 was the invented date.", f"The {R} was the invented date."),
    ("The invented release is dated 2025-06-14.", f"The invented release is dated {R}."),
    ("Data published 14/06/2025 showed little change.", f"Data published {R} showed little change."),
    ("Data published 14.06.2025 showed little change.", f"Data published {R} showed little change."),
    ("On Thursday, June 5, 2025 the invented bank cut.", f"On Thursday, {R} the invented bank cut."),
    # 2 month with year
    ("Inflation rose in June 2025, invented figures show.", f"Inflation rose in {R}, invented figures show."),
    ("Inflation rose in Jun. 2025, invented figures show.", f"Inflation rose in {R}, invented figures show."),
    ("The invented peak came in June of 2025.", f"The invented peak came in {R}."),
    ("The invented peak came in October '22.", f"The invented peak came in {R}."),
    # 3 month with day
    ("The invented meeting is on June 14.", f"The invented meeting is on {R}."),
    ("The invented meeting is on 14 June.", f"The invented meeting is on {R}."),
    ("The invented meeting is on June 14th, a Thursday.", f"The invented meeting is on {R}, a Thursday."),
    ("The invented decision on May 5 was a surprise.", f"The invented decision on {R} was a surprise."),
    ("Invented minutes of 3 March showed a split.", f"Invented minutes of {R} showed a split."),
    ("The invented council meets on 14-15 June.", f"The invented council meets on {R}."),
    ("The invented council met on June 14-15, 2025.", f"The invented council met on {R}."),
    ("The invented decision came on Dec. 14.", f"The invented decision came on {R}."),
    # 4, 5 years and their forms
    ("Invented growth was weak in 2025.", f"Invented growth was weak in {R}."),
    ("The invented bank's 2025's outlook was cut.", f"The invented bank's {R}'s outlook was cut."),
    ("The invented 2024-25 budget was tight.", f"The invented {R} budget was tight."),
    ("The invented 2025/26 season is long.", f"The invented {R} season is long."),
    ("Rates peaked in '23 and fell in ’24, it said.", f"Rates peaked in {R} and fell in {R}, it said."),
    ("Invented growth in Q2 2025 was 0.1%.", f"Invented growth in {R} was 0.1%."),
    ("Invented growth in 2Q25 was 0.1%.", f"Invented growth in {R} was 0.1%."),
    ("Invented growth in H1 2025 was weak.", f"Invented growth in {R} was weak."),
    ("Inflation was 2.1% in 1999, an invented low.", f"Inflation was 2.1% in {R}, an invented low."),
    ("By 2039 the invented debt will have doubled.", f"By {R} the invented debt will have doubled."),
    ("Invented rates will stay high until mid-2026.", f"Invented rates will stay high until mid-{R}."),
    ("The invented bank sees a cut by end-2025 or early-2026.",
     f"The invented bank sees a cut by end-{R} or early-{R}."),
    ("Invented pre-2020 and post-2022 rules differ.", f"Invented pre-{R} and post-{R} rules differ."),
    ("Invented output (2024) rose, as in 2022 and 2023.", f"Invented output ({R}) rose, as in {R} and {R}."),
    ("Invented growth in the third quarter of 2025 was weak.",
     f"Invented growth in the third quarter of {R} was weak."),
    # 6 month names used as dates
    ("The invented bank cut in June.", f"The invented bank cut in {R}."),
    ("Analysts expect a move at the June meeting.", f"Analysts expect a move at the {R} meeting."),
    ("Prices have risen since July, invented data show.", f"Prices have risen since {R}, invented data show."),
    ("June's invented figures were weak.", f"{R}'s invented figures were weak."),
    ("The invented survey ended in Sept. and was published later.",
     f"The invented survey ended in {R}. and was published later."),
    ("The invented bank may cut in May.", f"The invented bank may cut in {R}."),
    ("A cut by mid-May is priced in.", f"A cut by mid-{R} is priced in."),
    ("The May meeting is the invented focus.", f"The {R} meeting is the invented focus."),
    ("May's invented data were mixed.", f"{R}'s invented data were mixed."),
    ("In May the invented index fell.", f"In {R} the invented index fell."),
    ("Policymakers met in March and in April.", f"Policymakers met in {R} and in {R}."),
    ("March's invented data were strong.", f"{R}'s invented data were strong."),
    ("The invented council cut at its March, May, June and July meetings.",
     f"The invented council cut at its {R}, {R}, {R} and {R} meetings."),
    ("Invented prices rose in April and May.", f"Invented prices rose in {R} and {R}."),
    ("The invented May-June rally faded.", f"The invented {R}-{R} rally faded."),
    ("Invented sales fell over April/May.", f"Invented sales fell over {R}/{R}."),
    ("May or June, the invented board will act.", f"{R} or {R}, the invented board will act."),
    ("The invented cut came between April to May, the note said.",
     f"The invented cut came between {R} to {R}, the note said."),
    ("Rates were cut in early May, the invented note said.", f"Rates were cut in early {R}, the invented note said."),
    ("Invented exports fell in May 2025 and in Dec.", f"Invented exports fell in {R} and in {R}."),
    # look-alikes that stay
    ("Rates may fall further, the invented economist said.", None),
    ("Theresa May spoke to invented reporters.", None),
    ("March on, the invented protesters said.", None),
    ("Inflation stood at 2.5% in the invented euro zone.", None),
    ("The S&P 500 rose on the invented news.", None),
    ("The COVID-19 shock is over, the invented official said.", None),
    ("The invented bank cut by 25 basis points next week.", None),
    ("The invented fund holds 2025 bp of spread and 2030 points.", None),
    ("The invented project cost $2025 million and €2030.", None),
    ("Growth was 2025% in the invented model.", None),
    ("The invented balance fell by -2025 units.", None),
    ("The invented fund raised EUR 2025 bln and USD 2030 mln.", None),
    ("The invented bank holds 2025 billion euros, 2030 euros and 1999 dollars.", None),
    ("Invented loans of 2024 million and 2031 tn were made, with EUR2026 left.", None),
    ("Jan Smets spoke on Thursday, in the invented second quarter.", None),
    ("An invented rate of 3.2025 was quoted, with 12,2025 units.", None),
    ("The invented Q2 data were weak, as in Q3.", None),
    ("The invented 10-year yield rose on Monday, as it did last month.", None),
    ("May the invented outlook improve, the official said.", None),
    ("Rates may fall in June and may rise later, the invented note said.",
     f"Rates may fall in {R} and may rise later, the invented note said."),
    ("The invented bank said June and may cut again, Theresa May said.",
     f"The invented bank said {R} and may cut again, Theresa May said."),
)


def check_cases() -> list[str]:
    """The cases that fail, with what the rule gives; also each case's
    output must be unchanged by a second pass."""
    errors = []
    for text, want in CASES:
        want = text if want is None else want
        got, _ = blind_text(text)
        if got != want:
            errors.append(f"{text!r}: gives {got!r}, expected {want!r}")
        elif blind_text(got)[0] != got:
            errors.append(f"{text!r}: a second pass changes {got!r}")
    return errors


MONTH_OR_YEAR = re.compile(r"\b\d{4}\b|\b(?:" + "|".join(_FULL + _ABBR) + r")\b")
