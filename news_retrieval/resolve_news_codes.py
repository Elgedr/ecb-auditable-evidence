"""
Resolve Reuters news codes to labels, with the news metadata endpoint.

Every story carries subject codes (G:, M:, B: and others) that mean nothing on
their own. This script looks up their labels, for example M:I = Topic:ECB. The
codes can help screening, but they never replace the D3 test.

    python3 resolve_news_codes.py lookup M:1QD Topic:ECB Topic:CEN
    python3 resolve_news_codes.py children M:1QD --limit 40
    python3 resolve_news_codes.py resolve-index ~/thesis-data/retrieval/headlines_index.parquet
    python3 resolve_news_codes.py report

Needs LSEG Workspace running. The labels are LSEG content, so they are written
to the data folder only.
"""

from __future__ import annotations

import json
import re
import logging
from pathlib import Path

import pandas as pd

from fetch_ecb_news import (Config, close_session, data_root, log_request, open_session, require,
                            run_started, script_version, short_error, utc_now, with_retries)

log = logging.getLogger("codes")

DATA_DIR = data_root() / "retrieval"   # D13: a retrieval output, LSEG content
CACHE_PATH = DATA_DIR / "code_cache.json"
TABLE_PATH = DATA_DIR / "code_labels.csv"
RUNS_PATH = DATA_DIR / "code_runs.jsonl"     # one record per run (§5)
TREE_PATH = DATA_DIR / "code_tree.json"      # child lists, for §5 (kept apart from the cache)

METADATA_URL = "/data/news/v1/metadata/{code}"
CHILDREN_URL = "/data/news/v1/metadata/{code}/children"

# Returned for a code LSEG answers with 404 ("News code identifier not
# found"). Only this is cached as unresolved; any other failure is not
# cached, so the code is asked for again on the next run.
NOT_FOUND = "not found"

CFG = Config()  # only its request pause and retry settings are used


# --------------------------------------------------------------------------
# Endpoint access
# --------------------------------------------------------------------------

def endpoint_definition():
    try:
        from lseg.data.delivery import endpoint_request
    except ImportError:
        from refinitiv.data.delivery import endpoint_request
    return endpoint_request


def _get(url: str, what: str, errors: list | None = None):
    """GET one metadata URL. Returns the raw dict, NOT_FOUND, or None.

    The library does not raise on an HTTP error (is_success is False). A 404
    means the code does not exist; anything else is raised for with_retries().
    """
    endpoint_request = endpoint_definition()

    def call():
        resp = endpoint_request.Definition(url=url).get_data()
        if getattr(resp, "is_success", True):
            return resp
        errors = getattr(resp, "errors", None) or []
        if any(getattr(e, "code", None) == 404 for e in errors):
            return NOT_FOUND
        raise RuntimeError("; ".join(f"{getattr(e, 'code', '?')} {getattr(e, 'message', '')}"
                                     for e in errors) or "request failed")

    resp = with_retries(call, what=what, cfg=CFG,
                        on_error=(lambda exc: errors.append(short_error(exc))) if errors is not None else None)
    if resp is None or resp == NOT_FOUND:
        return resp
    raw = getattr(resp.data, "raw", None)
    return raw if isinstance(raw, dict) else None


def fetch_code(code: str):
    """Resolve one qcode or readable name, and log the request (D13).

    Returns the newsCode record, NOT_FOUND, or None for a failure that may
    be temporary.
    """
    import urllib.parse

    errors: list[str] = []
    raw = _get(METADATA_URL.format(code=urllib.parse.quote(code, safe="")), code, errors)
    rec = raw if raw is None or raw == NOT_FOUND else (raw.get("newsCode") or None)
    log_request(CFG, "code", "failed" if rec is None else "not_found" if rec == NOT_FOUND else "ok",
                error="; ".join(errors) or None, code=code)
    return rec


def fetch_children(code: str, limit: int = 50) -> list[dict] | None:
    """A code's child codes, or None if the request failed."""
    import urllib.parse

    raw = _get(CHILDREN_URL.format(code=urllib.parse.quote(code, safe="")),
               f"children of {code}")
    if raw is None:
        return None
    if raw == NOT_FOUND:
        return []
    # The payload key varies; take whichever list of records is present.
    for key in ("newsCodes", "children", "data"):
        value = raw.get(key)
        if isinstance(value, list):
            return value[:limit]
    return []


