```mermaid
flowchart TB

L1{"L1 - What does the claim assert about wages,<br>labour costs, or labour market tightness?"} -- Elevated or increasing --> L2a{"L2a - Is an implication stated?"}

L1 -- Moderating or easing --> L2b{"L2b - Is an implication stated?"}

L1 -- Both elevated AND moderating<br>(direction governs) --> L2b

L1 -- Stable or explicitly balanced --> N0["neutral<br><i>neither adds to nor subtracts<br>from price pressure</i>"]

L1 -- State asserted as uncertain<br>or disputed --> L2c{"L2c - Is a lean stated?"}

L1 -- No state asserted --> ND["no_direction<br><i>wages named as topic<br>or incidental term only</i>"]

L2a -- "Inflationary -<br>pass-through asserted<br>as occurring" --> H1["hike_supporting<br><i>wage pressure with<br>pass-through asserted</i>"]

L2a -- "Offset - absorbed by margins,<br>matched by productivity" --> N1["neutral<br><i>pressure asserted together<br>with its neutralisation</i>"]

L2a -- "Policy stance -<br>rates less restrictive<br>than assumed" --> H2["hike_supporting<br><i>tightness asserted as requiring<br>a tighter stance</i>"]

L2a -- "Risk only - possible,<br>not occurring" --> LH3["leaning_hike<br><i>upward risk asserted,<br>pass-through not stated</i>"]

L2a -- None stated --> LH1["leaning_hike<br><i>conditioning factor<br>not stated</i>"]

L2b -- "Disinflationary -<br>pass-through asserted<br>as occurring" --> C1["cut_supporting<br><i>moderation with<br>pass-through asserted</i>"]

L2b -- "Offset - moderation absorbed,<br>margins rebuilding,<br>effect buffered" --> N3["neutral<br><i>moderation asserted together<br>with its neutralisation</i>"]

L2b -- "Not yet transmitted -<br>lags, effects pending" --> LC1["leaning_cut<br><i>cost effect asserted,<br>price effect pending</i>"]

L2b -- "Policy stance -<br>permits easing" --> C2["cut_supporting<br><i>loosening asserted as permitting<br>a less restrictive stance</i>"]

L2b -- "Risk only - possible,<br>not occurring" --> LC4["leaning_cut<br><i>downward risk asserted,<br>pass-through not stated</i>"]

L2b -- None stated --> LC2["leaning_cut<br><i>conditioning factor<br>not stated</i>"]

L2c -- Leans towards elevated --> LH2["leaning_hike"]

L2c -- Leans towards moderating --> LC3["leaning_cut"]

L2c -- "No lean, or two-sided" --> N2["neutral"]

  

N0:::neut

ND:::none

H1:::hike

N1:::neut

H2:::hike

LH3:::hike

LH1:::hike

C1:::cut

N3:::neut

LC1:::cut

C2:::cut

LC4:::cut

LC2:::cut

LH2:::hike

LC3:::cut

N2:::neut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03
```