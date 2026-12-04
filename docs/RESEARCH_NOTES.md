# Research Notes

**Purpose:** record research findings, assumptions and limitations, keeping
verified facts separate from proposals.

## 1. Source status

| Source | Status at DEV-001 | Status at DEV-001B (2026-12-04) |
|--------|-------------------|---------------------------------|
| `references/project_specification.docx` (primary requirements) | Not available | Present and readable (text extracted to `references/extracted/`). **Not yet reviewed.** |
| `references/notebooklm_mdp_research.txt` (recommendations, not all approved) | Not available | Present and readable. **Not yet reviewed.** |
| `references/tsiakas_2015.pdf` (cited by the specification) | Not available | Present (valid PDF header). **Not yet reviewed.** |

No findings are recorded yet. The content review is task RES-002.

**Rule:** do not invent academic references. Cite only documents that exist in
`references/` or that the user provides.

## 2. Findings

_None recorded yet._

Template for each entry:

    ### F-<n>: <short title>
    - Source: <file, section/page>
    - Finding: <what the source says>
    - Status: Requirement | Recommendation (unapproved) | Background
    - Impact on design: <link to MDP_DESIGN.md / DECISIONS.md>

## 3. Working assumptions

Engineering assumptions taken from the DEV-001 task brief. They are not
clinically validated:

- A-1: Difficulty can be split into discrete levels along three dimensions:
  angle, target zone size and repetitions.
- A-2: Adapting once per set gives enough feedback per decision while keeping
  the patient's experience stable within a set.
- A-3: Changing one dimension by one level per step keeps changes gradual and
  makes their effect easier to attribute.
- A-4: A simulated patient is enough to develop and debug the algorithm. It does
  **not** show clinical effectiveness.
- A-5: The state space is small enough for tabular methods (to be confirmed once
  the levels are defined).

## 4. Known limitations

- No clinical thresholds or difficulty values are validated. All are TBD.
- Simulation results describe how the algorithm behaves, not what happens to
  patients.
- Tabular RL needs a discrete, small state space, so continuous measurements
  must be discretized. Model B may enlarge the state space and slow learning.
- Per-patient learning has few samples (a few sets per session). This is the
  main reason for using Dyna-Q's model-based planning, and it needs to be checked
  by experiment.
- MediaPipe Pose accuracy and its effect on measured angles have not been
  evaluated yet.
