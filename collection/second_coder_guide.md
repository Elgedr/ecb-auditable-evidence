# Guide for the second coder

Version 1.0, 23.11.2026. Fixed before training. It explains how to use the files. It adds no coding rule: the rules are in the codebook, the criteria and the trees. Wording corrected on 29.11.2026, before the coding stage: you code on Ellina's laptop, and no file is sent; no coding rule changed.

## What you will do

You will read Reuters news stories about the European Central Bank (ECB). In each story you record, sentence by sentence, the claims it makes that bear on the ECB's next interest-rate decision. You follow a written codebook. Another coder codes the same stories separately. Comparing the two codings shows how consistently the written rules can be applied.

There are two stages:

1. **Training:** 15 stories from one meeting that is not part of the study. Only the time you spend is recorded; your training coding is not used in the results.
2. **Coding:** whole groups of 10 stories, from about the beginning of December. They come later, as a second folder on the same laptop.

## Six rules

1. **Work alone.** Until the author (Ellina) tells you that both codings are finished, do not discuss the codebook, the stories or your coding with anyone. This includes Ellina and anyone else who has worked on the project.
2. **Use only the written rules:** the files in `instrument/`. Do not look up how other people code central-bank texts.
3. **No AI tools.** Do not paste any sentence into ChatGPT, Claude or any other AI model, and do not ask one how to code something.
4. **Questions go to Ellina by email.** The answer will only point you to a section of the codebook. If the codebook does not decide a case, choose the closest reading, code it, and write the point in `codebook_gaps` in the timing sheet.
5. **Do not go back.** Once a story is finished, do not change it because of something you learn later. Write what you learned in `codebook_gaps`. Fix only the format errors you are sent.
6. **The stories are licensed Reuters texts.** You code on Ellina's laptop, and the files stay there. Do not copy, forward, upload or share them, and do not photograph the screen.

## Your files

| File | What it is |
| --- | --- |
| `instrument/criteria_v1.0.md` | The 15 criteria: what a claim can be about |
| `instrument/extraction_codebook_v1.2.md` | What counts as a claim, and how to code it |
| `instrument/trees_v1.1.md` | One decision tree per criterion, which gives the direction label |
| `instrument/second_coder_guide.md` | This guide |
| `views/001.txt`, `002.txt`, … | The stories: the headline (context only), then the sentences, numbered S1, S2, … (training: 15; coding: 10 per group) |
| `claims_second_training.xlsx` (coding: `claims_second_gold.xlsx`) | Tab **claims** (one row per claim), tab **exclusions** (one row per excluded sentence), tab **help** (what each column takes) |
| `timing_second_training.csv` (coding: `timing_second_gold.csv`) | One row per story: date, start and end time, breaks, and codebook gaps; in the coding stage also the story's group |

## Before you start: read, and note the time

Read `criteria_v1.0.md`, then the whole codebook, then `trees_v1.1.md`. Use the tables in the trees file. Note when you start and finish reading, and give it to Ellina with your first three stories.

## For each story

1. **Start.** In the timing sheet, write the date (`YYYY-MM-DD`) and the start time (`HH:MM`, UTC).
2. **Read the whole story once without coding** (codebook §3, step 1). The headline is context only: no claim is coded from it.
3. **Go through it sentence by sentence,** following codebook §3. Each sentence is one of these:
   - **No claim:** write nothing.
   - **Excluded** (codebook §6): one row in the **exclusions** tab, with `position`, `sentences` and `reason`.
   - **A claim:** one row in the **claims** tab:
     - `position`: the story's number (the file name);
     - `sentences`: `S7`, or `S7-S8` for a claim that needs two consecutive sentences. Write the numbers; never retype the text;
     - `criterion`, then `tree_path` and `direction` from that criterion's tree. A path names each node and the row number of the branch taken in that node's table, for example `L1.3 > L2b.1` (codebook §2.1). The label at the end of the path is the `direction`;
     - `forced_branch = yes` if no branch fits and you took the closest one; say why in `note`;
     - `attribution_type` (codebook §5).
     
     If one sentence makes claims on two criteria, or holds two positions, write one row each, with the same `sentences`.
   - **A claim that fits no criterion:** `criterion = other`. Leave `tree_path` and `direction` empty, and say in `note` what it is about.
   - `q19`: as the help tab and codebook §2.6 describe, in either tab.
4. **Finish.** Write the end time, and any break inside the story in `break_minutes`. In `codebook_gaps`, list every point where the codebook did not tell you what to do: one short line each, separated by `;`.

Try to finish each story in one sitting. Take breaks between stories rather than inside them, for example in blocks of three or four stories.

## Checks

After your first three stories, save and close the claims sheet and the timing sheet and tell Ellina; she checks them on the laptop. You will get back a list of format errors by story, for example a sentence number that does not exist, or a path that does not lead to the label you wrote. The list never says whether a label is right. Fix the errors, then go on. At the end of training, the same check follows again; in the coding stage, after each group of 10.

## Time

Reading takes about 2–3 hours. Expect roughly 15 minutes per story once you know the rules, so training takes about 4 hours of coding. Each later group of 10 stories takes about 2–3 hours.
