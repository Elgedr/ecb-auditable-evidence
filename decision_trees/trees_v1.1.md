**Version 1.1** 
**Date:** 2026-11-11
**Frozen:** yes

**Changes from 1.0 (pilot of 2025-04-17, decided 10.11.2026):** rows appended only; no existing row changed or reordered, so every v1.0 path keeps its meaning. A1: L1.6-L1.8 and the nodes L2e and L2f. C1: L2a.3 and L2b.3. Rule 3 rewritten for conditional _would_ (codebook §4). Change log: `extraction_codebook/changes_v1.2_from_pilot.md`.
  
**This is the coding instrument.** It contains what a coder executes and nothing else. How the trees were derived, traversed and what they cannot establish is written in thesis.  
  
**Companion to:** `criteria_v1.0.md` (criterion assignment, frozen)  
  
## How to use a tree  
  
A tree takes a claim **already assigned to a criterion** and returns a direction label and the path traversed to it. It does not assign the criterion - that uses `criteria_v1.0.md`.  
  
**Labels:**  
`hike_supporting` +2   
`leaning_hike` +1   
`neutral` 0   
`leaning_cut` −1  
`cut_supporting` −2   
`no_direction` (excluded from aggregation, counted separately)  
  
**Four rules apply to every tree.**  
  
1. **Code what the claim says, not what is true.** "Wage growth is moderating" takes the moderating branch whether or not wages are in fact moderating.  
2. **Asserted and expected states are coded alike.** "Wage growth had been slowing" and "a further decrease was anticipated" both assert a state.  
3. **Conditional claims are coded on the main clause** (codebook §4). Strip the conditional clause. A remaining present modal (_could, may, might_) asserts a present risk and is coded. A _would_ whose condition is a possible future event - stated in a clause, carried by a hypothetical subject ("a wider conflict would…"), or given in the previous sentence - also asserts a present risk and takes the risk branch (in C1, the leaning label). A _would_ under a condition contrary to fact asserts nothing. **Reported-speech _would_ with no condition is backshifted future tense and is an assertion.**
4. **Presupposed content is coded** where the main clause asserts nothing codeable - "the expected upward effect of ETS2" presupposes that effect.  
  
**Two criteria are sign-inverted.** B6 - a stronger euro is disinflationary, so appreciation is cut-side. B1 - a more restrictive _delivered_ stance is cut-side, because the policy in place is doing more of the work. Each carries a warning at the head of its tree.  
  
**Three terms are shared across criteria and are the main source of misassignment.** _Growth_ (economic A4, wage A5, credit B1, money B5); _persistence_ (of inflation A2, of the stance C1); _fragmentation_ (euro area financing conditions B3, global supply chains A7, a fragmented world A8/A7). Identify what the sentence is about before what words it contains.  
  
## Index  
  
| Criterion | Name                          | L2 Question                          | Sign           |
| --------- | ----------------------------- | ------------------------------------ | -------------- |
| **A1**    | `inflation_outlook`           | temporary or persistent?             |                |
| **A2**    | `underlying_inflation`        | broad or one measure?                |                |
| **A3**    | `inflation_expectations`      | actual or risk?                      |                |
| **A4**    | `growth_activity`             | implication for inflation stated?    |                |
| **A5**    | `labour_wages`                | implication stated?                  |                |
| **A6**    | `shock_origin`                | second-round effects or persistence? |                |
| **A7**    | `external_environment`        | effect asserted as occurring?        |                |
| **A8**    | `fiscal_policy`               | effect asserted as occurring?        |                |
| **B1**    | `transmission_and_conditions` | implication stated?                  | ⚠ **inverted** |
| **B3**    | `fragmentation`               | rate implication stated?             |                |
| **B4**    | `financial_stability`         | implication for the decision stated? |                |
| **B5**    | `monetary_credit_aggregates`  | implication stated?                  |                |
| **B6**    | `exchange_rate`               | implication stated?                  | ⚠ **inverted** |
| **C1**    | `policy_path`                 | force or urgency asserted?           |                |
| **C2**    | `risk_and_uncertainty`        | response asserted?                   |                |
  
  
## A1  `inflation_outlook`  
  
**Input premise.** The claim has been assigned to A1 under the boundary rules in `criteria_v1.0.md`ts stated subject is the projected path of headline HICP inflation. A claim whose subject is a named component or underlying measure is A2 (tie-break, `criteria_v1.0.md` A1). A claim whose subject is the degree of uncertainty around the outlook, or the balance of risks around it, is C2.  
  
**Precedence rule - level governs, unlike A2 and A5.** Where a claim asserts both a position relative to target and a revision to the previous assessment, **the position governs at L1 and the revision is read at L2.** "Headline inflation was currently at around the 2% target, and this had occurred earlier than previously anticipated" routes L1 at target → L2c revised down.  
  
### L1 - What does the claim assert about the projected path of headline inflation relative to the 2% target?  
  
| Branch                                                        | →              |
| ------------------------------------------------------------- | -------------- |
| **Above target** - overshooting, or at risk of overshooting   | L2a            |
| **Below target** - undershooting, or at risk of undershooting | L2b            |
| **At target, on track, or as previously projected**           | L2c            |
| **Path asserted as uncertain or two-sided**                   | L2d            |
| **No state asserted** - the outlook named as a topic only     | `no_direction` |
| **Falling or slowing, or at risk of slowing** - position against target not stated: "inflation is slowing", "price pressures are fading" | L2e |
| **Rising or accelerating, or at risk of rising** - position against target not stated | L2f |
| **Away from target, side not stated** - "not yet at target" | `no_direction` - deviation asserted without its side |
  
### L2a - Above target: is the deviation qualified?  
  
| Branch                                                         | Label             | Reason                                                  |
| -------------------------------------------------------------- | ----------------- | ------------------------------------------------------- |
| **Persistent** - extended period, unlikely to abate on its own | `hike_supporting` | Overshoot asserted as lasting                           |
| **Temporary** - base effects, expected to reverse              | `neutral`         | Overshoot asserted together with its reversal           |
| **Policy stance** - restriction required                       | `hike_supporting` | Overshoot asserted as requiring a tighter stance        |
| **Risk only** - overshoot asserted as possible, not occurring  | `leaning_hike`    | Upward risk asserted; overshoot not stated as occurring |
| **None stated**                                                | `leaning_hike`    | Overshoot asserted, persistence not stated              |
  
### L2b - Below target: is the deviation qualified?  
  
| Branch                                                         | Label            | Reason                                                     |
| -------------------------------------------------------------- | ---------------- | ---------------------------------------------------------- |
| **Persistent** - extending into the medium term                | `cut_supporting` | Undershoot asserted as lasting                             |
| **Temporary** - base effects, expected to reverse              | `neutral`        | Undershoot asserted together with its reversal             |
| **Policy stance** - easing warranted                           | `cut_supporting` | Undershoot asserted as requiring a less restrictive stance |
| **Risk only** - undershoot asserted as possible, not occurring | `leaning_cut`    | Downward risk asserted; undershoot not stated as occurring |
| **None stated**                                                | `leaning_cut`    | Undershoot asserted, persistence not stated                |
  
### L2c - At target or as projected: is the assessment revised?  
  
| Branch                                                    | Label          | Reason                                                       |
| --------------------------------------------------------- | -------------- | ------------------------------------------------------------ |
| **Revised down**, or target reached earlier than expected | `leaning_cut`  | Path confirmed at target but with less pressure than assumed |
| **Revised up**, or target reached later than expected     | `leaning_hike` | Path confirmed at target but with more pressure than assumed |
| **Confirmed**, no change to the assessment                | `neutral`      | Baseline confirmed                                           |
  
