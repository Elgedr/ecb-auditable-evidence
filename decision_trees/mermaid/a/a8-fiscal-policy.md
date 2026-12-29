```mermaid
flowchart TB

X["⚠ A8 vs A4 - fiscal action named as the driver is A8;<br>only the activity outcome named is A4<br>⚠ A8 vs A7 - domestic fiscal action is A8;<br>external conditions are A7"] --> L1{"L1 - What does the claim assert<br>about fiscal policy?"}

L1 -- Expansionary, or adding to price<br>pressure, or at risk of it --> L2a{"L2a - Is the inflationary effect<br>asserted as occurring?"}

L1 -- Contractionary, or subtracting from<br>price pressure, or at risk of it --> L2b{"L2b - Is the disinflationary effect<br>asserted as occurring?"}

L1 -- Fiscal effect asserted as limited,<br>delayed, or offset --> N0["neutral"]

L1 -- Fiscal stance or effects<br>asserted as uncertain --> L2c{"L2c - Is a lean stated?"}

L1 -- No state asserted --> ND["no_direction"]

L2a -- Effect asserted<br>as occurring --> H1["hike_supporting"]

L2a -- "Offset - absorbed,<br>or matched by capacity" --> N1["neutral"]

L2a -- "Policy stance - monetary<br>response required" --> H2["hike_supporting"]

L2a -- Risk only --> LH1["leaning_hike"]

L2a -- None stated --> LH2["leaning_hike"]

L2b -- Effect asserted<br>as occurring --> C1["cut_supporting<br><i>⚠ untraversed</i>"]

L2b -- "Offset - absorbed" --> N2["neutral<br><i>⚠ untraversed</i>"]

L2b -- "Policy stance - monetary</br>response required" --> C2["cut_supporting<br><i>⚠ untraversed</i>"]

L2b -- Risk only --> LC1["leaning_cut<br><i>⚠ untraversed</i>"]

L2b -- None stated --> LC2["leaning_cut<br><i>⚠ untraversed</i>"]

L2c -- Leans expansionary --> LH3["leaning_hike"]

L2c -- Leans contractionary --> LC3["leaning_cut"]

L2c -- No lean --> N3["neutral"]

  

X:::warn

N0:::neut

ND:::none

H1:::hike

N1:::neut

H2:::hike

LH1:::hike

LH2:::hike

C1:::cut

N2:::neut

C2:::cut

LC1:::cut

LC2:::cut

LH3:::hike

LC3:::cut

N3:::neut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

classDef warn fill:#fff,stroke:#842029,stroke-width:2px,stroke-dasharray:4

```