# RES-002: Review

Author: Reviewer

## Cycle 1: 2026-12-04

### Scope reviewed
- Diff / files: `git status`, `git diff` for `docs/MDP_DESIGN.md`, `docs/RESEARCH_NOTES.md`,
  `docs/DECISIONS.md`, `docs/ROADMAP.md`; new `docs/ADVISOR_QUESTIONS.md`;
  `workflow/tasks/RES-002/{TASK,PLAN,IMPLEMENTATION}.md`.
- Sources used for verification:
  - `references/tsiakas_2015.pdf`, read in full (8 pages, **including the raster
    figures and tables**) with the Read tool, and cross-checked against
    `references/extracted/tsiakas_2015.txt` (form-feed pages).
    Note: the text extraction **does not contain** Fig. 2 (Dyna-Q pseudocode), Table 1
    (MDP definition), Tables 2-6, the reward formula R(S) (p.4) or the ϱ formula (p.7);
    they are images (24 image objects in the PDF). Citations that depend on them were
    verified against the rendered pages, not against the `.txt`.
  - `references/extracted/final_project_official.txt`, `project_specification.txt`,
    both `*_equations.txt`, `media/spec_official/image3.png` (Fig. 1), `image5.png`
    (Fig. 3) and `image7.svg` (Fig. 4).
  - `references/extracted/physiotherapist_interview.txt` (Hebrew, line numbers via `cat -n`).
  - `references/notebooklm_mdp_research.txt`.

### Citation verification

**Tsiakas et al. (2015): every [EVID] item checked.** All 13 [EVID] claims in
`MDP_DESIGN.md` and the 11 Tsiakas citations in the `RESEARCH_NOTES.md` findings table.

