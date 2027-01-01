import os
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:///./companybrain.db"
)

SECRET_KEY = os.getenv("SECRET_KEY", "").strip()
if (len(SECRET_KEY.encode()) < 32 or len(set(SECRET_KEY)) < 12
        or SECRET_KEY.startswith("REPLACE_WITH_")):
    raise RuntimeError("Set SECRET_KEY to a random secret of at least 32 bytes")

ALGORITHM = os.getenv(
    "ALGORITHM",
    "HS256"
)
if ALGORITHM != "HS256":
    raise RuntimeError("Only HS256 is supported")

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60)
)

AI_SERVICE_URL = os.getenv(
    "AI_SERVICE_URL",
    "http://localhost:8001"
)
