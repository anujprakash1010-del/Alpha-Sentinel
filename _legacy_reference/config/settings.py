"""Application settings. Secrets are read from the environment only."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = "Stock Intelligence Platform"
    version: str = "1.0.0-phase1"
    host: str = "127.0.0.1"
    port: int = 5000
    debug: bool = False
    gemini_api_key: str | None = os.getenv("GEMINI_API_KEY")


settings = Settings(
    host=os.getenv("SIP_HOST", "127.0.0.1"),
    port=int(os.getenv("SIP_PORT", "5000")),
    debug=os.getenv("SIP_DEBUG", "0") == "1",
)
