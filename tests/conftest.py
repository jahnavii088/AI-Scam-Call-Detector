import os
import secrets
import tempfile

from dotenv import load_dotenv

load_dotenv()
if not os.getenv("TEST_MONGODB_URI"):
    raise RuntimeError(
        "Configure TEST_MONGODB_URI for the isolated callsentry_test database"
    )
os.environ.update(
    DATA_DIR=tempfile.mkdtemp(),
    WHISPER_MODEL=os.getenv("TEST_MODEL", "tiny"),
    ENV="test",
    GOOGLE_CLIENT_ID="",
    GOOGLE_CLIENT_SECRET="",
    OPENAI_API_KEY="",
    REDIS_URL="",
    S3_BUCKET="",
    MONGODB_DB_NAME="callsentry_test",
    MONGODB_URI=os.environ["TEST_MONGODB_URI"],
    JWT_SECRET_KEY=secrets.token_hex(40),
)
