# news_retrieval

Scripts that download the Reuters news about the ECB from LSEG Workspace and check what was downloaded. The meeting windows come from `collection/meetings_windows.csv`. Screening and selection happen later, in the corpus registry (`collection/registry_cli.py`). Codes such as D12 or C6 are sections of `collection/Corpus collection protocol.md`.

All scripts need LSEG Workspace (desktop) running and signed in. Run the scripts from this folder with `python3`.

## Scripts

| Script | What it does |
| --- | --- |
| `fetch_ecb_news.py` | The download pipeline. `probe`: how far back the archive reaches. `survey`: the corpus size, estimated from a sample of days. `headlines`: every window day's headlines, with their metadata. `stories`: the story texts, in the order of D15; a stopped run resumes where it left off. `polls`: the Reuters poll of each meeting window (D12). `manifest`: the provenance record |
| `c6_recall.py` | The recall check C6: how many relevant stories the ECB topic tag misses. It writes to the data folder only, never to the registry |
| `resolve_news_codes.py` | Looks up Reuters subject codes, for example `M:I` = `Topic:ECB` |
| `check_lead_markers.py` | Checks which lead marker the stories carry, month by month. Writes its report to `checks/` |

The text-cleaning rule (D20) is in `collection/registry/story_text.py`. The registry and the checks here use the same code.

## Typical order

```bash
python3 fetch_ecb_news.py probe
python3 fetch_ecb_news.py survey --meetings ../collection/meetings_windows.csv
python3 fetch_ecb_news.py headlines --meetings ../collection/meetings_windows.csv
python3 fetch_ecb_news.py stories --meetings ../collection/meetings_windows.csv
python3 fetch_ecb_news.py polls --meetings ../collection/meetings_windows.csv --meeting 2025-04-17 --search-only   # C8 first
python3 fetch_ecb_news.py polls --meetings ../collection/meetings_windows.csv
python3 c6_recall.py days && python3 c6_recall.py bodytest --day 2024-05-28 && python3 c6_recall.py search
python3 fetch_ecb_news.py manifest
```

## Data and logs

Everything downloaded is Reuters content and is kept in the data folder (`~/thesis-data`, D13), not here. `corpus/` holds what the API returned, unedited; `retrieval/` holds what the scripts make from it, and their logs.

Every request is logged in `retrieval/fetch_log.jsonl`, and every run records the script's SHA-256 and the git commit.

## Tests

`test_fetch_stories.py` uses a fake LSEG library and sends no requests. `test_repository_guard.py` fails if a licensed file (`*.html`, `*.parquet`, a `headlines_raw/` or `data/` folder) is in the repository folder.
