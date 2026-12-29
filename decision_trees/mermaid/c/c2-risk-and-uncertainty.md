```mermaid
flowchart TB

X["⚠ C2 vs A1 - the central path is A1;<br>the distribution of outcomes around it is C2"] --> L1{"L1 - What does the claim assert<br>about risk or uncertainty?"}

L1 -- Risks skewed<br>to the upside --> L2a{"L2a - Is a response<br>asserted?"}

L1 -- Risks skewed<br>to the downside --> L2b{"L2b - Is a response<br>asserted?"}

L1 -- "Risks balanced<br>or two-sided" --> N0["neutral<br><i>no direction favoured</i>"]

L1 -- The LEVEL of uncertainty,<br>no skew stated --> N1["neutral<br><i>argues for caution —<br>no change to the stance</i>"]

L1 -- Uncertainty about a specific<br>variable or estimate --> ND1["no_direction<br><i>concerns an input,<br>not the stance</i>"]

L1 -- No state asserted --> ND2["no_direction"]

L2a -- Response asserted<br>as required --> H1["hike_supporting<br><i>⚠ untraversed</i>"]

L2a -- "Offset - unlikely to</br>materialise, or contained" --> N2["neutral"]

L2a -- Observed without<br>consequence --> LH1["leaning_hike"]

L2b -- Response asserted<br>as required --> C1["cut_supporting<br><i>⚠ untraversed</i>"]

L2b -- "Offset - unlikely<br>to materialise" --> N3["neutral"]

L2b -- Observed without<br>consequence --> LC1["leaning_cut"]

  

X:::warn

N0:::neut

N1:::neut

ND1:::none

ND2:::none

H1:::hike

N2:::neut

LH1:::hike

C1:::cut

N3:::neut

LC1:::cut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

classDef warn fill:#fff,stroke:#842029,stroke-width:2px,stroke-dasharray:4
```