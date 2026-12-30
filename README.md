# ecb-auditable-evidence

[![DOI](https://zenodo.org/badge/github/1506342604.svg)](https://doi.org/10.5281/zenodo.25807102)

The online materials for the master's thesis *Structuring Pre-Meeting Commentary into Auditable Evidence: LLM-Assisted versus Manual Extraction for a Transparent Multicriteria Model of ECB Rate Decisions* (Ellina Gedrojets, Tallinn University of Technology, 2027; supervisor Innar Liiv).

The thesis prints an example tree, the uses of language models and the main results. Everything else it refers to is here.

## Start here

Most readers need only these files.

| File | What it is | Thesis |
|---|---|---|
| `criteria/criteria_v1.0.md` | The 15 criteria and their boundary rules | §5.2 |
| `extraction_codebook/extraction_codebook_v1.2.md` | What a claim is and how it is coded | §5.4 |
| `decision_trees/trees_v1.1.md` | How each claim gets its direction | §5.4.2 |
| `preregistration/predictions.md` | What was predicted before each run (a short version) | §7.4, §9.4 |
| `results/` | The stored results of the analysis | §8.2–8.4, Appendix 4 |

## Folders

The folders follow the order of the work.

| Stage | Folder | What it holds |
|---|---|---|
| Instruments | `criteria/`, `extraction_codebook/`, `decision_trees/` | The criteria, the codebook (used by both the human coders and the model) and the trees |
| Corpus | `news_retrieval/` | Downloads the Reuters news from LSEG |
| | `collection/` | Screens, ranks and selects the documents; the collection protocol, its rules and the registry |
| | `meeting_dataset/` | The 34 meetings and the ECB Survey of Monetary Analysts data |
| | `scripts/` | Two corpus steps: the registry steps after the protocol freeze, and the second code-label run |
| Evidence | `claims/` | Supports the hand coding |
| | `extraction/` | Runs the model extraction |
| Analysis | `analysis/` | Matches the claims and runs the decision model |
| | `results/` | The stored results |
| | `checks/` | Checks reported in the thesis or the protocol |
| | `post_hoc/` | Analyses decided after the results (B1–B3, the checker experiment and the grading count) |
| Fixed in advance | `preregistration/` | The predictions |

The code and the frozen records use these folder names, so they cannot change. Codes in file names, such as D19 or C6, are sections of the collection protocol.

## Everything else

| File or folder | What it is | Thesis |
|---|---|---|
| `extraction_codebook/FROZEN.md` | When the codebook, trees and criteria were frozen, with a checksum for each | §5.4 |
| `extraction_codebook/changes_v1.2_from_pilot.md` | The changes made after the codebook pilot | §5.4.4 |
| `decision_trees/mermaid/` | The trees as diagrams | §5.4.2 |
| `decision_trees/traversal_record.md` | How the trees were tried on six ECB Accounts (a short version) | §5.4.2 |
| `collection/Corpus collection protocol.md` | The rules for collecting the corpus, frozen on 5 November 2026 | §5.3 |
| `collection/deviations.md` | Changes to those rules after the freeze, with dates | §5.3 |
| `collection/screening_guide.md` | How the screening rules were applied, one meeting at a time | §5.3 |
| `collection/gold_coding_guide.md` | How the gold standard was coded, fixed before any gold-standard document was opened | §5.5 |
| `collection/poll_tie_rule.md` | How a tie in the Reuters poll (rung 5) is scored, fixed on 11 November 2026 | §7.2, §7.4 |
| `collection/document_registry.csv` | Every document in the registry, with how it was selected, by Reuters story ID and publication time | §3.3, §5.3 |
| `criteria/criteria_v1.0_derivation.md` | How the 15 criteria were derived from the ECB's documents | Chapter 4 |
| `criteria/sources/` | The 13 ECB statements and 6 Accounts behind the term counts, unchanged | §4.4 |
| `meeting_dataset/` | The 34 meetings and the ECB Survey of Monetary Analysts data | §5.3, §7.2, §8.3, §8.5 |
| `extraction/prompt/` | The prompt and the output schema given to the model, frozen on 24 November 2026 | §6.1 |
| `post_hoc/` | Analyses decided after the results, each with its design, code and stored results: B1–B3 (including the decomposition in Table 29), the checker experiment, in which a second model call re-applies the codebook to the main run's claims, and the count of how often the second coder and the model read the author's supporting claims as leaning (`post_hoc/grading/`) | §8.2, §8.3, §8.5, §8.6, Appendix 4 |
| The code folders | See "Folders" above | §3.3, §6 |

## No Reuters text

The corpus is Reuters news, licensed through LSEG. It cannot be shared. This repository holds no article text, no headline and no extracted claim. The registry gives the story ID of each document, so a reader with LSEG access can retrieve the same texts. The examples in the codebook and the trees come from ECB documents, with the source named, or are invented. The documents in the code's tests are invented.

## Running the code

Use Python 3.12.5:

```
python3 -m pip install -r requirements.txt pyarrow
python3 -m pytest
```

`pyarrow` is missing from `requirements.txt`. The file is kept as it was when the analysis was frozen.

The term counts in `checks/` are kept as CSV files. Running `checks/account_counts.py` and `checks/statement_counts.py` on the PDFs in `criteria/sources/` rebuilds the full reports, which list every matching sentence. They are identical apart from the Python version line.

The commands that read real data need the licensed texts in a separate data folder (`~/thesis-data`). Without them, only the tests run. In a clone of this repository, 2,115 tests pass. Seven tests of the codebook pilot are skipped, because they need an old draft of the codebook from the development history. Two more are skipped without the data folder or without R and the `smaa` package. The pilot is not part of the thesis results. The checks and the checker experiment have their own tests: `python3 -m pytest checks` (39 pass) and `python3 -m pytest post_hoc/checker` (31 pass).

## Versions

The code was written in a private repository. This repository holds the final files, without the history. Since 29 November 2026 only comments, help texts and README files changed, and seven pilot tests were marked to be skipped. `post_hoc/` and five documents were added on 10 December 2026, and `post_hoc/grading/` and `results/v4/` on 19 December 2026. The designs and scripts in `post_hoc/` are frozen by checksum. One-off scripts that no result depends on, and early drafts of the protocol and the codebook, are left out.

Commit IDs in the files (the rules, deviations, manifests and results) refer to the development repositories, which are not published; the checksums are what identifies each file.

| Step | Date |
|---|---|
| Criteria first committed as frozen (version 1.0) | 4 October 2026 |
| Collection protocol frozen, version 1.0 | 5 November 2026 |
| Codebook and trees frozen | 11 November 2026 |
| Analysis code frozen, version 1 | 15 November 2026 |
| Analysis code, version 2 (rung 5 uses every recorded poll) | 24 November 2026 |
| Prompt frozen | 24 November 2026 |
| Analysis code, version 3 (a new tie rule in the matching) | 25 November 2026 |
| Stored results produced | 26 November 2026 |
| Post-hoc analyses B1–B3 run | 5 December 2026 |
| Second extraction run | 10 December 2026 |
| Checker experiment frozen and run (post hoc) | 10 December 2026 |
| Analysis code, version 4 (comments shortened; no code changed) | 10 December 2026 |
| The second run and the date-blind run analysed (`results/v4/stability/`) | 10 December 2026 |
| The second coder's results analysed (`results/v4/`: three-way comparison, rung 2b, coder mix) | 15 December 2026 |
| Post-hoc grading count (`post_hoc/grading/`) | 19 December 2026 |

After the first freeze of the criteria, and before the codebook pilot, the definitions of C1 and C2 were reworded and C1 gained one exclusion (what markets or analysts expect the Council to decide), between 4 and 10 October 2026. The file in use is the one frozen with the codebook on 11 November (`extraction_codebook/FROZEN.md`).

After the stored results were produced, only the second coder's tools changed, and a script was added that writes the tables in `results/`. The analysis and extraction code did not change. On 10 December 2026, the comments in the analysis code were shortened, so the code was frozen again as version 4 (`collection/deviations.md`). No code changed, and RQ2 computed again under version 4 gave the same results.

SHA-256 of the collection protocol in this repository: `544f7c09fa64205ae1bc166fa87e7e137b28ccd3b612ef61a4a566ac35fc08a1`.

To check the frozen files, run `shasum -a 256` on them and compare the result with `extraction_codebook/FROZEN.md` or, for the collection protocol, with the checksum above.

## References inside the files

References to the author's unpublished working notes and to section numbers of the working draft were removed from the comments in the code. They remain in a few messages that the programs print, and in the records, which are kept as written:

- "§0.1 row …" or "row …": a row of the author's working notes. These notes are not published.
- "§0.5 row …" (in the code's comments: "predictions row …"): a row of `preregistration/predictions.md`.
- "thesis §…", or a bare "§…" in `analysis/`: a section of the working draft. It does not always match the submitted thesis.
- "D…", "C…" and "§…" in `collection/` and `news_retrieval/`: sections of the collection protocol.
- "Table 27" in `post_hoc/checker/`, written on 10 December 2026: Table 29 of the submitted thesis. The other table numbers in `post_hoc/` match it.

The README files use the section and table numbers of the submitted thesis. The files in `results/v4/` keep the names and titles that the code gave them; `results/README.md` maps them to the thesis.

## Licence

The code is under the MIT licence (`LICENSE`). All other files, including the documents and the stored results, are under the Creative Commons Attribution 4.0 licence ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). These licences do not cover material from others. The ECB texts and survey files (`criteria/sources/`, `meeting_dataset/sma/`) remain the ECB's. The Reuters story identifiers and the Reuters poll values (the "Rung 5" columns in `results/v4/rq2/`) come from LSEG.