### L2d - Uncertain or two-sided: is a lean stated?  
  
| Branch                           | Label          |
| -------------------------------- | -------------- |
| Leans above target               | `leaning_hike` |
| Leans below target               | `leaning_cut`  |
| No lean, or explicitly two-sided | `neutral`      |

### L2e - Slowing, position against target not stated: is a response asserted?

| Branch | Label | Reason |
| ------ | ----- | ------ |
| **Policy stance** - easing asserted as warranted | `cut_supporting` | Slowing asserted as permitting a less restrictive stance |
| **Risk only** - a further slowdown asserted as possible | `leaning_cut` | Downward risk asserted; slowing not stated as occurring |
| **None stated** | `leaning_cut` | Slowing asserted; position against target and persistence not stated |

### L2f - Rising, position against target not stated: is a response asserted?

| Branch | Label | Reason |
| ------ | ----- | ------ |
| **Policy stance** - restriction asserted as required | `hike_supporting` | Rise asserted as requiring a tighter stance |
| **Risk only** - a further rise asserted as possible | `leaning_hike` | Upward risk asserted; rise not stated as occurring |
| **None stated** | `leaning_hike` | Rise asserted; position against target and persistence not stated |
  
  
## A2  `underlying_inflation`  
  
**Input premise.** The claim has been assigned to A2 under the boundary rules in `criteria_v1.0.md`. **The A1 tie-break applies at input:** where a claim names a specific inflation measure - core, services, domestic, PCCI, HICP excluding energy, or "underlying" - it is A2 regardless of whether the claim concerns the measure's level or its direction.  
  
**Precedence rule - direction governs, as in A5 and unlike A1.** Where a claim asserts an elevated level and a declining direction - "while core inflation remained elevated, it was projected to decline" - it is coded as declining.  
  
**One exception, stated to prevent a misreading.** A measure described as **stable at a level above target** is _persistent_, not stable, and routes to L1's first branch. "HICP inflation excluding energy … had been unchanged at 2.5% for the fifth consecutive month" asserts persistence above target, which is precisely what A2 exists to capture.  
  
### L1 - What does the claim assert about underlying inflation?  
  
| Branch                                                                                                                               | →                                                                      |
| ------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------- |
| **Elevated, rising, or persistent above target or at risk of rising** - sticky, stubborn, broadening, unchanged at an elevated level | L2a                                                                    |
| **Declining or easing, or at risk of declining** - including elevated but declining (direction governs)                              | L2b                                                                    |
| **Consistent with target** - settling at, or stable at, around 2%                                                                    | `neutral` - underlying dynamics asserted as compatible with the target |
| **Measures diverging** - some rising, some declining                                                                                 | L2c                                                                    |
| **No state asserted** - underlying inflation named as a topic only                                                                   | `no_direction`                                                         |
  
### L2a - Elevated or persistent: how broad, and why?  
  
| Branch                                                                                                    | Label             | Reason                                                 |
| --------------------------------------------------------------------------------------------------------- | ----------------- | ------------------------------------------------------ |
| **Broad-based** - most measures, or a persistent domestic driver named (services, wages, domestic demand) | `hike_supporting` | Persistence asserted as general or domestically rooted |
| **Risk only** - movement asserted as possible, not occurring                                              | leaning_hike      | Upward risk asserted; movement not stated as occurring |
| **Offset** - driven by volatile or temporary components, expected to reverse                              | `neutral`         | Elevation asserted together with its temporary cause   |
| **Policy stance** - restriction required to address it                                                    | `hike_supporting` | Persistence asserted as requiring a tighter stance     |
| **Single measure, breadth not stated**                                                                    | `leaning_hike`    | One measure elevated; generality not asserted          |
  
### L2b - Declining or easing: how broad, and why?  
  
| Branch                                                                              | Label            | Reason                                                   |
| ----------------------------------------------------------------------------------- | ---------------- | -------------------------------------------------------- |
| **Broad-based** - most measures declining, or the easing of a domestic driver named | `cut_supporting` | Easing asserted as general or domestically rooted        |
| **Offset** - decline asserted as temporary or incomplete, pressures still building  | `neutral`        | Easing asserted together with its reversal               |
| **Risk only** - movement asserted as possible, not occurring                        | leaning_cut      | Downward risk asserted; movement not stated as occurring |
| **Policy stance** - easing warranted                                                | `cut_supporting` | Easing asserted as permitting a less restrictive stance  |
| **Single measure, or partial breadth**                                              | `leaning_cut`    | One or some measures easing; generality not asserted     |
  
### L2c - Measures diverging: which way does the balance lean?  
  
| Branch                                 | Label          |
| -------------------------------------- | -------------- |
| Balance leans towards elevated         | `leaning_hike` |
| Balance leans towards declining        | `leaning_cut`  |
| No balance stated, or explicitly mixed | `neutral`      |
  
## A3  `inflation_expectations`  
  
**Input premise.** The claim has been assigned to A3 under the boundary rules in `criteria_v1.0.md`: its stated subject is expectations of **inflation** - held by markets, forecasters, firms or households.  
  
**LOAD-BEARING EXCLUSION - apply before entering the tree.** Expectations of the **policy rate or of the rate decision** are not A3 claims. Market pricing of the policy path is the external comparison anchor against which the model's output is assessed; coding it as evidence would place the comparison target inside the evidence base and compromise outcome-blindness. Such claims are excluded: they produce no claim row and are logged in the schema gap log (codebook §6).
  
**Keep the SMA distinction straight.** The Survey of Monetary Analysts reports expectations of both inflation and the policy rate. SMA _inflation_ expectations are A3 evidence; SMA _rate_ expectations are the comparison anchor and are excluded.  
  
**Anchoring is a matter of distance from target, not of level.** Expectations can de-anchor upward or downward, and the two point in opposite directions. The tree therefore branches on direction at L1.  
  
### L1 - What does the claim assert about inflation expectations?  
  
| Branch                                                                  | →                                                               |
| ----------------------------------------------------------------------- | --------------------------------------------------------------- |
| **Anchored at or around target**, with no risk to that asserted         | `neutral` - expectations asserted as consistent with the target |
| **Above target, rising, or at risk of de-anchoring upward**             | L2a                                                             |
| **Below target, falling, or at risk of de-anchoring downward**          | L2b                                                             |
| **De-anchoring asserted, direction not stated**                         | `no_direction` - distance from target asserted without its sign |
| **No state asserted** - expectations named as a topic or a channel only | `no_direction`                                                  |
  
### L2a - Upward: actual, or risk?  
  
| Branch                                                                                    | Label             | Reason                                                 |
| ----------------------------------------------------------------------------------------- | ----------------- | ------------------------------------------------------ |
| **Actual** - expectations measured or reported above target                               | `hike_supporting` | Upward de-anchoring asserted as occurring              |
| **Risk, with a policy response stated** - tightening needed to keep expectations anchored | `hike_supporting` | Upward risk asserted as requiring a tighter stance     |
| **Offset** - elevated reading attributed to risk premia or measurement                    | `neutral`         | Elevation asserted together with its artefactual cause |
| **Risk only, no response stated**                                                         | `leaning_hike`    | Upward risk asserted; consequence not stated           |
  
### L2b - Downward: actual, or risk?  
  
