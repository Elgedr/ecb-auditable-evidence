```mermaid
flowchart TB

W["⚠ SIGN INVERSION<br><i>more restrictive delivered = cut side<br>less restrictive delivered = hike side</i>"] --> X["⚠ Market pricing of the POLICY PATH<br>is the comparison anchor → excluded: no claim row, logged in the schema gap log"]

X --> L1{"L1 - What does the claim assert about the<br>restrictiveness actually being delivered?"}

L1 -- More restrictive than assumed,<br>or restriction still to come --> L2a{"L2a - Is an implication stated?"}

L1 -- Less restrictive than assumed,<br>or restriction fading --> L2b{"L2b - Is an implication stated?"}

L1 -- Transmission or conditions<br>as expected --> N0["neutral"]

L1 -- Restrictiveness asserted as<br>uncertain or disputed --> L2c{"L2c - Is a lean stated?"}

L1 -- Method or measurement only --> ND1["no_direction<br><i>how to assess restrictiveness,<br>no state asserted</i>"]

L1 -- No state asserted --> ND2["no_direction"]

L2a -- "Inflation effect - restriction<br>bringing inflation down" --> C1["cut_supporting"]

L2a -- "Offset - restriction<br>insufficient" --> N1["neutral"]

L2a -- "Policy stance - less additional<br>restriction required" --> C2["cut_supporting"]

L2a -- Risk only --> LC2["leaning_cut"]

L2a -- None stated --> LC1["leaning_cut"]

L2b -- "Inflation effect - accommodation<br>supporting activity or prices" --> H1["hike_supporting"]

L2b -- "Offset - easing<br>incomplete" --> N2["neutral"]

L2b -- "Policy stance - further</br>restriction required" --> H2["hike_supporting"]

L2b -- Risk only --> LH2["leaning_hike"]

L2b -- None stated --> LH1["leaning_hike"]

L2c -- Leans more restrictive --> LC3["leaning_cut"]

L2c -- Leans less restrictive --> LH3["leaning_hike"]

L2c -- No lean --> N3["neutral"]

  

W:::warn

X:::warn

N0:::neut

ND1:::none

ND2:::none

C1:::cut

N1:::neut

C2:::cut

LC2:::cut

LC1:::cut

H1:::hike

N2:::neut

H2:::hike

LH2:::hike

LH1:::hike

LC3:::cut

LH3:::hike

N3:::neut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

classDef warn fill:#fff,stroke:#842029,stroke-width:2px,stroke-dasharray:4
```