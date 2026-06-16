from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import run_fetch


if __name__ == "__main__":
    result = run_fetch(force=True)
    print(result)
    raise SystemExit(0 if result.get("ok") else 1)