| # | Doc location | Claim | Tsiakas location found | Result |
|---|--------------|-------|------------------------|--------|
| E1 | MDP §2 | Acts per exercise execution within a session (§4.1, p.3) | §4.1 p.3 ("at time t ... performs action a_t and observes s_t+1"; "perform the same exercise at a higher difficulty"); consistent with §4.2 p.3-4 time units and §5.1 p.5 "previous exercise execution" | Correct |
| E2 | MDP §4 | Uses pain (detected, self-reported), not fatigue (§4.2 pp.3-4; Table 1 p.4) | §4.2 pp.3-4; Table 1 p.4 has no fatigue feature | Correct |
| E3 | MDP §6 | 5-tuple {S, A, R, T, γ}, T = P(s'\|s,a) (§3, p.2) | §3 p.2, verbatim | Correct |
| E4 | MDP §6 | Hand-defined probability tables (§5, pp.4-6, Tables 2-6) | §5 starts p.4 ("manually defined probability models"); Tables 2-5 p.5, Table 6 p.6 | Correct |
| E5 | MDP §7 | State features: correctness, duration, facial pain detection, NRS-11 report, report age, quit signal (§4.2 pp.3-4; Table 1 p.4) | §4.2 text pp.3-4; "Quit Signal" appears only in Table 1 p.4 (image) | Correct |
| E6 | MDP §8 | Session runs to a goal state or quit state (§4.1, p.3) | §4.1 p.3, verbatim | Correct |
| E7 | MDP §9 | Tsiakas observes pain (§4.2, pp.3-4) | §4.2 p.4 | Correct |
| E8 | MDP §10 | R = 10 success, −100 quit, e^level·N(time; 3, 2) otherwise (§4.4, p.4) | Formula image p.4 | Correct |
| E9 | MDP §11 | Same start state, all features zero; ε = 0.9; decreased by 0.01 % after each successful session; Q and Model initialised for all (s,a) (§6 p.6; Fig. 2 p.3) | §6 p.6 (first three); "Initialize Q(s,a) and Model(s,a) ∀ s∈S, a∈A" in Fig. 2 p.3 | Correct |
| E10 | MDP §12 | Safety inside the policy (lower difficulty on pain, ask for report) and large quit penalty (§4.3-4.4, p.4) | §4.3 bullets 3 and 5 p.4; §4.4 p.4 | Correct |
| E11 | MDP §13 | Model update, planning on previously visited (s,a) (§3, p.3) | §3 p.3 ("randomly samples only from the set of state-action pairs that have previously been experienced"); Fig. 2 p.3 | Correct |
| E12 | MDP §13 | Fig. 2 assumes a deterministic environment (p.3) | Fig. 2 p.3: "Model(s,a) ← s', r assuming deterministic environment" | Correct |
| E13 | MDP §13 | γ = 0.9, N = 100, ε-greedy with decay, 30 000 simulated interactions, quits and average discounted reward per 1000 sessions (§6, pp.6-7) | §6 p.6 (ε) and p.7 (N, 30000, γ, per 1000 sessions) | Correct |
| - | MDP §13, F-13 | "No learning-rate value was found in Tsiakas" | α appears only symbolically (Fig. 2); no value anywhere | Correct |
| - | MDP §7, F-4 | §2 p.2 POMDP with fatigue levels, marked secondary/unverified, not [EVID] | §2 p.2, ref [17] | Correct and correctly labelled |
| - | RN F-3, F-4, F-5, F-6, F-10, F-11, F-12, F-13 | Same content as E1-E13 | As above | Correct |
| - | RN F-8, F-9, F-14 | Tsiakas §4.2 / §4.2-4.4 | Content correct, **page missing** | Correct content (R-3) |

Tally: Tsiakas 24 citations checked, 24 correct in content, 0 wrong, 3 without page numbers (R-3).

**Specification [REQ] citations (25 checked).** Against `final_project_official.txt`
(line numbers below), the equations file and figures:
§4.4.1/EQ8 state (l.105-109, EQ8); §4.4.1 "user's current condition" (l.104);
§4.4.1 clock position ↔ shoulder angle with no mapping (l.107); §4.4.1 repetitions
"during the exercise session" (l.109); §4.4.2 one dimension, one level, increase,
decrease or keep (l.112); §4.4.2/§4.4.4 "gradual and safe" (l.113, l.136); §4.4.4
harder/easier directions (l.137-138); §4.4.4 "maintain" (l.139) and Fig. 3 "maintain
difficulty" (image5.png); Fig. 4 up/down only, no keep (image7.svg); EQ10 T = P(s'|s,a);
§4.4.4 "determined according to the user's performance ... and the reward" (l.137);
§4.3 "next training cycle" (l.81); Fig. 4 "next attempt", "Goal state / Session
complete", "Quit state / User stopped early", "100 simulated updates", sign rules
(image7.svg); "100" absent from the spec text except §4.9 III's 100 ms (so "Fig. 4 only"
is correct); §4.10 tests 3-5 (l.217-225); §4.3.3 and FR4 metrics (l.89, l.167);
§4.4.3/EQ9 reward and sign rules (l.117, EQ9); EQ1 in §3.3 (l.58-62); EQ15 α = 0.1,
EQ17 γ = 0.9, §4.5 ε-greedy and planning after each real interaction (l.143-152);
§4.5 cites Tsiakas for the configuration paragraph (l.144); §4.5 last paragraph and
NFR5 personalisation (l.153, l.182); §4.8 II fatigue/pain/day-to-day (l.193);
§4.9 IV 90 % (l.201); §4.10 simulation evaluation (l.206); Fig. 1 mock-up
"Target 1-2 o'clock", "Shoulder angle 128°", "6/10" (image3.png); F-15: Sutton & Barto
2018 (l.55, l.59) and Kim et al. 2023 (l.65-68) cited but not listed; Pope 1997 and
Sassi 2025 listed but never cited (grep of all in-text citations); stale "Section 3.5"
(l.102); dangling "is illustrated in" (l.154).
Tally: 25 checked, 25 correct, 0 wrong.

**Specification versions (own comparison).** Sentence-set comparison of the two text
extractions: differences are limited to headings/numbering, the rewritten abstract,
"Therefore" → "Accordingly", the GitHub link, figure renumbering plus the new Fig. 1
caption, and the dangling sentence before Fig. 4. `diff` of the two equation files
differs only in the `Source:` line. The "no substantive difference" conclusion
(RESEARCH_NOTES §4, D-020) is confirmed.

