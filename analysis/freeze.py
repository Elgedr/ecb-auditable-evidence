"""analysis-freeze, and the check every analysis command runs first (DESIGN.md §6).

The freeze is made once per version (v1, v2, ...). It refuses unless the tests
pass, the stored draws match their hashes, the invented R check passed with the
current code, the risk-only rows are confirmed and the report templates are
current. It logs the commit and the SHA-256 of every tracked file in analysis/,
of checks/smaa_r_check.R and of requirements.txt.

After the freeze, every analysis command refuses if one of these files has
changed. A change needs a new version, with a reason, and its results go to
that version's folder.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from . import draws as draws_mod
from . import r_check
from . import report as report_mod
from . import variants
from .meetings import load as load_meetings

REPO = Path(__file__).resolve().parent.parent
ACTION = "analysis_freeze"
EXTRA = ("checks/smaa_r_check.R", "requirements.txt")
R_REPORT = r_check.FOLDER / "invented" / "report.json"
TEMPLATES_INDEX = report_mod.TEMPLATES / "README.md"


class Refused(Exception):
    pass


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_files(repo: Path = REPO) -> list[str]:
    """Every tracked file in analysis/, and the extras."""
    out = subprocess.run(["git", "-C", str(repo), "ls-files", "analysis"], capture_output=True, text=True,
                         check=True).stdout.split()
    return sorted(set(out) | set(EXTRA))


def file_hashes(repo: Path = REPO) -> dict[str, str]:
    return {f: _sha(repo / f) for f in frozen_files(repo)}


def latest(entries: list[dict]) -> Optional[dict]:
    found = [e for e in entries if e.get("action") == ACTION]
    return found[-1] if found else None


def versions(entries: list[dict]) -> list[str]:
    return [e["version"] for e in entries if e.get("action") == ACTION]


def changed(entry: dict, repo: Path = REPO) -> list[str]:
    """Files added, removed or changed since the freeze."""
    now, then = file_hashes(repo), entry["files_sha256"]
    return sorted(f for f in set(now) | set(then) if now.get(f) != then.get(f))


def require(entries: list[dict], repo: Path = REPO) -> dict:
    """The current frozen version, refused if none or if a file has changed."""
    entry = latest(entries)
    if entry is None:
        raise Refused("no analysis_freeze entry: the analysis code is not frozen")
    diff = changed(entry, repo)
    if diff:
        raise Refused(f"{len(diff)} files changed since analysis_freeze {entry['version']} "
                      f"({', '.join(diff[:5])}): freeze a new version with --reason first")
    return entry


def _tests_pass(repo: Path) -> tuple[bool, str]:
    proc = subprocess.run(["python3", "-m", "pytest", "analysis", "-q", "-p", "no:cacheprovider"],
                          cwd=repo, capture_output=True, text=True)
    return proc.returncode == 0, (proc.stdout.strip().splitlines() or [""])[-1]


def _templates_current(root: Path) -> list[str]:
    tables = report_mod.templates(load_meetings(probe=False))
    with tempfile.TemporaryDirectory() as tmp:
        report_mod.write(Path(tmp), tables)
        return sorted(p.name for p in Path(tmp).iterdir()
                      if not (root / report_mod.TEMPLATES / p.name).exists()
                      or _sha(p) != _sha(root / report_mod.TEMPLATES / p.name))


def _risk_only_current() -> bool:
    with tempfile.TemporaryDirectory() as tmp:
        variants.write_risk_only_rows(Path(tmp) / "rows.md")
        return _sha(Path(tmp) / "rows.md") == _sha(variants.RISK_ONLY_FILE)


def prepare(root: Path, entries: list[dict], commit: str, risk_only_reviewed: bool,
            after_gold_freeze: Optional[str] = None, reason: Optional[str] = None,
            repo: Path = REPO, run_tests: bool = True) -> tuple[dict, list[str]]:
    """The analysis_freeze entry, and the checks passed. Refused with every
    problem found."""
    problems, passed = [], []
    previous = latest(entries)
    if previous is not None:
        diff = changed(previous, repo)
        if not diff:
            problems.append(f"{previous['version']} is frozen and no file has changed since")
        elif not reason:
            problems.append(f"{len(diff)} files changed since {previous['version']}: a new version needs --reason")
    version = f"v{len(versions(entries)) + 1}"
    if any(e.get("action") == "gold_freeze" for e in entries) and not after_gold_freeze:
        problems.append("gold_freeze exists: freezing the analysis after it needs --after-gold-freeze REASON (D11)")
    if not risk_only_reviewed:
        problems.append("the author has not confirmed analysis/risk_only_rows.md (--risk-only-reviewed)")
    if not _risk_only_current():
        problems.append("analysis/risk_only_rows.md is not what the code writes from the trees")
    else:
        passed.append("risk-only rows current")
    try:
        d = draws_mod.load(root)
        manifest = json.loads((root / draws_mod.FOLDER / draws_mod.MANIFEST).read_text(encoding="utf-8"))
        if "arrays" not in manifest:
            raise ValueError("the draws manifest records no content hashes")
        draws_hashes = manifest["arrays"]
        passed.append(f"draws match their content hashes ({d.n} rows)")
    except (OSError, ValueError) as e:
        problems.append(f"draws: {e}")
        draws_hashes = None
    report_path = root / R_REPORT
    r_report = None
    if not report_path.exists():
        problems.append("no invented R check report: run r-check --invented")
    else:
        r_report = json.loads(report_path.read_text(encoding="utf-8"))
        if not r_report.get("passed"):
            problems.append("the invented R check did not pass")
        elif r_report.get("code_sha256") != r_check.code_sha256():
            problems.append("the invented R check report was made with other code: rerun r-check --invented")
        else:
            passed.append(f"invented R check passed with the current code ({r_report['meetings']} meetings)")
    stale = _templates_current(root)
    if stale:
        problems.append(f"{len(stale)} template files differ from report --template now: rerun it")
    else:
        passed.append("templates current")
    if run_tests:
        ok, summary = _tests_pass(repo)
        (passed if ok else problems).append(f"analysis tests: {summary}")
    if problems:
        raise Refused("; ".join(problems))
    entry = {"version": version, "commit": commit, "reason": reason, "after_gold_freeze": after_gold_freeze,
             "risk_only_reviewed": True, "files_sha256": file_hashes(repo), "draws_content_sha256": draws_hashes,
             "r_check_report_sha256": _sha(report_path), "r_version": r_report["r_version"],
             "smaa_version": r_report["smaa_version"], "templates_index_sha256": _sha(root / TEMPLATES_INDEX),
             "previous": previous["version"] if previous else None}
    return entry, passed
