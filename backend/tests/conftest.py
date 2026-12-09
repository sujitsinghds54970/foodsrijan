import os
import sys
from pathlib import Path

os.environ.setdefault(
    "SECRET_KEY",
    "foodsrijan-tests-only-secret-key-not-for-deployments-123456",
)

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
