# How the criteria were derived and tested

**Companion to `criteria_v1.0.md`.** The instrument holds the definitions a coder uses; this file holds the evidence for each criterion, how the set was built, and how it was tested. Nothing here is needed to assign a criterion.

## 1 Provenance and standing

The criteria set was derived in four stages from progressively more distant sources, and then retested. Every criterion traces to quoted evidence; every change between versions is recorded as a finding rather than a correction.

| Stage     | Source                                                        | n                     | Criteria added | Principal contribution                                                                                                                                          |
| --------- | ------------------------------------------------------------- | --------------------- | -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1         | ECB strategy statements and overviews, 2021 and 2025          | 4                     | 11             | The two-pillar hierarchy; the institution's own residual category                                                                                               |
| 2         | Monetary policy decisions and statements, Sep 2022 - Mar 2026 | 13                    | +4             | The operative formulation, first stated 16 Mar 2023; a fourth input from 24 Jul 2025; the exchange rate and external environment, both unstated in the strategy |
| 3         | Accounts of Governing Council meetings                        | 6                     | 0              | Impersonal attribution; dissent only at turning points; monetary aggregates noted as data, never argued                                                         |
| 4         | Reaction-function estimation literature                       | 4                     | 0              | First source external to the institution; monetary aggregates confirmed; exchange rate correct in sign, insignificant                                           |
| §5.1      | Boundary test, B1 vs B2, blind two-coder                      | 10 sentences          | **-1 (merge)** | κ ≈ 0.07; criteria merged into `transmission_and_conditions`                                                                                                    |
| §5.2      | Coverage test, two unseen Accounts                            | 78 claims             | **+1**         | Residual 7.7%, clustering on fiscal policy → A8 added                                                                                                           |
| §5.3      | Boundary test, A4 vs A8                                       | -                     | 0              | Not testable: no fiscal claims in unseen material. A8 retained provisionally                                                                                    |
| §5.4-§5.5 | Boundary test, A1 vs A2                                       | 19, then 13 sentences | 0              | First test invalid (extraction fault); retest 9/13, κ ≈ 0.38. Retained separately with an untested tie-break                                                    |

**Total: 15 criteria plus the residual category.**

No criterion was added by stages 3 or 4 - ttwo source types, one of them external to the ECB, produced none. The single addition since stage 2 came from testing on unseen material rather than from further reading. Closure cannot be claimed at this granularity, because the coverage test then added A8 (§5.2). This is why the residual category exists and why its rate is monitored during coding.

**Scope note.** The estimation literature (stage 4) ends by 2003. Clarida, Galí & Gertler (1998) predate the ECB. Gerdesmeier & Roffia (2003) estimate a synthetic euro-area central bank over 1985-2002, with 38 months of ECB policy. Carstensen (2006) and Sauer & Sturm (2003) cover 1999-2003 under the original two-pillar strategy. None covers the study period, so the literature is treated as corroboration of criterion relevance, not as a description of the study period. Its coefficients are not used. They are estimated from outcomes, which would compromise outcome-blindness, and they mix the central bank’s preferences with the structure of the economy (Gerdesmeier & Roffia 2003, p. 7, fn. 1).

## 2 Notes on the hierarchy

The criteria are organised under the ECB's own two-pillar assessment framework, unchanged in substance between the 2021 and 2025 strategy statements:

> "The integrated assessment builds on two interdependent analyses: the economic analysis and the monetary and financial analysis. Within this framework, the economic analysis focuses on real and nominal economic developments, whereas the monetary and financial analysis examines monetary and financial indicators, with a focus on the operation of the monetary transmission mechanism and the possible risks to medium-term price stability from financial imbalances and monetary factors." - Strategy statement (2025) ¶9; substantively identical (2021) ¶9

The ECB stresses that the two analyses are **interdependent**. The hierarchy is an organising device required by the decision model, not a claim that the pillars are independent.

**On Pillar C.** The two-pillar framework describes how the ECB assesses the economy. It does not cover how the Council reasons about its own conduct - the path of policy and the risks around the baseline. Both appear in every statement examined, in changing form: the path as signalled increases until February 2023, as the restriction already delivered, and from April 2024 as the refusal to pre-commit; the risks in every risk assessment and, from July 2025, among the named decision inputs. Both are decision-relevant, but they are not economic or financial indicators, and placing them under either institutional pillar would misdescribe them. Pillar C is an analytical addition and is labelled as such throughout, so that the institutional provenance of Pillars A and B is not compromised by it.