**Interview line references (9 checked).** Lines 10 (post-surgical protocols, not too
intense at start), 13 (giving up gradual progression is the most serious mistake),
14 (imprecise angles cannot harm as much as fail to help), 30 (post-surgical
protocols), 40 (0-10 scale; 3-4 fine, 7-8 reduce intensity), 44 (resistance-band
variant), 46 (enlarge the clock), 48 (stop when very painful, continue when hard),
50 (tired work is productive; hard vs painful). 9/9 correct. Always presented as
clinician input/[APPROVAL], never [EVID]. The physiotherapist's name (line 1) is not
reproduced in `docs/` (good for privacy).

**NotebookLM (5 claims checked).** §6 set-level claim attributing support to Tsiakas
and Santello (l.94); §7 "Clinical literature confirms ..." with no source (l.114);
"20% drop in peak angular velocity" (l.115); older numbering "Chapter 3.4" (l.5);
ReADAPT summary incl. e^level·N(time;3,2) (l.48-50, matches Tsiakas Table 1 and p.4).
5/5 correctly characterised; no NotebookLM content is labelled [EVID].

No invented references, pages or clinical values were found. Unavailable works
(Santello, Sassi, Kim, Sutton & Barto, etc.) are listed as not reviewed and nothing
relies on them.

### Mathematical soundness (independent check)
- |S_A| = 5·3·4 = 60 [SIM]; |A| = 7 after merging the three keeps; valid-action count
  in [4, 7] when all n_d ≥ 2 (each boundary dimension loses exactly one direction;
  KEEP always valid); n_d = 1 gives no ±1 action. All correct.
- EQ1 transcribed correctly (MDP §13).
- Deterministic difficulty transition f(s, a) plus stochastic outcome (D-022): sound
  under Model A, with the caveats in R-1.
- Markov analysis (§7): correct that, relative to Model A, the outcome distribution
  depends on hidden history, so the process is partially observable and non-stationary.
- Episode/terminal semantics (§8, D-023): truncation vs terminal is correctly
  distinguished; the bootstrapping treatment of a safety stop is not stated (R-2).
- Dyna-Q (§13): correctly notes that Tsiakas' model is a deterministic last-outcome
  model (Fig. 2) and that this can mislead planning with stochastic, non-stationary
  patient outcomes; with Model A the model's useful content is reward and termination.

### Acceptance criteria verification
| AC | Result | Evidence |
|----|--------|----------|
| AC-1 | PASS | `MDP_DESIGN.md` §0-§14 cover state (§4), actions (§5), transition (§6), Markov (§7), decision step (§2), episodes/terminal (§8), Model A and B (§4), observations (§9), reward analysis only (§10), cold start (§11), safety (§12), Dyna-Q (§13). The old banner is replaced by §0. |
| AC-2 | PASS | Every [EVID] item in MDP_DESIGN cites section and page; 24/24 Tsiakas citations correct (table above). 25/25 [REQ] citations correct. No [EVID] on NotebookLM, the interview or unavailable works (MDP §0 l.27-28 states this explicitly). Pages missing in three RESEARCH_NOTES rows that are not labelled evidence (R-3, minor). |
| AC-3 | PASS | Numeric difficulty values appear only as [SIM] (MDP §3-4, RN A-5/A-6, D-027) or "TBD, requires validation" (MDP §3 table). Interview numbers (pain 3-4 / 7-8) only as clinician statements with line refs under [APPROVAL] (MDP §12). Tsiakas values only as [EVID]; α, γ, N as [REQ]. No new academic reference. |
| AC-4 | PASS | RN §1 source status (pptx "Not reviewed"), §2 F-1..F-15, §4 versions with the no-substantive-difference conclusion, §5 inaccessible content. |
| AC-5 | PASS | `git diff docs/DECISIONS.md` has no removed lines; D-020..D-027 added, all `Proposed`, each with a rationale subsection; D-021 records the renumbering with source "human milestone brief 2026-12-04"; `grep -i approved` shows bold **Approved** only on D-016..D-019. Notes on D-006/D-008 are text only. |
| AC-6 | PASS | ROADMAP table: RES-002 In progress; DEV-002, DEV-003, DEV-004, EDU-001 with the PLAN §4 step 4 titles, "Not started (milestone)"; DEV-005 reward, DEV-006 Q-Learning, DEV-007 Dyna-Q etc. "Proposed". |
| AC-7 | PASS | `docs/ADVISOR_QUESTIONS.md`: separate, prioritised advisor (A-1..A-9) and physiotherapist (P-1..P-9) sections; every row has an F-/Q-/spec reference. 34 lines. |
| AC-8 | PASS | MDP §14: Q-1..Q-10 each with a status (Q-4, Q-5 partly; Q-9 open, as planned); Q-11..Q-15 added. I agree with the developer's Q-2 and Q-10 "Partly answered by spec" judgement. |
| AC-9 | PASS | Developer-changed files are exactly the planned five docs plus IMPLEMENTATION.md. Other modified files (`CLAUDE.md`, `.claude/**`, `workflow/STATUS.md`, `TASKS.md`, `WORKFLOW.md`) are Orchestrator-owned changes made before this task for `learning/` ownership (logged in STATUS.md "Milestone progress log"); CLAUDE.md §2 (sources) is unchanged, so DR-1 is respected. No code or test changes. Suite passes (below); IMPLEMENTATION.md records 441 passed. |
| AC-10 | PASS | English, tables, no emojis. MDP_DESIGN 274 lines (guide "about 250"; slightly over, acceptable), ADVISOR_QUESTIONS 34 lines. |

