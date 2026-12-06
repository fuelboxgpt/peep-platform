"""GD-01 spike tests: make the repository root importable so that ``spikes.gd01`` resolves under plain ``pytest``."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
