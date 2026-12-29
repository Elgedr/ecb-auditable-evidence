"""The second coder's packets for training and for coding (protocol D13;
collection/second_coder_guide.md).

Training uses the 15 pilot documents of 2025-04-17. Coding uses 40 gold
documents, in four groups of ten, taken from a fixed random order of the gold
meetings. In both, documents appear as in gold coding and are named by position
only; the keys from position to document stay outside the packet.

The coder works on the author's computer, and each handover is logged with the
SHA-256 of every file. Returned sheets are checked for format only. Coding
stops at the end of the group that reaches the number of matched claims set by
Bloch and Kraemer's formula, or on 21 December 2026, and is then frozen.
"""

from __future__ import annotations

import csv
import hashlib
import math
import random
import zipfile
from dataclasses import dataclass, replace
from pathlib import Path

from . import check as chk
from . import gold, sheet, trees

REPO = Path(__file__).resolve().parent.parent
SEED = 93
MEETING = "2025-04-17"
DOCUMENTS = 15          # the documents of the codebook pilot
PILOT_ORDER = Path("work") / f"pilot_order_{MEETING}.csv"
PACKET_DIR = Path("coding") / "second" / "training"
KEY_FILE = Path("work") / "second_training_order.csv"
SHEET_NAME = "claims_second_training.xlsx"
TIMING_NAME = "timing_second_training.csv"
TIMING_COLUMNS = ("position", "view_file", "date_utc", "start_utc", "end_utc", "break_minutes",
                  "minutes", "codebook_gaps")
GUIDE = REPO / "collection" / "second_coder_guide.md"
INSTRUMENT = (chk.CRITERIA, chk.CODEBOOK, chk.TREES_V11, GUIDE)
TRANSFER = "second_coder_transfer"
PURPOSE = "training"
# The gold profile, but documents are named as training positions.
PROFILE = replace(chk.GOLD, name="second", doc_label="a position in the training packet")


@dataclass(frozen=True)
class Packet:
    purpose: str
    folder: Path
    key: Path
    sheet: str
    timing: str
    timing_columns: tuple[str, ...]
    profile: chk.Profile


TRAINING = Packet(PURPOSE, PACKET_DIR, KEY_FILE, SHEET_NAME, TIMING_NAME, TIMING_COLUMNS, PROFILE)

# --- the coding packet (stage 2) ---
ROW90_SEED = 90
ROW90_ORDER = ("2024-07-18", "2024-10-17", "2022-10-27", "2026-09-10",
               "2024-03-07", "2024-09-12", "2023-09-14", "2026-04-30")
GOLD_SEED = 95          # the order within each group; no other draw uses it
GROUPS = 4              # decided by the author on 29.11.2026
PER_GROUP = 10          # the frozen gold documents of a meeting
GOLD_TIMING_COLUMNS = ("position", "group", "view_file", "date_utc", "start_utc", "end_utc",
                       "break_minutes", "minutes", "codebook_gaps")
GOLD_PROFILE = replace(chk.GOLD, name="second", doc_label="a position in the coding packet",
                       provenance={**chk.GOLD_PROVENANCE, "coder": "manual_second"})
GOLD_PACKET = Packet("gold", Path("coding") / "second" / "gold", Path("work") / "second_gold_order.csv",
                     "claims_second_gold.xlsx", "timing_second_gold.csv", GOLD_TIMING_COLUMNS, GOLD_PROFILE)
KEY_COLUMNS = ("position", "group", "meeting_id", "document_id")
PACKET_ACTION = "second_gold_packet"
MATCHED = "second_matched"
FREEZE = "second_coder_freeze"           # the name analysis/pipeline.second_coder() reads
CLAIMS_OUT = Path("work") / "claims_second.csv"
EXCLUSIONS_OUT = Path("work") / "exclusions_second.csv"
DEADLINE = "2026-12-21"
Z = 1.645
ALPHA_MIN = 0.667                        # 0.667 exactly, not 2/3
LABELS = ("hike_supporting", "leaning_hike", "neutral", "leaning_cut", "cut_supporting", "no_direction")


def n_required(p_c: float, z: float = Z, a: float = ALPHA_MIN) -> int:
    """Row 90: the number of matched claims for direction α (Bloch and
    Kraemer, as given by Krippendorff 2004, p. 239)."""
    if not 0 < p_c < 1:
        raise ValueError(f"p_c {p_c}: not a share strictly between 0 and 1")
    return math.ceil(z ** 2 * ((1 + a) * (3 - a) / (4 * (1 - a) * p_c * (1 - p_c)) - a))


def rarest(claim_rows: list[dict]) -> tuple[str, float, dict[str, int]]:
    """The rarest of the six direction labels among the claims (`other`,
    which has no label, left out): its name, its share p_c, and every
    label's count."""
    rows = [r for r in claim_rows if r["criterion"] != "other"]
    odd = sorted({r["direction"] for r in rows} - set(LABELS))
    if odd:
        raise ValueError(f"labels outside the six: {', '.join(odd)}")
    counts = {k: sum(r["direction"] == k for r in rows) for k in LABELS}
    label = min(LABELS, key=lambda k: (counts[k], LABELS.index(k)))
    return label, counts[label] / len(rows), counts


