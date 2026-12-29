
**Version 1.0** 
**Date:** 2026-09-14
**Frozen:** yes

**This is the criterion-assignment instrument.** It holds what a coder needs to assign a claim to a criterion, and nothing else. How the criteria were derived and tested is in `criteria_v1.0_derivation.md`. Direction is assigned separately, by the decision trees.

**How to use it.** Assign each claim to one criterion by its primary subject - what the sentence is about, not which words it contains (codebook §3, §7). Where two criteria are close, apply the **Boundary** rules. If none fits, use `other`. B2 is retired - merged into B1 - and is never a valid value.

## Hierarchy

```
GOAL: the rate decision (hike / hold / cut)
│
├── PILLAR A - Economic analysis                         [the ECB's own]
│   A1  inflation_outlook              named input #1
│   A2  underlying_inflation           named input #2
│   A3  inflation_expectations
│   A4  growth_activity
│   A5  labour_wages
│   A6  shock_origin
│   A7  external_environment
│   A8  fiscal_policy
│
├── PILLAR B - Monetary and financial analysis           [the ECB's own]
│   B1  transmission_and_conditions    named input #3
│   B3  fragmentation
│   B4  financial_stability
│   B5  monetary_credit_aggregates
│   B6  exchange_rate
│
├── PILLAR C - Policy conduct                  [analytical addition, not the ECB's]
│   C1  policy_path
│   C2  risk_and_uncertainty           named input #4, from 24 Jul 2025
│
└── OTHER
    O1  other
```

## Criteria

### PILLAR A - Economic analysis

#### A1  `inflation_outlook`

**Definition.** Claims about the projected path of headline HICP inflation over the medium term.

**Include.** The projected path; deviation from the 2% target; staff projection revisions; near-term against medium-term path; owner-occupied housing cost measures used as cross-checks (2025 ¶3).

**Exclude.** Realised inflation prints reported as data with no forward implication → not a claim. Persistence, breadth or composition → **A2**. The _degree of uncertainty_ around the projection framed as a reason to act or wait → **C2**.

**Boundary - A1 vs A2, tie-break.** Where a claim concerns a _component or underlying measure_ of inflation and describes its _future path_ - "services inflation has yet to show a stable downward trend", "underlying measures suggest inflation will settle at 2%" - code **A2**. The subject governs, not the predicate. A1 applies only where the subject is headline inflation or the aggregate projection. If the sentence names a specific measure (core, services, domestic, PCCI, underlying), code A2 regardless of whether the claim is about its level or its direction.

**Boundary - A1 vs C2.** From July 2025 the ECB names both the outlook and the risks around it. A claim about the central path is A1; a claim about the uncertainty or the balance of risks around it is C2.

#### A2  `underlying_inflation`

**Definition.** Claims about the persistence, breadth or domestic origin of inflation, as distinct from its headline level.

**Include.** Core and other underlying measures; breadth of price increases; domestic against imported pressure; persistence assessments.

**Exclude.** The headline path → A1. Wage growth or profit margins as a stated driver → **A5**. The nature of the shock producing the inflation → **A6**.

**Boundary - A2 vs A5.** Domestic price pressure is composed of wages and margins. If wages, labour costs or margins are the stated subject, code A5; if the subject is the inflation measure itself, code A2. "Wage growth is moderating" is A5. "Underlying inflation is easing" is A2.

**Boundary - A2 vs A6.** A2 concerns the _character_ of current inflation; A6 the _nature of the shock_ driving it. "Inflation is now broad-based rather than energy-driven" is A2. "This is a supply shock, so the appropriate response differs" is A6.

**Boundary - A2 vs A1.** See the tie-break under A1. A2 takes precedence where a specific inflation measure is named, including where the claim is about that measure's future path.

#### A3  `inflation_expectations`

**Definition.** Claims about whether inflation expectations - of markets, forecasters, firms or households - remain anchored at the target.

**Include.** Market-implied expectations; survey expectations, including the SMA and SPF; household and firm expectations; anchoring and de-anchoring; credibility of the target.

**Exclude.** Realised inflation → A1 or A2.

⚠️ **LOAD-BEARING EXCLUSION.** Expectations of the **rate decision itself** - market pricing of the policy path, or what analysts expect the Council to decide - are not a criterion. They are the external comparison anchor. Such material is **excluded**: it produces no claim row and is logged in the schema gap log (codebook §6). It is not coded as `other`.

#### A4  `growth_activity`

**Definition.** Claims about real economic activity - output, demand, potential output, capacity - and their implications for price pressure.

**Include.** GDP and demand; output gap and potential output; recession or overheating risk; capacity constraints; consumer and business confidence; productivity where framed as bearing on capacity; the equilibrium real rate where framed as bearing on the stance.

**Exclude.** Labour market and wages → **A5**. Financing conditions constraining activity → **B1**. External or global demand → **A7**. Fiscal action named as the driver → **A8**.

**Boundary - A4 vs A8.** If fiscal action is named as the driver, code A8; if only the demand or activity outcome is named, code A4. Never both.

#### A5  `labour_wages`

**Definition.** Claims about labour market tightness, wage growth, wage-setting dynamics, or profit margins, and their transmission to prices.

**Include.** Wage growth and negotiated wages; unit labour costs; employment, unemployment and labour market tightness; **profit margins**, absorbing or passing through costs; second-round effects.

**Exclude.** Aggregate demand effects of employment → A4. The resulting inflation measure → A2.

