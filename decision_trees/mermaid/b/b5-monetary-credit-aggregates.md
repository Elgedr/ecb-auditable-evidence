```mermaid
flowchart TB

L1{"L1 - What does the claim assert about<br>monetary or credit aggregates?"} -- Strong, accelerating,<br>above reference value --> L2a{"L2a - Is an implication stated?"}

L1 -- Weak, decelerating,<br>or contracting --> L2b{"L2b - Is an implication stated?"}

L1 -- Stable, normal pace --> N0["neutral"]

L1 -- Figure reported<br>without characterisation --> ND1["no_direction<br><i>a number, not an assessment</i>"]

L1 -- No state asserted --> ND2["no_direction<br><i>named as a topic only</i>"]

L2a -- "Inflationary, or<br>vulnerability build-up" --> H1["hike_supporting"]

L2a -- "Offset - special factors,<br>asserted uninformative" --> N1["neutral"]

L2a -- "Policy stance -<br>tightening warranted" --> H2["hike_supporting"]

L2a -- Risk only --> LH2["leaning_hike"]

L2a -- None stated --> LH1["leaning_hike"]

L2b -- "Disinflationary -<br>weak price pressure" --> C1["cut_supporting"]

L2b -- "Offset - special factors,<br>balance-sheet reduction" --> N2["neutral"]

L2b -- "Policy stance -<br>easing warranted" --> C2["cut_supporting"]

L2b -- Risk only --> LC2["leaning_cut"]

L2b -- None stated --> LC1["leaning_cut"]

  

N0:::neut

ND1:::none

ND2:::none

H1:::hike

N1:::neut

H2:::hike

LH2:::hike

LH1:::hike

C1:::cut

N2:::neut

C2:::cut

LC2:::cut

LC1:::cut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03
```