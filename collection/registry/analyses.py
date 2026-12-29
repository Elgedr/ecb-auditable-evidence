"""Analyses on the stored registry, after screening and ranking. None of them
changes the registry.

* volume_control_set (D7): the main-period stories used to hold the volume
  equal in the quiet-period check;
* sma_subset (D7): the documents published before the SMA survey deadline;
* d19_sample and d19_agreement (D19): the re-check of 50 screening decisions;
* d18_counts (D18): eligible candidates per day and type;
* rule10 (§5): what a metadata exclusion rule would remove.
"""

from __future__ import annotations

import random
import re
from collections import Counter, defaultdict
from datetime import date, datetime, time
from typing import Iterable, Optional

from build_meetings_windows import FRANKFURT

from .schema import CAP, RANKED_STATUSES, Code, Period, Status

D19_SEED = 19
D18_MEETINGS = ("2025-04-17", "2024-06-06")


def _ranked(reg, meeting_id: str, period: str) -> list:
    """A period's ranked stories not excluded after reading, in rank order."""
    return sorted((c for c in reg.candidates
                   if c.meeting_id is not None and c.meeting_id.isoformat() == meeting_id
                   and c.period is not None and c.period.value == period
                   and c.rank is not None and c.status is not Status.excluded),
                  key=lambda c: c.rank)


# --- D7: volume control ---------------------------------------------------------------------

def volume_control_set(reg, meeting_id: str) -> dict:
    """D7: q is the number of quiet-period documents added at the meeting
    (its selected quiet stories, at most 10); the set is the first 10 + q
    ranked main-period stories not excluded after reading. Fewer if the main
    period has fewer, and the meeting is then listed (short)."""
    q = sum(1 for c in _ranked(reg, meeting_id, "quiet") if c.status is Status.selected)
    main = _ranked(reg, meeting_id, "main")
    want = CAP + q
    chosen = main[:want]
    return {"meeting_id": meeting_id, "q": q, "wanted": want,
            "candidates": [c.candidate_id for c in chosen], "short": len(chosen) < want}


# --- D7: SMA-deadline subset ----------------------------------------------------------------

def _before_deadline(c, deadline: date) -> bool:
    """Published before 00:00 Frankfurt time on the deadline day; the day
    itself is excluded (D7). The time is that of the kept version."""
    cutoff = datetime.combine(deadline, time(0), tzinfo=FRANKFURT)
    return c.published_at_utc < cutoff


def sma_subset(reg, deadlines: dict[str, date]) -> list[dict]:
    """Per meeting with a deadline: the selected main-period documents, those
    before the deadline (main rule, both arms), and the model arm's check:
    the first ten pre-deadline stories in the stored order (D7)."""
    out = []
    for meeting_id, deadline in sorted(deadlines.items()):
        main = _ranked(reg, meeting_id, "main")
        selected = [c for c in main if c.status is Status.selected]
        kept = [c for c in selected if _before_deadline(c, deadline)]
        check = [c for c in main if _before_deadline(c, deadline)][:CAP]
        out.append({"meeting_id": meeting_id, "deadline": deadline.isoformat(),
                    "selected": len(selected), "before_deadline": len(kept),
                    "subset": [c.candidate_id for c in kept],
                    "model_check": [c.candidate_id for c in check]})
    return out


# --- D19: screening re-check ----------------------------------------------------------------

D19_STRATUM = 25
D19_WAIT_DAYS = 7


def _first_in(reg, meetings: Iterable[str]) -> dict[str, dict]:
    """The first logged sheet decisions of the meetings' candidates. E2 rows
    and §5 rule exclusions never pass through a sheet, so they are not here
    (D19)."""
    ms = set(meetings)
    meeting_of = {c.candidate_id: (c.meeting_id.isoformat() if c.meeting_id else None)
                  for c in reg.candidates}
    return {cid: d for cid, d in reg.first_decisions().items() if meeting_of.get(cid) in ms}


def _first_label(d: dict) -> str:
    return "eligible" if d.get("doc_type") else "excluded"


