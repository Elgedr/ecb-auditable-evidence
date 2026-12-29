# Model check, 2026-10-25

**Purpose:** confirm that the model snapshot exists and that a strict JSON-schema
labelling call works with the planned settings.

| | |
| --- | --- |
| Script | `checks/model_check_2026-10-25.py` |
| SHA-256 | `4e7e7bec6dd1cf34fb7b80341a0240cf561f0efbc6391b6b0b828e05db65255e` |
| Python | 3.12.5 |
| `openai` package | 3.37.0 |
| Command | `python3 checks/model_check_2026-10-25.py` |

## Settings

- Model: `gpt-5.2-2025-12-11`
- Reasoning effort: `none`
- Temperature: 0
- `store=False`
- Strict JSON schema with the labels `leaning_cut`, `neutral`, `leaning_hike`

## Output

```
Model(id='gpt-5.2-2025-12-11', created=1765313028, object='model', owned_by='system', shutdown_date=None)
gpt-5.2-2025-12-11 {"label":"neutral"}
```

## Result

- The snapshot `gpt-5.2-2025-12-11` is available; no shutdown date is set.
- `temperature=0` is accepted together with reasoning effort `none`.
- The answer follows the schema, and the response names the exact snapshot.
- The label itself is not meaningful: the prompt had no codebook or criteria.