| Branch                                                                                | Label            | Reason                                                        |
| ------------------------------------------------------------------------------------- | ---------------- | ------------------------------------------------------------- |
| **Actual** - expectations measured or reported below target                           | `cut_supporting` | Downward de-anchoring asserted as occurring                   |
| **Risk, with a policy response stated** - easing needed to keep expectations anchored | `cut_supporting` | Downward risk asserted as requiring a less restrictive stance |
| **Offset** - low reading attributed to negative risk premia or measurement            | `neutral`        | Low reading asserted together with its artefactual cause      |
| **Risk only, no response stated**                                                     | `leaning_cut`    | Downward risk asserted; consequence not stated                |
  
## A4  `growth_activity`  
  
**Input premise.** The claim has been assigned to A4 under the boundary rules in `criteria_v1.0.md`: its stated subject is real economic activity - output, GDP, demand, investment, consumption, capacity, the output gap. Excluded at input: fiscal action named as the driver (A8); labour market and wages (A5); external or global demand, trade and tariffs (A7); financing conditions or transmission of past decisions as the subject (B1).  
  
**Precedence rule - direction governs, as in A2 and A5.** Where a claim asserts a level and a direction of change pointing opposite ways, the direction governs.  
  
**The single mandate, and why L2 asks about inflation.** The Governing Council stated the constraint directly in the Account of 11-12 December 2024:  
  
> "it was recalled that the Governing Council had a single mandate, namely to maintain price stability, rather than a dual mandate which would pose a trade-off between price stability on the one hand and growth and employment considerations on the other hand - although it had to be recognised that a weaker economy could imply further downward pressure on inflation."  
  
Growth bears on the decision only through its implication for inflation. A4's second level therefore asks, as A5's does, whether that implication is stated - and the offset branch, where a movement in activity is asserted _not_ to carry through to inflation, is where the single mandate is visible in the corpus.  
  
### L1 - What does the claim assert about real economic activity?  
  
| Branch                                                            | Covers                                                                                          | →              |
| ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- | -------------- |
| **Strong, expanding, or overheating** - or at risk of overheating | robust growth, recovery, closing or positive output gap, capacity constraints, excess demand    | L2a            |
| **Weak, contracting, or slowing** - or at risk of recession       | slowdown, stagnation, recession risk, weak investment or consumption, growth below expectations | L2b            |
| **At potential, or stable**                                       |                                                                                                 | `neutral`      |
| **State asserted as uncertain or disputed**                       | conflicting evidence on the state of activity                                                   | L2c            |
| **No state asserted** - activity named as a topic only            |                                                                                                 | `no_direction` |
  
### L2a - Strong or expanding: is an implication for inflation stated?  
  
| Branch                                                                                                   | Label             | Reason                                                                               |
| -------------------------------------------------------------------------------------------------------- | ----------------- | ------------------------------------------------------------------------------------ |
| **Inflationary** - demand pressure feeding into prices, asserted as occurring                            | `hike_supporting` | Strong activity with its inflationary effect asserted                                |
| **Offset** - strength asserted not to carry through to prices: supply-led, productivity-driven, absorbed | `neutral`         | Strength asserted together with its neutralisation                                   |
| **Policy stance** - demand must be restrained, restriction required                                      | `hike_supporting` | Activity asserted as requiring a tighter stance                                      |
| **Risk only** - overheating asserted as possible, not occurring                                          | `leaning_hike`    | Upward risk asserted; inflationary effect not stated as occurring                    |
| **None stated**                                                                                          | `leaning_hike`    | Strong activity conventionally signals price pressure; the implication is not stated |
  
### L2b - Weak or slowing: is an implication for inflation stated?  
  
| Branch                                                                              | Label            | Reason                                                                                    |
| ----------------------------------------------------------------------------------- | ---------------- | ----------------------------------------------------------------------------------------- |
| **Disinflationary** - weak demand lowering inflation, asserted as occurring         | `cut_supporting` | Weak activity with its disinflationary effect asserted                                    |
| **Offset** - weakness asserted as insufficient to lower inflation, or supply-driven | `neutral`        | Weakness asserted together with the denial of its disinflationary effect                  |
| **Policy stance** - weakness permits or requires easing                             | `cut_supporting` | Activity asserted as permitting a less restrictive stance                                 |
| **Risk only** - recession or undershoot asserted as possible, not occurring         | `leaning_cut`    | Downward risk asserted; disinflationary effect not stated as occurring                    |
| **None stated**                                                                     | `leaning_cut`    | Weak activity conventionally signals easing price pressure; the implication is not stated |
  
### L2c - State asserted as uncertain: is a lean stated?  
  
| Branch                           | Label          |
| -------------------------------- | -------------- |
| Leans towards strong             | `leaning_hike` |
| Leans towards weak               | `leaning_cut`  |
| No lean, or explicitly two-sided | `neutral`      |
  
## A5  `labour_wages`  
  
**Input premise.** The claim has been assigned to A5 under the boundary rules in `criteria_v1.0.md`: its stated subject is wages, labour costs, labour market tightness, or profit margins. If the stated subject is an inflation measure with labour as the driver, the claim is A2, not A5. If the subject is inflation expectations embedded in wage-setting, it is A3. If the subject is the risk of undershooting the inflation target, it is A1.  
  
Claims asserting a current state and claims asserting an expected state are coded alike.  
  
**Precedence rule - direction governs, as in A2 and unlike A1.** Where a claim asserts both an elevated level and a moderating direction - "although the pace of wage growth was still strong, it had continued to moderate visibly" - it is coded as moderating.  
  
### L1 - What does the claim assert about wages, labour costs, or labour market tightness?  
  
| Branch                                      | Covers                                                                      | →                         |
| ------------------------------------------- | --------------------------------------------------------------------------- | ------------------------- |
| **Elevated or increasing**                  | wage growth high or rising, labour market tight, labour costs increasing    | L2a                       |
| **Moderating or easing**                    | wage growth slowing, labour market softening, costs easing                  | L2b                       |
| **Stable, or explicitly balanced**          |                                                                             | `neutral`                 |
| **Both elevated and moderating**            | e.g. "still strong but continuing to moderate"                              | → L2b (direction governs) |
| **State asserted as uncertain or disputed** | conflicting evidence on the current state                                   | L2c                       |
| **No state asserted**                       | wages named only as a topic, a source of uncertainty, or an incidental term | `no_direction`            |
  
### L2a - Elevated or increasing: is an implication stated?  
  
| Branch                                                                              | Label             | Reason                                                                                      |
| ----------------------------------------------------------------------------------- | ----------------- | ------------------------------------------------------------------------------------------- |
| **Inflationary** - feeds into prices, second-round effects asserted as occurring    | `hike_supporting` | Wage pressure with its pass-through to prices asserted                                      |
| **Offset** - absorbed by margins, matched by productivity, no pass-through expected | `neutral`         | Wage pressure asserted together with its neutralisation                                     |
| **Policy stance** - rates less restrictive than thought, restriction must continue  | `hike_supporting` | Labour tightness asserted as requiring a tighter stance                                     |
| **Risk only** - inflationary implication asserted as possible, not occurring        | `leaning_hike`    | Upward risk to inflation asserted; pass-through not stated as occurring                     |
| **None stated**                                                                     | `leaning_hike`    | Tight labour market typically signals price pressure; the conditioning factor is not stated |
  
### L2b - Moderating or easing: is an implication stated?  
  
