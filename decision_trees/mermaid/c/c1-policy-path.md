```mermaid
flowchart TB

X["⚠ An ARGUMENT for a decision is C1 evidence.<br>An EXPECTATION or market pricing of the decision<br>is the comparison anchor → excluded: no claim row, logged in the schema gap log"] --> Y["⚠ C1 vs B1 - B1 asks how restrictive the stance IS;<br>C1 asks what the stance SHOULD DO"]

Y --> L1{"L1 - What change to the stance<br>does the claim argue for?"}

L1 -- "More restriction -<br>raise, normalise, act forcefully" --> L2a{"L2a - Is force or<br>urgency asserted?"}

L1 -- "Less restriction -<br>cut, ease, move toward neutral" --> L2b{"L2b - Is force or<br>urgency asserted?"}

L1 -- "Maintain the present stance -<br>hold, patience, persistence" --> N0["neutral<br><i>no change argued for</i>"]

L1 -- "Procedure only - data-dependence,<br>meeting-by-meeting, no pre-commitment" --> ND1["no_direction<br><i>how to decide,<br>not what to decide</i>"]

L1 -- No stance claim --> ND2["no_direction"]

L2a -- Force, urgency, or<br>the larger move --> H1["hike_supporting<br><i>tightening argued for,<br>force asserted</i>"]

L2a -- Measured, gradual, or<br>the smaller move --> LH1["leaning_hike<br><i>tightening argued for,<br>force declined</i>"]

L2b -- Force, urgency, or<br>the larger move --> C1["cut_supporting<br><i>easing argued for,<br>force asserted</i>"]

L2b -- Measured, gradual, or<br>the smaller move --> LC1["leaning_cut<br><i>easing argued for,<br>force declined</i>"]

L2a -- "None stated -<br>no force, size or measure" --> LH2["leaning_hike<br><i>tightening argued for,<br>force not addressed</i>"]

L2b -- "None stated -<br>no force, size or measure" --> LC2["leaning_cut<br><i>easing argued for,<br>force not addressed</i>"]

  

X:::warn

Y:::warn

N0:::neut

ND1:::none

ND2:::none

H1:::hike

LH1:::hike

C1:::cut

LC1:::cut

LH2:::hike

LC2:::cut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

classDef warn fill:#fff,stroke:#842029,stroke-width:2px,stroke-dasharray:4
```