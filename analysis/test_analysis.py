import hashlib
from datetime import date

import pytest

from analysis import config, meetings, sma


def _dataset():
    return {r["meeting"]: r for r in meetings.dataset_rows()}


@pytest.fixture(scope="module")
def ms():
    return meetings.load(probe=False)


def test_counts(ms):
    assert len(ms) == 34
    assert sum(m.decision == "hold" for m in ms) == 14
    assert sum(m.change for m in ms) == 9
    assert sum(not m.change for m in ms) == 25
    assert sum(m.gold for m in ms) == 8
    assert sum(m.after_release for m in ms) == 6
    assert sum(m.after_release and m.gold for m in ms) == 2
    assert sum(m.contested for m in ms) == 4
    assert sum(m.development for m in ms) == 13
    assert [m.meeting_id for m in ms if m.prompt_pilot] == ["2023-03-16", "2026-06-11"]


def test_previous(ms):
    assert ms[0].previous == "hold" and ms[0].change
    for a, b in zip(ms, ms[1:]):
        assert b.previous == a.decision
    assert all(m.main_start > config.RELEASE_DATE for m in ms if m.after_release)


def test_probe_groups():
    path = meetings.data_root() / meetings.PROBE
    if not path.exists():
        pytest.skip("the probe run is in the data folder")
    ms = meetings.load()
    assert sum(m.probe == "recalled" for m in ms) == 16
    assert sum(m.probe == "dont_know" for m in ms) == 18
    assert sum(m.probe == "wrong" for m in ms) == 0


def test_probe_wrong_answer_is_its_own_group():
    row = {"answer": "raise", "direction_correct": "True", "size_correct": "False"}
    assert meetings._probe_group(row) == "wrong"
    assert meetings._probe_group({**row, "size_correct": "True"}) == "recalled"
    assert meetings._probe_group({"answer": "dont_know", "direction_correct": "",
                                  "size_correct": ""}) == "dont_know"


def test_sma_files_unchanged():
    lines = (sma.SMA / "SHA256SUMS").read_text().splitlines()
    assert len(lines) == 35
    for line in lines:
        digest, name = line.split(maxsplit=1)
        assert hashlib.sha256((sma.SMA / name).read_bytes()).hexdigest() == digest


def test_sma_reproduces_dataset():
    ds = _dataset()
    dist = sma.distributions()
    assert len(dist) == 24
    assert min(dist) == "2023-10-26"
    for mid, d in dist.items():
        assert d.modal == ds[mid]["modal"]
        assert round(d.raw[d.modal], 1) == float(ds[mid]["p"])
        assert sum(d.p.values()) == pytest.approx(1.0)
        assert d.raw_sum == pytest.approx(100.0, abs=1.0)


def test_sma_first_size_only():
    # 2023 rounds also hold MRO_SIZE_DIST_FIRST: it must not enter
    d = sma.distribution("2023-10-26", sma.files()["OCT23"])
    assert d.raw_sum == pytest.approx(100.0, abs=1.0)


def test_no_distribution_before_october_2023():
    assert all(date.fromisoformat(mid) >= config.SMA_FROM for mid in sma.distributions())


def test_deadlines_file():
    found, missing = sma.deadlines()
    assert len(found) == 34 and not missing
    with open(sma.DEADLINES) as f:
        rows = f.read().splitlines()
    assert rows[0] == "meeting_id,survey_deadline,source"
    assert {r.split(",")[0]: tuple(r.split(",")[1:]) for r in rows[1:]} == found
    assert all(date.fromisoformat(d) < date.fromisoformat(m) for m, (d, _) in found.items())
    assert sum(src == sma.FROM_ROUND_DATES for _, src in found.values()) == 28


def test_deadlines_from_reports():
    found, _ = sma.deadlines()
    assert {m: d for m, (d, src) in found.items() if src != sma.FROM_ROUND_DATES} == {
        "2026-02-05": "2026-01-21", "2026-03-19": "2026-03-05", "2026-04-30": "2026-04-15",
        "2026-06-11": "2026-05-27", "2026-07-23": "2026-07-08", "2026-09-10": "2026-08-26"}


def test_reports_unchanged():
    lines = (sma.REPORTS / "SHA256SUMS").read_text().splitlines()
    assert len(lines) == 6
    for line in lines:
        digest, name = line.split(maxsplit=1)
        assert hashlib.sha256((sma.REPORTS / name).read_bytes()).hexdigest() == digest


def test_survey_period():
    # the two rounds checked by hand against the round-dates file
    assert sma.survey_period("The survey period was from 28 November to 1 December 2022 and")[1] \
        == date(2022, 12, 1)
    assert sma.survey_period("The survey period was\nfrom 27 February to 2 March 2023.")[1] \
        == date(2023, 3, 2)
    with pytest.raises(ValueError):
        sma.survey_period("no period here")
