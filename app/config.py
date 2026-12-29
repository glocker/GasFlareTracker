import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

FIRMS_MAP_KEY = os.environ.get("FIRMS_MAP_KEY", "")


def database_url() -> str:
    return os.environ["DATABASE_URL"]
