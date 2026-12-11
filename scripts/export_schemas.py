"""Export authoritative JSON Schema from Pydantic v2 ProjectModel."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))

from buildmind.schema import ProjectModel  # noqa: E402


def main() -> None:
    schema = ProjectModel.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    target = ROOT / "packages" / "schema" / "project.schema.json"
    target.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Exported {target.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
