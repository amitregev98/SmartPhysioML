"""Adaptive Shoulder Rehabilitation backend package.

The backend is independent of any frontend framework. Subpackages:

- ``backend.core``: shared domain types and configuration (no RL, CV or I/O logic).
- ``backend.rl``: reinforcement learning (MDP, Q-Learning, Dyna-Q). Must not depend
  on MediaPipe, web frameworks, databases or frontend code.
- ``backend.simulation``: simulated patients for developing and evaluating the
  adaptive algorithm before real camera input is integrated.
"""

__version__ = "0.1.0"