| Branch                                                                                                                             | Label            | Reason                                                                                                |
| ---------------------------------------------------------------------------------------------------------------------------------- | ---------------- | ----------------------------------------------------------------------------------------------------- |
| **Disinflationary** - easing cost pressures, supporting lower inflation, asserted as occurring                                     | `cut_supporting` | Wage moderation with its pass-through to prices asserted                                              |
| **Not yet transmitted** - moderation real but price effects still to come, or delayed                                              | `leaning_cut`    | Moderation asserted, price effect asserted as pending                                                 |
| **Offset** - moderation absorbed or neutralised: margins rebuilding, productivity offsetting, effect on prices explicitly buffered | `neutral`        | Moderation asserted together with its neutralisation                                                  |
| **Policy stance** - permits easing, restriction no longer required                                                                 | `cut_supporting` | Labour loosening asserted as permitting a less restrictive stance                                     |
| **Risk only** - disinflationary implication asserted as possible, not occurring                                                    | `leaning_cut`    | Downward risk to inflation asserted; pass-through not stated as occurring                             |
| **None stated**                                                                                                                    | `leaning_cut`    | Moderating wage growth typically signals easing price pressure; the conditioning factor is not stated |
  
### L2c - State asserted as uncertain: is a lean stated?  
  
| Branch                                                                      | Label          | Reason                                              |
| --------------------------------------------------------------------------- | -------------- | --------------------------------------------------- |
| **Leans towards elevated** - e.g. upward surprises cited                    | `leaning_hike` | Uncertain state with an upward lean asserted        |
| **Leans towards moderating** - e.g. indicators point down, decline expected | `leaning_cut`  | Uncertain state with a downward lean asserted       |
| **No lean, or explicitly two-sided**                                        | `neutral`      | Labour developments asserted as genuinely two-sided |
  
**L2c and the risk-only branches are different things.** L2c is reached when the _current state_ is contested - an expected decline set against a contrary surprise. The risk-only branches are reached when the state is clear but its _implication for inflation_ is asserted only as possible.  
  
## A6  `shock_origin`  
  
**Input premise.** The claim has been assigned to A6 under the boundary rules in `criteria_v1.0.md`: its stated subject is the nature or source of the shock driving inflation - supply against demand, energy and food price shocks, supply bottlenecks and disruptions - offered as bearing on the appropriate response.  
  
**A6 against A7.** A **physical supply disruption** is A6: rare earths, shipping, harvests, energy supply. **Trade policy as an external condition** is A7: tariffs, export controls, retaliation. Where a trade measure causes a physical disruption, the claim's stated subject governs. "Risks from some very specific supply disruptions, such as those relating to rare earths, were unlikely to be inflationary" is A6; "export controls that China had placed on some key materials … posed notable upside risks" is A7.  
  
### L1 - What does the claim assert about the shock?  
  
| Branch                                                                                           | Covers                                                                                                    | →              |
| ------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------- | -------------- |
| **A shock raising inflation** - or at risk of doing so                                           | energy or food prices rising, supply disruption pushing prices up, bottlenecks                            | L2a            |
| **A shock lowering inflation** - or at risk of doing so                                          | energy prices falling, excess supply, overcapacity in a traded good                                       | L2b            |
| **A shock present, its inflationary effect denied or contained**                                 | "unlikely to be inflationary", "little evidence of second-round effects", disruption risk asserted as low | `neutral`      |
| **Attribution of inflation to supply or demand**, without a direction of change                  | "supply-side factors played a much larger role"                                                           | L2c            |
| **Doctrine only** - how policy should respond to shocks in general, with no shock state asserted | "monetary policy was not equipped to address supply shocks"                                               | `no_direction` |
| **No shock claim** - a shock named as a topic, or more information said to be needed             |                                                                                                           | `no_direction` |
  
### L2a - Shock raising inflation: are second-round effects or persistence asserted?  
  
| Branch                                                                         | Label             | Reason                                                                                   |
| ------------------------------------------------------------------------------ | ----------------- | ---------------------------------------------------------------------------------------- |
| **Second-round effects or persistence asserted** as occurring                  | `hike_supporting` | A shock asserted as propagating, which the ECB's stated framework requires a response to |
| **First-round only, or temporary** - the effect asserted as direct and passing | `neutral`         | A shock asserted together with the ground for looking through it                         |
| **Policy stance** - a response asserted as required                            | `hike_supporting` | The shock asserted as requiring a tighter stance                                         |
| **Risk only** - the shock or its effect asserted as possible                   | `leaning_hike`    | Upward risk asserted; the shock not stated as occurring                                  |
| **None stated**                                                                | `leaning_hike`    | A shock raising inflation; propagation not addressed                                     |
  
### L2b - Shock lowering inflation: are second-round effects or persistence asserted?  
  
| Branch                                                                                             | Label            | Reason                                                           |
| -------------------------------------------------------------------------------------------------- | ---------------- | ---------------------------------------------------------------- |
| **Second-round effects or persistence asserted** - downward propagation into wages or expectations | `cut_supporting` | A disinflationary shock asserted as propagating                  |
| **First-round only, or temporary**                                                                 | `neutral`        | A shock asserted together with the ground for looking through it |
| **Policy stance** - a response asserted as required                                                | `cut_supporting` | The shock asserted as requiring a less restrictive stance        |
| **Risk only**                                                                                      | `leaning_cut`    | Downward risk asserted                                           |
| **None stated**                                                                                    | `leaning_cut`    | A shock lowering inflation; propagation not addressed            |
  
### L2c - Attribution: to what?  
  
| Branch                                                               | Label          | Reason                                                                                                                                     |
| -------------------------------------------------------------------- | -------------- | ------------------------------------------------------------------------------------------------------------------------------------------ |
| **Supply-side** - inflation attributed principally to supply factors | `leaning_cut`  | Under the ECB's stated framework, supply shocks are looked through unless they propagate, so a supply attribution argues for less response |
| **Demand-side** - inflation attributed principally to demand         | `leaning_hike` | Demand-driven inflation is within the reach of policy and argues for response                                                              |
| **Both, or no attribution stated as dominant**                       | `neutral`      | Attribution asserted as mixed                                                                                                              |
  
  
## A7  `external_environment`  
  
**Input premise.** The claim has been assigned to A7 under the boundary rules in `criteria_v1.0.md`: its stated subject is conditions outside the euro area - geopolitical developments, trade policy and tariffs, export controls, global demand, supply-chain fragmentation - framed as bearing on the euro area outlook.  
  
**A7 against A6.** **Trade policy as an external condition** is A7: tariffs, export controls, retaliation, overcapacity abroad. A **physical supply disruption** is A6: rare earths, shipping, harvests. Where a trade measure would cause a physical disruption, the claim's stated subject governs. "Export controls that China had placed on some key materials … posed notable upside risks" is A7; "the risk of major, generalised supply chain disruptions could be quite low" is A6.  
  
**A7 against A4.** External demand is A7; euro area demand is A4. Where a claim concerns euro area growth with external conditions as the cause, the euro area outcome governs and the claim is A4.  
  
### L1 - What does the claim assert about external conditions?  
  
| Branch                                                                            | Covers                                                                                                                                       | →              |
| --------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | -------------- |
| **An external development raising euro area inflation** - or at risk of doing so  | tariffs raising import prices, export controls, supply-chain fragmentation, geopolitical escalation, spillovers from higher inflation abroad | L2a            |
| **An external development lowering euro area inflation** - or at risk of doing so | weaker external demand for euro area exports, overcapacity abroad, trade diversion into the euro area, falling export prices                 | L2b            |
| **External conditions present, effect on the euro area denied or contained**      |                                                                                                                                              | `neutral`      |
| **External conditions asserted as uncertain or two-sided**                        |                                                                                                                                              | L2c            |
| **No state asserted** - external conditions named as a topic only                 |                                                                                                                                              | `no_direction` |
  
### L2a - Raising inflation: is the effect asserted as occurring?  
  
