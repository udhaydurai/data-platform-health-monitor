import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATABASE_DIR = BASE_DIR / "data"
DATABASE_DIR.mkdir(exist_ok=True)
DATABASE_URL = f"sqlite+aiosqlite:///{DATABASE_DIR / 'platform_health.db'}"
SYNC_DATABASE_URL = f"sqlite:///{DATABASE_DIR / 'platform_health.db'}"

API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))

SIMULATOR_INTERVAL_SECONDS = int(os.getenv("SIMULATOR_INTERVAL", "5"))
HEALING_CHECK_INTERVAL_SECONDS = int(os.getenv("HEALING_INTERVAL", "10"))