**On placing A8 in Pillar A.** Fiscal policy is neither a monetary nor a financial indicator, and the Council's arguments about it concern its effect on demand, capacity and thus on the inflation outlook - which is what Pillar A covers. The placement is an interpretation rather than something the framework determines; the ECB assigns fiscal policy to neither pillar because it does not name it among its decision inputs. The statements mention it mainly as advice to governments, and in 2023 as a condition for a tighter policy (A8).

**Numbering.** B2 is retired following the merge (§5.1). Identifiers are not renumbered, so that references in the decision log and in earlier versions remain resolvable.

## 3 The operative reaction function

Four of the criteria correspond to inputs the ECB names explicitly - three first stated on 16 March 2023 and named at every meeting since, in the wording below from 14 September 2023, and a fourth from 24 July 2025:

> "In particular, the Governing Council's interest rate decisions will be based on its assessment of the **inflation outlook** in light of the incoming economic and financial data, the **dynamics of underlying inflation**, and the **strength of monetary policy transmission**."

From **24 July 2025**, the first meeting under the revised strategy, a fourth element is added:

> "…based on its assessment of the inflation outlook **and the risks surrounding it**, in light of the incoming economic and financial data, as well as the dynamics of underlying inflation and the strength of monetary policy transmission."

The Council organises its deliberation around these explicitly: members assess incoming data "in accordance with the three main elements that the Governing Council had communicated in 2023, and updated in July 2025, **as shaping its reaction function**" (Account, 18-19 March 2026).

Named inputs map to A1, A2, B1 and C2. The remaining eleven criteria are recovered from the statements, the deliberative record and the estimation literature.

## 4 Evidence and notes per criterion

#### A1  `inflation_outlook`

**Evidence.**

- "…based on its assessment of the **inflation outlook** in light of the incoming economic and financial data…" - every statement from 16 Mar 2023
- "aiming for two per cent inflation over the medium term", symmetric, HICP the appropriate measure - strategy statement 2025 ¶3, ¶5
- "The new Eurosystem staff projections show headline inflation averaging 2.1 per cent in 2025, 1.9 per cent in 2026, 1.8 per cent in 2027 and 2.0 per cent in 2028" - statement, 18 Dec 2025
- "the process of disinflation seemed to be proceeding largely as expected" - Account, 25-26 Oct 2023

⚠️ **Observed in practice.** Six of nineteen sentences in an A1/A2 boundary test belonged to C2 rather than to either A1 or A2 (§5.4), which suggests this boundary is invoked frequently in deliberation and may itself warrant testing.

⚠️ **Tested, below threshold.** A1/A2 reached 9 of 13, κ ≈ 0.38 (§5.5) - above chance, below the conventional floor of 0.667. The tie-break above was added in response and has not itself been tested. Coding decisions turning on this boundary carry more uncertainty than others.


#### A2  `underlying_inflation`

**Evidence.**

- "…the **dynamics of underlying inflation**…" - every statement from 16 Mar 2023
- "Price pressures have continued to strengthen and **broaden across the economy**" - statement, 8 Sep 2022
- "**domestic price pressures**, including from rising wages and still robust profit margins, are becoming an increasingly important driver of inflation" - recurring
- "most indicators of underlying inflation appeared to have passed their peak and continued to decline, a signal for which the Governing Council had been waiting for months" - Account, 25-26 Oct 2023
- "HICP inflation excluding energy… had been unchanged at 2.5% for the fifth consecutive month" - Account, 29-30 Oct 2025

⚠️ **Tested, below threshold.** A1/A2 reached 9 of 13, κ ≈ 0.38 (§5.5) - above chance, below the conventional floor of 0.667. The tie-break above was added in response and has not itself been tested. Coding decisions turning on this boundary carry more uncertainty than others.


#### A3  `inflation_expectations`

The Governing Council does not observe this distinction: in the Account of 25-26 October 2023, "the fact that market participants had also moved back the date at which they expected a first rate cut was seen as evidence that they did not perceive a risk of overtightening." The exclusion is correct for this design and creates a documented blind spot - a class of reasoning the Council performs that this pipeline cannot represent. Such claims are excluded: they produce no claim row and are logged in the schema gap log.

**Evidence.**

- "The two per cent inflation target provides a clear anchor for inflation expectations, which is essential for maintaining price stability" - strategy statement 2025 ¶5
- "guard against the risk of a **persistent upward shift in inflation expectations**" - statement, 8 Sep 2022
- "Inflation expectations remained well anchored, with most measures of longer-term inflation expectations continuing to stand at around 2%" - Account, 29-30 Oct 2025
- "the median respondent in both the Survey of Monetary Analysts and the Survey of Professional Forecasters expected inflation to be 2.0% in 2027" - Account, 29-30 Oct 2025


#### A4  `growth_activity`

**Evidence.**

