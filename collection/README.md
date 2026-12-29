# collection

The corpus registry and its rules (`Corpus collection protocol.md`). Codes such as D2 or §4 are sections of the protocol. The registry holds licensed text, so it is kept in the data folder (`~/thesis-data`), not here.

## Documents

| File | What it is |
| --- | --- |
| `Corpus collection protocol.md` | The collection rules, frozen as version 1.0 on 5 November 2026 |
| `deviations.md` | Changes after the freeze, with date, commit and reason |
| `document_registry.csv` | Every document in the registry, with how it was selected, by Reuters story ID and publication time (no headlines or text) |
| `meetings_windows.csv` | The 34 meetings and their main and quiet-period windows (D2) |
| `pilot_rules.md`, `pilot_results.md`, `pilot_market_rule.md` | The codebook pilot (meeting of 17 April 2025) and the market rule (D5) it tested |
| `gold_rules.md` | The rules of the gold-standard coding |
| `gold_coding_guide.md` | How the gold-standard coding was done, fixed before any gold-standard document was opened |
| `second_coder_guide.md` | The guide given to the second coder |
| `screening_guide.md` | How the screening rules (D3–D6) were applied, with the precedents |
| `d19_rules.md` | The rules of the screening re-check (D19) |
| `poll_tie_rule.md` | How a tie in the Reuters poll is scored (rung 5) |

## Code

| File | What it does |
| --- | --- |
| `registry_cli.py` | The command line |
| `build_meetings_windows.py` | Builds `meetings_windows.csv` |
| `registry/store.py` | The registry; checks and logs every change before writing it |
| `registry/story_text.py` | Cleans the text of each story (D20) |
| `registry/ranking.py` | Picks the version to keep (D6) and ranks the stories (D7) |
| `registry/coding_text.py` | Makes the text that the hand coder and the model read (D13) |
| `registry/section11.py` | The check of text cleaning across the two markup formats (§6) |
| `registry/polls.py` | Finds the Reuters polls among the candidate stories (D12) |

The other files in `registry/` hold the file formats, the import, the end-of-window checks and the analyses of the registry.

## Main commands, in order

```bash
python3 registry_cli.py init
python3 registry_cli.py import-index
python3 registry_cli.py register-texts
python3 registry_cli.py section11
python3 registry_cli.py assign-e5
python3 registry_cli.py export-screening --meeting 2025-04-17 --out ~/thesis-data/work/2025-04-17.csv
python3 registry_cli.py apply-screening ~/thesis-data/work/2025-04-17.csv
python3 registry_cli.py rank --meeting 2025-04-17
python3 registry_cli.py add-document --meeting 2025-04-17
python3 registry_cli.py build-coding-texts
python3 registry_cli.py check-window
```

Every command refuses rather than write an inconsistent registry. Tests: `python3 -m pytest -q` from the repository root; every test document is invented.
