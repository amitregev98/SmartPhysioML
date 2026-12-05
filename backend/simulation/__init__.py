"""Simulated patients for developing and evaluating the adaptive algorithm.

SIMULATION-ONLY. Simulation parameters are engineering assumptions, not clinically
approved settings.

Modules:

- `profiles`: latent parameters of six synthetic patient profiles.
- `patient`: `SyntheticPatient`, which turns physical exercise settings into observed
  performance (accuracy, movement quality, time, completion) plus a separate latent
  snapshot (fatigue, session capacity).

Rule against circular validation: performance is generated only from latent patient
parameters versus physical demand. This package contains no reward, no policy and no
"optimal" difficulty, and it must not import `backend.rl` or `backend.safety`.
"""
