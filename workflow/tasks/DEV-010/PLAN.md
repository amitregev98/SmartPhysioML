# DEV-010: Plan

Author: Planner · Revision: 1 · Date: 2026-12-06

## 1. Inputs reviewed
- `workflow/tasks/DEV-010/TASK.md`; `workflow/tasks/QA-002/TASK.md` appendix, "PHASE 4" (lines 382-457, governs), plus the PHASE 5 (line 461) and PHASE 6 (line 517) headings for the interfaces DEV-010 must serve.
- `CLAUDE.md` (sections 3-6, 8-10), `backend/rl/q_learning.py`, `backend/rl/dyna_q.py`, `backend/rl/spaces.py`, `backend/training/runner.py` (`TrainingStreams`, `make_streams`), `backend/core/difficulty.py` (`DifficultyConfig`), `backend/reward/set_reward.py` (`RewardConfig`), `tests/test_smoke.py` (forbidden-import rule for `backend.rl`), `docs/DECISIONS.md` (last ID D-045; D-046 belongs to QA-002).
- Not re-read: `references/extracted/project_specification.txt`. The spec contains no persistence requirement that this plan relies on; the brief is the requirement source. Nothing here depends on the spec text.
- Status of sources: the Milestone 3 brief is an owner authorisation (human). All design choices below that are not in the brief are **Proposed**.

## 2. Requirements
Approved (brief, PHASE 4, QA-002/TASK.md):
- R1 Persist all state needed for reproducible continuation, or document each exclusion.
- R2 Persistence abstraction separate from the algorithms; local, transparent format (JSON + validated numeric arrays); no pickle, no DB, no cloud, no real patient data.
- R3 Save, load, validation, schema versioning, compatibility checking, corrupted-file handling, atomic replace, explicit missing-checkpoint behaviour, clear errors for incompatible configurations; never silently reset.
- R4 Deterministic test, both algorithms: N+M continuous steps equal N steps, save, load into a new instance, M steps (state, actions, Q-table, internal model).
- R5 Tests for missing, malformed, incompatible, corrupted checkpoints.
- R6 Document the format and the extension path to a database.

Task restrictions (TASK.md): no change to Q-Learning/Dyna-Q results (including n=0 equal to Q-Learning), reward, masking, safety, simulator, seeds; no new dependency; no commit or push.

Proposed (this plan): package name and placement, snapshot dataclasses, schema layout, fingerprint recipe, exception hierarchy, default checkpoint directory (section 6).

## 3. Current state of the code
Inventory of ALL learning state (verified by reading the classes):

`QLearningAgent` (`backend/rl/q_learning.py`), private attributes:
- `_n_states`, `_n_actions` (ints); `_config: QLearningConfig` (frozen: `learning_rate`, `discount`, `initial_q`, `epsilon: EpsilonSchedule(initial, decay_factor, minimum)`).
- `_q`: float64 array (n_states, n_actions); `_update_counts`: int64 array, same shape.
- `_decay_count`, `_real_steps`, `_planning_updates`: ints. Epsilon is DERIVED (`schedule.value(decay_count)`), never stored, so persisting `decay_count` and the schedule is enough.
- `_rng`: a `numpy.random.Generator` held by reference (given at construction). The agent has no public access to it.

`DynaQAgent(QLearningAgent)` (`backend/rl/dyna_q.py`) adds:
- `_dyna: DynaQConfig(planning_steps, model_kind)`; `_planning_rng` (separate Generator, must not be the same object as `_rng`).
- `_model: dict[(s, a)] -> list[ModelOutcome]` where `ModelOutcome(reward: float, next_state: int, next_mask: read-only bool ndarray | None, terminal, truncated)`; one entry per pair for LAST_OBSERVATION, all outcomes in order for ALL_OUTCOMES.
- `_observed_pairs: list[(s, a)]` in first-observation order. ORDER MATTERS: `plan` draws `planning_rng.integers(len(pairs))` and indexes this list, so a different order would change results.

Not held by the agents (and therefore not part of an agent checkpoint):
- The state/action mappings. The state index comes from `StateSpace(DifficultyConfig)` (angle slowest, repetitions fastest) and the action index from `backend/rl/spaces.py` (`action_index`/`action_at`). They are code plus `DifficultyConfig`, so they are covered by fingerprints (below), not stored as tables.
- The reward config (`RewardConfig`, nested frozen dataclasses with `TimeScoreConfig` and `ChallengeShapingConfig`) and `DifficultyConfig` (tuples of floats/ints). Agents never see them; the runner does.
- The patient simulator generator and the training streams (`TrainingStreams.patient/exploration/planning` in `runner.py`). The patient stream belongs to the simulator, not to learning state. Documented exclusion.

