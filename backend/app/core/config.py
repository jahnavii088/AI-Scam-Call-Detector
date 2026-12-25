import os
import re
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
ROOT = Path(os.getenv("DATA_DIR", ".local"))
ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
PROD = os.getenv("ENV") == "production"
SECRET = os.getenv("JWT_SECRET_KEY", "")
if len(SECRET) < 32:
    raise RuntimeError("Configure a random JWT_SECRET_KEY of at least 32 characters")
NAME = os.getenv("MONGODB_DB_NAME", "callsentry")
if not re.fullmatch("[a-zA-Z0-9_-]{1,63}", NAME) or NAME in {
    "admin",
    "local",
    "config",
}:
    raise RuntimeError("Invalid application database name")
if PROD and not os.getenv("S3_BUCKET"):
    raise RuntimeError("Production requires S3_BUCKET")
