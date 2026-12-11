"""Common metadata and path-safe filename helpers for BuildMind exporters."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

EXPORTER_VERSION = "3.0.0"


def sanitize_filename(project_name: str, revision: int, suffix: str, ext: str) -> str:
    """Prevent path traversal and produce safe downloadable filenames."""
    base = (
        re.sub(r"[^a-zA-Z0-9_-]+", "-", (project_name or "buildmind").strip())
        .strip("-")
        .lower()
    )
    if not base:
        base = "buildmind-project"
    clean_ext = re.sub(r"[^a-zA-Z0-9]+", "", ext.lower())
    clean_sfx = re.sub(r"[^a-zA-Z0-9_-]+", "-", suffix.lower()).strip("-")
    return f"{base}-rev{revision}-{clean_sfx}.{clean_ext}"


@dataclass
class ExportArtifact:
    file_name: str
    mime_type: str
    export_format: str
    data: bytes
    generation_ms: int = 0
    generated_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    unsupported_notes: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