def d19_sample(reg, meetings: list[str], now: Optional[datetime] = None) -> dict[str, list[str]]:
    """Two strata of 25 (first judged eligible, first excluded), each drawn
    with a new random.Random(19) over sorted candidate IDs; a smaller stratum
    is taken whole. Refused until screening of the meetings is complete and
    seven days have passed since the last of their first decisions (D19)."""
    from datetime import timedelta, timezone

    ms = set(meetings)
    open_rows = [c.candidate_id for c in reg.candidates
                 if c.meeting_id is not None and c.meeting_id.isoformat() in ms
                 and c.status is Status.unscreened]
    if open_rows:
        raise ValueError(f"screening of {', '.join(meetings)} is not complete "
                         f"({len(open_rows)} unscreened)")
    first = _first_in(reg, meetings)
    if not first:
        raise ValueError(f"no logged screening decisions in {', '.join(meetings)}")
    last = max(datetime.fromisoformat(d["at_utc"].replace("Z", "+00:00")) for d in first.values())
    now = now or datetime.now(timezone.utc)
    if now < last + timedelta(days=D19_WAIT_DAYS):
        raise ValueError(f"the last first decision was at {last:%Y-%m-%d %H:%M} UTC; the "
                         f"re-check waits {D19_WAIT_DAYS} days (D19)")
    out = {}
    for label in ("eligible", "excluded"):
        ids = sorted(cid for cid, d in first.items() if _first_label(d) == label)
        out[label] = ids if len(ids) <= D19_STRATUM else \
            sorted(random.Random(D19_SEED).sample(ids, D19_STRATUM))
    return out


def krippendorff_alpha(pairs: list[tuple[str, str]]) -> Optional[float]:
    """Krippendorff's α for nominal data, two coders, no missing values:
    1 - D_o / D_e from the coincidence matrix."""
    if not pairs:
        return None
    o: Counter = Counter()
    for a, b in pairs:
        o[(a, b)] += 1
        o[(b, a)] += 1
    n = 2 * len(pairs)
    marg: Counter = Counter()
    for (a, _), v in o.items():
        marg[a] += v
    disagree = sum(v for (a, b), v in o.items() if a != b)
    expected = sum(marg[a] * marg[b] for a in marg for b in marg if a != b)
    if expected == 0:
        return None          # every value the same: α is not defined
    return round(1 - (n - 1) * disagree / expected, 4)


def _agreement(pairs: list[tuple[str, str]]) -> dict:
    return {"n": len(pairs),
            "agreement": round(sum(a == b for a, b in pairs) / len(pairs), 4) if pairs else None,
            "alpha": krippendorff_alpha(pairs)}


def _d19_scopes(first: dict[str, dict], second: dict[str, dict]) -> dict:
    out = {}
    for scope in ("all", "eligible", "excluded"):
        ids = [cid for cid in sorted(second)
               if scope == "all" or _first_label(first[cid]) == scope]
        ee = [(_first_label(first[cid]), second[cid]["decision"]) for cid in ids]
        types = [(first[cid]["doc_type"], second[cid].get("doc_type")) for cid in ids
                 if _first_label(first[cid]) == "eligible" and second[cid]["decision"] == "eligible"]
        out[scope] = {"eligible_vs_excluded": _agreement(ee), "type": _agreement(types)}
    return out


def d19_agreement(reg, meetings: list[str], second: dict[str, dict],
                  coded_documents: Iterable[str] = ()) -> dict:
    """Agreement of the re-check with the first decisions (D19): eligible
    versus excluded, and the type among items judged eligible both times,
    each as per-cent agreement and Krippendorff's α (nominal), overall and
    per stratum. second: candidate_id -> {"decision", "doc_type"}.

    Reported twice: for every item, and without the items whose document
    the author has coded (coded_documents: the pilot's documents and the
    gold documents), since a coded text can be remembered when the item
    is judged again. The draw (d19_sample) is not affected."""
    from .schema import document_id_for

    first = _first_in(reg, meetings)
    missing = sorted(set(second) - set(first))
    if missing:
        raise ValueError(f"no first decision logged for {', '.join(missing[:10])}")
    coded = set(coded_documents)
    left_out = sorted(cid for cid in second if document_id_for(reg.candidate(cid).story_id) in coded)
    return {"all_items": _d19_scopes(first, second),
            "without_author_coded_documents": _d19_scopes(
                first, {cid: d for cid, d in second.items() if cid not in left_out}),
            "left_out": len(left_out), "coded_documents": len(coded)}


