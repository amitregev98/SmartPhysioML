"""Safety constraints that have the final say over any action the agent proposes.

- Independent of the learning agent: this package imports only `backend.core`
  and never any reinforcement learning code (CLAUDE.md section 3, D-010, D-026).
- SIMULATION-ONLY: the specification defines no safety layer (finding F-12), so
  every rule here is an example for simulation. No clinical values are included;
  clinical limits are TBD, requires validation.

Modules:

- `constraints`: `SafetyContext`, the `SafetyConstraint` protocol and the example
  `LevelRangeConstraint`.
- `gate`: `SafetyGate`, which combines the constraints and reviews a proposed action.
"""
