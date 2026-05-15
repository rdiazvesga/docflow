"""
Configuración centralizada de DocFlow.
Lee variables de entorno desde .env
"""
import os
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

# ── OpenAI ────────────────────────────────────────────
OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL      = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_MAX_TOKENS = int(os.getenv("OPENAI_MAX_TOKENS", "2000"))

# ── Base de datos ─────────────────────────────────────
DB_CONFIG = {
    "host":     os.getenv("DB_HOST",     "localhost"),
    "port":     int(os.getenv("DB_PORT", "5432")),
    "database": os.getenv("DB_NAME",     "docflow"),
    "user":     os.getenv("DB_USER",     "postgres"),
    "password": os.getenv("DB_PASSWORD", ""),
}
DB_URL = (
    f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
)

# ── API ───────────────────────────────────────────────
API_HOST  = os.getenv("API_HOST",  "0.0.0.0")
API_PORT  = int(os.getenv("API_PORT", "8000"))
API_DEBUG = os.getenv("API_DEBUG", "True") == "True"

# ── Dashboard ─────────────────────────────────────────
DASH_HOST = os.getenv("DASH_HOST", "localhost")
DASH_PORT = int(os.getenv("DASH_PORT", "8050"))

# ── Rutas ─────────────────────────────────────────────
UPLOAD_DIR  = Path(os.getenv("UPLOAD_DIR",  str(ROOT_DIR / "uploads")))
CLIENTS_DIR = Path(os.getenv("CLIENTS_DIR", str(ROOT_DIR / "clients")))

# Crear directorio de uploads si no existe
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)