```mermaid
flowchart TB

L1{"L1 - What does the claim assert about underlying inflation?"} -- Elevated, rising, persistent<br>above target, or at risk of rising --> L2a{"L2a - How broad, and why?"}

L1 -- "Declining or easing, or at risk<br>of declining (incl. elevated but<br>declining - direction governs)" --> L2b{"L2b - How broad, and why?"}

L1 -- "Consistent with target -<br>settling at around 2%" --> N0["neutral<br><i>underlying dynamics compatible<br>with the target</i>"]

L1 -- "Measures diverging -<br>some rising, some declining" --> L2c{"L2c - Which way does<br>the balance lean?"}

L1 -- No state asserted --> ND["no_direction<br><i>named as a topic only</i>"]

L2a -- "Broad-based - most measures,<br>or domestic driver named" --> H1["hike_supporting<br><i>persistence general or<br>domestically rooted</i>"]

L2a -- "Offset - volatile or temporary<br>components, will reverse" --> N1["neutral<br><i>elevation asserted with<br>its temporary cause</i>"]

L2a -- "Policy stance -<br>restriction required" --> H2["hike_supporting<br><i>persistence asserted as requiring<br>a tighter stance</i>"]

L2a -- Single measure,<br>breadth not stated --> LH1["leaning_hike<br><i>generality not asserted</i>"]

L2a -- "Risk only - possible,<br>not occurring" --> LH3["leaning_hike<br><i>upward risk asserted,<br>movement not stated</i>"]

L2b -- "Broad-based - most measures,<br>or domestic driver easing" --> C1["cut_supporting<br><i>easing general or<br>domestically rooted</i>"]

L2b -- "Offset - decline temporary,<br>pressures still building" --> N2["neutral<br><i>easing asserted with<br>its reversal</i>"]

L2b -- "Policy stance -<br>easing warranted" --> C2["cut_supporting<br><i>easing asserted as permitting<br>a less restrictive stance</i>"]

L2b -- Single measure,<br>or partial breadth --> LC1["leaning_cut<br><i>generality not asserted</i>"]

L2b -- "Risk only - possible,<br>not occurring" --> LC3["leaning_cut<br><i>downward risk asserted,<br>movement not stated</i>"]

L2c -- Leans elevated --> LH2["leaning_hike"]

L2c -- Leans declining --> LC2["leaning_cut"]

L2c -- No balance stated --> N3["neutral"]

  

N0:::neut

ND:::none

H1:::hike

N1:::neut

H2:::hike

LH1:::hike

LH3:::hike

C1:::cut

N2:::neut

C2:::cut

LC1:::cut

LC3:::cut

LH2:::hike

LC2:::cut

N3:::neut

classDef hike fill:#f8d7da,stroke:#842029

classDef cut fill:#d1e7dd,stroke:#0f5132

classDef neut fill:#e2e3e5,stroke:#41464b

classDef none fill:#fff3cd,stroke:#664d03

```