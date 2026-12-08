"""Smoke tests: verify the environment and that the package skeleton imports.

These tests check infrastructure only. They contain no algorithmic behaviour.
"""

import importlib
import sys

import pytest

BACKEND_MODULES = [
    "backend",
    "backend.core",
    "backend.rl",
    "backend.safety",
    "backend.simulation",
]


def test_python_version_is_3_11() -> None:
    assert sys.version_info[:2] == (3, 11)


def test_numpy_is_available() -> None:
    import numpy as np

    assert np.zeros(3).shape == (3,)


@pytest.mark.parametrize("module_name", BACKEND_MODULES)
def test_backend_package_imports(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module.__doc__, f"{module_name} should document its responsibility"


def test_backend_exposes_version() -> None:
    import backend

    assert isinstance(backend.__version__, str)


def test_rl_package_has_no_forbidden_dependencies() -> None:
    """The RL package must not pull in CV, web, database or frontend libraries."""
    forbidden = ("mediapipe", "cv2", "fastapi", "starlette", "sqlalchemy")
    for name in forbidden:
        sys.modules.pop(name, None)
    importlib.reload(importlib.import_module("backend.rl"))
    loaded = [name for name in forbidden if name in sys.modules]
    assert not loaded, f"backend.rl imported forbidden modules: {loaded}"
