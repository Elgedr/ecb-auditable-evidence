"""The model's user message (DESIGN.md §2): registry/coding_text.view() of
the stored coding text, the same function the coders' views come from (D13).

Before use, a record's SHA-256 is recomputed from the headline and view
items (coding_text_sha256); the record is refused if it differs from the
stored hash or, when given, the registered one (documents.csv).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
if str(REPO / "collection") not in sys.path:
    sys.path.insert(0, str(REPO / "collection"))

from registry import coding_text     # noqa: E402


class CodingTextChanged(ValueError):
    pass


def recomputed_sha256(record: dict) -> str:
    sentences = [coding_text.Sentence(s["paragraph"], s["text"]) for s in record["sentences"]]
    headings = [(h["paragraph"], h["text"]) for h in record["headings"]]
    return coding_text.coding_text_sha256(record["headline"],
                                          coding_text.view_items(sentences, headings))


def check_record(record: dict, registered_sha256: str | None = None) -> None:
    """Refuse a record whose text no longer hashes to its stored SHA-256, or
    whose sentences are not numbered S1..Sn in order."""
    doc = record.get("document_id", "?")
    if [s["n"] for s in record["sentences"]] != list(range(1, len(record["sentences"]) + 1)):
        raise CodingTextChanged(f"{doc}: the sentences are not numbered 1..n in order")
    got = recomputed_sha256(record)
    if got != record["sha256"]:
        raise CodingTextChanged(f"{doc}: the coding text hashes to {got}, not its stored {record['sha256']}")
    if registered_sha256 is not None and got != registered_sha256:
        raise CodingTextChanged(f"{doc}: the coding text hashes to {got}, not its registered {registered_sha256}")


def user_message(record: dict, registered_sha256: str | None = None) -> str:
    check_record(record, registered_sha256)
    return coding_text.view(record)
