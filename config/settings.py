"""Central application settings. Secrets are read from environment only."""
from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

@dataclass(frozen=True)
class Settings:
    app_name: str = "Stock Intelligence Platform"
    version: str = "1.0.0"
    host: str = os.getenv("SIP_HOST", "127.0.0.1")
    port: int = int(os.getenv("SIP_PORT", "5000"))
    debug: bool = os.getenv("SIP_DEBUG", "0") == "1"
    data_dir: Path = BASE_DIR / "storage" / "data"
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY")

settings = Settings()