- "the analysis of developments in the short term in economic growth, employment and inflation" - strategy overview 2025
- "recent data point to a **substantial slowdown** in euro area economic growth, with the economy expected to stagnate" - statement, 8 Sep 2022
- "Economic growth is expected to be stronger than in the September projections, driven especially by domestic demand" - statement, 18 Dec 2025
- "the growing evidence of a cyclical recovery of the economy, with a closing output gap" - Account, 29-30 Oct 2025
- The **output gap** is the most consistently significant non-inflation regressor across the estimation literature (Clarida, Galí & Gertler 1998; Gerdesmeier & Roffia 2003; Carstensen 2006)

⚠️ **Boundary not tested.** A4/A8 has the same cause-and-effect structure as the pair that failed in §5.1, but could not be tested: no fiscal claims appear in the unseen material examined (§5.3). A8 is retained **provisionally** and its coding rate is monitored.


#### A5  `labour_wages`

**Evidence.**

- "In the event of significant inflationary shocks, possible **non-linearities in price and wage setting** need to be taken into account" - strategy statement 2025 ¶6; **absent from 2021 ¶6**
- 45 sentences in all 13 monetary policy statements; 110 sentences in the Council's discussion of all six Accounts, 25 of them in the stance subsection
- "the magnitude of second-round effects depended on broader macroeconomic conditions, especially the strength of demand, **profit margins and the tightness of the labour market**, since these factors determined the ability of firms to pass through higher costs to consumer prices and the ability of workers to negotiate higher wages" - Account, 18-19 Mar 2026
- "wage inflation had already declined sharply, with the developments in negotiated wages being seen as particularly important" - Account, 29-30 Oct 2025
- Named instrument: the **ECB wage tracker** (strategy overview 2025)

**Note on profit margins.** Folded in rather than separated: in the corpus examined they occur only in the same sentences as wages, as the other half of the domestic cost pass-through argument.

⚠️ **Conditioning as well as directional.** A5 appears in the deliberative record as a condition on how _other_ evidence transmits to inflation, not only as evidence pointing towards hike or cut. This was resolved inside the A5 decision tree (§7, question 1).


#### A6  `shock_origin`

**Evidence.**

- "the appropriate monetary policy response to a deviation of inflation from the target is context-specific and depends on the **origin, magnitude and persistence** of the deviation"
    - strategy statement 2025 ¶7; identical 2021 ¶7
- "**Soaring energy and food prices**, demand pressures in some sectors owing to the reopening of the economy, and **supply bottlenecks** are still driving up inflation" - statement, 8 Sep 2022
- "monetary policy faced challenges in addressing the effects of adverse supply shocks on inflation" - Account, 25-26 Oct 2023
- "risks from some very specific supply disruptions, such as those relating to rare earths, were unlikely to be inflationary… they were a very small input in the overall cost structure"
    - Account, 29-30 Oct 2025

⚠️ **Conditioning rather than directional.** A6 modifies how other evidence should be weighed rather than pointing towards an outcome by itself. Resolved inside the A5 and A6 decision trees.


#### A7  `external_environment`

**Evidence.** Named as a decision input in **no strategy document**. 27 sentences on geopolitics in 12 of the 13 monetary policy statements, and 16 on trade tensions or tariffs in 6, 14 of them in 2025-26.

- "the outlook is still uncertain, owing particularly to **ongoing global trade disputes and geopolitical tensions**" - statement, 30 Oct 2025
- "the adverse **geopolitical situation**, especially Russia's unjustified aggression towards Ukraine, is weighing on the confidence of businesses and consumers" - statement, 8 Sep 2022
- "excess capacity in China and initial signs of lower export prices and trade rerouting towards Europe posed a significant downside risk to the medium-term inflation outlook" - Account, 29-30 Oct 2025
- "a fragmentation of global supply chains pushed up import prices and added to capacity constraints in the domestic economy" - Account, 29-30 Oct 2025

**Note.** Trade and tariff language concentrates in the 2025-26 material. Whether this reflects a durable criterion or a period-specific concern cannot be settled from the corpus examined.


#### A8  `fiscal_policy`

**Evidence.** Named as a decision input in **no strategy document**. "Fiscal" appears in 17 sentences in 12 of the 13 monetary policy statements, mostly as advice to governments. None names it as a decision input, but four statements of 2023 tie government support measures to the policy response: they would "call for a stronger monetary policy response" (4 May 2023). Four separate arguments in the Council discussion of 29-30 October 2025, advanced on both sides of the risk assessment:

