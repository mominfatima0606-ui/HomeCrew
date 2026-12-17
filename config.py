import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "helperhub-dev-secret-key-change-in-prod")
    DATABASE_DIR = BASE_DIR / "database"
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{DATABASE_DIR / 'helperhub.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = BASE_DIR / "uploads"
    INVOICE_FOLDER = BASE_DIR / "invoices"
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024  # 10 MB max upload size

    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
    ALLOWED_DOC_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "pdf"}

    # External integration flags (clearly detected for demo vs live modes)
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
    OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "").strip()
    RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
    RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
    SMTP_HOST = os.environ.get("SMTP_HOST", "").strip()
    SMTP_PORT = int(os.environ.get("SMTP_PORT", "587") or 587)
    SMTP_USER = os.environ.get("SMTP_USER", "").strip()
    SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "").strip()

    @classmethod
    def ensure_directories(cls):
        for path in [
            cls.DATABASE_DIR,
            cls.INVOICE_FOLDER,
            cls.UPLOAD_FOLDER / "profiles",
            cls.UPLOAD_FOLDER / "documents",
            cls.UPLOAD_FOLDER / "problems",
            cls.UPLOAD_FOLDER / "chat",
            cls.UPLOAD_FOLDER / "reviews",
            cls.UPLOAD_FOLDER / "qrcodes",
        ]:
            path.mkdir(parents=True, exist_ok=True)
