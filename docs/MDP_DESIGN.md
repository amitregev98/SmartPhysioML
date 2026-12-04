# MDP Design (Preliminary)

**Status:** Draft. Nothing in this document is implemented yet.
Values marked **TBD** must not be invented: they come from the project
specification, the academic advisor, or clinical validation.

> **Source limitation (DEV-001):** `references/project_specification.docx` and
> `references/notebooklm_mdp_research.txt` were **not present** in the repository
> when this document was written. It reflects only the preliminary architecture
> decisions given in the DEV-001 task brief. Check it against the specification
> once it is available.
>
> **Update (DEV-001B):** the reference documents are now present and readable.
> They have not been reviewed yet; validating this design against them is RES-002.

## 1. Problem statement

Adjust the difficulty of the Clock Exercise to an individual patient, so that the
exercise stays challenging but achievable, without ever leaving safe limits.
Adaptation is formulated as an MDP and solved with tabular Q-Learning and Dyna-Q.

## 2. Decision epoch

- One decision per **completed set** (preliminary decision D-006).
- Step *t* = end of set *t*; the action sets the difficulty of set *t+1*.

## 3. Difficulty dimensions

The difficulty configuration is a tuple of discrete levels:

| Dimension          | Meaning (preliminary)                        | Levels |
|--------------------|----------------------------------------------|--------|
| Angle              | Target shoulder angle / range of motion      | TBD    |
| Target zone size   | Size of the tolerance zone around the target | TBD    |
| Repetitions        | Repetitions per set                          | TBD    |

Physical values for each level (degrees, zone size, rep count) are **TBD —
require clinical validation** and must stay in configuration, not code.

## 4. State space

Let L_angle, L_zone, L_reps be the finite level sets.

**Model A** (baseline):

    s = (a, z, r),   a in L_angle, z in L_zone, r in L_reps
    |S_A| = |L_angle| * |L_zone| * |L_reps|

**Model B** (experimental, pending academic approval):

    s = (a, z, r, p),   p in P

where `p` is a discretized fatigue or performance proxy. How `p` is defined,
measured and discretized is an open question (Q-3).

Whether the state should also include the patient's last-set performance
(rather than difficulty only) is an open question (Q-2).

## 5. Action space

Each action changes **exactly one** dimension by **one** level, or keeps the
current difficulty:

    A = { keep,
          angle+1, angle-1,
          zone+1,  zone-1,
          reps+1,  reps-1 }          |A| = 7

The direction of "harder" for the zone dimension (a smaller zone is harder) must
be defined explicitly in configuration.

## 6. Safety layer (independent of the agent)

A separate component checks every proposed action before it is applied:

    a_exec = Safety(s, a_proposed, context)

- Masks actions that would leave configured bounds.
- May force a decrease or a "keep" (rules TBD, e.g. on pain reports or poor
  movement quality).
- Is deterministic, configurable and tested on its own.
- The agent cannot override it.

How the agent learns from overridden actions (learn from the proposed or the
executed action) is an open question (Q-6).

## 7. Transition model

Transitions come from patient performance, which is stochastic and unknown.
During development they come from a **simulated patient** (parameters are
engineering assumptions, not clinical data). Dyna-Q learns a model
`M(s, a) -> (r, s')` from observed transitions and uses it for planning.

## 8. Reward function

**Not defined yet (out of scope for DEV-001).** Requirements to settle:

- Which performance metrics it uses (e.g. success rate, accuracy within the
  target zone, completed repetitions, movement quality): TBD.
- How it rewards a suitable challenge rather than only success: TBD.
- Penalties for unsafe or uncomfortable outcomes: TBD.

## 9. Learning algorithms (planned)

**Q-Learning update:**

    Q(s,a) <- Q(s,a) + alpha * [ r + gamma * max_a' Q(s',a') - Q(s,a) ]

**Dyna-Q:** after each real step, update the model `M(s,a) <- (r, s')` and do
`n` planning updates on previously seen (s, a) pairs sampled from `M`.

Hyperparameters (alpha, gamma, epsilon schedule, n planning steps, Q
initialisation) are **TBD** and will be set by experiment, with fixed seeds.

## 10. Open questions

| ID  | Question |
|-----|----------|
| Q-1 | Number of levels and physical values per dimension (needs clinical input). |
| Q-2 | Should the state contain recent performance, or difficulty only? |
| Q-3 | Model B: which fatigue/performance proxy, how measured, how discretized? Is Model B approved? |
| Q-4 | Reward function definition and weights. |
| Q-5 | Episode definition: one session, several sessions, or continuing task? Is the Q-table kept per patient across sessions? |
| Q-6 | Learning from the proposed or the executed action when the safety layer overrides. |
| Q-7 | Safety rules: triggers for forced decrease or stop; source of pain/discomfort input. |
| Q-8 | Initial difficulty for a new patient (and cold-start / Q-table initialisation). |
| Q-9 | Is set-end adaptation confirmed by the specification (vs. per-repetition or per-session)? |
| Q-10 | Evaluation metrics and baselines (e.g. fixed difficulty, rule-based staircase). |