- "The effects of fiscal expansion on growth and inflation could also be more limited than expected if additional spending were to be delayed or if it led households to maintain a high saving rate…"
- "…without the expected upward effect of the EU Emissions Trading System 2 on projected inflation in 2027, a sustainable return of inflation to target after the expected undershoot in 2026 would be further delayed."
- "…there could be a stronger boost to inflation from fiscal policy than currently expected, and inflation could also be higher if defence and infrastructure spending were greater than anticipated in the baseline projections."
- "…from a structural perspective, a more fragmented world with high fiscal spending was likely to exert inflationary rather than disinflationary pressures…"

⚠️ **Boundary not tested.** A4/A8 has the same cause-and-effect structure as the pair that failed in §5.1, but could not be tested: no fiscal claims appear in the unseen material examined (§5.3). A8 is retained **provisionally** and its coding rate is monitored.


#### B1  `transmission_and_conditions`

**Formed by merging** the former B1 `transmission_strength` and B2 `financial_conditions` after a blind two-coder test returned agreement of 5 of 10 and Cohen's κ ≈ 0.07 (§5.1).

**Evidence.**

- "…the **strength of monetary policy transmission**" - every statement from 16 Mar 2023; “transmission” and its forms appear in 45 sentences in 12 of the 13 statements
- "a focus on the functioning of the monetary policy transmission mechanism, in particular via the **credit, bank lending, risk-taking and asset pricing channels**" - strategy overview 2025
- "lags and uncertainty in the transmission of monetary policy to the economy and to inflation"
    - strategy statement 2025 ¶7; identical 2021 ¶7
- "transmission was proceeding more strongly than had been anticipated in September… a significant part of the interest rate pass-through was still pending" - Account, 25-26 Oct 2023
- "the ongoing shrinking of the Eurosystem balance sheet and the appreciation of the euro relative to earlier in the year added some restrictiveness to financial conditions" - Account, 29-30 Oct 2025


#### B3  `fragmentation`

**Evidence.**

- "impairments in transmission, owing, for example, to **fragmentation or market stress**"
    - strategy overview 2025
- The Transmission Protection Instrument, introduced 2022 and cited in strategy statement 2025 ¶8; instruments serving "the protection of monetary policy transmission" distinguished from those calibrating the stance
- Flexible PEPP reinvestment "with a view to countering risks to the transmission mechanism"
    - statement, 8 Sep 2022
- The TPI is named in a fixed sentence in all 13 press releases; the statements themselves never discuss financial fragmentation (their four uses of "fragment" concern global trade). Financial fragmentation is mentioned twice in the six Accounts, both times to note its absence (Sep 2022, Dec 2023)

⚠️ **Low frequency is a sampling artefact, not a finding.** None of the six meetings examined occurred during a fragmentation episode, and the instrument designed for such episodes was not in use at any of them. This criterion must **not** be reported alongside B4 and B5 as evidence of a stated-versus-revealed gap.


#### B4  `financial_stability`

**Evidence.**

- "the **resilience of the financial sector is a necessary condition** to prevent a potential conflict between price and financial stability. The Governing Council systematically assesses the interactions between monetary policy and financial stability at regular intervals" - strategy statement 2025 ¶9; **new in 2025**
- "a more systematic evaluation of the longer-term build-up of financial vulnerabilities and imbalances and their possible implications for the **tail risks to output and inflation**"
    - strategy overview 2025
- Only **2** sentences, both in one statement (18 Dec 2025); 10 sentences in four of the six Accounts, mostly in the review of the analyses; once in the stance subsection
- "geopolitical uncertainty and the possibility of a sudden repricing in global financial markets pose risks to financial stability… **Macroprudential policy remains the first line of defence**"
    - statement, 18 Dec 2025

⚠️ **Stated-versus-revealed gap.** Substantially elevated in the 2025 strategy; rare in the statements and in the stance discussion, and where it appears the task is explicitly assigned to macroprudential policy rather than to the rate decision. Retained so that the gap is measurable.


#### B5  `monetary_credit_aggregates`

**Evidence.**

- "The integrated analytical framework will **continue to consider** the information from monetary and credit aggregates… reflecting their **ongoing relevance** for the assessment of the build-up of vulnerabilities in and risks to price stability" - strategy overview 2025
- Money growth reported as data in 6 of the 13 statements, from February 2023 to July 2024 and none later: "Broad money - as measured by M3 - grew at a subdued rate…"
- 3 sentences in the six Accounts, all in the review of the analyses, as data; none in the stance or decisions subsections
- Carstensen (2006): "the monetary growth measure which was announced by the ECB as the first pillar of their monetary strategy **does not play an outstanding role for the actual interest rate decisions**"
- Gerdesmeier & Roffia (2003): the **money growth gap** - deviation of M3 growth from its reference value - "turns out to have a positive impact on the euro area interest rate", for a synthetic euro area over 1985-2002, which the authors read as a pre-1999 “fictitious central bank” (p. 24); the result is not robust to the estimator or to adding stock prices (Tables 6 and 8)

