import os
from typing import Any, Dict
from pathlib import Path

from dotenv import load_dotenv


load_dotenv(Path(__file__).resolve().parent / ".env")


def _get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(
            f"Falta la variable de entorno obligatoria: {name}. "
            "Revisa el archivo .env.example para configurarla."
        )
    return value


def load_db_config() -> Dict[str, Any]:
    return {
        "host": _get_required_env("DB_HOST"),
        "user": _get_required_env("DB_USER"),
        "password": _get_required_env("DB_PASSWORD"),
        "database": _get_required_env("DB_NAME"),
        "port": int(os.getenv("DB_PORT", "5432")),
    }


def load_bot_config() -> Dict[str, Any]:
    return {
        "telegram_token": _get_required_env("TELEGRAM_TOKEN"),
        "chat_id_admin": int(_get_required_env("CHAT_ID_ADMIN")),
    }
