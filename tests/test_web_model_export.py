"""The web app's generated Model A file must match the backend configuration."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_exporter():
    spec = importlib.util.spec_from_file_location("export_web_model", ROOT / "scripts" / "export_web_model.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_generated_web_model_is_up_to_date() -> None:
    exporter = _load_exporter()
    expected = exporter.render(exporter.build_model())
    actual = (ROOT / "docs" / "js" / "model" / "model_a.js").read_text(encoding="utf-8")
    assert actual == expected, "docs/js/model/model_a.js is stale: run python scripts/export_web_model.py"


def test_exported_model_matches_model_a_shape() -> None:
    model = _load_exporter().build_model()
    assert len(model["actions"]) == 7
    assert [a["index"] for a in model["actions"]] == list(range(7))
    sizes = (len(model["targetAnglesDeg"]), len(model["targetZoneTolerancesDeg"]), len(model["repetitionCounts"]))
    assert all(n >= 1 for n in sizes)
    for dimension, level in model["initialLevels"].items():
        assert dimension in model["dimensions"]
        assert 0 <= level < sizes[model["dimensions"].index(dimension)]


def test_golden_reference_cases_are_up_to_date() -> None:
    exporter = _load_exporter()
    expected = exporter.render_golden(exporter.build_golden())
    actual = (ROOT / "docs" / "tests" / "golden" / "model_a_golden.json").read_text(encoding="utf-8")
    assert actual == expected, "docs/tests/golden/model_a_golden.json is stale: run python scripts/export_web_model.py"
