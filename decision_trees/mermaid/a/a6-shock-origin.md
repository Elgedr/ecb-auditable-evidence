```mermaid
flowchart TB

X["⚠ A6 vs A7 - physical supply disruption is A6;<br>trade policy as an external condition is A7"] --> L1{"L1 - What does the claim<br>assert about the shock?"}

L1 -- A shock raising inflation,<br>or at risk of doing so --> L2a{"L2a - Are second-round effects<br>or persistence asserted?"}

L1 -- A shock lowering inflation,<br>or at risk of doing so --> L2b{"L2b - Are second-round effects<br>or persistence asserted?"}

L1 -- Shock present, inflationary<br>effect denied or contained --> N0["neutral<br><i>ground for looking through<br>it asserted</i>"]

L1 -- Attribution to supply or demand,<br>without a direction of change --> L2c{"L2c -Attribution to what?"}

L1 -- "Doctrine only - how policy should<br>respond to shocks in general" --> ND1["no_direction<br><i>framework, not a state</i>"]

L1 -- No shock claim --> ND2["no_direction"]

L2a -- "Second-round effects or<br>persistence asserted" --> H1["hike_supporting"]

L2a -- "First-round only,<br>or temporary" --> N1["neutral"]

L2a -- "Policy stance -<br>response required" --> H2["hike_supporting"]

L2a -- Risk only --> LH1["leaning_hike"]

L2a -- None stated --> LH2["leaning_hike"]

L2b -- Downward propagation<br>asserted --> C1["cut_supporting"]

L2b -- "First-round only,<br>or temporary" --> N2["neutral"]

L2b -- "Policy stance -<br>response required" --> C2["cut_supporting"]

L2b -- Risk only --> LC1["leaning_cut"]

L2b -- None stated --> LC2["leaning_cut"]

L2c -- "Supply-side<br>(looked through)" --> LC3["leaning_cut<br><i>⚠ direction from ECB doctrine,<br>not from the claim</i>"]

L2c -- "Demand-side<br>(within policy's reach)" --> LH3["leaning_hike"]

L2c -- Both, or none dominant --> N3["neutral"]

  

X:::warn

N0:::neut

ND1:::none

ND2:::none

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

LC3:::cut

LH3:::hike

N3:::neut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

classDef warn fill:#fff,stroke:#842029,stroke-width:2px,stroke-dasharray:4
```