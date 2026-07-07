import subprocess
import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
REQUIREMENTS_FILE = BASE_DIR / "requirements.txt"


def run(cmd):
    print(f"\n>> Ejecutando: {' '.join(cmd)}")
    subprocess.check_call(cmd)


def main():
    if not REQUIREMENTS_FILE.exists():
        print(f"No se encontro {REQUIREMENTS_FILE.name} en {BASE_DIR}")
        sys.exit(1)

    print("Instalando dependencias del proyecto...")
    run([sys.executable, "-m", "pip", "install", "--upgrade", "pip"])
    run([sys.executable, "-m", "pip", "install", "--upgrade", "setuptools", "wheel"])
    run([sys.executable, "-m", "pip", "install", "-r", str(REQUIREMENTS_FILE)])

    print("\nVerificando imports principales...")
    modules = [
        ("psycopg2", "psycopg2"),
        ("pandas", "pandas"),
        ("openpyxl", "openpyxl"),
        ("telegram", "python-telegram-bot"),
        ("gspread", "gspread"),
        ("google.oauth2.service_account", "google-auth"),
        ("requests", "requests"),
        ("dotenv", "python-dotenv"),
    ]

    failed = []
    for module_name, package_name in modules:
        try:
            __import__(module_name)
            print(f"[OK] {module_name}")
        except Exception as exc:
            failed.append((module_name, package_name, str(exc)))
            print(f"[ERROR] {module_name}: {exc}")

    if failed:
        print("\nAlgunas verificaciones fallaron:")
        for module_name, package_name, error in failed:
            print(f"- {module_name} ({package_name}): {error}")
        sys.exit(1)

    print("\nDependencias instaladas correctamente.")
    print(f"Archivo usado: {REQUIREMENTS_FILE}")
    print(f"Para ejecutar el bot: {sys.executable} telegram_audit_bot.py")


if __name__ == "__main__":
    main()