Gaps that DEV-010 must close with minimal changes:
1. No way to read or write the private state (including generator states) without touching underscore attributes: persistence must not reach into privates, so the classes need a small public export/import surface.
2. The generators are injected objects. Restoring into a NEW instance needs fresh `Generator(PCG64)` objects whose `bit_generator.state` is set from the file.
3. `numpy.random.Generator.bit_generator.state` is a plain dict for PCG64 (`bit_generator`, `state{state, inc}`, `has_uint32`, `uinteger`); `state` and `inc` are 128-bit integers, beyond what many JSON consumers read exactly. The plan stores them as decimal strings.
4. Existing tests, results, seeds and `n=0 == Q-Learning` must be unchanged: the hooks are read-only snapshot creation plus a classmethod constructor; `learn`, `select_action`, `plan`, `update` are not edited.
5. QA-002 is concurrently editing only the return annotation of `_is_plain_int` in `q_learning.py`. DEV-010 implementation starts after QA-002 closes (dependency, section 5).

## 4. Design and implementation steps
All items are **Proposed** (section 6) unless stated otherwise.

### Step 1: minimal hooks in the algorithm classes (`backend/rl`)
New module `backend/rl/snapshot.py` (stdlib + NumPy only; passes the forbidden-import test):
- `@dataclass(frozen=True) QLearningSnapshot`: `n_states`, `n_actions`, `config: QLearningConfig`, `q: ndarray` (float64 copy), `update_counts: ndarray` (int64 copy), `decay_count`, `real_steps`, `planning_updates`, `exploration_rng_state: dict` (deep copy of `bit_generator.state`).
- `@dataclass(frozen=True) DynaQSnapshot`: `base: QLearningSnapshot`, `dyna: DynaQConfig`, `planning_rng_state: dict`, `observed_pairs: tuple[tuple[int, int], ...]` (first-observation order), `model: tuple[tuple[tuple[int, int], tuple[ModelOutcome, ...]], ...]` in the SAME order as `observed_pairs`.
- Helper `generator_from_state(state: dict) -> np.random.Generator`: accepts only `bit_generator == "PCG64"` (what `default_rng` builds), creates `Generator(PCG64())`, assigns `bit_generator.state`; any NumPy rejection becomes `ValueError`.

Edits to existing classes (additive only; no existing method body changes):
- `QLearningAgent.snapshot() -> QLearningSnapshot` and `@classmethod from_snapshot(cls, snapshot) -> QLearningAgent`. The classmethod builds the instance with fresh generators from the stored states, then assigns arrays and counters inside the class (so no outside code touches privates). It re-validates semantics (shapes equal `(n_states, n_actions)`, dtypes, finite Q, counts >= 0, counters >= 0 ints) and raises `ValueError` on any violation.
- `DynaQAgent.snapshot() -> DynaQSnapshot` and `from_snapshot(cls, snapshot)`. The restore must NOT call `learn` or `plan` (no draws, no counter changes); it assigns `_model`, `_observed_pairs`, restores each mask as a read-only copy exactly like `learn` does. Both snapshot methods return copies, so later learning never mutates a snapshot (test).
- Semantic validation of the model lives in `from_snapshot` (pairs unique and in range, model keys equal the pair set, masks have `n_actions` entries and at least one True, `terminal` implies mask None and non-terminal implies mask present, `terminal` and `truncated` not both set, LAST_OBSERVATION has exactly one outcome per pair, ALL_OUTCOMES at least one).
- `runner.py` is NOT edited. `LearningAgent` Protocol unchanged.

