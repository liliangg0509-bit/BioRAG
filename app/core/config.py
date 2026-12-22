"""Runtime paths live outside the tracked application."""

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT / ".env", override=False)
FRONTEND = PROJECT / "frontend"
ROOT = Path(os.getenv("BIO_KB") or PROJECT / "private").expanduser().resolve()
RUN = Path(os.getenv("BIO_RUN") or PROJECT / ".run").expanduser().resolve()
DEMO = not os.getenv("BIO_KB")
OFFLINE = not (os.getenv("BIORAG_API_KEY") or os.getenv("BIORAG_KEY_FILE"))
MODEL = os.getenv("BIORAG_MODEL", "deepseek-v4-1-flash-261017")
URL = os.getenv("BIORAG_URL", "https://ark.cn-beijing.volces.com/api/v3/chat/completions")


def api_key():
    if OFFLINE:
        raise RuntimeError("Configure BIORAG_API_KEY first")
    return (
        os.getenv("BIORAG_API_KEY")
        or Path(os.environ["BIORAG_KEY_FILE"]).expanduser().read_text().strip()
    )
