"""Core domain types and configuration shared across the backend.

Modules:

- `difficulty`: Model A state (`DifficultyState`), configuration (`DifficultyConfig`)
  and the SIMULATION-ONLY example configuration.
- `actions`: the seven difficulty actions.
- `transitions`: deterministic difficulty transition and action validity.

Must not depend on reinforcement learning, safety, simulation, computer vision,
API or storage code.
"""
