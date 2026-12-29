```mermaid
flowchart TB

L1{"L1 - What does the claim assert<br>about real economic activity?"} -- "Strong, expanding, overheating<br>- or at risk of overheating" --> L2a{"L2a - Is an implication<br>for inflation stated?"}

L1 -- "Weak, contracting, slowing<br>- or at risk of recession" --> L2b{"L2b - Is an implication<br>for inflation stated?"}

L1 -- At potential, or stable --> N0["neutral<br><i>activity neither adding to nor<br>subtracting from price pressure</i>"]

L1 -- State asserted as<br>uncertain or disputed --> L2c{"L2c - Is a lean stated?"}

L1 -- No state asserted --> ND["no_direction<br><i>activity named as a topic only</i>"]

L2a -- "Inflationary - demand pressure<br>feeding into prices" --> H1["hike_supporting<br><i>strong activity with<br>inflationary effect asserted</i>"]

L2a -- "Offset - supply-led,<br>productivity-driven, absorbed" --> N1["neutral<br><i>strength asserted with<br>its neutralisation</i>"]

L2a -- "Policy stance -<br>demand must be restrained" --> H2["hike_supporting<br><i>activity asserted as requiring<br>a tighter stance</i>"]

L2a -- "Risk only - possible,<br>not occurring" --> LH3["leaning_hike<br><i>upward risk asserted</i>"]

L2a -- None stated --> LH1["leaning_hike<br><i>implication not stated</i>"]

L2b -- "Disinflationary - weak demand<br>lowering inflation" --> C1["cut_supporting<br><i>weak activity with<br>disinflationary effect asserted</i>"]

L2b -- "Offset - insufficient to lower<br>inflation, or supply-driven" --> N2["neutral<br><i>weakness asserted with the denial<br>of its disinflationary effect</i>"]

L2b -- "Policy stance -<br>permits easing" --> C2["cut_supporting<br><i>activity asserted as permitting<br>a less restrictive stance</i>"]

L2b -- "Risk only - recession<br>or undershoot possible" --> LC3["leaning_cut<br><i>downward risk asserted</i>"]

L2b -- None stated --> LC1["leaning_cut<br><i>implication not stated</i>"]

L2c -- Leans strong --> LH2["leaning_hike"]

L2c -- Leans weak --> LC2["leaning_cut"]

L2c -- "No lean, or two-sided" --> N3["neutral"]

  

N0:::neut

ND:::none

H1:::hike

N1:::neut

H2:::hike

LH3:::hike

LH1:::hike

C1:::cut

N2:::neut

C2:::cut

LC3:::cut

LC1:::cut

LH2:::hike

LC2:::cut

N3:::neut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03
```