| Branch                                                                              | Label             | Reason                                                                        |
| ----------------------------------------------------------------------------------- | ----------------- | ----------------------------------------------------------------------------- |
| **Effect asserted as occurring** - import prices rising, spillovers arriving        | `hike_supporting` | External pressure asserted as reaching euro area prices                       |
| **Offset** - effect asserted as small, absorbed, or unlikely to reach the euro area | `neutral`         | Pressure asserted together with its containment                               |
| **Policy stance** - a response asserted as required                                 | `hike_supporting` | External pressure asserted as requiring a tighter stance                      |
| **Risk only** - the effect asserted as possible                                     | `leaning_hike`    | Upward risk asserted; the effect not stated as occurring                      |
| **None stated**                                                                     | `leaning_hike`    | An external development conventionally inflationary; the effect not addressed |
  
### L2b - Lowering inflation: is the effect asserted as occurring?  
  
| Branch                                                                             | Label            | Reason                                                                           |
| ---------------------------------------------------------------------------------- | ---------------- | -------------------------------------------------------------------------------- |
| **Effect asserted as occurring** - export demand falling, cheaper imports arriving | `cut_supporting` | External disinflation asserted as reaching euro area prices                      |
| **Offset** - effect asserted as small or absorbed                                  | `neutral`        | Disinflation asserted together with its containment                              |
| **Policy stance** - a response asserted as required                                | `cut_supporting` | External disinflation asserted as permitting a less restrictive stance           |
| **Risk only**                                                                      | `leaning_cut`    | Downward risk asserted                                                           |
| **None stated**                                                                    | `leaning_cut`    | An external development conventionally disinflationary; the effect not addressed |
  
### L2c - Uncertain or two-sided: is a lean stated?  
  
| Branch                           | Label          |
| -------------------------------- | -------------- |
| Leans towards raising inflation  | `leaning_hike` |
| Leans towards lowering inflation | `leaning_cut`  |
| No lean, or explicitly two-sided | `neutral`      |
  
## A8  `fiscal_policy`  
  
**Input premise.** The claim has been assigned to A8 under the boundary rules in `criteria_v1.0.md`: its stated subject is the fiscal stance, public expenditure including defence and infrastructure, or tax and regulatory measures with price effects such as the EU Emissions Trading System.  
  
**A8 against A4 - the boundary the criteria list could not test.** If **fiscal action is named as the driver**, code A8; if **only the demand or activity outcome is named**, code A4. Never both. The corpus contains one case that tests this and is not resolved by it: "This was likely to result in the economy eventually hitting capacity constraints, which would probably start in specific sectors, such as defence and construction" (Oct 2025 s29), where _this_ refers anaphorically to fiscal support in the preceding sentence. The claim's own subject is capacity constraints, so it is coded A4, and the case is recorded as the boundary's first live instance.  
  
**A8 against A7.** Domestic fiscal action is A8; external conditions are A7. Where a claim compounds them - "a more fragmented world with high fiscal spending" - the more specific element governs.  
  
### L1 - What does the claim assert about fiscal policy?  
  
| Branch                                                                          | Covers                                                                                                                                             | →              |
| ------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- |
| **Expansionary, or adding to price pressure** - or at risk of doing so          | higher public spending, defence and infrastructure expenditure, fiscal support to demand, a tax or regulatory measure raising prices, such as ETS2 | L2a            |
| **Contractionary, or subtracting from price pressure** - or at risk of doing so | consolidation, spending withdrawn, a measure lowering prices                                                                                       | L2b            |
| **Fiscal effect asserted as limited, delayed, or offset**                       | "the effects of fiscal expansion … could be more limited than expected"                                                                            | `neutral`      |
| **Fiscal stance or its effects asserted as uncertain**                          |                                                                                                                                                    | L2c            |
| **No state asserted** - fiscal policy named as a topic only                     |                                                                                                                                                    | `no_direction` |
  
### L2a - Expansionary: is the inflationary effect asserted as occurring?  
  
| Branch                                                                                   | Label             | Reason                                                          |
| ---------------------------------------------------------------------------------------- | ----------------- | --------------------------------------------------------------- |
| **Effect asserted as occurring** - fiscal expansion asserted as exerting upward pressure | `hike_supporting` | Expansion with its inflationary effect asserted                 |
| **Offset** - effect asserted as absorbed, or matched by capacity                         | `neutral`         | Expansion asserted together with its neutralisation             |
| **Policy stance** - a monetary response asserted as required                             | `hike_supporting` | Fiscal expansion asserted as requiring a tighter stance         |
| **Risk only** - the effect asserted as possible                                          | `leaning_hike`    | Upward risk asserted; the effect not stated as occurring        |
| **None stated**                                                                          | `leaning_hike`    | Expansion conventionally inflationary; the effect not addressed |
  
### L2b - Contractionary: is the disinflationary effect asserted as occurring?  
  
| Branch                                                       | Label            | Reason                                                                 |
| ------------------------------------------------------------ | ---------------- | ---------------------------------------------------------------------- |
| **Effect asserted as occurring**                             | `cut_supporting` | Consolidation with its disinflationary effect asserted                 |
| **Offset** - effect asserted as absorbed                     | `neutral`        | Consolidation asserted together with its neutralisation                |
| **Policy stance** - a monetary response asserted as required | `cut_supporting` | Consolidation asserted as permitting a less restrictive stance         |
| **Risk only**                                                | `leaning_cut`    | Downward risk asserted                                                 |
| **None stated**                                              | `leaning_cut`    | Consolidation conventionally disinflationary; the effect not addressed |
  
### L2c - Uncertain: is a lean stated?  
  
| Branch                           | Label          |
| -------------------------------- | -------------- |
| Leans expansionary               | `leaning_hike` |
| Leans contractionary             | `leaning_cut`  |
| No lean, or explicitly two-sided | `neutral`      |
  
## B1  `transmission_and_conditions`  
  
**SIGN INVERSION - read before coding.** B1 is coded on **how restrictive the delivered stance is**, not on whether transmission is "strong". A stance asserted as **more restrictive** than assumed - transmission proceeding strongly, pass-through still pending, financing conditions tight - means the policy already in place is doing more work, and argues for **less additional restriction**: the **cut side**. A stance asserted as **less restrictive** - transmission impaired, conditions easing, rates near or below neutral - argues for **more restriction**: the **hike side**. This is the second inverted criterion after B6.  
  
**Input premise.** The claim has been assigned to B1 under the boundary rules in `criteria_v1.0.md` (as merged, §5.1): its stated subject is the transmission of monetary policy to financing conditions and the real economy, or the prevailing level of those conditions. Excluded at input: uneven transmission across member states (B3); systemic risk and vulnerability build-up (B4); the euro named as the driver (B6); what the policy stance _ought to be_ (C1).  
  
**LOAD-BEARING EXCLUSION.** Market pricing of the **policy rate path** is the external comparison anchor and is not B1 evidence, even where the Council treats it as a component of financing conditions: "markets had revised their expected interest rate path to higher levels, which - if maintained for some time - would contribute to a sufficiently restrictive monetary policy stance" (Oct 2023 s3) is excluded and logged in the schema gap log.
  
### L1 - What does the claim assert about the restrictiveness actually being delivered?  
  
