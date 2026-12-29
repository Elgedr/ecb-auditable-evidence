```mermaid
flowchart TB

X["⚠ Three senses of 'fragmentation' -<br>euro area financial divergence is B3;<br>global supply chains is A7;<br>a fragmented world is neither"] --> L1{"L1 - What does the claim assert about<br>divergence across member states?"}

L1 -- Divergence widening,<br>fragmentation emerging --> L2a{"L2a - Is a rate<br>implication stated?"}

L1 -- Divergence narrowing,<br>or contained --> L2b{"L2b - Is a rate<br>implication stated?"}

L1 -- Addressed by a dedicated instrument<br>(TPI, reinvestment), not by the rate --> ND1["no_direction<br><i>concerns the instrument,<br>not the rate</i>"]

L1 -- No state asserted --> ND2["no_direction"]

L2a -- Constrains rate policy --> C1["cut_supporting<br><i>⚠ untraversed</i>"]

L2a -- Addressed by instrument --> N1["neutral<br><i>⚠ untraversed</i>"]

L2a -- Risk only --> LC1["leaning_cut<br><i>⚠ untraversed</i>"]

L2a -- None stated --> LC2["leaning_cut<br><i>⚠ untraversed</i>"]

L2b -- Removes a constraint --> LH1["leaning_hike<br><i>⚠ untraversed</i>"]

L2b -- None stated --> N2["neutral<br><i>⚠ untraversed</i>"]

  

X:::warn

ND1:::none

ND2:::none

C1:::cut

N1:::neut

LC1:::cut

LC2:::cut

LH1:::hike

N2:::neut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

classDef warn fill:#fff,stroke:#842029,stroke-width:2px,stroke-dasharray:4
```