### Step 2: persistence package `backend/persistence/`
Depends on `backend.rl`, `backend.core`, `backend.reward` (never the reverse; add an import-direction test). Standard library plus NumPy only. Modules:
- `errors.py`: `PersistenceError(Exception)` base; subclasses `CheckpointNotFoundError`, `CheckpointFormatError` (not UTF-8, invalid JSON, duplicate keys, NaN/Infinity, wrong types or shapes, unknown or missing keys, checksum mismatch, oversize file), `CheckpointVersionError` (schema_version or algorithm_version unsupported), `CheckpointCompatibilityError` (fingerprint, algorithm, dimensions or expected-config mismatch; message names each mismatching item), `CheckpointWriteError`. Messages never include absolute personal paths beyond the path the caller gave.
- `fingerprint.py`: see mathematical section. Public: `canonical_json`, `fingerprint_of`, `reward_config_fingerprint`, `difficulty_config_fingerprint`, `mapping_fingerprint(space)`, `CompatibilityContext` (frozen dataclass of the three fingerprint strings, with `from_configs(reward_config, difficulty_config)`).
- `codec.py`: pure functions `snapshot_to_document(snapshot, context) -> dict` and `document_to_snapshot(document, expected_context, *, expected_q_config=None, expected_dyna_config=None) -> QLearningSnapshot | DynaQSnapshot`. No file access; strict, validates every field, checksum, version, compatibility.
- `files.py`: `write_json_atomic(path, document)` and `read_json_checked(path, max_bytes)` (atomic replace, size cap, strict JSON parsing).
- `store.py`: `CheckpointStore` (Protocol: `exists`, `save`, `load`, `try_load`) and `JsonFileCheckpointStore(directory)`.

### Step 3: store API (the surface DEV-011 and DEV-012 build on)
```
class JsonFileCheckpointStore:
    def __init__(self, directory: Path, *, max_bytes: int = ...) -> None   # directory is not created at construction
    def exists(self, key: str) -> bool
    def save(self, key: str, agent: QLearningAgent, context: CompatibilityContext) -> None
    def load(self, key, context, *, expected_q_config=None, expected_dyna_config=None) -> QLearningAgent  # DynaQAgent when the file says dyna_q
    def try_load(self, key, context, ...) -> QLearningAgent | None   # None ONLY when no file exists
```
- `key` must match `^[A-Za-z0-9_-]{1,64}$` (ValueError otherwise); file is `<directory>/<key>.json`. This prevents path traversal and fixes the opaque-id rule DEV-011 needs. The store never interprets the key.
- `load` on a missing file raises `CheckpointNotFoundError`; `try_load` returns `None` only for a missing file and re-raises every other error (corrupt, version, compatibility). There is no code path that returns a fresh agent: reset is always the caller's explicit act (DEV-011).
- `save` creates the directory if needed (`mkdir(parents=True, exist_ok=True)`), snapshots the agent, builds the document, writes atomically. A failure leaves any previous checkpoint intact and no temp file behind.
- Atomic write: temp file in the SAME directory (`tempfile.mkstemp(dir=directory, prefix=".tmp-", suffix=".json")`), write UTF-8 bytes, `flush`, `os.fsync`, close, then `os.replace(temp, target)`; on any exception remove the temp file and raise `CheckpointWriteError` from the cause. On Windows `os.replace` fails if the target is held open by another process; this is reported as `CheckpointWriteError`, never swallowed.
- Read: size check (`stat` and read at most `max_bytes + 1`), strict UTF-8 decode, `json.loads` with `parse_constant` raising (rejects NaN, Infinity) and `object_pairs_hook` rejecting duplicate keys.

### Document layout (schema_version 1)
```
{ "format": "adaptive-shoulder-rehab-checkpoint",
  "schema_version": 1,
  "algorithm": "q_learning" | "dyna_q",
  "algorithm_version": 1,
  "fingerprints": {"reward": "sha256:<hex>", "difficulty": "sha256:<hex>", "mapping": "sha256:<hex>"},
  "dimensions": {"n_states": int, "n_actions": int},
  "config": {"learning_rate", "discount", "initial_q",
             "epsilon": {"initial", "decay_factor", "minimum"},
             "dyna": {"planning_steps", "model_kind"}          // only for dyna_q
            },
  "counters": {"decay_count", "real_steps", "planning_updates"},
  "arrays": {"q": [[float]], "update_counts": [[int]]},
  "model": { "observed_pairs": [[s, a], ...],                   // only for dyna_q
             "outcomes": [ {"outcomes": [ {"reward", "next_state", "next_mask": [bool]|null,
                                           "terminal", "truncated"} ]} ] },   // same order as observed_pairs
  "rng": {"exploration": {"bit_generator": "PCG64", "state": "<decimal str>", "inc": "<decimal str>",
                          "has_uint32": int, "uinteger": int},
          "planning": {...}},                                   // planning only for dyna_q
  "checksum": "sha256:<hex>" }
```
`algorithm_version` is a module constant per algorithm in `codec.py`; it is bumped whenever the update, selection or planning semantics change (a v1 checkpoint then cannot be loaded silently into changed semantics). The model is stored as a list parallel to `observed_pairs` rather than a dict keyed by pair text, so order is explicit and no key parsing is needed. Excluded on purpose (documented in `docs/PERSISTENCE.md`): epsilon value (derived), simulator and patient generator, training logs, runner state, the full reward/difficulty configs (only fingerprints; the caller supplies the configs, a human-readable copy is optional and Deferred), timestamps and any identity.

