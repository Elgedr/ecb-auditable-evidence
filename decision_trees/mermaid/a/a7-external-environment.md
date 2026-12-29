```mermaid
flowchart TB

X["⚠ A7 vs A6 - trade policy as an external condition is A7;<br>physical supply disruption is A6<br>⚠ A7 vs A4 - external demand is A7; euro area demand is A4"] --> L1{"L1 - What does the claim assert<br>about external conditions?"}

L1 -- An external development raising<br>euro area inflation, or at risk of it --> L2a{"L2a - Is the effect<br>asserted as occurring?"}

L1 -- An external development lowering<br>euro area inflation, or at risk of it --> L2b{"L2b - Is the effect<br>asserted as occurring?"}

L1 -- External conditions present,<br>effect denied or contained --> N0["neutral"]

L1 -- "Asserted as uncertain<br>or two-sided" --> L2c{"L2c - Is a lean stated?"}

L1 -- No state asserted --> ND["no_direction"]

L2a -- Effect asserted<br>as occurring --> H1["hike_supporting"]

L2a -- "Offset - small, absorbed,<br>unlikely to reach euro area" --> N1["neutral"]

L2a -- "Policy stance -<br>response required" --> H2["hike_supporting"]

L2a -- Risk only --> LH1["leaning_hike"]

L2a -- None stated --> LH2["leaning_hike"]

L2b -- Effect asserted<br>as occurring --> C1["cut_supporting"]

L2b -- "Offset - small<br>or absorbed" --> N2["neutral"]

L2b -- "Policy stance -<br>response required" --> C2["cut_supporting"]

L2b -- Risk only --> LC1["leaning_cut"]

L2b -- None stated --> LC2["leaning_cut"]

L2c -- Leans raising --> LH3["leaning_hike"]

L2c -- Leans lowering --> LC3["leaning_cut"]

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