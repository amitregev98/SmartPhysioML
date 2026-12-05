"""Reinforcement learning components (MDP, tabular Q-Learning, Dyna-Q).

Modules so far:

- `spaces`: integer indexing of states and actions (for the Q-table) and action masks.
- `episode`: outcome and terminal/truncated semantics of one decision step.
- `q_learning`: tabular Q-Learning agent (integers and boolean masks only; stdlib and NumPy).

- `dyna_q`: Dyna-Q agent (Q-Learning plus planning with a last-observation or all-outcomes model).

This package must remain independent of MediaPipe, FastAPI, databases, any frontend
framework, and (D-035) of `backend.safety` and `backend.training`.
"""