### Files to create or change
Create:
- `backend/rl/snapshot.py`; `backend/persistence/__init__.py`, `errors.py`, `fingerprint.py`, `codec.py`, `files.py`, `store.py`.
- `docs/PERSISTENCE.md` (format, field table, versioning and migration policy, exclusions with reasons, safety notes, how to run, future database path: a `CheckpointStore` implementation keyed by the same opaque key storing the same document as a JSON/BLOB column plus indexed columns for schema_version, algorithm and fingerprints; no database is added now).
- Tests: `tests/test_snapshot.py` (hooks), `tests/test_persistence_fingerprint.py`, `tests/test_persistence_codec.py`, `tests/test_persistence_files.py`, `tests/test_persistence_store.py`, `tests/test_persistence_equivalence.py`.
Change (additive only):
- `backend/rl/q_learning.py`, `backend/rl/dyna_q.py` (snapshot hooks; re-export in `backend/rl/__init__.py` only if the package already re-exports its public names).
- `tests/test_package_boundaries.py`: add the rule `backend.persistence` may import core/rl/reward only, and `backend.rl`, `backend.core`, `backend.reward`, `backend.training`, `backend.simulation`, `backend.safety` must not import `backend.persistence`.
- `docs/DECISIONS.md` (new rows as Proposed, IDs assigned by the Orchestrator), `docs/ROADMAP.md`, `docs/RESEARCH_NOTES.md` only if a finding arises, `learning/CURRENT_STATE.md` (must name the basename of every `git status --porcelain` path, including the new directories), `learning/DEVELOPMENT_JOURNAL.md` (one entry), `workflow/tasks/DEV-010/IMPLEMENTATION.md`.
Do not touch: `backend/training/**`, `backend/simulation/**`, `backend/safety/**`, `backend/reward/**`, `backend/core/**`, `experiments/**`, `.gitignore`, `.codex/`, `AGENTS.md`, `requirements.txt`, `pyproject.toml`.

### Expected mathematical behaviour
There is no new learning mathematics. The contract is exact state preservation.

- **Bit-exact floats.** Python `json` writes a float with `repr` (shortest string that round-trips) and parses it back to the identical float64. So `Q_loaded == Q_saved` bitwise (`np.array_equal` and `tobytes()` equal). `allow_nan=False` on write; NaN/Infinity rejected on read. Reward values stored in outcomes are floats and round-trip the same way.
- **Equivalence property.** Let `A` run steps `1..N+M` with a scripted, fixed observation sequence. Let `B` run steps `1..N`, `snapshot -> document -> JSON text -> parse -> from_snapshot`, then steps `N+1..N+M`. Required: every action chosen by `select_action` at each step is identical, and the final `snapshot()` of A equals that of B in every field (Q, counts, counters, model, observed-pair order, both generator states). It holds because (a) epsilon is a function of `decay_count`, (b) the generators resume from the exact state, (c) `observed_pairs` order and outcome order are preserved, (d) no hidden state exists (inventory in section 3). For ALL_OUTCOMES, outcome order matters and is preserved.
- **RNG state.** `state` and `inc` (128-bit) as decimal strings, `has_uint32` and `uinteger` as ints; reload by assigning `bit_generator.state`. After restore, `rng.bit_generator.state == saved state` and the next `random()` draws match.
- **Counter invariant** checked on load: `sum(update_counts) == real_steps` (both change only in `learn`). Not enforced (could be falsified by a legal direct `update` call): "unobserved entry equals Q0".
- **Fingerprint** = `"sha256:" + hex(SHA-256(canonical_json(plain(x)).encode("utf-8")))`, with `canonical_json = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)`. `plain(x)`: dataclass -> `{"__type__": ClassName, field: plain(value)...}`; Enum -> its `.value`; tuple/list -> list; int/float/str/bool/None as is; anything else -> `TypeError` (no silent `str()`). Fingerprints cover: `RewardConfig` (incl. nested configs), `DifficultyConfig`, and the mapping = `{"state_order": "angle_slowest_reps_fastest", "n_states", "actions": [Action name at index i for i in range(NUMBER_OF_ACTIONS)]}`. A recipe tag `"fingerprint_recipe": 1` is part of each hashed payload. Tests: equal configs give equal hashes, changing any single field (e.g. one reward weight, one angle level, action order) changes the hash, key order does not matter, 1 vs 1.0 are distinguished only if the types differ (document the behaviour).
- **Checksum** = SHA-256 of `canonical_json(document without "checksum")`. It detects accidental corruption and non-recomputed edits. It is NOT a security mechanism (no secret; someone who edits and recomputes passes). Stated in docs.
- **Edge cases:** n=0 Dyna-Q checkpoint (empty model, empty pairs) round-trips; fresh untrained agent round-trips; ALL_OUTCOMES with many outcomes; terminal outcome with `next_mask=null`; a model with zero-size lists in JSON; ints given as floats (e.g. `3.0`) or bools where ints are required are rejected; unknown extra keys rejected; Q table of wrong shape rejected; huge nested lists capped by `max_bytes`.

