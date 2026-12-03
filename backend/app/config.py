"""Runtime settings loaded from the environment and backend/.env."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_ROOT / ".env")

# CrewAI telemetry should not block a local run when the network is restricted.
os.environ.setdefault("CREWAI_DISABLE_TELEMETRY", "true")
os.environ.setdefault("OTEL_SDK_DISABLED", "true")


def _flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    def __init__(self) -> None:
        self.openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
        self.serper_api_key = os.getenv("SERPER_API_KEY", "").strip()
        model = os.getenv("OPENAI_MODEL", "openai/gpt-4o-mini").strip() or "openai/gpt-4o-mini"
        if "/" not in model:
            model = f"openai/{model}"
        self.openai_model = model
        self.force_dry_run = _flag("DRY_RUN")
        self.data_dir = BACKEND_ROOT / "data" / "runs"
        self.cors_origin_regex = r"http://(localhost|127\.0\.0\.1)(:\d+)?"

    @property
    def live_ready(self) -> bool:
        return bool(self.openai_api_key and self.serper_api_key) and not self.force_dry_run


settings = Settings()
