"""End-to-end test: one meeting through the whole chain, by the commands as
they are run from day 11 (protocol v1.0). Run: pytest -q

The data folder is built from invented rows and bodies, as the retrieval
stages would leave it; only the 2025-04-17 window is used.
"""

import csv
import json
from datetime import datetime, timedelta, timezone

import registry_cli
from registry.adapter import read_collection
from registry.endcheck import Level, end_of_window_check
from registry.schema import document_id_for
from registry.store import Registry
from test_adapter import M, RETRIEVED, RUN, WINDOWS, build, row

N_MAIN, N_QUIET = 14, 3
POLL = "urn:newsml:newsroom:20250403:nPOLL00001:0"
ALERT = "urn:newsml:newsroom:20250320:nALERT0001:0"
SHORT = "urn:newsml:newsroom:20250321:nSHORT0001:0"


def sid(i: int) -> str:
    return f"urn:newsml:newsroom:2025:nE2E{i:05d}:0"


def body(i: int) -> str:
    words = " ".join(f"invented{i}x{j}" for j in range(140))
    return (f'<div><p class="tr-npp-lead">FRANKFURT (Reuters) - Story {i} opens here. {words}.</p>'
            f"<p>A second invented paragraph of story {i}.</p></div>")


def stories():
    """(story_id, Frankfurt day, versionCreated, headline, urgency, body)."""
    t0 = datetime(2025, 3, 10, 9, tzinfo=timezone.utc)
    out = []
    for i in range(N_MAIN):
        t = t0 + timedelta(days=i)
        out.append((sid(i), t.date().isoformat(), t, f"Invented main story number {i}", 3, body(i)))
    q0 = datetime(2025, 4, 11, 9, tzinfo=timezone.utc)
    for i in range(N_QUIET):
        t = q0 + timedelta(days=i)
        out.append((sid(100 + i), t.date().isoformat(), t, f"Invented quiet story number {i}", 3,
                    body(100 + i)))
    t = datetime(2025, 4, 3, 9, tzinfo=timezone.utc)
    out.append((POLL, "2025-04-03", t, "ECB to hold, Reuters poll of invented economists finds", 3,
                body(900)))
    t = datetime(2025, 3, 20, 13, tzinfo=timezone.utc)
    out.append((ALERT, "2025-03-20", t, "INVENTED ALERT HEADLINE", 1, "<div><p>Alert.</p></div>"))
    t = datetime(2025, 3, 21, 13, tzinfo=timezone.utc)
    out.append((SHORT, "2025-03-21", t, "Invented short story", 3,
                "<div><p>FRANKFURT (Reuters) - An invented story of a dozen words only.</p></div>"))
    return out


def test_one_meeting_through_the_whole_chain(tmp_path):
    root = ["--root", str(tmp_path)]
    s = stories()

    # 1. The headline collection, as the headline stage leaves it, imported once.
    build(tmp_path, rows=[row(sid_, day, t.strftime("%Y-%m-%dT%H:%M:%SZ"), headline=h, urgency=u)
                          for sid_, day, t, h, u, _ in s])
    reg = Registry.init(tmp_path)
    c = read_collection(tmp_path, WINDOWS)
    reg.import_index(c.queries, c.records, c.inputs)

    # 2. Every body, as the story stage leaves it, then registered.
    raw, log = tmp_path / "corpus" / "raw", tmp_path / "retrieval" / "fetch_log.jsonl"
    raw.mkdir(parents=True)
    with log.open("a") as fh:
        for sid_, _, _, _, _, html in s:
            (raw / f"{document_id_for(sid_)}.html").write_text(html)
            fh.write(json.dumps({"kind": "story", "time": "2026-11-02T10:00:00.000Z",
                                 "outcome": "ok", "story_id": sid_, "attempt": 1}) + "\n")
    assert registry_cli.main(root + ["register-texts"]) == 0

    # 2b. §6, then the automatic E5 (D4): the alert and the short story.
    assert registry_cli.main(root + ["section11", "--report", str(tmp_path / "reports" / "s11.md"),
                                     "--cases", str(tmp_path / "reports" / "s11.csv")]) == 0
    assert registry_cli.main(root + ["assign-e5"]) == 0
    reg = Registry.load(tmp_path)
    assert {c.story_id for c in reg.candidates if c.exclusion_code is not None
            and (c.note or "").startswith("automatic E5")} == {ALERT, SHORT}

    # 3. Screening: export (the gate passes), fill, apply.
    sheet = tmp_path / "work" / "sheet.csv"
    assert registry_cli.main(root + ["export-screening", "--meeting", M, "--out", str(sheet)]) == 0
    rows = list(csv.DictReader(sheet.open(encoding="utf-8-sig")))
    assert len(rows) == N_MAIN + N_QUIET + 1                    # the automatic E5 rows are not shown
    by_story = {Registry.load(tmp_path).candidate(r["candidate_id"]).story_id: r for r in rows}
    for sid_, r in by_story.items():
        if sid_ == POLL:
            r["exclusion_code"] = "E4"
        else:
            r["doc_type"] = "news"
    with sheet.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(by_story.values())
    assert registry_cli.main(root + ["apply-screening", str(sheet)]) == 0

    # 4. Ranking, documents, coding texts.
    assert registry_cli.main(root + ["rank", "--meeting", M]) == 0
    assert registry_cli.main(root + ["add-document", "--meeting", M]) == 0
    assert registry_cli.main(root + ["build-coding-texts", "--meeting", M]) == 0

    # 5. The poll, as the poll stage leaves it, recorded by hand.
    bodies = tmp_path / "corpus" / "poll_bodies"
    bodies.mkdir(parents=True)
    (bodies / f"{document_id_for(POLL)}.html").write_text(body(900))
    with log.open("a") as fh:
        fh.write(json.dumps({"kind": "poll", "stage": "body", "outcome": "ok", "story_id": POLL,
                             "meeting_id": M, "time": "2026-11-04T09:00:00.000Z"}) + "\n")
    assert registry_cli.main(root + ["add-poll", "--meeting", M, "--story", POLL,
                                     "--headline", "ECB to hold, Reuters poll of invented economists finds",
                                     "--published", "2025-04-03T09:00:00Z",
                                     "--hike", "0", "--hold", "40", "--cut", "5"]) == 0

    # 6. Every file checked, and the meeting complete.
    assert registry_cli.main(root + ["validate", "--check-files"]) == 0
    reg = Registry.load(tmp_path, check_files=True)
    assert len(reg.documents) == 10 + 4 + 3                     # 10 selected + 4 reserve, 3 quiet
    assert all(d.coding_text_sha256 for d in reg.documents)
    report = end_of_window_check(reg, [M])
    errors = [(f.check, f.message) for f in report.findings if f.level is Level.ERROR]
    assert errors == [], errors
    m = report.meetings[0]
    assert (m.main_eligible, m.main_selected, m.quiet_selected, m.poll) == (N_MAIN, 10, N_QUIET, "found")
    # Every hand decision is in the log, with the sheet it came from; the
    # automatic E5 rows are not (D19).
    first = reg.first_decisions()
    assert len(first) == N_MAIN + N_QUIET + 1