⚠️ **The best-evidenced stated-versus-revealed finding in the ontology**, established across four independent source types: the strategy preserves the criterion, the statements report the aggregate as data, the Council notes it only as data and does not argue about it, and estimation for the ECB period finds the announced measure uninformative while a constructed refinement, money overhang, carries some weight (Carstensen). Retained so that the absence can be measured rather than assumed. A figure reported without characterisation is not coded as directional (codebook §8).


#### B6  `exchange_rate`

**Evidence.** Named as a decision input in **no strategy document**; the ECB does not target the exchange rate. 4 sentences in 3 of the 13 statements (8 Sep 2022, 24 Jul 2025, 18 Dec 2025); the term "exchange rate" does not occur. Three of the four link the euro to inflation. Examples from the statements and the Accounts:

- "**The depreciation of the euro has also added to the build-up of inflationary pressures.**"
    - statement, 8 Sep 2022
- "A **stronger euro** could also bring inflation down further than expected" - Account, 29-30 Oct 2025
- "the **appreciation of the euro** relative to earlier in the year added some restrictiveness to financial conditions" - Account, 29-30 Oct 2025
- Gerdesmeier & Roffia (2003), testing four exchange rate measures on 1985-2002 data: "as expected, the short-term interest rate has positively responded to a depreciation of these measures of the exchange rate. However, the coefficients of these variables are not found to be significant on a statistical basis"

⚠️ **Corroborated in direction, not in significance.** Linked to inflation in three statement sentences and present in deliberation, yet not statistically detectable in the estimated rule. A criterion may be deliberated without being recoverable from outcomes alone - which is the case for reading deliberation rather than only decisions.


#### C1  `policy_path`

**Evidence.** The procedural commitment (data-dependent, meeting-by-meeting, not pre-committing) is in all 13 monetary policy statements, in 21 sentences, and in the decisions subsection of all six Accounts, in 14 sentences; named as a criterion in **no strategy document**.

- "…future policy rate decisions will continue to be **data-dependent and follow a meeting-by-meeting approach**" - statement, 8 Sep 2022
- "a data-dependent and meeting-by-meeting approach to determining the **appropriate level and duration of restriction**, and it is **not pre-committing to a particular rate path**"
    - statement, 11 Apr 2024
- "Members **widely concurred**… that monetary policy should continue to be data-dependent and not follow a pre-set path" - Account, 7-8 Sep 2022
- "With rates in restrictive territory, **patience and persistence** were needed" - Account, 25-26 Oct 2023

**Note.** The wording shifts from "level and duration of **restriction**" during tightening and holding to "appropriate monetary policy **stance**" from 12 December 2024, after the cuts had begun in June 2024.

**Note on frequency.** The procedural commitment - data-dependence, meeting-by-meeting, no pre-commitment - is mostly reaffirmed rather than debated: 14 of its 17 sentences in the Accounts are in the decisions subsection. The exception is June 2024, where three sentences in the stance subsection argue over whether a cut was consistent with data-dependence. The path of policy itself is argued about extensively in the stance discussion: traversal found thirteen C1 claims across six Accounts, ten of them in one meeting.


#### C2  `risk_and_uncertainty`

**Evidence.**

- "…based on its assessment of the inflation outlook **and the risks surrounding it**…" - every statement from 24 Jul 2025
- "the Governing Council takes into account not only the most likely path for inflation and the economy but also **surrounding risks and uncertainty, including through the appropriate use of scenario and sensitivity analyses**" - strategy statement 2025 ¶9; **no equivalent in 2021 ¶9**
- "most members viewed the risks surrounding the inflation outlook as **two-sided** and saw the distribution of risks around the baseline as relatively unchanged" - Account, 29-30 Oct 2025
- "the uncertainty surrounding the economic outlook had increased… **also affecting the assessment of the appropriate monetary policy stance**" - Account, 25-26 Oct 2023

⚠️ **Regime-specific by construction.** Absent from the operative formulation before 24 July 2025, present in every statement after. The pre-2025 absence is not a coding failure. C2 nonetheless appears in the 2023 deliberation, so the criterion predates its formal enumeration - which is itself evidence for the stated-versus-revealed argument.


#### O1  `other`

**Evidence.** The residual is the institution's own: "…allows the Governing Council in its monetary policy decisions to **cater for other considerations relevant to the pursuit of price stability**"

- strategy statement 2025 ¶7; identical wording 2021 ¶7.

## 5 Tests performed

### 5.1 Boundary test: B1 against B2 - **FAILED, criteria merged**

