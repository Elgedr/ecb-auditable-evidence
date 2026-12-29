# Results

The stored outputs of the analysis. They hold numbers only. The files at the top level come from the main extraction run (`main-20261124T223051Z`) and version 3 of the analysis code. The folder `v4/` holds the outputs of version 4 (below).

| File | What it holds |
|---|---|
| `rq2.json` | All outputs for the 34 meetings: the acceptabilities and rank acceptabilities, the central weights with their number of draws, the share of each criterion and pillar, the result with equal weights, the share of ties and the labels by criterion |
| `rank_acceptabilities.csv`, `central_weights.csv`, `equal_weights.csv` | The same values as tables, made from `rq2.json` by `checks/appendix_r_tables.py` |
| `rung3_other_meetings.md` | The results on model-extracted evidence (rung 3) for the 26 meetings outside the gold standard (thesis §8.3) |

Appendix 4 of the thesis prints the results for the eight gold-standard meetings.

## Version 4 (`v4/`)

Version 4 of the analysis code differs from version 3 only in comments and docstrings (`collection/deviations.md`). It was used for the analyses run from 10.12.2026 on: the second extraction run (`rerun-20261210T153136Z`), the date-blind run and the second coder. Each folder is copied unchanged from the data folder. Its `manifest.json` lists the SHA-256 of every file, and the registry log records the manifest's SHA-256 with the run (`rq2_run`, `stability_run`, `three_way_run`, `coder_mix_run`).

| Folder | What it holds | Thesis |
|---|---|---|
| `v4/rq2/` | RQ2 with the second run, and with the second coder's evidence (rung 2b) at the four meetings both coders coded in full: the acceptability of the decision taken and the Brier score of every rung, by meeting | §8.3 (Table 14, Figure 3), §8.4, Appendix 4 |
| `v4/stability/` | The second run and the date-blind run against the main run: paired claims, direction agreement and change rates by group, and the knowledge probe by meeting | §8.2, §8.4 |
| `v4/three_way/` | The 40 double-coded documents: precision, recall, F1, agreement and Krippendorff's α for the author and the second coder, the model and the author, and the model and the second coder, with document-bootstrap intervals (10,000 replicates, seed 92); counts only for the criteria with fewer than 20 claims | §8.2 (Table 13) |
| `v4/coder_mix/` | 1,000 codings per meeting that mix the two coders (seed 94), against rungs 2, 2b and 3 | §8.4, Figure 3 |
| `v4/adjudication/` | The adjudication of the 577 discrepancies by criterion, and how often the gold standard was judged to depart, by whom the second coder agreed with (row 83) | §8.2 |

`v4/adjudication/` has no manifest, because the adjudication check writes no registry entry. It leaves out `adjudication.json`, which also holds the adjudicator's free-text notes on four codebook gaps.

The post-hoc grading count of 19.12.2026 is in `post_hoc/grading/`, with its design, script and results.

### Names inside `v4/`

The files in `v4/` keep the names and titles that the analysis code gave them, because each manifest lists them by name and checksum. Their numbers come from the working draft. In the submitted thesis:

| File | In the thesis |
|---|---|
| `rq2/8.3_by_meeting` | Table 14 |
| `rq2/8.3_criteria` | Table 23 |
| `rq2/8.3_all_rungs` | Table 22 gives rungs 2, 3 and 4 of it |
| `three_way/8.2_three_way`, `three_way/8.2_alpha` | Table 13 |
| `stability/8.7_leakage`, `stability/8.7_probe` | §8.4 |
| `coder_mix/8.4_coder_mix` | §8.4 and Figure 3 |

In the titles, "Table [X]" stands for a table whose number the code did not know, "§7.6" is §7.3, and "(Optional)" marks an analysis that the plan listed as optional. "row …" is a row of the author's working notes, and "§0.5 row …" a row of `preregistration/predictions.md` (see the main README).
