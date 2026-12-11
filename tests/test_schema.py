"""Schema contract tests validating Pydantic, JSON Schema, and shared fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from buildmind.schema import ProjectModel

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_FILE = ROOT / "packages" / "schema" / "project.schema.json"
SAMPLES_DIR = ROOT / "data" / "samples"


def test_exported_json_schema_matches_pydantic() -> None:
    expected = ProjectModel.model_json_schema()
    expected["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    actual = json.loads(SCHEMA_FILE.read_text("utf-8"))
    assert actual == expected


def test_golden_fixture_passes_pydantic_and_jsonschema() -> None:
    golden = json.loads((SAMPLES_DIR / "golden.json").read_text("utf-8"))
    schema = json.loads(SCHEMA_FILE.read_text("utf-8"))
    jsonschema.validate(instance=golden, schema=schema)
    model = ProjectModel.model_validate(golden)
    assert model.schemaVersion == "1.0.0"
    assert model.region.city == "Kolhapur"
    assert model.region.currency == "INR"


def test_invalid_fixture_rejected_by_pydantic_and_jsonschema() -> None:
    invalid = json.loads((SAMPLES_DIR / "invalid.json").read_text("utf-8"))
    schema = json.loads(SCHEMA_FILE.read_text("utf-8"))
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(instance=invalid, schema=schema)
    with pytest.raises(ValidationError):
        ProjectModel.model_validate(invalid)