Ten sentences containing transmission, financing-condition, credit or lending vocabulary were extracted from the Council discussion of the Account of 23-24 July 2025 (1,251 words). Two coders assigned each to B1 or B2 independently and blind, applying the boundary rule as written, with a forced choice. The threshold was fixed in advance: eight or more agreements would retain the split, six or fewer would merge.

**Agreement 5 of 10. Chance agreement 0.46. Cohen's κ ≈ 0.07.** One coder marked all ten items as easy.

Disagreement was systematic. Four of five mismatches contain the word _transmission_, and in each the same coder assigned B2 where the other assigned B1; the fifth runs the other way and contains no transmission vocabulary. The coders had applied different but internally coherent readings - _process against state_, and _causal chain against description of a state_. Both are admitted by the definition as written.

**Decision:** merged into B1 `transmission_and_conditions`.

**Generalisation:** that a coder judged every item easy while achieving chance-level agreement establishes that self-assessed coding difficulty is not a usable proxy for schema clarity. Boundary rules require testing, not inspection.

### 5.2 Coverage test: two unseen Accounts - **PASSED after one addition**

The Council discussion sections of two Accounts not used in derivation - 25-26 October 2023 (896 words, 2021 strategy) and 29-30 October 2025 (1,654 words, 2025 strategy) - were coded in full. The threshold was fixed in advance: a residual rate below 5% adequate, above 15% incomplete, between the two dependent on clustering.

Of 82 sentences, four were procedural, leaving **78 codeable claims**. The residual was used **six times, 7.7%** - 3.6% in the 2023 Account, 10.0% in the 2025 Account.

**Four of the six concerned fiscal policy**, all in the 2025 Account, all advanced as arguments about the direction of the inflation outlook. Criterion A8 was added. The residual falls to **2.6%**.

Criterion distribution across the 78 claims: C2 12 A1 12 B1 11 A5 7 C1 6 A2 6 A7 6 A6 4 A3 4 A8 4 A4 3 B6 1 B3 0 B4 0 B5 0.

**Limitation:** coded by one coder. A coverage check, not an inter-rater measurement.

### 5.3 Boundary test: A4 against A8 - **not performed; boundary untested**

The A4/A8 boundary carries the same cause-and-effect structure as the pair that failed in §5.1: one criterion names a driver (fiscal action), the other names its effect (demand, activity, capacity). It was therefore scheduled for testing under the same design.

**The test could not be assembled.** Testing requires sentences drawn from material not used to construct the definitions. The Council discussion of the meeting of 11-12 December 2024 (1,349 words) was extracted for this purpose. Filtering for growth, activity, output, capacity, fiscal, spending, expenditure, defence and tax vocabulary returned eight candidate sentences, of which none makes a fiscal-policy claim. The nearest is a reference to "fiscal and trade uncertainty" occurring within a list of uncertainties attaching to incoming United States policy, which falls under A7 `external_environment` rather than A8. The remaining seven matched on the word _demand_ in transmission contexts, on wages, or on modelling methodology.

**This is consistent with the criterion's evidence base.** A8 was added on the strength of four claims occurring in a single meeting (§5.2). In the thirteen monetary policy statements, "fiscal" appears in 17 sentences, mostly as advice to governments; four statements of 2023 tie government support measures to a tighter policy, but none names fiscal policy as a decision input. No strategy document names it as an input. The only deliberation in the corpus that argues about fiscal policy is the meeting from which the criterion was derived.

Testing the boundary on that same meeting would establish nothing, since the definitions were written from it. No other material in the corpus contains enough A8 content to assemble a test set.

**Decision.** The A4/A8 boundary is recorded as **untested**, and A8 is retained **provisionally**. The criterion is kept rather than returned to the residual category because the four claims it covers were substantive arguments about the direction of the inflation outlook, advanced by members on both sides of the risk assessment, and because returning them to `other` would raise the residual rate above the threshold fixed in advance. The boundary is to be tested when sufficient material accumulates, and the A8 coding rate is monitored during extraction: a rate near zero would indicate that the criterion does not earn its place outside the meeting that produced it.

**Consequence for interpretation.** Any result in which A8 is pivotal must be treated with more caution than results turning on criteria whose boundaries were tested.

### 5.4 Boundary test: A1 against A2 - **invalid; extraction fault, retest required**

The A1/A2 boundary was flagged at every derivation stage as carrying the highest expected disagreement, and was tested under the design used in §5.1.

**Design.** Sentences were extracted from the Council discussion of the meeting of 11-12 December 2024 (1,349 words), a meeting not used in derivation, by filtering for inflation, price, HICP, core, underlying, persistence and disinflation vocabulary. Twenty candidates were returned; one, stating the reaction function, was excluded as procedural. Two coders assigned the remaining nineteen to A1 or A2 independently and blind, with a forced choice. The threshold was fixed in advance at fifteen or more agreements to retain the split and eleven or fewer to merge.