## 5. Risks and dependencies
Dependencies:
- QA-002 must close first (it edits `_is_plain_int` annotation in `q_learning.py`); DEV-010 implementation starts afterwards to avoid a concurrent edit of the same file. Re-read `q_learning.py` at start.
- No new dependency (stdlib `json`, `hashlib`, `os`, `tempfile`, `pathlib`, `dataclasses`; NumPy exists).

Risks:
| # | Risk | Mitigation |
|---|------|-----------|
| 1 | Hooks change algorithm behaviour | Additive methods only; full existing suite (1760 tests, incl. n=0 equivalence and recorded results) must pass unchanged; add a test that taking a snapshot does not alter later results |
| 2 | Hidden state missed, so resume differs from continuous run | Inventory in section 3; the equivalence test compares complete `snapshot()` of both runs and every action; reviewer cross-checks the attribute list against `vars(agent)` (test: the set of attribute names equals the documented set, so a future new attribute fails loudly) |
| 3 | Large ints in RNG state lost by other JSON readers | Decimal strings; round-trip test |
| 4 | Silent acceptance of wrong-but-valid-looking file (tampered Q) | Checksum, strict schema, config revalidation, fingerprints; tests flip one value, reorder pairs, change a count |
| 5 | Partial write corrupts the only checkpoint | Temp file in same directory, fsync, `os.replace`; failure-injection test |
| 6 | Windows file-locking on replace; antivirus/OneDrive holds (project lives in OneDrive) | Error surfaced as `CheckpointWriteError`; tests use `tmp_path`; documented |
| 7 | Path traversal or identity leakage through keys | Key regex; no names or timestamps stored; docs say synthetic data only |
| 8 | Runtime checkpoints committed accidentally | Tests use `tmp_path`; no default directory is created by the code; if the Orchestrator later fixes a default (for example `data/checkpoints/`), `.gitignore` needs an entry (Orchestrator owns it) |
| 9 | Fingerprint recipe drift (adding a config field changes all hashes) | Intended: it flags incompatibility explicitly. Documented as a version policy; recipe tag included |
| 10 | Algorithm semantics change later but old files still load | `algorithm_version` check; policy in docs |
| 11 | Scope creep into DEV-011/012 (contexts, sessions, history, reset) | Out of scope list in section 9 |
| 12 | Wall-clock cost of validation for big models | State space is small; ALL_OUTCOMES grows with steps; `max_bytes` cap documented; no performance claim |

