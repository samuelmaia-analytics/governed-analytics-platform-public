from __future__ import annotations

import os
import pathlib
import sys

# Always overrides a real key, so tests never use it.
os.environ["GAP_PSEUDONYMIZATION_KEY"] = "synthetic-test-key-not-a-secret-000"

ROOT_DIR = pathlib.Path(__file__).resolve().parent.parent

if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