def _decision_text(d: dict) -> str:
    code = d.get("exclusion_code")
    return f"excluded: {code}" if code else f"eligible: {d.get('doc_type')}"


def d19_disagreements(reg, meetings: list[str], second: dict[str, dict]) -> list[dict]:
    """Each item where the re-check differs from the first decision: on
    eligible versus excluded, or on the type when both are eligible. For the
    classification afterwards (collection/d19_rules.md)."""
    first = _first_in(reg, meetings)
    out = []
    for cid in sorted(second):
        f, s = first[cid], second[cid]
        if _first_label(f) != s["decision"]:
            kind = "eligible_vs_excluded"
        elif s["decision"] == "eligible" and f.get("doc_type") != s.get("doc_type"):
            kind = "type"
        else:
            continue
        out.append({"candidate_id": cid, "kind": kind, "first_decision": _decision_text(f),
                    "second_decision": _decision_text(s), "second_reason": s.get("reason", "")})
    return out


# --- D18: documents-per-day count -------------------------------------------------------------

def d18_counts(reg, meetings: Iterable[str] = D18_MEETINGS) -> dict:
    """Eligible candidates per Frankfurt day and type, from the main window's
    start to the day before the decision, and the quiet-period share (D18)."""
    out = {}
    for meeting_id in meetings:
        eligible = [c for c in reg.candidates
                    if c.meeting_id is not None and c.meeting_id.isoformat() == meeting_id
                    and (c.status in RANKED_STATUSES | {Status.eligible}
                         or (c.status is Status.excluded and c.rank is not None))]
        per_day: dict[str, Counter] = defaultdict(Counter)
        for c in eligible:
            per_day[c.published_at_utc.astimezone(FRANKFURT).date().isoformat()][c.doc_type.value] += 1
        quiet = sum(c.period is Period.quiet for c in eligible)
        out[meeting_id] = {"eligible": len(eligible),
                           "per_day": {d: dict(v) for d, v in sorted(per_day.items())},
                           "quiet_share": round(quiet / len(eligible), 4) if eligible else None}
    return out


# --- §5: metadata exclusion rule -------------------------------------------------------------

def _screened_in(c) -> bool:
    """Screened eligible by hand: eligible, ranked, or excluded only after
    reading (D8)."""
    return (c.status in RANKED_STATUSES | {Status.eligible}
            or (c.status is Status.excluded and c.rank is not None))


RULE10_TEST_MEETINGS = ("2025-04-17", "2022-09-08", "2026-03-19")   # §5: develop, validate
RULE10_NOTE = "§5 metadata rule"


def rule10_matches(c, policy_codes: set[str], ric) -> bool:
    """§5's shape: no subject code from the policy set, and an equity-style
    RIC present (ric: the compiled pattern, applied with re.search)."""
    codes = set((c.subject_codes or "").split(";")) - {""}
    rics = [r for r in (c.ric_codes or "").split(";") if r]
    return not codes & policy_codes and any(ric.search(r) for r in rics)


def rule10(reg, policy_codes: set[str], equity_ric: str, meetings: Iterable[str]) -> dict:
    """§5's admissible shape: no subject code from the policy set and an
    equity-style RIC present -> E3. Per meeting: candidates the rule would
    remove, and how many of them were screened eligible (false exclusions).
    Adopted only if zero false exclusions in every meeting."""
    ric = re.compile(equity_ric)
    out, adopted = {}, True
    for meeting_id in meetings:
        cands = [c for c in reg.candidates
                 if c.meeting_id is not None and c.meeting_id.isoformat() == meeting_id]
        removed = [c for c in cands if rule10_matches(c, policy_codes, ric)]
        lost = [c for c in removed if _screened_in(c)]
        unscreened = sum(c.status is Status.unscreened for c in removed)
        out[meeting_id] = {"candidates": len(cands), "removed": len(removed),
                           "eligible_lost": len(lost), "unscreened_among_removed": unscreened,
                           "lost": [c.candidate_id for c in lost]}
        adopted = adopted and not lost and unscreened == 0
    return {"meetings": out, "adopted": adopted}