## 6. Decisions required (human approval)
No clinical, mathematical-model or new-dependency decision arises. No decision in this task is a human gate; the items below are engineering choices to be decided by the Orchestrator and recorded as Proposed in `docs/DECISIONS.md` (next free ID(s) assigned by the Orchestrator; D-046 is QA-002's).

| # | Decision | Planner recommendation | Status |
|---|----------|------------------------|--------|
| P-1 | Format: JSON, stdlib only, no pickle, no database | As stated | Required by the brief (not a free choice) |
| P-2 | Placement: `backend/persistence/` depending on core/rl/reward; snapshot dataclasses and hooks in `backend/rl` | As in section 4 | Orchestrator, Proposed |
| P-3 | Hook style: `snapshot()` and `from_snapshot()` classmethod (vs. public setters or reading privates) | Snapshot, as it keeps invariants inside the class | Orchestrator, Proposed |
| P-4 | RNG state stored as decimal strings; only PCG64 accepted | As stated | Orchestrator, Proposed |
| P-5 | Fingerprint recipe, checksum (integrity, not security), `algorithm_version` = 1 | As stated | Orchestrator, Proposed |
| P-6 | Schema policy: unknown newer version = error; older version = error until a migration is registered (registry empty in v1); no automatic migration now | As stated | Orchestrator, Proposed |
| P-7 | Checkpoint is self-describing (stores agent config); callers may pass expected configs, mismatch is `CheckpointCompatibilityError` | As stated | Orchestrator, Proposed |
| P-8 | No default checkpoint directory in code; caller supplies it. A later default needs a `.gitignore` entry | As stated | Orchestrator |
| P-9 | Reward and difficulty configs stored as fingerprints only (no readable copy) | As stated; readable copy Deferred | Orchestrator, Proposed |
| P-10 | `delete`/reset API not in DEV-010 (belongs to DEV-011 explicit reset) | As stated | Orchestrator |

Owner awareness (not blocking): a Q-table checkpoint trained against one reward or difficulty configuration is deliberately unloadable under another; transferring knowledge across configurations would be a separate, unapproved research decision.

## 7. Acceptance criteria
- AC-1 `QLearningAgent` and `DynaQAgent` expose `snapshot()` and `from_snapshot()`; snapshots are copies (later learning does not change a taken snapshot) and a snapshot/restore performs no draw and no counter change.
- AC-2 No existing test changes or fails; results of Q-Learning, Dyna-Q (incl. n=0 equals Q-Learning), reward, masking, safety, simulator and seeds are unchanged; no edit inside `learn`, `select_action`, `update`, `plan`, `plan_pair`.
- AC-3 Equivalence, Q-Learning: N+M continuous versus N, save to file, load into a fresh object, M: all chosen actions, Q-table, counts, counters and both RNG states identical (bitwise).
- AC-4 Equivalence, Dyna-Q: as AC-3 plus identical model, observed-pair order and planning RNG state; parametrised over LAST_OBSERVATION and ALL_OUTCOMES, planning_steps 0 and >0, with truncated and terminal steps and masks included.
- AC-5 Round trip: `document -> JSON text -> document` and `save -> load` are lossless for fresh, trained, n=0 and large-outcome agents; loaded agent class matches the stored algorithm.
- AC-6 Missing file: `exists` is False, `load` raises `CheckpointNotFoundError`, `try_load` returns `None`; `try_load` never returns `None` for any other fault; no code path creates a fresh agent.
- AC-7 Corruption: empty file, truncated JSON, non-UTF-8 bytes, NaN/Infinity tokens, duplicate keys, wrong top-level type, oversize file, missing/extra/mistyped keys each raise `CheckpointFormatError` (never a bare `KeyError`, `TypeError`, `JSONDecodeError`).
- AC-8 Tamper: changing one Q value, a count, a counter, a model reward, a pair order or an RNG field without updating the checksum raises `CheckpointFormatError`; recomputing the checksum after a semantic violation (negative count, wrong shape, `sum(counts) != real_steps`, mask length, unknown model_kind, out-of-range next_state, terminal with mask) is still rejected by validation.
- AC-9 Versions: unsupported `schema_version` (older, newer, wrong type, bool) and `algorithm_version` raise `CheckpointVersionError`; unknown `format` or `algorithm` raise `CheckpointFormatError`.
- AC-10 Compatibility: different reward, difficulty or mapping fingerprint, different dimensions, different expected config raise `CheckpointCompatibilityError` naming the mismatching item; never a silent reset or partial load.
- AC-11 Atomicity: injected failure in write or `os.replace` leaves the previous checkpoint byte-identical and no temp file in the directory; temp file is created in the target directory; a successful save leaves exactly one file.
- AC-12 Fingerprints are deterministic, key-order independent, and change on any single field change of reward config, difficulty config or action order.
- AC-13 Key validation rejects path separators, `..`, empty, over-long, non-ASCII keys with `ValueError`; nothing is written outside the directory.
- AC-14 Import direction: `backend.persistence` imports only stdlib, NumPy, core, rl, reward; no other backend package imports it; `backend.rl` still passes the forbidden-import test; no `pickle`, `marshal`, `shelve`, `sqlite3` import in `backend/persistence` (tested by scanning source).
- AC-15 `docs/PERSISTENCE.md` exists and documents format, versions, exclusions, safety, runtime-file policy and database path; decisions recorded as Proposed.
- AC-16 `.venv\Scripts\python.exe -m pytest` fully green (warnings are errors), pyright 0 errors (was 0), `git status` shows no tracked runtime checkpoint files, no commit or push, `learning/CURRENT_STATE.md` names every changed path basename.

## 8. Test strategy
- Fixed seeds, property checks, `tmp_path` only; no network, no sleeps, no files outside `tmp_path`.
- Driver for equivalence tests: a small deterministic scripted environment inside the test (no simulator needed), e.g. a seeded `Generator` separate from agent streams producing `(reward, next_state, terminal, truncated, mask)` tuples, identical for both runs; or reuse `run_episode` pieces only if it does not require simulator state. The driver calls `select_action` then `learn` each step. Use two settings: N=40, M=60 and an edge N=0 (save a fresh agent) plus N=1.
- Equality helper `assert_snapshots_identical(a, b)` in a shared test helper: Q via `tobytes`, counts, counters, pairs order, per-outcome fields (mask included), RNG dicts.
- Hook tests (`test_snapshot.py`): copy semantics, no draws on snapshot or restore, rejection of bad snapshots in `from_snapshot` (each semantic rule), generator helper rejects non-PCG64, attribute-inventory test (`set(vars(agent))` equals the documented names).
- Codec tests: golden document for a tiny deterministic agent (keys, types, version fields) asserted structurally, not as an exact large text; mutation tests built by loading the document dict, changing one field, optionally re-signing the checksum with a test helper, and asserting the exact exception class.
- File tests: atomic failure injection via `monkeypatch` on `os.replace` and on the write step; directory listing before and after; oversize; permission and Windows-lock cases are not simulated.
- Store tests: exists/load/try_load matrix, key validation, overwrite of an older checkpoint, two keys isolated (saving key A leaves key B file unchanged: groundwork for DEV-011).
- Boundary/source-scan tests as in AC-14.
- Regression: run the entire existing suite; a before/after check that the milestone-2 recorded experiment tests are untouched.
- The coupled working-tree test (`learning/CURRENT_STATE.md` basenames) is satisfied before the final full-suite run.

## 9. Deferred (out of scope)
- Interfaces for later phases (described only, not planned):
  - DEV-011 (per-patient learning contexts) will call `store.save/load/try_load` with an opaque synthetic key per patient (the key regex is the only constraint), keep one agent per patient, pass its own `CompatibilityContext`, and implement explicit reset itself. The store guarantees isolation by file (tested for two keys) and holds no simulator data: agents only see integers and boolean masks, so hidden simulator variables cannot enter a checkpoint.
  - DEV-012 (session lifecycle) will call `try_load` at session start (cold start only when it returns `None`, an explicit caller decision), and `save` at session end after the learning update; it must make duplicate-update protection and session records itself. Mid-session crash safety comes from the atomic replace (the file is always the last complete checkpoint). A `schema_version` bump plus a registered migration is the path for adding fields.
- Not in DEV-010: `delete`/reset, per-patient registry, session records, history, progress metrics, readable copy of reward/difficulty configs inside the file, compression, encryption or signing, file locking between processes, database or cloud storage, schema migrations, a CLI, a default checkpoint directory, persistence of simulator or runner streams, `LearningAgent` Protocol changes, changes to `runner.py`.

## 10. Developer handoff prompt
Task ID: DEV-010 (Milestone 3, Phase 4: learning persistence). Role: developer. Start only after the Orchestrator confirms QA-002 is closed (it edits `_is_plain_int` in `backend/rl/q_learning.py`).

Read first: `workflow/tasks/DEV-010/TASK.md`, this PLAN.md (sections 3, 4, 7, 8), the PHASE 4 text in `workflow/tasks/QA-002/TASK.md` appendix, `CLAUDE.md`, `backend/rl/q_learning.py`, `backend/rl/dyna_q.py`, `backend/rl/spaces.py`, `tests/test_package_boundaries.py`, `tests/test_smoke.py`.

Approved: the Milestone 3 brief (PHASE 4 requirements). Everything else in the plan is Proposed: implement it as written, and record the choices P-2 to P-10 in `docs/DECISIONS.md` as Proposed rows (use the IDs the Orchestrator gives you; do not set any to Approved).

Implement, in this order, running the full suite after each step:
1. `backend/rl/snapshot.py`, `snapshot()` and `from_snapshot()` on both agents (additive only; do not edit `learn`, `select_action`, `update`, `plan`, `plan_pair`). Tests `tests/test_snapshot.py`.
2. `backend/persistence/` (`errors`, `fingerprint`, `codec`, `files`, `store`) exactly per the document layout and exception mapping in the plan. Every failure on read maps to one of the `Checkpoint*Error` classes; no bare `KeyError`, `TypeError`, `JSONDecodeError`, `OSError` escapes from `load` or `try_load`.
3. Tests per section 8, including the equivalence tests for BOTH algorithms (file round trip, not just in memory) and all AC-1 to AC-16 checks. Extend `tests/test_package_boundaries.py`.
4. `docs/PERSISTENCE.md`, decision rows, ROADMAP update, `learning/DEVELOPMENT_JOURNAL.md` entry, `learning/CURRENT_STATE.md` (must contain the basename of every path from `git status --porcelain`, including `persistence`, `snapshot.py`, `PERSISTENCE.md`, `.codex`/`AGENTS.md` if they still appear), then `workflow/tasks/DEV-010/IMPLEMENTATION.md` ("Cycle 1").

Hard restrictions: no pickle/marshal/shelve/sqlite3, no new dependency, no database or cloud, no real patient data, no timestamps or identity in checkpoints, no default checkpoint directory in code, tests write only under `tmp_path`, no edits outside the ownership list (`backend/**`, `tests/**` except `tests/review/`, `docs/**`, `learning/CURRENT_STATE.md`, `learning/DEVELOPMENT_JOURNAL.md`, `workflow/tasks/DEV-010/IMPLEMENTATION.md`), do not touch `.gitignore`, `.codex/`, `AGENTS.md`, `workflow/STATUS.md`, `workflow/TASKS.md`. Do not implement per-patient contexts, sessions, reset or migrations. No commit or push. Type hints and docstrings on all public names; no magic numbers (`max_bytes`, regex and versions are named constants); English only; warnings are errors.

Report in IMPLEMENTATION.md: files changed, tests added, full-suite count and result, pyright result (must remain 0 errors), `git status`, deviations from the plan with reasons, open questions, and a statement of which state is excluded from checkpoints and why.

## 11. Reviewer handoff prompt
Task ID: DEV-010. Role: reviewer. Independent verification; write only `tests/review/**` and `workflow/tasks/DEV-010/REVIEW.md` ("Cycle N" sections, keep earlier findings). Do not edit production code or the developer's tests.

Inputs: TASK.md, PLAN.md (sections 3, 4, 7), IMPLEMENTATION.md, the diff (`git status`, `git diff`), PHASE 4 text in the QA-002 TASK appendix, `backend/rl/q_learning.py`, `backend/rl/dyna_q.py`, `backend/persistence/**`, `docs/PERSISTENCE.md`.

Verify independently, with your own tests in `tests/review/test_dev010_independent.py` (not copies of the developer's tests):
1. State inventory: list every attribute of both agents yourself (`vars(agent)`) and confirm each is persisted or explicitly documented as excluded. Look for any missed state (for example a generator held elsewhere, or derived values stored that could go stale).
2. Equivalence with your own scripted driver and different seeds and sizes (include N=0, N=1, a restore at a point where ALL_OUTCOMES has repeated outcomes for one pair, and terminal and truncated steps); compare actions and full state; also run two consecutive save/load cycles (N, save, load, K, save, load, M) against the continuous run.
3. Algorithm behaviour unchanged: diff of `learn`, `select_action`, `update`, `plan`, `plan_pair` bodies against HEAD shows no change; milestone-2 results and n=0 equals Q-Learning still hold.
4. Failure modes, each expecting the specific exception class: missing, empty, truncated, non-UTF-8, NaN token, duplicate key, wrong types, extra keys, wrong shapes, bool/float where int is required, negative counts, inconsistent counters, out-of-range indices, bad masks, unknown model_kind, bad RNG state, newer/older/bool schema_version, wrong algorithm_version, each fingerprint mismatch, expected-config mismatch, tampered value with stale checksum and with re-signed checksum.
5. No silent reset: confirm there is no code path where `load` or `try_load` returns a fresh agent after any fault other than a missing file for `try_load`.
6. Atomic write: failure injection leaves the old file intact and no temp files; temp file is in the same directory; key traversal attempts cannot write outside the directory.
7. Safety and hygiene: no pickle/marshal/shelve/sqlite3, no new dependency, no files outside `tmp_path` created by tests (`git status` clean of runtime files), import direction rules hold, no personal paths or timestamps in the format, `docs/PERSISTENCE.md` matches the code (field names, versions, exclusions), decisions recorded as Proposed only.
8. Run `.venv/Scripts/python.exe -m pytest` (full) and the pyright command used in QA-001; report counts. Check `learning/CURRENT_STATE.md` coupling.

Verdict: `APPROVED`, `CHANGES_REQUIRED` (list each finding with file, evidence and the AC it breaks) or `BLOCKED`. At most two correction cycles.