**Result.** Agreement 9 of 19, Cohen's κ ≈ 0.05. Under the pre-registered threshold this indicates a merge.

**The result is not acted upon, because the test instrument was faulty.** Inspection of the ten disagreements shows that they do not concern the A1/A2 distinction:

- **Six are claims belonging to C2 `risk_and_uncertainty`** - "there were still many upside and downside risks to the inflation outlook"; "uncertainty surrounded the future policies to be pursued by the incoming US Administration"; "required higher compensation for downside risks over the medium term". Their subject is the degree of uncertainty around the outlook, not the outlook or its composition. Forced into a binary choice between two criteria neither of which applies, the two coders resolved the same ambiguity in opposite directions.
- **Three are not inflation claims at all.** They entered the set through the keyword filter on _repriced_, _priced in_, and an occurrence of _inflation_ inside a remark about modelling the natural rate. Their subjects are transmission and methodology.
- **One is a genuine boundary case.** "Turning to underlying inflation, members concurred that most measures were consistent with inflation returning to target in a timely manner" carries both an explicit A2 signpost and an A1 predicate.

**On the ten sentences whose subject is in fact the level, path, persistence or composition of inflation, agreement is 9 of 10.** The Account's own drafting supports the distinction: the discussion signposts it, opening one block with "Regarding the inflation outlook" and a later one with "Turning to underlying inflation".

**Decision.** The boundary is recorded as **untested**; A1 and A2 are retained separately pending a valid test. Neither the pre-registered merge nor a claim that the boundary passed is warranted: the first would act on a broken measurement, the second would revise the analysis after seeing the number.

**Corrected extraction rule for the retest.** A sentence is included only where its **primary subject** is the level, path, persistence, breadth or composition of inflation. Excluded: sentences whose primary subject is the degree of uncertainty around the outlook (C2), the transmission of policy (B1), or analytical method. Expected yield 10-14 sentences per Account rather than 19.

**Methodological finding.** A forced binary choice between two criteria, applied to sentences belonging to a third, produces disagreement indistinguishable from boundary failure. The extraction rule for a boundary test must therefore be stricter than a keyword filter, because the real coding task assigns from the full criteria set while the test permits only two options. This constraint did not arise in §5.1, where the vocabulary of transmission and financing conditions is not shared with other criteria.

### 5.5 Boundary test: A1 against A2 - **partial agreement; boundary retained, rule amended, not retested**

Following the invalid test reported in §5.4, the A1/A2 boundary was retested with the corrected extraction rule.

**Design.** The Council discussion of the meeting of 5-6 March 2025 (949 words, 36 sentences), not used in derivation or in any earlier test, was extracted. Applying the rule from §5.4 - a sentence is included only where its primary subject is the level, path, persistence, breadth or composition of inflation - returned **13 sentences from 36**. The 23 exclusions comprised nine claims about the degree of uncertainty (C2), eight about transmission (B1), three about activity (A4), two procedural, and one about expectations (A3). Extraction was performed by the coder who did not participate in constructing the criterion definitions. Two coders then assigned each sentence to A1 or A2 independently and blind, with a forced choice. The threshold was fixed in advance: eleven or more agreements to retain the split, eight or fewer to merge, nine or ten to sharpen the boundary and retest.

**Result.** Agreement **9 of 13**, Cohen's κ ≈ 0.38 - above chance, and below the conventional floor of 0.667 for tentative conclusions.

**The extraction rule worked.** No disagreement in this test arose from a sentence belonging to a third criterion, which was the fault that invalidated §5.4. All four disagreements concern the A1/A2 distinction itself.

**Three of the four disagreements share one structure:** a claim whose subject is a component or underlying measure of inflation, and whose predicate concerns that measure's future path.

- "while services inflation had declined in February, its momentum had yet to show conclusive signs of a stable downward trend"
- "this continued to depend on … a swift and significant deceleration in services inflation in the coming months"
- "Turning to underlying inflation, members concurred that most measures of underlying inflation suggested that inflation would settle at around the 2% medium-term target on a sustained basis"

The boundary rule as written distinguished the _path_ of inflation from _what lies beneath the headline_. It did not specify which governs when what lies beneath the headline is itself described as going somewhere. The fourth disagreement concerns a claim about the stability of successive projections, which is marginal to both criteria and arguably should not have passed extraction.

**Decision.** A1 and A2 are **retained separately**. A tie-break rule added to A1's definition in `criteria_v1.0.md`: where a specific inflation measure is named, the criterion is A2 regardless of whether the claim concerns level or direction. Applied to this test set, the tie-break resolves all three of the structural disagreements and would have produced agreement of 12 of 13.