def meeting_order(meetings: set[str]) -> list[str]:
    """Row 90's order, drawn again; refused if it is not the one recorded."""
    order = random.Random(ROW90_SEED).sample(sorted(meetings), len(ROW90_ORDER))
    if tuple(order) != ROW90_ORDER:
        raise ValueError("random.Random(90).sample(sorted(gold meetings), 8) is not the row 90 order")
    return order


def gold_groups(documents: dict[str, str], meetings: list[str]) -> list[dict]:
    """documents: frozen gold document -> meeting. The key rows: the first
    GROUPS meetings of the fixed order, each one group of its PER_GROUP
    documents in gold.draw(sorted IDs, seed=95) order; positions 1.. across
    the groups."""
    rows = []
    for g, m in enumerate(meetings[:GROUPS], start=1):
        ids = sorted(d for d, mm in documents.items() if mm == m)
        if len(ids) != PER_GROUP:
            raise ValueError(f"group {g}: {len(ids)} frozen gold documents, not {PER_GROUP}")
        rows += [{"group": g, "meeting_id": m, "document_id": d} for d in gold.draw(ids, seed=GOLD_SEED)]
    for i, r in enumerate(rows, start=1):
        r["position"] = i
    return rows


def write_key(path: Path, rows: list[dict]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=KEY_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows({k: r[k] for k in KEY_COLUMNS} for r in rows)
    tmp.replace(path)
    return sha256(path)


def read_groups(path: Path) -> list[int]:
    """The group of each position in a coding-packet key."""
    with path.open(encoding="utf-8") as fh:
        return [int(r["group"]) for r in csv.DictReader(fh)]


def timing_rows(order: list[str], packet: Packet = TRAINING, groups: list[int] | None = None) -> list[dict]:
    rows = gold.timing_rows(order)
    if packet.purpose == TRAINING.purpose:
        return rows
    return [{"position": r["position"], "group": g, "view_file": r["view_file"]} for r, g in zip(rows, groups)]


def gold_view_problems(texts: dict[str, str], gold_views: Path, positions: dict[str, int],
                       order: list[str]) -> list[str]:
    """Each packet view (texts: views/NNN.txt -> text, as views() makes
    them, or as read from the packet) is the gold view of the same document
    (positions: document -> its gold position), byte for byte but for the
    first line, which names the position in each folder."""
    out = []
    for i, d in enumerate(order, start=1):
        name = f"views/{gold.view_name(i)}"
        if d not in positions:
            out.append(f"{name}: its document is not in the gold order")
            continue
        mine = texts[name].encode("utf-8").split(b"\n", 1)
        theirs = (gold_views / gold.view_name(positions[d])).read_bytes().split(b"\n", 1)
        if mine[0] != f"Position {i:03d}".encode() or mine[1:] != theirs[1:]:
            out.append(f"{name}: not the gold view of its document")
    return out


def matched(reference, compared) -> int:
    """Claims paired by the frozen rule (analysis/match.py), `other` left
    out: the units direction α is computed on."""
    from analysis import match as match_mod
    m = match_mod.match(reference.claims, compared.claims)
    return sum(a.criterion != "other" for a, _ in m.pairs)


def pilot_documents(root: Path) -> list[str]:
    return gold.read_order(root / PILOT_ORDER)


def draw(document_ids: list[str]) -> list[str]:
    return gold.draw(document_ids, seed=SEED)


def views(root: Path, order: list[str]) -> tuple[dict[str, str], dict[str, int]]:
    """views/NNN.txt -> text, as the gold copies are made; and the counts
    replaced."""
    out, removed = {}, {"header line replaced": 0, **{k: 0 for k in gold.IDENTIFYING}}
    for pos, d in enumerate(order, start=1):
        text, counts = gold.view_copy(root, d, pos)
        out[f"views/{gold.view_name(pos)}"] = text
        removed["header line replaced"] += 1
        for k, n in counts.items():
            removed[k] += n
    return out, removed


def build(root: Path, order: list[str], spec: Packet = TRAINING, groups: list[int] | None = None) -> dict[str, int]:
    """Write the packet folder; the views' replaced counts are returned.
    Never over an existing folder."""
    packet = root / spec.folder
    if packet.exists():
        raise FileExistsError(f"{packet} exists; the {spec.purpose} packet is built once")
    texts, removed = views(root, order)
    (packet / "views").mkdir(parents=True)
    for name, text in texts.items():
        (packet / name).write_text(text, encoding="utf-8")
    sheet.make_sheet(packet / spec.sheet, list(range(1, len(order) + 1)), gold=True,
                     tree_paths=trees.path_choices(trees.load(chk.TREES_V11)))
    with (packet / spec.timing).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=spec.timing_columns, lineterminator="\n")
        w.writeheader()
        w.writerows(timing_rows(order, spec, groups))
    (packet / "instrument").mkdir()
    for src in INSTRUMENT:
        (packet / "instrument" / src.name).write_bytes(src.read_bytes())
    return removed


