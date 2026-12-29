```mermaid
flowchart TB

X["⚠ B4 vs B1 - stress in the financial system is B4;<br>the level of financing conditions is B1<br>⚠ The ECB assigns financial stability to<br>macroprudential policy - a textual rule"] --> L1{"L1 - What does the claim assert<br>about financial stability?"}

L1 -- "Stress, vulnerability build-up,<br>or tail risk - or at risk of it" --> L2a{"L2a - Is an implication<br>for the decision stated?"}

L1 -- Resilience, or vulnerabilities<br>contained --> L2b{"L2b - Is an implication<br>for the decision stated?"}

L1 -- Response assigned to<br>macroprudential policy --> ND1["no_direction<br><i>not a rate criterion<br>on the ECB's own account</i>"]

L1 -- No state asserted --> ND2["no_direction"]

L2a -- "Disinflationary - weighs<br>on demand" --> C1["cut_supporting"]

L2a -- Constrains tightening --> C2["cut_supporting"]

L2a -- "Offset - system<br>resilient enough" --> N1["neutral"]

L2a -- Risk only --> LC1["leaning_cut"]

L2a -- None stated --> LC2["leaning_cut"]

L2b -- Removes a constraint --> LH1["leaning_hike"]

L2b -- None stated --> N2["neutral"]

  

X:::warn

ND1:::none

ND2:::none

C1:::cut

C2:::cut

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