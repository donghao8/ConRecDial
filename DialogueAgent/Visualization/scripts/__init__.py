"""Shared locations for the local DialogueAgent viewer."""

from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parent
RUN = ROOT / "V212" / "Harness" / "runs" / "full"
