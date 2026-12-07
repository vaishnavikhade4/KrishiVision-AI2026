import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Safely load .env with or without python-dotenv
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, ".env"))
except ImportError:
    env_file = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_file):
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("'\"")
                    if key not in os.environ:
                        os.environ[key] = val

IS_VERCEL = bool(os.getenv("VERCEL"))
DEFAULT_DB_PATH = "/tmp/database.db" if IS_VERCEL else os.path.join(BASE_DIR, "database.db")
DEFAULT_UPLOAD_DIR = "/tmp/uploads" if IS_VERCEL else os.path.join(BASE_DIR, "static", "uploads")


def _normalize_db_uri(uri):
    if uri.startswith("postgres://"):
        return "postgresql+pg8000://" + uri[len("postgres://"):]
    if uri.startswith("postgresql://"):
        return "postgresql+pg8000://" + uri[len("postgresql://"):]
    return uri


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "krishimitra_secure_session_key_2026_hackathon")
    SQLALCHEMY_DATABASE_URI = _normalize_db_uri(
        os.getenv("DATABASE_URI", "sqlite:///" + DEFAULT_DB_PATH)
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Model configuration
    MODEL_PATH = os.path.join(BASE_DIR, "models", "plant_disease_model.keras")
    
    # Weather & External APIs
    WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "")
    DATA_GOV_IN_API_KEY = os.getenv("DATA_GOV_IN_API_KEY", "")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    
    # Upload settings
    UPLOAD_FOLDER = DEFAULT_UPLOAD_DIR
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB max upload
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Session & Cookie Security
    TEMPLATES_AUTO_RELOAD = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = IS_VERCEL
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_SECURE = IS_VERCEL
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