### Independent tests
| Test | Purpose | Result |
|------|---------|--------|
| none | Documentation-only task; the handoff asked for no tests. Verification was done by source comparison (above). | n/a |

### Test run
Command: `.venv/Scripts/python.exe -m pytest -q`
```
........................................................................ [ 65%]
........................................................................ [ 81%]
........................................................................ [ 97%]
.........                                                                [100%]
441 passed in 13.48s
```

### Findings
| ID | Severity | Location | Description | Status |
|----|----------|----------|-------------|--------|
| R-1 | minor | `docs/MDP_DESIGN.md` §6 (l.125-128) | "The stochastic part of P(s'\|s,a) is only whether the episode ends" holds only if the agent learns from the executed action (or the gate depends on s alone). If it learns from the proposed action (Q-6 open) and the gate depends on hidden context, s' = f(s, Gate(s, a, context)) is stochastic from the agent's view. Also, session-end (Goal) depends on the set index, which is not in Model A, so P(terminal \| s, a) is non-stationary within a session. Both are implied elsewhere (§7, §12, Q-6) but not linked in §6. | open (non-blocking) |
| R-2 | minor | `docs/MDP_DESIGN.md` §8, D-023 | Safety stops get their own reason and no Quit Penalty, but whether a safety stop is treated as terminal (no bootstrap) or as truncation (bootstrap) for learning is not stated. This matters for the later Q-Learning/Dyna-Q tasks. | open (non-blocking) |
| R-3 | minor | `docs/RESEARCH_NOTES.md` F-8, F-9, F-14 (Source column) | Tsiakas cited by section only ("§4.2", "§4.2-4.4"); the page is missing (pp.3-4). Content is correct, and these rows are not labelled verified evidence. | open (non-blocking) |

Observation (no finding): `references/extracted/tsiakas_2015.txt` lacks every figure,
table and displayed formula of the paper. Future agents that rely on the `.txt`
alone cannot re-verify E5 (quit signal), E8, E9 (initialisation) or E12. The
Orchestrator may want to note this next to the extraction.

### Verdict
`APPROVED`

All ten acceptance criteria pass. Every Tsiakas citation checks out against the
PDF, including section and page. All 25 checked specification citations, the 9
interview line references and the 5 NotebookLM characterisations are also correct.
No status in DECISIONS.md changed, and the suite passes. R-1 to R-3 are minor
clarity issues and do not block. They can be fixed in a later touch of these docs
(for example when DEV-003 documents its transition and outcome types).

### Recommended follow-ups (non-blocking)
1. R-1: in `MDP_DESIGN.md` §6, add one sentence: the determinism claim assumes
   learning from the executed action (Q-6), and Goal termination depends on the
   set index, which is outside Model A (see §7).
2. R-2: in `MDP_DESIGN.md` §8 or the Q-6 row, add an open question: is a safety stop
   terminal or truncation for bootstrapping?
3. R-3: add "pp.3-4" to the Tsiakas citations in RESEARCH_NOTES F-8, F-9 and F-14.