def fetch_children_logged(code: str) -> list[dict] | None:
    """All child codes of one code, the request logged (D13). None if the
    request failed; [] if LSEG does not know the code."""
    import urllib.parse

    errors: list[str] = []
    raw = _get(CHILDREN_URL.format(code=urllib.parse.quote(code, safe="")),
               f"children of {code}", errors)
    kids = None if raw is None else [] if raw == NOT_FOUND else next(
        (v for k in ("newsCodes", "children", "data") if isinstance(v := raw.get(k), list)), [])
    log_request(CFG, "code_children", "failed" if kids is None else "ok",
                error="; ".join(errors) or None, code=code,
                children=None if kids is None else len(kids))
    return kids


def fetch_tree(roots: list[str], recursive: list[str], tree: dict, stats: dict) -> dict:
    """Children of every code in roots (one level), and of every code below
    the codes in recursive (the whole subtree). Kept apart from the cache, so
    code_labels.csv, which §5 cites, does not change (§5).

    tree: code -> {"children": [records], "children_count": n or None}.
    A code already in tree is not asked again."""
    stats.update({"requested": 0, "ok": 0, "failed": 0, "incomplete": 0})
    queue = [(c, False) for c in roots] + [(c, True) for c in recursive]
    failed: list[str] = []
    lib = open_session()
    try:
        while queue:
            code, deep = queue.pop(0)
            if code not in tree:
                kids = fetch_children_logged(code)
                stats["requested"] += 1
                if kids is None:
                    failed.append(code)
                    stats["failed"] += 1
                    continue
                stats["ok"] += 1
                tree[code] = {"children": kids}
                if len(tree) % 25 == 0:
                    save_tree(tree)
            if deep:
                queue += [(k["id"], True) for k in tree[code]["children"]
                          if k.get("id") and (k.get("childrenCount") or 0) > 0]
    finally:
        save_tree(tree)
        close_session(lib)
        stats["still_failed"] = failed
    return tree


def load_tree() -> dict:
    return json.loads(TREE_PATH.read_text(encoding="utf-8")) if TREE_PATH.exists() else {}