| Branch                                                                                          | Covers                                                                                                                | →               |
| ----------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- | --------------- |
| **More restrictive than assumed, or restriction still to come**                                 | conditions tightened, transmission proceeding strongly, pass-through still pending, credit subdued against benchmarks | L2a (cut side)  |
| **Less restrictive than assumed, or restriction fading**                                        | rates accommodative or near neutral, conditions easing, transmission impaired or receding, credit reviving            | L2b (hike side) |
| **Transmission or conditions as expected**                                                      | "transmission continued to be smooth"                                                                                 | `neutral`       |
| **Restrictiveness asserted as uncertain or disputed**                                           |                                                                                                                       | L2c             |
| **Method or measurement only** - how restrictiveness should be assessed, with no state asserted | natural-rate estimation, model uncertainty, which indicators to use                                                   | `no_direction`  |
| **No state asserted**                                                                           | transmission named as a topic or channel only                                                                         | `no_direction`  |
  
### L2a - More restrictive: is an implication stated?  
  
| Branch                                                                           | Label            | Reason                                                                 |
| -------------------------------------------------------------------------------- | ---------------- | ---------------------------------------------------------------------- |
| **Inflation effect** - restriction asserted as bringing inflation down           | `cut_supporting` | Restriction delivered, with its disinflationary effect asserted        |
| **Offset** - restriction asserted as insufficient, or offset by other conditions | `neutral`        | Restriction asserted together with the denial of its sufficiency       |
| **Policy stance** - less additional restriction required, or room to ease        | `cut_supporting` | Delivered restriction asserted as reducing the need for further action |
| **Risk only** - further tightening of conditions asserted as possible            | `leaning_cut`    | Downward risk to conditions asserted                                   |
| **None stated**                                                                  | `leaning_cut`    | Restriction delivered; its consequence not stated                      |
  
### L2b - Less restrictive: is an implication stated?  
  
| Branch                                                                         | Label             | Reason                                                         |
| ------------------------------------------------------------------------------ | ----------------- | -------------------------------------------------------------- |
| **Inflation effect** - accommodation asserted as supporting activity or prices | `hike_supporting` | Accommodation delivered, with its inflationary effect asserted |
| **Offset** - easing asserted as incomplete, or offset by other conditions      | `neutral`         | Easing asserted together with the denial of its sufficiency    |
| **Policy stance** - further restriction required, or normalisation incomplete  | `hike_supporting` | Insufficient restriction asserted as requiring further action  |
| **Risk only** - weakening of transmission asserted as possible                 | `leaning_hike`    | Upward risk to conditions asserted                             |
| **None stated**                                                                | `leaning_hike`    | Accommodation delivered; its consequence not stated            |
  
### L2c - Restrictiveness uncertain: is a lean stated?  
  
| Branch                           | Label          |
| -------------------------------- | -------------- |
| Leans more restrictive           | `leaning_cut`  |
| Leans less restrictive           | `leaning_hike` |
| No lean, or explicitly two-sided | `neutral`      |
  
## B3  `fragmentation`  
  
**Input premise.** The claim has been assigned to B3 under the boundary rules in `criteria_v1.0.md`: its stated subject is divergence in financing conditions or sovereign spreads **across euro area member states** that impairs uniform transmission.  
  
**"Fragmentation" has three senses in the corpus, and only one is B3.** _Euro area financial fragmentation_ - divergent spreads and financing conditions across member states - is B3. _Global supply chain fragmentation_ is A7. _A fragmented world_ as a structural condition raising the equilibrium rate is neither, and belongs with whichever criterion the claim's subject names. All four vocabulary matches in the traversal corpus use one of the second two senses.  
  
### L1 - What does the claim assert about divergence across member states?  
  
| Branch                                                                                                              | →              |
| ------------------------------------------------------------------------------------------------------------------- | -------------- |
| **Divergence widening, or fragmentation emerging** - spreads rising, financing conditions diverging                 | L2a            |
| **Divergence narrowing, or fragmentation contained**                                                                | L2b            |
| **Fragmentation addressed by a dedicated instrument** - TPI, flexible reinvestment - rather than by the policy rate | `no_direction` |
| **No state asserted**                                                                                               | `no_direction` |
  
### L2a - Divergence widening: is a rate implication stated?  
  
| Branch                                                                         | Label            | Reason                                                                    |
| ------------------------------------------------------------------------------ | ---------------- | ------------------------------------------------------------------------- |
| **Constrains rate policy** - caution required, tightening harder to deliver    | `cut_supporting` | Fragmentation asserted as limiting how far the rate can move              |
| **Addressed by instrument** - the TPI or reinvestment asserted as the response | `neutral`        | Fragmentation asserted together with a response outside the rate decision |
| **Risk only**                                                                  | `leaning_cut`    | Widening asserted as possible                                             |
| **None stated**                                                                | `leaning_cut`    | Divergence conventionally constrains the rate; the implication not stated |
  
### L2b - Divergence narrowing: is a rate implication stated?  
  
| Branch                                                   | Label          | Reason                                            |
| -------------------------------------------------------- | -------------- | ------------------------------------------------- |
| **Removes a constraint** - the rate can move more freely | `leaning_hike` | Containment asserted as widening the policy space |
| **None stated**                                          | `neutral`      | Containment asserted without consequence          |
  
## B4  `financial_stability`  
  
**Input premise.** The claim has been assigned to B4 under the boundary rules in `criteria_v1.0.md`: its stated subject is the resilience of the financial system, the build-up of vulnerabilities, or tail risks to output and inflation arising from financial imbalances.  
  
**B4 against B1.** B1 concerns the _level_ of financing conditions and the transmission of policy to them. B4 concerns _stress in the financial system itself_ - asset price corrections, banking sector resilience, vulnerability build-up. Where a claim names financial stress as the cause and financing conditions as the effect, the stated subject governs: "a deterioration in financial market sentiment could lead to tighter financing conditions" is B1, because its predicate is the conditions; "an increase in volatility and risk aversion …, possibly prompted by a sharp correction in some asset prices, could weigh on domestic demand" is B4, because its subject is the market disturbance.  
  
**The ECB assigns financial stability elsewhere.** The statements are explicit: "**Macroprudential policy remains the first line of defence** against the build-up of financial vulnerabilities" (18 Dec 2025). Where a claim assigns the response to macroprudential policy rather than to the rate decision, it routes to `no_direction`. This is a textual rule, not an inference.  
  
  
### L1 - What does the claim assert about financial stability?  
  
| Branch                                                                                    | →              |
| ----------------------------------------------------------------------------------------- | -------------- |
| **Stress, vulnerability build-up, or a tail risk materialising** - or at risk of doing so | L2a            |
| **Resilience, or vulnerabilities contained**                                              | L2b            |
| **The response assigned to macroprudential policy** rather than to the rate decision      | `no_direction` |
| **No state asserted** - financial stability named as a topic, or as a periodic assessment | `no_direction` |
  
### L2a - Stress or vulnerability: is an implication for the decision stated?  
  
| Branch                                                                             | Label            | Reason                                                                      |
| ---------------------------------------------------------------------------------- | ---------------- | --------------------------------------------------------------------------- |
| **Disinflationary** - stress asserted as weighing on demand and lowering inflation | `cut_supporting` | Financial stress with its disinflationary effect asserted                   |
| **Constrains tightening** - stress asserted as limiting how far the rate can rise  | `cut_supporting` | Stress asserted as narrowing the policy space                               |
| **Offset** - the system asserted as resilient enough to absorb it                  | `neutral`        | Stress asserted together with its containment                               |
| **Risk only**                                                                      | `leaning_cut`    | Stress asserted as possible                                                 |
| **None stated**                                                                    | `leaning_cut`    | Financial stress conventionally disinflationary; the implication not stated |
  
### L2b - Resilience: is an implication for the decision stated?  
  