def files_sha256(packet: Path) -> dict[str, str]:
    """Every file in the packet, by its path inside it."""
    return {f.relative_to(packet).as_posix(): sha256(f)
            for f in sorted(packet.rglob("*")) if f.is_file()}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scan(path: Path) -> dict[str, int]:
    """gold.IDENTIFYING counted in one file (an xlsx: in its parts)."""
    if path.suffix == ".xlsx":
        with zipfile.ZipFile(path) as z:
            text = "".join(z.read(n).decode("utf-8", "replace") for n in z.namelist())
    else:
        text = path.read_bytes().decode("utf-8", "replace")
    return gold.scan(text)


def packet_problems(root: Path, order: list[str], spec: Packet = TRAINING,
                    groups: list[int] | None = None) -> list[str]:
    """What the packet must be when it is handed over: the files build() wrote and
    no others; the views as gold.view_copy makes them; the sheets empty; the
    instrument unchanged; no document, candidate or story ID in any file and
    no date outside the instrument."""
    packet = root / spec.folder
    texts, _ = views(root, order)
    expected = {*texts, spec.sheet, spec.timing, *(f"instrument/{p.name}" for p in INSTRUMENT)}
    have = set(files_sha256(packet))
    out = [f"{name}: not in the packet" for name in sorted(expected - have)]
    out += [f"{name}: not part of the packet; remove it" for name in sorted(have - expected)]
    for name, text in texts.items():
        if name in have and (packet / name).read_text(encoding="utf-8") != text:
            out.append(f"{name}: differs from its coding view")
    for src in INSTRUMENT:
        name = f"instrument/{src.name}"
        if name in have and sha256(packet / name) != sha256(src):
            out.append(f"{name}: differs from {src.relative_to(REPO)}")
    if spec.sheet in have:
        for tab in (sheet.SHEET, sheet.EXCLUSIONS):
            if sheet.read_sheet(packet / spec.sheet, tab, gold=True):
                out.append(f"{spec.sheet}: the {tab} tab is not empty")
    if spec.timing in have:
        header, rows = gold.read_timing(packet / spec.timing)
        fixed = spec.timing_columns[:spec.timing_columns.index("view_file") + 1]
        if tuple(header) != spec.timing_columns or [tuple(r[k] for k in fixed) for r in rows] != [
                tuple(str(r[k]) for k in fixed) for r in timing_rows(order, spec, groups)] \
                or any(r[k] for r in rows for k in spec.timing_columns[len(fixed):]):
            out.append(f"{spec.timing}: not the empty timing sheet")
    for name in sorted(have):
        found = scan(packet / name)
        ids = {k: n for k, n in found.items() if n and k != "date"}
        if ids or (found["date"] and not name.startswith("instrument/")):
            out.append(f"{name}: " + ", ".join(f"{k} {n}" for k, n in found.items() if n))
    return out


def zip_problems(zip_path: Path, packet: Path) -> list[str]:
    """The zip holds the packet's files and no others, each encrypted, each
    with the CRC-32 of the packet's file (read without the password)."""
    import zlib
    with zipfile.ZipFile(zip_path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
    names = {i.filename.removeprefix(f"{packet.name}/"): i for i in infos}
    want = {f.relative_to(packet).as_posix(): f for f in packet.rglob("*") if f.is_file()}
    out = [f"{n}: not in the zip" for n in sorted(set(want) - set(names))]
    out += [f"{n}: in the zip but not in the packet" for n in sorted(set(names) - set(want))]
    for n in sorted(set(want) & set(names)):
        if not names[n].flag_bits & 0x1:
            out.append(f"{n}: not encrypted in the zip (zip -e)")
        if names[n].CRC != zlib.crc32(want[n].read_bytes()):
            out.append(f"{n}: the zip's copy differs from the packet's")
    return out


def transfer_entry(log_entries: list[dict], key_sha256: str) -> dict | None:
    """The logged training transfer for this key, if any."""
    found = [e for e in log_entries if e.get("action") == TRANSFER and e.get("key_sha256") == key_sha256]
    return found[-1] if found else None


def fill_minutes(path: Path, order: list[str]) -> int:
    """minutes = end - start - break for the positions with an end time, as
    for gold; nothing else changes. Call only after gold.timing_problems()
    found nothing."""
    header, rows = gold.read_timing(path)
    gold.check_positions(rows, order)
    filled = 0
    for r in rows:
        if r["end_utc"].strip():
            r["minutes"] = gold.net_minutes(r)
            filled += 1
        else:
            r["minutes"] = ""
    gold.write_timing(path, header, rows)
    return filled