def save_tree(tree: dict) -> None:
    tmp = TREE_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(tree, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(TREE_PATH)


def descendants(tree: dict, code: str) -> set[str]:
    """Every code below code in the stored tree."""
    out, todo = set(), [code]
    while todo:
        for k in tree.get(todo.pop(), {}).get("children", []):
            if k.get("id") and k["id"] not in out:
                out.add(k["id"])
                todo.append(k["id"])
    return out


def tree_labels(tree: dict) -> dict[str, dict]:
    """code -> its record as listed under a parent (label, readable)."""
    return {k["id"]: k for v in tree.values() for k in v.get("children", []) if k.get("id")}


# --------------------------------------------------------------------------
# Cache
# --------------------------------------------------------------------------

def load_cache() -> dict:
    if CACHE_PATH.exists():
        try:
            return json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            log.warning("Cache unreadable; starting a new one.")
    return {}


def save_cache(cache: dict) -> None:
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    CACHE_PATH.write_text(json.dumps(cache, indent=1, sort_keys=True),
                          encoding="utf-8")


def resolve_many(codes: list[str], cache: dict, stats: dict | None = None) -> dict:
    """Resolve codes not already cached.

    A code LSEG does not know (404) is cached as None, so it is not asked
    for again. A failure that may be temporary is not cached. stats, if
    given, receives the counts for the run record.
    """
    todo = [c for c in codes if c not in cache]
    counts = {"codes": len(codes), "already_cached": len(codes) - len(todo),
              "requested": 0, "resolved": 0, "not_found": 0, "failed": 0}
    if stats is not None:
        stats.update(counts)
    log.info("%d codes requested, %d already cached, %d to resolve",
             len(codes), len(codes) - len(todo), len(todo))
    if not todo:
        return cache

    lib = open_session()
    failed: list[str] = []
    try:
        for n, code in enumerate(todo, start=1):
            rec = fetch_code(code)
            counts["requested"] += 1
            if rec is None:
                failed.append(code)
                counts["failed"] += 1
            else:
                cache[code] = None if rec == NOT_FOUND else rec
                counts["not_found" if rec == NOT_FOUND else "resolved"] += 1
            if n % 25 == 0:
                log.info("%d/%d resolved", n, len(todo))
                save_cache(cache)
    finally:
        # Also on a stop (closed session, daily limit): keep what was done.
        save_cache(cache)
        close_session(lib)
        if stats is not None:
            stats.update(counts, still_failed=failed)
    if failed:
        log.error("%d codes failed and were not cached; run again to retry: %s",
                  len(failed), ", ".join(failed[:20]) + (" ..." if len(failed) > 20 else ""))
    return cache


# --------------------------------------------------------------------------
# Code extraction from a corpus index
# --------------------------------------------------------------------------

def codes_in_index(index_path: str | Path, column: str = "subject_codes") -> pd.Series:
    """Distinct qcodes in the headlines index, with the number of rows
    carrying each.

    Rows, not stories: the index can hold several versions of one story.
    Codes are separated by ";"; entries containing spaces are dropped, as
    they are not single codes.
    """
    df = pd.read_parquet(require(Path(index_path).expanduser(), "headlines index"))
    if column not in df.columns:
        raise SystemExit(
            f"Column '{column}' not in {index_path}. Found: {list(df.columns)}. "
            "The index was probably built before fetch_ecb_news.py stored "
            "subject codes; fetch the headlines again."
        )
    exploded = (
        df[column].fillna("").str.split(";").explode().str.strip()
    )
    exploded = exploded[(exploded != "") & (~exploded.str.contains(" "))]
    return exploded.value_counts()


# --------------------------------------------------------------------------
# Output
# --------------------------------------------------------------------------

def build_table(cache: dict, counts: pd.Series | None = None) -> pd.DataFrame:
    rows = []
    for code, rec in sorted(cache.items()):
        row = {
            "code": code,
            "prefix": code.split(":", 1)[0] if ":" in code else "",
            "label": (rec or {}).get("label"),
            "readable": (rec or {}).get("readable"),
            "group": (rec or {}).get("group"),
            "searchable": (rec or {}).get("searchable"),
            "children": (rec or {}).get("childrenCount"),
            "description": (rec or {}).get("description"),
            "resolved": rec is not None,
        }
        if counts is not None:
            row["rows"] = int(counts.get(code, 0))
        rows.append(row)
    table = pd.DataFrame(rows)
    if table.empty:
        return table
    sort_cols = ["rows", "code"] if counts is not None else ["code"]
    return table.sort_values(
        sort_cols, ascending=[False, True] if counts is not None else [True]
    ).reset_index(drop=True)


def write_run_record(command: str, started_at: str, stats: dict, **extra) -> dict:
    """One line in retrieval/code_runs.jsonl: when, what, how many requests,
    and the SHA-256 of code_labels.csv as it stands after the run, which
    §5's code sets cite (§5)."""
    import hashlib

    record = {"started_at": started_at, "finished_at": utc_now(), "command": command,
              **extra, **stats, **script_version(__file__),
              "code_labels_sha256": (hashlib.sha256(TABLE_PATH.read_bytes()).hexdigest()
                                     if TABLE_PATH.exists() else None),
              "code_labels_rows": (sum(1 for _ in TABLE_PATH.open()) - 1
                                   if TABLE_PATH.exists() else 0)}
    RUNS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with RUNS_PATH.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    return record


def write_table(table: pd.DataFrame) -> None:
    TABLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(TABLE_PATH, index=False)
    resolved = int(table["resolved"].sum()) if len(table) else 0
    log.info("Wrote %s (%d codes, %d resolved)", TABLE_PATH, len(table), resolved)


# Labels that suggest a code belongs to §5's policy set. A reading aid only:
# the set is chosen by hand and written into §5 as codes.
POLICY_WORDS = re.compile(
    r"central bank|monetary|interest rate|\bECB\b|european central|inflation|euro ?zone|"
    r"\beconom|government (bond|debt)|sovereign|money market|foreign exchange|currenc|"
    r"\bbond|yield|banking|financial (market|stabilit)", re.IGNORECASE)


# §5's policy set, by category (chosen on 03.11.2026). Codes are matched by
# their readable mnemonic (Topic:XXX), so the set is written as codes in §5.
E_POLICY = {"MCE", "INT", "PLCY", "ECI", "CENSPK", "FEDSPK", "INLOW", "INTRIS", "CURINT",
            "DEVAL", "REVAL", "AUCT", "BNDBUY", "AAA", "AAADWN", "DEFLT", "BNKCAP", "BNKREG",
            "FINREG", "RCH", "MEVN"}
M_POLICY = {
    "international economic body": {"IMF", "WBNK", "G7", "G8", "G20", "OECD", "WTO", "WEF",
                                    "DEVFIN"},
    "government finances": {"GFIN", "MOF"},
    "trade and tariffs": {"TRD", "TRF", "TRWAR", "TRDEMB"},
    "EU institutions": {"BRU", "EUCOM", "EUPRL"},
    "top news flag": {"TOPNWS", "TOPALL", "NEWS1", "TOPNP", "TOPA"},
    "market report": {"MKTREP"},
    "analysis": {"ANV", "ANLINS"},
    "commentary": {"CLM"},
    "preview or diary": {"PREV", "DIARY"},
    "poll": {"APOLL", "RPOLL"},
}
# Close to a category but not plainly in it: listed, not in the set, so the
# choice is made by hand. Adding one can only lower what the rule removes.
M_BORDERLINE = {"CBDC": "central-bank digital currency, not a bank",
                "STCOIN": "stablecoins", "OPEC": "an oil cartel, not an economic body",
                "TAX": "taxation", "SDS": "subsidies", "FDINV": "foreign direct investment",
                "REP": "'Reports', not market reports", "INSI": "technical (chart) analyses",
                "INSGHT": "insights", "BRV": "Breakingviews", "BRVF": "Breakingviews",
                "BRVTBV": "Breakingviews", "MOSTRD": "most read",
                "EU": "the European Union in general, on all but two candidates"}
_CENTRAL_BANK = re.compile(r"central bank|reserve bank|federal reserve|national bank|^bank of |"
                           r"bundesbank|riksbank|norges bank|people's bank|netherlands bank|"
                           r"bank negara|bank indonesia|monetary authority", re.IGNORECASE)
_EU_BODY = re.compile(r"european (commission|parliament|council|investment bank|stability mech)|"
                      r"eurogroup|eu institutions", re.IGNORECASE)
_INTL_BODY = re.compile(r"international monetary fund|world bank|international settlements|"
                        r"financial stability board|development bank|reconstruction and develop",
                        re.IGNORECASE)


def constant_codes(table: pd.DataFrame, n: int = 6) -> list[str]:
    """The n codes carried by the most index rows: those on (almost) every
    candidate, which separate nothing and are never in the set."""
    return list(table.sort_values(["rows", "code"], ascending=[False, True]).head(n)["code"])


def policy_category(code: str, readable, label, constant: set[str], financials: set[str]) -> str:
    """The §5 category of one code, or "" if it is not in the policy set."""
    mnemonic = readable.split(":", 1)[1] if isinstance(readable, str) and ":" in readable else ""
    label = label if isinstance(label, str) else ""
    prefix = code.split(":", 1)[0]
    if code in constant or (isinstance(readable, str) and readable.startswith("Source:SUGG")):
        return ""
    if prefix == "A":
        return "A: all"
    if prefix == "I":
        return "I: all"
    if prefix == "E":
        return "economy, policy, bank regulation" if mnemonic in E_POLICY else ""
    if prefix == "B":
        return "financials (B:261 and below)" if code in financials else ""
    if prefix != "M" or mnemonic in M_BORDERLINE:
        return ""
    for category, names in M_POLICY.items():
        if mnemonic in names:
            return category
    if mnemonic.startswith("SIG") and label.startswith("Significant"):
        return "significant news flag"
    if _CENTRAL_BANK.search(label) and "digital currenc" not in label.lower():
        return "other central bank"
    if _EU_BODY.search(label):
        return "EU institutions"
    if _INTL_BODY.search(label):
        return "international economic body"
    return ""


def write_worksheet(out: Path) -> dict:
    """§5 worksheet in the data folder: every code of code_labels.csv by
    prefix and frequency, with a flag for labels that suggest the policy
    set, and the table's SHA-256, which §5 cites (§5)."""
    import hashlib

    out = Path(out).expanduser().resolve()
    repo = Path(__file__).resolve().parent.parent
    if out == repo or repo in out.parents:
        raise SystemExit(f"{out} is inside the code repository; write the worksheet to the data folder")
    table = pd.read_csv(require(TABLE_PATH, "code labels"))
    table["policy_word"] = [
        "yes" if POLICY_WORDS.search(f"{l if isinstance(l, str) else ''} "
                                     f"{r if isinstance(r, str) else ''}") else ""
        for l, r in zip(table["label"], table["readable"])]
    # Codes LSEG does not resolve one by one, labelled from a parent's child
    # list where the tree has them (tree command).
    tree = load_tree()
    listed = tree_labels(tree)
    for col, key in (("label", "label"), ("readable", "readable")):
        found = table["code"].map(lambda c: (listed.get(c) or {}).get(key))
        table["label_source"] = table.get("label_source", pd.Series("", index=table.index))
        missing = table[col].isna() & found.notna()
        table.loc[missing, col] = found[missing]
        table.loc[missing, "label_source"] = "parent's child list"
    financials = {"B:261"} | descendants(tree, "B:261")
    constant = set(constant_codes(table))
    table["policy_set"] = [policy_category(c, r, l, constant, financials)
                           for c, r, l in zip(table["code"], table["readable"], table["label"])]
    table["borderline"] = [
        M_BORDERLINE.get(r.split(":", 1)[1], "") if c.startswith("M:") and isinstance(r, str)
        and ":" in r else "" for c, r in zip(table["code"], table["readable"])]
    table["never"] = ["on every candidate" if c in constant else "" for c in table["code"]]
    table = table.sort_values(["prefix", "rows", "code"], ascending=[True, False, True])
    out.mkdir(parents=True, exist_ok=True)
    table[["prefix", "code", "readable", "label", "rows", "resolved", "label_source", "policy_set",
           "borderline", "never", "policy_word"]].to_csv(out / "code_sets_worksheet.csv", index=False)
    by_prefix = table.groupby("prefix").agg(codes=("code", "size"),
                                            resolved=("resolved", "sum"), rows=("rows", "sum"),
                                            policy_word=("policy_word", lambda x: (x == "yes").sum()))
    by_prefix.to_csv(out / "code_sets_by_prefix.csv")
    meta = {"written_at": utc_now(), "code_labels_sha256":
            hashlib.sha256(TABLE_PATH.read_bytes()).hexdigest(), "codes": len(table),
            "code_tree_sha256": (hashlib.sha256(TREE_PATH.read_bytes()).hexdigest()
                                 if TREE_PATH.exists() else None),
            "constant_codes": sorted(constant), "financials_found": len(financials),
            "policy_set": int((table["policy_set"] != "").sum())}
    (out / "code_sets_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------

def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Resolve Reuters news qcodes")
    parser.add_argument("--verbose", action="store_true")
    sub = parser.add_subparsers(dest="command", required=True)

    p_lookup = sub.add_parser("lookup", help="resolve one or more codes")
    p_lookup.add_argument("codes", nargs="+",
                          help="qcodes or readable names, e.g. M:1QD Topic:ECB")

    p_children = sub.add_parser("children", help="list a code's children")
    p_children.add_argument("code")
    p_children.add_argument("--limit", type=int, default=50)

    p_index = sub.add_parser("resolve-index",
                             help="resolve every code in a headlines index")
    p_index.add_argument("index", nargs="?", default=str(DATA_DIR / "headlines_index.parquet"),
                         help="path to headlines_index.parquet (default: the data folder's)")
    p_index.add_argument("--column", default="subject_codes")
    p_index.add_argument("--min-rows", type=int, default=1,
                         help="skip codes carried by fewer index rows than this")
    p_index.add_argument("--exclude-prefix", action="append", default=[], metavar="PREFIX",
                         help="leave out codes with this prefix, e.g. R or P (repeatable)")

    sub.add_parser("report", help="rebuild code_labels.csv from the cache")

    p_tree = sub.add_parser("tree", help="§5: child lists of codes, from LSEG, into "
                                         "retrieval/code_tree.json (code_labels.csv unchanged)")
    p_tree.add_argument("--recursive", nargs="*", default=[], metavar="CODE",
                        help="every code below these, e.g. B:261")
    p_tree.add_argument("--parents-of-prefix", nargs="*", default=[], metavar="PREFIX",
                        help="one level of children of every resolved code with this prefix "
                             "that has children, e.g. M B")

    p_ws = sub.add_parser("worksheet", help="§5: codes by prefix and frequency, for writing "
                                            "the code sets (sends no request)")
    p_ws.add_argument("--out", required=True, help="a folder in the data folder")

    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)-7s %(message)s",
    )
    cache = load_cache()

    if args.command == "lookup":
        cache = resolve_many(args.codes, cache)
        for code in args.codes:
            if code not in cache:
                print(f"\n{code}: failed (not cached; run again)")
                continue
            rec = cache[code]
            if rec is None:
                print(f"\n{code}: not found (LSEG does not know this code)")
                continue
            print(f"\n{code}")
            for key in ("label", "readable", "group", "searchable",
                        "childrenCount", "description"):
                if rec.get(key) is not None:
                    print(f"  {key:14}: {rec[key]}")
        write_table(build_table(cache))

    elif args.command == "children":
        lib = open_session()
        try:
            kids = fetch_children(args.code, limit=args.limit)
        finally:
            close_session(lib)
        if kids is None:
            print(f"Request for the children of {args.code} failed; run again.")
            return
        if not kids:
            print(f"No children returned for {args.code}.")
            return
        print(f"\n{len(kids)} child code(s) of {args.code}:\n")
        for kid in kids:
            print(f"  {str(kid.get('id','')):14} "
                  f"{str(kid.get('readable','')):24} {kid.get('label','')}")

    elif args.command == "resolve-index":
        started_at = utc_now()
        counts = codes_in_index(args.index, args.column)
        in_index = len(counts)
        counts = counts[counts >= args.min_rows]
        excluded = {p.rstrip(":") for p in args.exclude_prefix}
        counts = counts[[c.split(":", 1)[0] not in excluded for c in counts.index]]
        log.info("%d distinct codes carried by at least %d rows, without prefixes %s",
                 len(counts), args.min_rows, sorted(excluded) or "none")
        stats: dict = {}
        run_id = run_started(RUNS_PATH, command="resolve-index", excluded_prefixes=sorted(excluded),
                             codes_in_scope=len(counts), **script_version(__file__))
        completed = False
        try:
            cache = resolve_many(list(counts.index), cache, stats)
            table = build_table(cache, codes_in_index(args.index, args.column))
            write_table(table)
            completed = True
        finally:
            rec = write_run_record("resolve-index", started_at, stats, run_id=run_id,
                                   status="completed" if completed else "stopped",
                                   codes_in_index=in_index, min_rows=args.min_rows,
                                   excluded_prefixes=sorted(excluded))
            log.info("run recorded in %s: %d requests; code_labels.csv %s",
                     RUNS_PATH.name, rec.get("requested", 0), rec["code_labels_sha256"])
        print("\nMost frequent codes:\n")
        print(table.head(30)[
            ["code", "rows", "readable", "group", "label"]
        ].to_string(index=False))

    elif args.command == "report":
        write_table(build_table(cache))

    elif args.command == "tree":
        started_at = utc_now()
        roots = sorted(c for c, rec in cache.items()
                       if rec and c.split(":", 1)[0] in set(args.parents_of_prefix)
                       and (rec.get("childrenCount") or 0) > 0)
        stats: dict = {}
        run_id = run_started(RUNS_PATH, command="tree", recursive=args.recursive,
                             parents_of_prefix=args.parents_of_prefix, roots=len(roots),
                             **script_version(__file__))
        completed = False
        try:
            fetch_tree(roots, args.recursive, load_tree(), stats)
            completed = True
        finally:
            rec = write_run_record("tree", started_at, stats, run_id=run_id,
                                   status="completed" if completed else "stopped",
                                   recursive=args.recursive, parents_of_prefix=args.parents_of_prefix)
        print(f"{rec.get('requested', 0)} requests, {rec.get('failed', 0)} failed; "
              f"tree in {TREE_PATH}")

    elif args.command == "worksheet":
        meta = write_worksheet(args.out)
        print(f"worksheet of {meta['codes']} codes in {args.out}; "
              f"code_labels.csv {meta['code_labels_sha256']}")


if __name__ == "__main__":
    main()
