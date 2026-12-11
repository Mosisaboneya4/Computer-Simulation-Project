"""Write the baseline configuration snapshot used by the report and dashboard."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from terminal.config import default_alexandria, taranto_verification  # noqa: E402


def main() -> None:
    out_dir = ROOT / "config"
    out_dir.mkdir(parents=True, exist_ok=True)
    default_alexandria().dump_yaml(out_dir / "baseline.yaml")
    taranto_verification().dump_yaml(out_dir / "taranto_verification.yaml")
    print("Wrote config/baseline.yaml and config/taranto_verification.yaml")


if __name__ == "__main__":
    main()
