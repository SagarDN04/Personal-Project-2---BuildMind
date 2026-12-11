"""BuildMind API package."""

from __future__ import annotations

import sys
from pathlib import Path

for _pkg in ("geometry", "quantity", "costing", "exporters", "scheduling"):
    _pkg_dir = Path(__file__).resolve().parents[3] / "packages" / _pkg
    if _pkg_dir.exists() and str(_pkg_dir) not in sys.path:
        sys.path.insert(0, str(_pkg_dir))