| Branch                                                                               | Label          | Reason                                           |
| ------------------------------------------------------------------------------------ | -------------- | ------------------------------------------------ |
| **Removes a constraint** - resilience asserted as permitting the rate to move freely | `leaning_hike` | Resilience asserted as widening the policy space |
| **None stated**                                                                      | `neutral`      | Resilience asserted without consequence          |
  
## B5  `monetary_credit_aggregates`  
  
**Input premise.** The claim has been assigned to B5 under the boundary rules in `criteria_v1.0.md`: its stated subject is M3, broad money, credit aggregates, or a derived measure such as the money growth gap or money overhang. Credit _conditions_ - lending standards, loan demand, the cost of credit - are B1, not B5; B5 concerns the _aggregates_.  
  
### L1 - What does the claim assert about monetary or credit aggregates?  
  
| Branch                                                                                                                 | →              |
| ---------------------------------------------------------------------------------------------------------------------- | -------------- |
| **Strong, accelerating, or above reference value** - rapid money or credit growth, positive money gap, overhang        | L2a            |
| **Weak, decelerating, or contracting** - subdued or negative money or credit growth                                    | L2b            |
| **Stable, or growing at a normal pace**                                                                                | `neutral`      |
| **Figure reported without characterisation** - "M3 grew at 1.1%", with no assessment of whether that is strong or weak | `no_direction` |
| **No state asserted** - aggregates named as a topic only                                                               | `no_direction` |
  
**A bare figure routes to `no_direction`.** "Broad money grew at 1.1%" reports a number; "broad money grew at a subdued rate" characterises it. Only the characterisation enters the tree (codebook §8).
  
### L2a - Strong or accelerating: is an implication stated?  
  
| Branch                                                                                                                   | Label             | Reason                                                       |
| ------------------------------------------------------------------------------------------------------------------------ | ----------------- | ------------------------------------------------------------ |
| **Inflationary, or vulnerability build-up** - asserted as bearing on medium-term price stability or financial imbalances | `hike_supporting` | Aggregate growth with its implication asserted               |
| **Offset** - growth attributed to portfolio shifts, special factors, or asserted as uninformative                        | `neutral`         | Growth asserted together with the denial of its significance |
| **Policy stance** - tightening warranted                                                                                 | `hike_supporting` | Aggregate growth asserted as requiring a tighter stance      |
| **Risk only** - inflationary implication asserted as possible                                                            | `leaning_hike`    | Upward risk asserted                                         |
| **None stated**                                                                                                          | `leaning_hike`    | Characterised as strong; implication not stated              |
  
### L2b - Weak or decelerating: is an implication stated?  
  
| Branch                                                                                                    | Label            | Reason                                                                 |
| --------------------------------------------------------------------------------------------------------- | ---------------- | ---------------------------------------------------------------------- |
| **Disinflationary** - asserted as signalling weak price pressure                                          | `cut_supporting` | Weak aggregate growth with its implication asserted                    |
| **Offset** - weakness attributed to special factors or balance-sheet reduction, asserted as uninformative | `neutral`        | Weakness asserted together with the denial of its significance         |
| **Policy stance** - easing warranted                                                                      | `cut_supporting` | Weak aggregate growth asserted as permitting a less restrictive stance |
| **Risk only** - disinflationary implication asserted as possible                                          | `leaning_cut`    | Downward risk asserted                                                 |
| **None stated**                                                                                           | `leaning_cut`    | Characterised as weak; implication not stated                          |
  
## B6  `exchange_rate`  
  
**SIGN INVERSION - read before coding.** A **stronger** euro is **disinflationary**: appreciation lowers import prices and tightens financial conditions, and points towards **easing**. A **weaker** euro is **inflationary** and points towards **tightening**. This runs against the intuition carried over from every other criterion, where "strong" means hawkish. L1 therefore routes _appreciation to the cut side_ and _depreciation to the hike side_.  
  
**Input premise.** The claim has been assigned to B6 under the boundary rules in `criteria_v1.0.md`: its stated subject is the level or movement of the euro, treated as bearing on inflation or on the stance.  
  
**Where the euro is one cause among several.** The boundary rule in `criteria_v1.0.md` reads: "if the euro is named as the driver, code B6". This is read as applying where the euro is **the** driver - the subject of the claim. Where the euro is listed as one of several causes of an inflation outcome - "this had occurred earlier than previously anticipated as a result of lower energy prices and a stronger euro" - the claim's primary subject is the inflation outcome, and it is coded under A1 or A2. This is an interpretation of the frozen rule's wording ("_the_ driver"), not an amendment to it.  
  
Note that _**without**_ functions as a conditional trigger equivalent to _unless_: "without a timely reduction in monetary policy accommodation, inflationary pressures … might increase further" is coded on the main clause once the _without_ clause is stripped.  
  
### L1 - What does the claim assert about the euro?  
  
| Branch                                                                           | Effect          | →              |
| -------------------------------------------------------------------------------- | --------------- | -------------- |
| **Weakening or depreciating** - or at risk of depreciating                       | inflationary    | L2a            |
| **Strengthening or appreciating** - or at risk of appreciating                   | disinflationary | L2b            |
| **Stable**, or exchange-rate risks asserted as balanced                          |                 | `neutral`      |
| **Movement asserted without direction** - volatility, uncertainty about the euro |                 | `no_direction` |
| **No state asserted** -the exchange rate named as a topic only                   |                 | `no_direction` |
  
### L2a - Weakening: is an implication stated?  
  
| Branch                                                                                   | Label             | Reason                                                           |
| ---------------------------------------------------------------------------------------- | ----------------- | ---------------------------------------------------------------- |
| **Inflationary** - import prices rising, pass-through to inflation asserted as occurring | `hike_supporting` | Depreciation with its inflationary effect asserted               |
| **Offset** - effect asserted as small, temporary, or to be looked through                | `neutral`         | Depreciation asserted together with its neutralisation           |
| **Policy stance** - tightening required to counter it                                    | `hike_supporting` | Depreciation asserted as requiring a tighter stance              |
| **Risk only** - inflationary effect asserted as possible                                 | `leaning_hike`    | Upward risk asserted                                             |
| **None stated**                                                                          | `leaning_hike`    | Depreciation conventionally inflationary; implication not stated |
  
### L2b - Strengthening: is an implication stated?  
  
| Branch                                                                                       | Label            | Reason                                                              |
| -------------------------------------------------------------------------------------------- | ---------------- | ------------------------------------------------------------------- |
| **Disinflationary** - import prices falling, pass-through asserted as occurring              | `cut_supporting` | Appreciation with its disinflationary effect asserted               |
| **Offset** - effect asserted as small, near-term, or to be looked through                    | `neutral`        | Appreciation asserted together with its neutralisation              |
| **Policy stance** - appreciation has tightened conditions, reducing the need for restriction | `cut_supporting` | Appreciation asserted as doing part of the tightening               |
| **Risk only** - disinflationary effect asserted as possible                                  | `leaning_cut`    | Downward risk asserted                                              |
| **None stated**                                                                              | `leaning_cut`    | Appreciation conventionally disinflationary; implication not stated |
  
**The policy-stance branch admits effects through financial conditions.** The euro bears on the decision not only through prices but through financial conditions: "the appreciation of the euro … added some restrictiveness to financial conditions" asserts that the exchange rate has done part of the tightening, which argues for less restriction from policy rates. This is a directional claim reached without any statement about prices.  
  
## C1  `policy_path`  
  
**Input premise.** The claim has been assigned to C1 under the boundary rules in `criteria_v1.0.md`: its stated subject is the stance already delivered, the Council's own guidance, or its commitment to a decision-making procedure, treated as bearing on the next decision.  
  
