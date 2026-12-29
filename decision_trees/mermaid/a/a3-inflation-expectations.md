```mermaid
flowchart TB

X["⚠ Load-bearing exclusion - apply first<br><i>expectations of the POLICY RATE or of the<br>rate decision are not A3 claims →<br>excluded: no claim row, logged in the schema gap log</i>"] --> L1{"L1 - What does the claim assert about inflation expectations?"}

L1 -- "Anchored at or around target,<br>no risk asserted" --> N0["neutral<br><i>expectations consistent<br>with the target</i>"]

L1 -- "Above target, rising, or at<br>risk of de-anchoring upward" --> L2a{"L2a - Upward: actual, or risk?"}

L1 -- "Below target, falling, or at<br>risk of de-anchoring downward" --> L2b{"L2b - Downward: actual, or risk?"}

L1 -- "De-anchoring asserted,<br>direction not stated" --> ND1["no_direction<br><i>distance from target asserted<br>without its sign</i>"]

L1 -- No state asserted --> ND2["no_direction<br><i>named as a topic<br>or a channel only</i>"]

L2a -- "Actual - measured or<br>reported above target" --> H1["hike_supporting<br><i>upward de-anchoring<br>asserted as occurring</i>"]

L2a -- "Risk, with a policy<br>response stated" --> H2["hike_supporting<br><i>upward risk asserted as<br>requiring a tighter stance</i>"]

L2a -- "Offset - risk premia<br>or measurement" --> N1["neutral<br><i>elevation asserted with<br>its artefactual cause</i>"]

L2a -- "Risk only,<br>no response stated" --> LH1["leaning_hike<br><i>upward risk asserted,<br>consequence not stated</i>"]

L2b -- "Actual - measured or<br>reported below target" --> C1["cut_supporting<br><i>downward de-anchoring<br>asserted as occurring</i>"]

L2b -- "Risk, with a policy<br>response stated" --> C2["cut_supporting<br><i>downward risk asserted as<br>requiring a less restrictive stance</i>"]

L2b -- "Offset - negative risk<br>premia or measurement" --> N2["neutral<br><i>low reading asserted with<br>its artefactual cause</i>"]

L2b -- "Risk only,<br>no response stated" --> LC1["leaning_cut<br><i>downward risk asserted,<br>consequence not stated</i>"]

  

X:::warn

N0:::neut

ND1:::none

ND2:::none

H1:::hike

H2:::hike

N1:::neut

LH1:::hike

C1:::cut

C2:::cut

N2:::neut

LC1:::cut

classDef warn fill:#ffffff,stroke:#842029,stroke-dasharray:4 3

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

```
