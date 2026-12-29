```mermaid
flowchart TB

W["⚠ SIGN INVERSION<br><i>stronger euro = disinflationary = cut side<br>weaker euro = inflationary = hike side</i>"] --> L1{"L1 - What does the claim<br>assert about the euro?"}

L1 -- Weakening or depreciating<br>(inflationary) --> L2a{"L2a - Is an implication stated?"}

L1 -- Strengthening or appreciating<br>(disinflationary) --> L2b{"L2b - Is an implication stated?"}

L1 -- "Stable, or exchange-rate<br>risks balanced" --> N0["neutral"]

L1 -- "Movement without direction -<br>volatility, uncertainty" --> ND1["no_direction"]

L1 -- No state asserted --> ND2["no_direction<br><i>named as a topic only</i>"]

L2a -- "Inflationary - import<br>prices rising" --> H1["hike_supporting<br><i>depreciation with<br>inflationary effect asserted</i>"]

L2a -- "Offset - small, temporary,<br>looked through" --> N1["neutral"]

L2a -- "Policy stance -<br>tightening required" --> H2["hike_supporting<br><i>depreciation requiring<br>a tighter stance</i>"]

L2a -- Risk only --> LH2["leaning_hike"]

L2a -- None stated --> LH1["leaning_hike"]

L2b -- "Disinflationary - import<br>prices falling" --> C1["cut_supporting<br><i>appreciation with<br>disinflationary effect asserted</i>"]

L2b -- "Offset - small, near-term,<br>looked through" --> N2["neutral"]

L2b -- "Policy stance - appreciation<br>has tightened conditions" --> C2["cut_supporting<br><i>appreciation doing part<br>of the tightening</i>"]

L2b -- Risk only --> LC2["leaning_cut"]

L2b -- None stated --> LC1["leaning_cut"]

  

W:::warn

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

classDef warn fill:#fff,stroke:#842029,stroke-width:2px,stroke-dasharray:4
```