**C1 against B1 - the sharpest boundary in the set.** Both concern the policy stance and both use the word _restrictive_. **B1 asks how restrictive the stance _is_; C1 asks what the stance _should do_.** "The monetary policy stance remained restrictive" is B1. "With rates in restrictive territory, patience and persistence were needed" is C1. If the claim describes a state, it is B1; if it advocates or records an argument for a course of action, it is C1.  
  
**LOAD-BEARING EXCLUSION - an argument for a decision is evidence; an expectation of a decision is not.** A claim arguing that a particular move is warranted - "a 75 basis point increase was judged to be a proportionate response" - is C1 evidence. A claim reporting what markets or analysts _expect_ the Council to do is the external comparison anchor; it is excluded and logged in the schema gap log. The distinction is between advocacy and forecast, and it applies to reported positions as well: an account of what members argued is C1; an account of what the market has priced is not.  
  
  
### Direction is change relative to the current stance  
  
C1's direction is not the absolute restrictiveness of policy but the **change** a claim argues for, relative to where the stance now is. An argument to raise rates is hike-side whether rates are at zero or at four per cent; an argument to maintain the present stance is `neutral` whichever direction the last move went; an argument to move towards neutral from above is cut-side.  
  
This makes C1 context-independent, which matters because the alternative - coding "maintain restriction" against the prevailing cycle - would require the tree to know information the claim does not supply. It also aligns C1 with the outcome space of the decision model, which is _hike, hold, cut_.  
  
**Magnitude arguments carry strength, not direction.** An argument for 75 basis points and an argument for 50 both favour a hike; the outcome space cannot distinguish them. The five-point label set can, and does: the larger or more urgent move takes the supporting label, the smaller or more measured one takes the leaning label. "While a 25 basis point increase was seen as clearly insufficient … a 50 basis point hike would be large enough" is coded `leaning_hike` - a hike-side claim advanced against a stronger hike-side alternative.  
  
  
### L1 - What change to the stance does the claim argue for?  
  
| Branch                          | Covers                                                                             | →                                                                         |
| ------------------------------- | ---------------------------------------------------------------------------------- | ------------------------------------------------------------------------- |
| **More restriction**            | raise rates, normalise further, act forcefully, faster pace of tightening          | L2a                                                                       |
| **Less restriction**            | cut, ease, move towards neutral from above, unwind restriction                     | L2b                                                                       |
| **Maintain the present stance** | hold, patience and persistence, keep rates in restrictive territory for long       | `neutral` - no change to the stance argued for                            |
| **Procedure only**              | data-dependence, meeting-by-meeting, no pre-commitment to a rate path, optionality | `no_direction` - a commitment about _how_ to decide, not _what_ to decide |
| **No stance claim**             | the strategy recited, the stance named as a topic                                  | `no_direction`                                                            |
  
### L2a - More restriction: is force or urgency asserted?  
  
| Branch                                                                                                                                         | Label             | Reason                                     |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | ----------------- | ------------------------------------------ |
| **Force, urgency, or a larger move** - forceful, faster pace, determination signalled, the larger of the options under discussion              | `hike_supporting` | Tightening argued for, with force asserted |
| **Measured, gradual, or the smaller move** - sufficient rather than forceful, conditional on data, the smaller of the options under discussion | `leaning_hike`    | Tightening argued for, with force declined |
| **None stated** - tightening argued, with no force, size or measure stated | `leaning_hike` | Tightening argued for; force not addressed |
  
### L2b - Less restriction: is force or urgency asserted?  
  
| Branch                                                                                       | Label            | Reason                                 |
| -------------------------------------------------------------------------------------------- | ---------------- | -------------------------------------- |
| **Force, urgency, or a larger move** - decisive easing, faster pace of cuts                  | `cut_supporting` | Easing argued for, with force asserted |
| **Measured, gradual, or the smaller move** - gradual approach, cautious, conditional on data | `leaning_cut`    | Easing argued for, with force declined |
| **None stated** - easing argued, with no force, size or measure stated | `leaning_cut` | Easing argued for; force not addressed |
  
## C2  `risk_and_uncertainty`  
  
**Input premise.** The claim has been assigned to C2 under the boundary rules in `criteria_v1.0.md`: its stated subject is the _degree of uncertainty_ around the outlook, or the _balance of risks_ around it, rather than the central path itself.  
  
**C2 against A1 - the most frequently invoked boundary in the set.** A claim about the **central path** is A1; a claim about the **distribution of outcomes around it** is C2. "Inflation is projected to be below target for 18 months" is A1. "Risks surrounding the projected inflation path remained tilted to the upside" is C2. Several claims sit close to the line and are flagged in the traversal record below.  
  
### C2 has two objects, and only one of them carries a direction  
  
**The balance of risks is directional.** Risks tilted to the upside argue for tightening; tilted to the downside, for easing; two-sided, for neither. This is the object the ECB added to its operative formulation in July 2025 - "the inflation outlook **and the risks surrounding it**".  
  
**The level of uncertainty is not.** "Uncertainty about the outlook remained exceptionally high" says nothing about which way inflation will move. What it argues for is **caution**, and caution means declining to change the stance. Coded relative to the current stance - as in C1 - that is `neutral`, and the coding is context-independent: high uncertainty argues against a large move whether the last move was up or down.  
  
The tree therefore branches at the first level on which of the two the claim concerns.  
  
  
### L1 - What does the claim assert about risk or uncertainty?  
  
| Branch                                                                               | Covers                                                                         | →                                                                    |
| ------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------ | -------------------------------------------------------------------- |
| **Risks skewed to the upside**                                                       | tilted to the upside, distribution shifted up, upside risks predominating      | L2a                                                                  |
| **Risks skewed to the downside**                                                     | tilted to the downside, distribution shifted down                              | L2b                                                                  |
| **Risks balanced or two-sided**                                                      | "fairly balanced", "two-sided", distribution unchanged                         | `neutral` - no direction favoured                                    |
| **The level of uncertainty**, without a skew stated                                  | "uncertainty remained exceptionally high", "more uncertain than usual"         | `neutral` - argues for caution, that is, for no change to the stance |
| **Uncertainty about a specific variable or estimate**, without bearing on the stance | uncertainty about productivity, model and parameter uncertainty in an estimate | `no_direction`                                                       |
| **No state asserted**                                                                | risk named as a topic only                                                     | `no_direction`                                                       |
  
### L2a - Risks skewed upward: is a response asserted?  
  
| Branch                                                                                       | Label             | Reason                                                    |
| -------------------------------------------------------------------------------------------- | ----------------- | --------------------------------------------------------- |
| **Response asserted as required** - caution against easing, tightening warranted by the skew | `hike_supporting` | Upside skew asserted as requiring a change of stance      |
| **Offset** - the skew asserted as unlikely to materialise, or already contained              | `neutral`         | Skew asserted together with the ground for discounting it |
| **Observed without consequence**                                                             | `leaning_hike`    | Upside skew asserted; no response drawn from it           |
  
### L2b - Risks skewed downward: is a response asserted?  
  
| Branch                                                           | Label            | Reason                                                    |
| ---------------------------------------------------------------- | ---------------- | --------------------------------------------------------- |
| **Response asserted as required** - easing warranted by the skew | `cut_supporting` | Downside skew asserted as requiring a change of stance    |
| **Offset** - the skew asserted as unlikely to materialise        | `neutral`        | Skew asserted together with the ground for discounting it |
| **Observed without consequence**                                 | `leaning_cut`    | Downside skew asserted; no response drawn from it         |
