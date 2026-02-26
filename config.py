"""
Configuración centralizada del proyecto FILO.
Lee variables de entorno desde .env usando python-dotenv.
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Configuración base del proyecto."""

    # Flask
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-cambiar-en-produccion")
    DEBUG = os.getenv("DEBUG", "True").lower() in ("true", "1", "yes")

    # Servidor
    HOST = os.getenv("HOST", "127.0.0.1")
    PORT = int(os.getenv("PORT", 5057))

    # Base de datos
    DATABASE_PATH = os.getenv("DATABASE_PATH", "filo.db")

    # Google Sheets (Fase 3)
    GOOGLE_CREDENTIALS_PATH = os.getenv("GOOGLE_CREDENTIALS_PATH", "credentials/service_account.json")
    GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "")

    # Google Calendar (Fase 3)
    GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "")

    # WhatsApp (Fase 3)
    WHATSAPP_API_URL = os.getenv("WHATSAPP_API_URL", "")
    WHATSAPP_TOKEN = os.getenv("WHATSAPP_TOKEN", "")

    # Admin seed
    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "filo2026")

    # Uploads
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "img", "barberos")
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5MB

    # Google Calendar
    GOOGLE_SERVICE_ACCOUNT_FILE = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE", "credentials/google_service_account.json")
    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "")

    # Negocio
    HORA_INICIO = int(os.getenv("HORA_INICIO", 9))
    HORA_FIN = int(os.getenv("HORA_FIN", 19))
    INTERVALO_MINUTOS = int(os.getenv("INTERVALO_MINUTOS", 30))