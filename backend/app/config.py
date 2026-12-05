"""Runtime configuration, read from environment / backend/.env."""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

load_dotenv(BACKEND_DIR / ".env")

GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL: str = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_TIMEOUT: float = float(os.getenv("GEMINI_TIMEOUT", "25"))
SEED: int = int(os.getenv("SEED", "42"))

DATASET_CSV = DATA_DIR / "credit_g.csv"
DB_PATH = DATA_DIR / "trustchain.db"

HISTORY_SIZE = 700  # rows used to train the actuarial prior; the rest form the live docket
