```mermaid
flowchart TB

L1{"L1 - What does the claim assert about the projected path<br>of headline inflation relative to the 2% target?"} -- "Above target -<br>overshooting, or at risk" --> L2a{"L2a - Is the deviation qualified?"}

L1 -- "Below target -<br>undershooting, or at risk" --> L2b{"L2b - Is the deviation qualified?"}

L1 -- At target, on track,<br>or as previously projected --> L2c{"L2c - Is the assessment revised?"}

L1 -- "Path uncertain<br>or two-sided" --> L2d{"L2d - Is a lean stated?"}

L1 -- No state asserted --> ND["no_direction<br><i>outlook named as a topic only</i>"]

L2a -- "Persistent - extended,<br>won't abate on its own" --> H1["hike_supporting<br><i>overshoot asserted as lasting</i>"]

L2a -- "Temporary -<br>base effects, will reverse" --> N1["neutral<br><i>overshoot asserted together<br>with its reversal</i>"]

L2a -- "Policy stance -<br>restriction required" --> H2["hike_supporting<br><i>overshoot asserted as requiring<br>a tighter stance</i>"]

L2a -- "Risk only - possible,<br>not occurring" --> LH4["leaning_hike<br><i>upward risk asserted,<br>overshoot not stated</i>"]

L2a -- None stated --> LH1["leaning_hike<br><i>persistence not stated</i>"]

L2b -- "Persistent - into<br>the medium term" --> C1["cut_supporting<br><i>undershoot asserted as lasting</i>"]

L2b -- "Temporary -<br>base effects, will reverse" --> N2["neutral<br><i>undershoot asserted together<br>with its reversal</i>"]

L2b -- "Policy stance -<br>easing warranted" --> C2["cut_supporting<br><i>undershoot asserted as requiring<br>a less restrictive stance</i>"]

L2b -- "Risk only - possible,</br>not occurring" --> LC4["leaning_cut<br><i>downward risk asserted,<br>undershoot not stated</i>"]

L2b -- None stated --> LC1["leaning_cut<br><i>persistence not stated</i>"]

L2c -- Revised down, or<br>target reached earlier --> LC2["leaning_cut<br><i>at target with less pressure<br>than assumed</i>"]

L2c -- Revised up, or<br>target reached later --> LH2["leaning_hike<br><i>at target with more pressure<br>than assumed</i>"]

L2c -- Confirmed,<br>no change --> N3["neutral<br><i>baseline confirmed</i>"]

L2d -- Leans above target --> LH3["leaning_hike"]

L2d -- Leans below target --> LC3["leaning_cut"]

L2d -- "No lean, or two-sided" --> N4["neutral"]

L1 -- "Falling or slowing, or at risk -<br>position against target not stated" --> L2e{"L2e - Is a response asserted?"}

L1 -- "Rising or accelerating, or at risk -<br>position against target not stated" --> L2f{"L2f - Is a response asserted?"}

L1 -- "Away from target,<br>side not stated" --> ND2["no_direction<br><i>deviation asserted<br>without its side</i>"]

L2e -- "Policy stance -<br>easing warranted" --> C5["cut_supporting<br><i>slowing asserted as permitting<br>a less restrictive stance</i>"]

L2e -- "Risk only - possible,<br>not occurring" --> LC5["leaning_cut<br><i>downward risk asserted,<br>slowing not stated as occurring</i>"]

L2e -- None stated --> LC6["leaning_cut<br><i>position against target and<br>persistence not stated</i>"]

L2f -- "Policy stance -<br>restriction required" --> H5["hike_supporting<br><i>rise asserted as requiring<br>a tighter stance</i>"]

L2f -- "Risk only - possible,<br>not occurring" --> LH5["leaning_hike<br><i>upward risk asserted,<br>rise not stated as occurring</i>"]

L2f -- None stated --> LH6["leaning_hike<br><i>position against target and<br>persistence not stated</i>"]

  

ND:::none

H1:::hike

N1:::neut

H2:::hike

LH4:::hike

LH1:::hike

C1:::cut

N2:::neut

C2:::cut

LC4:::cut

LC1:::cut

LC2:::cut

LH2:::hike

N3:::neut

LH3:::hike

LC3:::cut

N4:::neut

ND2:::none

C5:::cut

LC5:::cut

LC6:::cut

H5:::hike

LH5:::hike

LH6:::hike

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03
```