def rule10_preview(reg, policy_codes: set[str], equity_ric: str) -> dict:
    """How many candidates the rule would remove, per meeting and overall.
    Counts only: it reads no screening decision and says nothing about
    eligibility (§5: the rule is tested on the three meetings once they are
    screened)."""
    ric = re.compile(equity_ric)
    out: dict[str, dict] = {}
    for c in reg.candidates:
        if c.meeting_id is None:
            continue
        m = out.setdefault(c.meeting_id.isoformat(), {"candidates": 0, "removed": 0})
        m["candidates"] += 1
        m["removed"] += rule10_matches(c, policy_codes, ric)
    total = {"candidates": sum(m["candidates"] for m in out.values()),
             "removed": sum(m["removed"] for m in out.values())}
    return {"meetings": dict(sorted(out.items())), "total": total}


# --- C11: false and missed version links ------------------------------------------------------

def c11_version_links(reg, meetings: Iterable[str] | None = None) -> dict:
    """§3, C11, from the version records logged by apply-screening, each
    candidate's last record counting. The screener's judgement of each
    proposal (link: same or different) decides: an E6 with a blank link
    counts as same. False-link share = different / (same + different), over
    every row with a proposal, whatever its code. A link judged later from the
    notes of an earlier sheet (log entry link_judgements) fills a record that
    has none. "Rejected" rows (a proposal, screened as something other than
    E6) are split by link and, within that, by the proposed kept version's
    code. Reporting only; no decision changes."""
    last: dict[str, dict] = {}
    later: dict[str, str] = {}
    after_ranking: set[str] = set()     # E6 found after ranking (D8): missed links too
    for entry in reg.log_entries():
        for d in entry.get("version_decisions", []):
            last[d["candidate_id"]] = d
        if entry.get("action") == "link_judgements":
            later.update(entry.get("links", {}))
        if entry.get("action") == "exclude_after_read" and entry.get("code") == Code.E6.value:
            after_ranking.add(entry["candidate_id"])
    want = set(meetings) if meetings else None
    by_id = {c.candidate_id: c for c in reg.candidates}
    after_ranking = {cid for cid in after_ranking
                     if not want or (by_id[cid].meeting_id and by_id[cid].meeting_id.isoformat() in want)}
    outcomes, links, split = Counter(), Counter(), Counter()
    for cid, d in last.items():
        c = by_id[cid]
        if want and (c.meeting_id is None or c.meeting_id.isoformat() not in want):
            continue
        outcomes[d["outcome"]] += 1
        if not d.get("proposed_duplicate_of"):
            continue
        link = d.get("link") or later.get(cid) or ("same" if d.get("decision") == Code.E6.value else None)
        links[link or "not judged"] += 1
        if d["outcome"] != "rejected":
            continue
        kept = by_id.get(d["proposed_duplicate_of"])
        if kept is None:
            where = "?"
        elif kept.status in RANKED_STATUSES | {Status.eligible}:
            where = "eligible"
        else:
            where = (kept.exclusion_code.value if kept.exclusion_code else "?") + \
                (", DIARY" if (kept.note or "").startswith("DIARY") else "")
        category = {"same": "link accepted, row excluded for another reason",
                    "different": "real rejection"}.get(link, "not judged")
        split[f"{category} | proposed kept version {where}"] += 1
    judged = links["same"] + links["different"]
    v10_base = outcomes["confirmed"] + outcomes["e6_other_kept"] + outcomes["rejected"]
    return {"outcomes": dict(sorted(outcomes.items())),
            "proposal_rows_by_link": dict(sorted(links.items())),
            "rejected_split": dict(sorted(split.items())),
            "false_links": {"different": links["different"], "of": judged,
                            "share": round(links["different"] / judged, 4) if judged else None,
                            # protocol v1.0 §3, reported beside the share for comparison
                            "v1.0 formula": {"rejected": outcomes["rejected"], "of": v10_base,
                                             "share": round(outcomes["rejected"] / v10_base, 4)
                                             if v10_base else None}},
            "missed_links": {"e6_without_proposal": outcomes["e6_without_proposal"],
                             "e6_after_ranking": len(after_ranking),
                             "total": outcomes["e6_without_proposal"] + len(after_ranking)},
            "undecided": outcomes["undecided"]}
