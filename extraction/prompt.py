"""The system prompt of the model arm (DESIGN.md §2): the wrapper, then codebook
v1.2, criteria v1.0 and trees v1.1, byte for byte.

The three frozen files are checked against the hashes recorded at the freeze
(extraction_codebook/FROZEN.md); a file that differs is refused, and no prompt
is built.

    python -m extraction.prompt [--root DATA_ROOT]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

from claims.check import CODEBOOK, CRITERIA, TREES_V11

WRAPPER = Path(__file__).resolve().parent / "prompt" / "wrapper_v1.md"
SEPARATOR = b"\n\n"
# (file, key in the codebook_freeze entry, SHA-256 in FROZEN.md), in prompt order
FROZEN = ((CODEBOOK, "codebook_sha256", "64442d11bee66e70ff5b69afb316153439d4ad86aaa0f244145e723fe1dafb02"),
          (CRITERIA, "criteria_sha256", "8b8918c053647a673db679ec995f761c58fcf1e34cb6b09ae11dd02adee671cf"),
          (TREES_V11, "trees_sha256", "71e6d364591076f3e7f328c9eafab0b3c699ba1a4680802523ba91e8c7abccdb"))
LOG = Path("registry") / "registry_log.jsonl"


class FrozenFileChanged(ValueError):
    pass


@dataclass(frozen=True)
class Prompt:
    text: str
    sha256: str
    wrapper_sha256: str
    frozen_sha256: dict[str, str]       # file name: SHA-256


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def frozen_errors(blobs: dict[Path, bytes], frozen=FROZEN, log_entries: list[dict] | None = None) -> list[str]:
    errors = []
    freezes = [e for e in log_entries or [] if e.get("action") == "codebook_freeze"]
    if log_entries is not None and not freezes:
        errors.append("the registry log has no codebook_freeze entry")
    for path, key, recorded in frozen:
        got = _sha256(blobs[path])
        if got != recorded:
            errors.append(f"{path.name} has SHA-256 {got}, not the frozen {recorded} (FROZEN.md)")
        if freezes and freezes[-1].get(key) != got:
            errors.append(f"{path.name} has SHA-256 {got}, not {freezes[-1].get(key)} "
                          f"(codebook_freeze, {freezes[-1].get('at_utc')})")
    return errors


def build(wrapper: Path = WRAPPER, frozen=FROZEN, log_entries: list[dict] | None = None) -> Prompt:
    blobs = {path: path.read_bytes() for path, _, _ in frozen}
    errors = frozen_errors(blobs, frozen, log_entries)
    if errors:
        raise FrozenFileChanged("\n".join(errors))
    head = wrapper.read_bytes()
    data = SEPARATOR.join([head, *blobs.values()])
    return Prompt(data.decode("utf-8"), _sha256(data), _sha256(head),
                  {path.name: _sha256(blob) for path, blob in blobs.items()})


def read_log(root: Path) -> list[dict]:
    path = root / LOG
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--root", type=Path, help="the data folder: also check its codebook_freeze entry")
    args = p.parse_args(argv)
    try:
        prompt = build(log_entries=read_log(args.root) if args.root else None)
    except FrozenFileChanged as e:
        sys.exit(str(e))
    print(f"prompt SHA-256: {prompt.sha256}")
    print(f"prompt length: {len(prompt.text)} characters")
    print(f"{WRAPPER.name}: {prompt.wrapper_sha256}")
    for name, digest in prompt.frozen_sha256.items():
        print(f"{name}: {digest}")


if __name__ == "__main__":
    main()
