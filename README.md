# Python Telegram Audit Bot

![Logo del proyecto](docs/assets/logo.svg)

Bot de Telegram para auditar tablas PostgreSQL, resumir actividad reciente y enviar reportes Excel con una vista operativa de la base de datos.

## Problema que resuelve

Cuando la auditoria de una base crece, revisar manualmente tablas, usuarios y movimientos recientes se vuelve lento. Este proyecto centraliza esa consulta y la entrega por Telegram en dos formatos:

- un resumen de texto para lectura rapida;
- un archivo Excel con el detalle completo de tablas, usuarios, operaciones y estadisticas.

## Caracteristicas

- Consulta tablas de usuario excluyendo esquemas internos.
- Combina datos de `auditoria.auditoria` con estadisticas de `pg_stat_user_tables`.
- Genera un resumen legible desde el comando `/status`.
- Exporta un Excel con formato para revision operativa.
- Ejecuta una carga inicial tipo snapshot para registrar el estado base.
- Programa un reporte automatico mensual al chat administrador.
- Soporta ejecucion directa por consola o en segundo plano sobre Windows.

## Tecnologias utilizadas

- Python 3.11+
- `python-telegram-bot`
- PostgreSQL
- `psycopg2-binary`
- `pandas`
- `openpyxl`
- `python-dotenv`

## Arquitectura / Flujo

```mermaid
flowchart LR
    A[Usuario de Telegram] -->|/status| B[Bot de Auditoria]
    B --> C[Consulta PostgreSQL]
    C --> D[Auditoria existente]
    C --> E[Estadisticas pg_stat_user_tables]
    D --> F[DataFrame consolidado]
    E --> F
    F --> G[Mensaje resumen]
    F --> H[Excel formateado]
    G --> A
    H --> A
    I[Job mensual] --> B
```

## Capturas de pantalla

![Vista ilustrativa del bot](docs/assets/bot-preview.svg)

La imagen anterior es una maqueta para presentar el repositorio. Cuando quieras, podes reemplazarla por capturas reales del chat y del Excel generado.

## Estructura del proyecto

```text
.
├── bot.py
├── config.py
├── telegram_audit_bot.py
├── check_func.py
├── check_owner.py
├── check_perms.py
├── instalar_dependencias_vm.py
├── instalar_todo_vm.bat
├── iniciar_bot_oculto.vbs
├── requirements.txt
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
└── docs/
    └── assets/
        ├── bot-preview.svg
        └── logo.svg
```

## Instalacion

1. Clona el repositorio.
2. Crea un entorno virtual.
3. Instala dependencias.

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

En Windows tambien podes usar:

```bat
instalar_todo_vm.bat
```

## Configuracion

1. Copia `.env.example` como `.env`.
2. Completa tus credenciales de Telegram y PostgreSQL.

```env
TELEGRAM_TOKEN=tu_token
CHAT_ID_ADMIN=tu_chat_id
DB_HOST=127.0.0.1
DB_PORT=5432
DB_NAME=tu_base
DB_USER=tu_usuario
DB_PASSWORD=tu_password
```

El proyecto ya no incluye credenciales hardcodeadas, asi que esta listo para publicarse de forma segura.

## Uso

Ejecutar en consola:

```bash
python telegram_audit_bot.py
```

Alias minimo:

```bash
python bot.py
```

En Windows, ejecucion oculta:

```bat
iniciar_bot_oculto.vbs
```

Comandos disponibles:

- `/start`: muestra la bienvenida y el comportamiento general del bot.
- `/status`: envia un resumen de auditoria y el Excel completo.

## Scripts auxiliares

- `check_func.py`: consulta el owner y el codigo de la funcion `fn_auditar_cambios`.
- `check_owner.py`: consulta el owner de la funcion.
- `check_perms.py`: revisa permisos y configuracion de seguridad vinculada a auditoria.

## Roadmap

- Agregar pruebas unitarias para el formateo y la construccion del reporte.
- Separar consultas SQL en modulos dedicados.
- Incorporar logs estructurados y manejo de errores mas detallado.
- Permitir filtros por esquema, tabla o rango de fechas desde Telegram.
- Agregar Docker y despliegue automatizado.

## Autor y contacto

**Autor:** Tobias Godoy

Si queres, en GitHub podes completar esta seccion con:

- LinkedIn
- Email profesional
- Portafolio

## Recomendaciones para GitHub

- **Nombre del repositorio sugerido:** `python-telegram-audit-bot`
- **Descripcion corta sugerida:** `Telegram bot that audits PostgreSQL tables and sends Excel reports with operational insights.`
- **Topics sugeridos:** `python`, `telegram-bot`, `postgresql`, `audit`, `monitoring`, `excel-report`, `openpyxl`

## Licencia

Distribuido bajo licencia MIT. Ver `LICENSE`.