**Two limitations, stated plainly.**

First, the pre-registered threshold treated a result of nine or ten as requiring a sharpened boundary **and a retest**. The boundary was sharpened; the retest was not performed. The criteria are therefore retained on the basis of a result that the pre-registered protocol did not treat as sufficient.

Second, the tie-break was formulated after inspecting the disagreements it resolves, and its effectiveness is asserted on the same data that motivated it. It has not been evaluated on independent material.

The consequence is that A1 and A2 are separated in the ontology without demonstrated inter-coder reliability at the conventional threshold. Results in which the A1/A2 distinction is pivotal carry correspondingly more uncertainty.

## 6 Boundary status at freeze

Three criterion pairs were identified as carrying confusion risk. One was resolved by merging; two remain without demonstrated reliability.

| Pair         | Risk                                                             | Status                                                                                                                                        |
| ------------ | ---------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| **A1 vs A2** | Flagged as highest expected disagreement since the first version | **Tested: 9/13, κ ≈ 0.38 (§5.5). Retained separately with an added tie-break; below the conventional reliability threshold and not retested** |
| **A4 vs A8** | Same cause-and-effect structure as the failed B1/B2 pair         | **Untested - see §5.3. A8 retained provisionally**                                                                                            |

## 7 Questions resolved after the freeze

|     | Question                             | Resolved                                                                                             |
| --- | ------------------------------------ | ---------------------------------------------------------------------------------------------------- |
| 1   | Are all criteria commensurable?      | The conditioning is placed inside A5's and A6's decision trees, so every criterion emits a direction |
| 2   | Prose definitions or decision trees? | Trees for all fifteen. They assign **direction**; these definitions still assign the **criterion**   |
| 3   | Can a span cross sentences?          | Sentence-bounded; one sentence may yield one claim per criterion (codebook §1)                       |
| 4   | Is a bare datum a claim?             | A figure without characterisation routes to `no_direction` (codebook §8)                             |

## 8 Version history

| v              | Date           | Sources added                 | Criteria       | Principal change                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| -------------- | -------------- | ----------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0.1            | 2026-08        | 4 strategy documents          | 11 + other     | Two-pillar hierarchy adopted from ¶9                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| 0.2            | 2026-08        | 13 monetary policy statements | 15 + other     | Three named inputs dated to 14 Sep 2023; fourth from 24 Jul 2025; A7, B6, C1, C2 added; Pillar C created                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| 0.3            | 2026-08        | 6 Accounts                    | 15 + other     | No new criteria; B5 zero in deliberation; attribution impersonal; dissent only at turning points                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| 0.4            | 2026-08        | 5 reaction-function papers    | 15 + other     | No new criteria; B5 confirmed externally; B6 correct sign but insignificant; estimates disagree with one another                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  |
| **1.0**        | **2026-09-13** | **Tests, not sources**        | **15 + other** | **B1/B2 merged after κ ≈ 0.07; A8 added after coverage test at 7.7% residual. Consolidated into a standalone document.**                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          |
| 1.0, revised   | 2026-10-03     | -                             | 15 + other     | Revised before any coding; version kept at 1.0. Split into an instrument and this record. O1: weather-driven food-price claims are A6. Excluded material produces no claim row, matching the codebook. C2's definition and A1/C2 boundary widened to include the balance of risks. B6's boundary now places the euro, as one of several causes, under A1, A2 or B1. C1's frequency note corrected from traversal.                                                                                                                                                                                                                                                                                                                                 |
| 1.0, corrected | 2026-10-10     | -                             | 15 + other     | Scope note and B5 evidence corrected after reading Gerdesmeier & Roffia in full: their estimates concern a synthetic euro area over 1985-2002, not the ECB over 1999-2003. No criterion or definition changed.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    |
| 1.0, corrected | 2026-11-08     | -                             | 15 + other     | Evidence corrected; no criterion or definition changed. The three named inputs are first stated on 16 Mar 2023, checked in all 34 statements of the study period, not 14 Sep 2023. Statement counts re-run with `checks/statement_counts.py` (distinct sentences in the press-conference statement): A5, A7, A8, B1, B3, B4, B5 and B6 corrected; B6 from 42 to 4 sentences, A8 from six to 17 with a conditional policy link in four 2023 statements. Stage 4 counts four papers, not five. C1's wording shift dated to 12 Dec 2024. Closure claim withdrawn (§1). Account counts re-run with `checks/account_counts.py` (the Council part of each Account, by subsection): A5, B3, B4 and B5 corrected; A7's Account count deleted (no record). |