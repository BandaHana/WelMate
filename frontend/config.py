"""Shared frontend connection settings."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
API_BASE_URL = os.getenv("API_BASE_URL", f"http://127.0.0.1:{os.getenv('API_PORT', '8000')}").rstrip("/")


def api_url(module: str) -> str:
    return f"{API_BASE_URL}/api/v1/{module}"