#### A6  `shock_origin`

**Definition.** Claims about the nature and source of the shock driving inflation - supply against demand, global against domestic, temporary against persistent - offered as bearing on the appropriate response.

**Include.** Supply against demand attribution; energy and food price shocks; supply bottlenecks and disruptions; explicit claims that the response should differ _because of_ the shock's nature.

**Exclude.** The resulting inflation path → A1. Breadth of inflation → A2. Geopolitics or trade policy as an external condition rather than a shock mechanism → **A7**.

#### A7  `external_environment`

**Definition.** Claims about conditions outside the euro area - geopolitical developments, trade policy and tariffs, global demand, supply chains - framed as bearing on the euro area outlook.

**Include.** Geopolitical conflict and tension; trade disputes, tariffs, export controls, protectionism; global demand and the external outlook; supply chain fragmentation; global energy supply where framed geopolitically.

**Exclude.** Energy _prices_ as an inflation driver → **A6**. The euro's external value → **B6**. Global financial market repricing → **B1** or **B4**.

#### A8  `fiscal_policy`

**Definition.** Claims about the fiscal stance, public expenditure, or tax and regulatory measures with price effects, where framed as bearing on the inflation outlook or on economic activity.

**Include.** Fiscal stance and its direction; public spending including defence and infrastructure; tax and regulatory measures with price effects, such as the EU Emissions Trading System; the interaction of fiscal expansion with capacity constraints.

**Exclude.** Sovereign spread widening framed as a transmission concern → **B3**. Aggregate demand with no fiscal attribution → **A4**.

**Boundary - A8 vs A4.** If fiscal action is named as the driver, code A8; if only the demand or activity outcome is named, code A4. Never both.

### PILLAR B - Monetary and financial analysis

#### B1  `transmission_and_conditions`

**Definition.** Claims about the transmission of monetary policy to financing conditions and the real economy, and about the prevailing level of those conditions.

**Include.** Pass-through to lending and deposit rates; transmission lags and pipeline effects; the four named channels; credit demand, supply and standards; borrowing costs; the overall tightness or looseness of financing conditions; balance-sheet effects on conditions.

**Exclude.** _Uneven_ transmission across member states → **B3**. Systemic risk and vulnerability build-up → **B4**. The euro's level named as the driver → **B6**.

#### B3  `fragmentation`

**Definition.** Claims about divergence in financing conditions or sovereign spreads across euro area member states that impairs uniform transmission.

**Include.** Sovereign spread widening framed as a transmission concern; cross-country divergence in financing conditions; references to the TPI or flexible reinvestment.

**Exclude.** Aggregate transmission → **B1**. Fiscal sustainability as such → **A8** or `other`.

#### B4  `financial_stability`

**Definition.** Claims about the resilience of the financial system, the build-up of vulnerabilities, or tail risks to output and inflation from financial imbalances.

**Include.** Banking sector resilience; vulnerability build-up; tail risks from imbalances; interaction with macroprudential policy.

**Exclude.** Current financing conditions → **B1**. Cross-country divergence → **B3**.

#### B5  `monetary_credit_aggregates`

**Definition.** Claims about money and credit aggregates as indicators of medium-term price pressure or vulnerability build-up.

**Include.** M3 and credit aggregate growth, and derived gap or overhang measures, where framed as bearing on price stability or vulnerability.

#### B6  `exchange_rate`

**Definition.** Claims about the level or movement of the euro treated as bearing on the inflation outlook or on the stance.

**Include.** Euro appreciation or depreciation framed as affecting inflation or financing conditions; import price effects attributed to the currency.

**Exclude.** Inflation effects with no currency attribution → A1 or A2. Global market repricing → B1 or B4.

**Boundary rule.** If the euro is the claim's subject - named as the driver - code B6. If the subject is inflation or financing conditions, code A1, A2 or B1, including where the euro is one of several listed causes. Never both.

### PILLAR C - Policy conduct _(analytical addition, not the ECB's)_

#### C1  `policy_path`

**Definition.** Claims about the monetary policy stance as the Council's own conduct: the stance already delivered, the stance argued for at the next decision, the Council's guidance, and its commitment to a decision-making procedure.

**Include.** Cumulative restriction delivered; the level and duration of restriction; the appropriate stance; the refusal to pre-commit; forward guidance and its absence.

**Exclude.** Transmission of past decisions to the economy → **B1** (mechanism, not stance). What markets or analysts expect the Council to decide → excluded (A3, codebook §6).

#### C2  `risk_and_uncertainty`

**Definition.** Claims about the uncertainty around the outlook, or the balance of risks around it, rather than the central path.

**Include.** Uncertainty framed as a reason for caution or gradualism; the balance and distribution of risks around the projection; scenario and sensitivity considerations; two-sidedness of risks.

**Exclude.** The central projection → A1. The named _source_ of the uncertainty → A6, A7 or A8. Both may be coded from the same sentence where both are stated.

### OTHER

#### O1  `other`

**Definition.** A decision-relevant consideration that fits no criterion above.

**Rule.** Every use is logged with the verbatim text and a note on why no criterion fitted. A sustained rate above 5% signals an incomplete set; a cluster of related uses signals a specific missing criterion, as occurred with fiscal policy.

**Known residual content after the coverage test.** Climate and weather events as a driver of food prices are food-price shocks and are coded under A6. Market pricing of the policy path is excluded, not residual (see A3).