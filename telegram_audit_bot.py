import asyncio
import io
import logging
from datetime import date, datetime

import pandas as pd
import psycopg2
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from config import load_bot_config, load_db_config

DB_CONFIG = {}
CHAT_ID_ADMIN = 0

# Configurar logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)
logging.getLogger("telegram").setLevel(logging.WARNING)
logging.getLogger("telegram.ext").setLevel(logging.WARNING)


def configure_windows_event_loop():
    """Evitar errores IOCP/event loop en algunas instalaciones de Windows."""
    try:
        if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    except Exception as exc:
        logger.warning("No se pudo ajustar la event loop policy de Windows: %s", exc)


def _format_audit_period(value):
    if value is None or pd.isna(value):
        return None

    if isinstance(value, datetime):
        return value.strftime("%Y/%m/%d - %H:%M")

    if isinstance(value, date):
        return value.strftime("%Y/%m/%d - %H:%M")

    if isinstance(value, str):
        return value

    return str(value)


def _format_stat_timestamp(value):
    if value is None or pd.isna(value):
        return None

    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")

    return str(value)


def _parse_fecha_mod_sql(field_name):
    return f"""
        CASE
            WHEN {field_name} ~ '^[0-9]{{4}}/[0-9]{{2}}/[0-9]{{2}} - [0-9]{{2}}:[0-9]{{2}}$'
            THEN TO_TIMESTAMP({field_name}, 'YYYY/MM/DD - HH24:MI')
            WHEN {field_name} ~ '^[0-9]{{2}}/[0-9]{{4}}$'
            THEN TO_TIMESTAMP('01/' || {field_name} || ' 00:00', 'DD/MM/YYYY HH24:MI')
            ELSE NULL
        END
    """


def get_audit_data():
    """Obtener una vista inicial de toda la base y combinarla con auditoria."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        query = """
        WITH all_tables AS (
            SELECT table_schema AS esquema, table_name AS nombre_tabla
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE'
              AND table_schema NOT IN ('pg_catalog', 'information_schema', 'auditoria')
        ),
        audit_by_table AS (
            SELECT
                esquema,
                nombre_tabla,
                STRING_AGG(DISTINCT usuario_db, ', ' ORDER BY usuario_db) AS usuarios_audit,
                STRING_AGG(DISTINCT tipo_operacion, ', ' ORDER BY tipo_operacion) AS operaciones_audit,
                MAX(
                    CASE
                        WHEN fecha_mod ~ '^[0-9]{4}/[0-9]{2}/[0-9]{2} - [0-9]{2}:[0-9]{2}$'
                        THEN TO_TIMESTAMP(fecha_mod, 'YYYY/MM/DD - HH24:MI')
                        WHEN fecha_mod ~ '^[0-9]{2}/[0-9]{4}$'
                        THEN TO_TIMESTAMP('01/' || fecha_mod || ' 00:00', 'DD/MM/YYYY HH24:MI')
                        ELSE NULL
                    END
                ) AS fecha_audit
            FROM auditoria.auditoria
            WHERE tipo_operacion <> 'INICIAL'
            GROUP BY esquema, nombre_tabla
        ),
        stat_tables AS (
            SELECT
                schemaname AS esquema,
                relname AS nombre_tabla,
                n_live_tup,
                n_tup_ins,
                n_tup_upd,
                n_tup_del,
                CASE
                    WHEN last_autoanalyze IS NULL
                     AND last_analyze IS NULL
                     AND last_autovacuum IS NULL
                     AND last_vacuum IS NULL
                    THEN NULL
                    ELSE CASE
                        WHEN GREATEST(
                            COALESCE(last_autoanalyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_analyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_autovacuum, 'epoch'::timestamp with time zone),
                            COALESCE(last_vacuum, 'epoch'::timestamp with time zone)
                        ) < '2000-01-01'::timestamp with time zone
                        THEN NULL
                        ELSE GREATEST(
                            COALESCE(last_autoanalyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_analyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_autovacuum, 'epoch'::timestamp with time zone),
                            COALESCE(last_vacuum, 'epoch'::timestamp with time zone)
                        )
                    END
                END AS fecha_estimada
            FROM pg_stat_user_tables
        )
        SELECT
            t.esquema,
            t.nombre_tabla,
            a.usuarios_audit,
            a.operaciones_audit,
            a.fecha_audit,
            s.fecha_estimada,
            COALESCE(s.n_live_tup, 0) AS filas_vivas,
            COALESCE(s.n_tup_ins, 0) AS inserts_total,
            COALESCE(s.n_tup_upd, 0) AS updates_total,
            COALESCE(s.n_tup_del, 0) AS deletes_total
        FROM all_tables t
        LEFT JOIN audit_by_table a
            ON a.esquema = t.esquema
           AND a.nombre_tabla = t.nombre_tabla
        LEFT JOIN stat_tables s
            ON s.esquema = t.esquema
           AND s.nombre_tabla = t.nombre_tabla
        ORDER BY
            COALESCE(a.fecha_audit, s.fecha_estimada) DESC NULLS LAST,
            t.esquema,
            t.nombre_tabla
        """

        cursor = conn.cursor()
        cursor.execute(query)
        rows = cursor.fetchall()
        cols = [desc[0] for desc in cursor.description]
        cursor.close()
        conn.close()

        df = pd.DataFrame(rows, columns=cols)

        if df.empty:
            return None

        df["Usuarios"] = df["usuarios_audit"].fillna("Sin registro en auditoria")
        df["Operacion"] = df["operaciones_audit"].fillna("Sin movimiento auditado")
        df["Ultima modificacion"] = df["fecha_audit"].apply(_format_audit_period)
        df["Referencia estadistica"] = df["fecha_estimada"].apply(_format_stat_timestamp)
        df["Filas"] = df["filas_vivas"].fillna(0).astype(int)

        def build_source(row):
            if row["Ultima modificacion"]:
                return "Auditoria"
            if row["Referencia estadistica"]:
                return "Estadistica PostgreSQL (aprox.)"
            return "Sin referencia"

        df["Origen"] = df.apply(build_source, axis=1)

        def build_summary(row):
            parts = []
            if row["Ultima modificacion"]:
                parts.append(f"Auditoria: {row['Ultima modificacion']}")
            if row["Referencia estadistica"]:
                parts.append(f"Estadistica: {row['Referencia estadistica']}")
            if not parts:
                parts.append("Sin datos previos")
            return " | ".join(parts)

        df["Referencia"] = df.apply(build_summary, axis=1)

        result = df[
            [
                "Usuarios",
                "esquema",
                "nombre_tabla",
                "Operacion",
                "Referencia",
                "Origen",
                "Filas",
                "inserts_total",
                "updates_total",
                "deletes_total",
            ]
        ].rename(
            columns={
                "esquema": "Mapa",
                "nombre_tabla": "Tabla",
                "inserts_total": "Inserts",
                "updates_total": "Updates",
                "deletes_total": "Deletes",
            }
        )

        return result

    except Exception as exc:
        logger.error("Error al obtener datos de auditoria: %s", exc)
        return None


def preload_initial_snapshot():
    """Persistir una foto inicial de todas las tablas dentro de auditoria.auditoria."""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        query = """
        WITH all_tables AS (
            SELECT table_schema AS esquema, table_name AS nombre_tabla
            FROM information_schema.tables
            WHERE table_type = 'BASE TABLE'
              AND table_schema NOT IN ('pg_catalog', 'information_schema', 'auditoria')
        ),
        audit_by_table AS (
            SELECT
                esquema,
                nombre_tabla,
                STRING_AGG(DISTINCT usuario_db, ', ' ORDER BY usuario_db) AS usuarios_audit,
                 MAX(
                    CASE
                        WHEN fecha_mod ~ '^[0-9]{4}/[0-9]{2}/[0-9]{2} - [0-9]{2}:[0-9]{2}$'
                        THEN TO_TIMESTAMP(fecha_mod, 'YYYY/MM/DD - HH24:MI')
                        WHEN fecha_mod ~ '^[0-9]{2}/[0-9]{4}$'
                        THEN TO_TIMESTAMP('01/' || fecha_mod || ' 00:00', 'DD/MM/YYYY HH24:MI')
                        ELSE NULL
                    END
                ) AS fecha_audit
            FROM auditoria.auditoria
            WHERE tipo_operacion <> 'INICIAL'
            GROUP BY esquema, nombre_tabla
        ),
        stat_tables AS (
            SELECT
                schemaname AS esquema,
                relname AS nombre_tabla,
                CASE
                    WHEN last_autoanalyze IS NULL
                     AND last_analyze IS NULL
                     AND last_autovacuum IS NULL
                     AND last_vacuum IS NULL
                    THEN NULL
                    ELSE CASE
                        WHEN GREATEST(
                            COALESCE(last_autoanalyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_analyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_autovacuum, 'epoch'::timestamp with time zone),
                            COALESCE(last_vacuum, 'epoch'::timestamp with time zone)
                        ) < '2000-01-01'::timestamp with time zone
                        THEN NULL
                        ELSE GREATEST(
                            COALESCE(last_autoanalyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_analyze, 'epoch'::timestamp with time zone),
                            COALESCE(last_autovacuum, 'epoch'::timestamp with time zone),
                            COALESCE(last_vacuum, 'epoch'::timestamp with time zone)
                        )
                    END
                END AS fecha_estimada
            FROM pg_stat_user_tables
        )
        INSERT INTO auditoria.auditoria (
            usuario_db,
            esquema,
            nombre_tabla,
            fecha_mod,
            tipo_operacion
        )
        SELECT
            'snapshot' AS usuario_db,
            t.esquema,
            t.nombre_tabla,
            COALESCE(
                TO_CHAR(a.fecha_audit, 'YYYY/MM/DD - HH24:MI'),
                TO_CHAR(s.fecha_estimada, 'YYYY/MM/DD - HH24:MI'),
                TO_CHAR(CURRENT_TIMESTAMP, 'YYYY/MM/DD - HH24:MI')
            ) AS fecha_mod,
            'INICIAL' AS tipo_operacion
        FROM all_tables t
        LEFT JOIN audit_by_table a
            ON a.esquema = t.esquema
           AND a.nombre_tabla = t.nombre_tabla
        LEFT JOIN stat_tables s
            ON s.esquema = t.esquema
           AND s.nombre_tabla = t.nombre_tabla
        ON CONFLICT (usuario_db, esquema, nombre_tabla, tipo_operacion)
        DO UPDATE SET
            fecha_mod = EXCLUDED.fecha_mod
        """
        cursor.execute(query)
        affected = cursor.rowcount
        conn.commit()
        cursor.close()
        conn.close()
        logger.info("Snapshot inicial persistido en auditoria.auditoria: %s filas", affected)
        return affected
    except Exception as exc:
        logger.error("Error al persistir snapshot inicial: %s", exc)
        return 0


def create_excel_report(df):
    """Crear archivo Excel con los datos de auditoria."""
    try:
        output = io.BytesIO()

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, sheet_name="Auditoria", index=False)

            worksheet = writer.sheets["Auditoria"]

            header_fill = PatternFill(
                start_color="4472C4", end_color="4472C4", fill_type="solid"
            )
            header_font = Font(bold=True, color="FFFFFF")
            border = Border(
                left=Side(style="thin"),
                right=Side(style="thin"),
                top=Side(style="thin"),
                bottom=Side(style="thin"),
            )

            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.border = border

            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter

                for cell in column:
                    try:
                        max_length = max(max_length, len(str(cell.value)))
                    except Exception:
                        pass

                worksheet.column_dimensions[column_letter].width = min(max_length + 2, 60)

            for row in worksheet.iter_rows(min_row=2, max_row=worksheet.max_row):
                for cell in row:
                    cell.border = border
                    cell.alignment = Alignment(horizontal="left", vertical="center")

        output.seek(0)
        return output

    except Exception as exc:
        logger.error("Error al crear Excel: %s", exc)
        return None


def format_audit_message(df):
    """Formatear datos de auditoria como mensaje de texto."""
    try:
        if df is None or df.empty:
            return "No hay registros de auditoria."

        message = "ESTADO DE AUDITORIA\n"
        message += "Incluye auditoria existente y analisis inicial de toda la base.\n"
        message += "=" * 50 + "\n\n"

        for _, row in df.head(25).iterrows():
            message += f"Mapa: {row['Mapa']}\n"
            message += f"Tabla: {row['Tabla']}\n"
            message += f"Usuario: {row['Usuarios']}\n"
            message += f"Operacion: {row['Operacion']}\n"
            message += f"Referencia: {row['Referencia']}\n"
            message += f"Origen: {row['Origen']}\n"
            message += f"Filas: {row['Filas']}\n"
            message += f"Movimientos acumulados: I={row['Inserts']} U={row['Updates']} D={row['Deletes']}\n"
            message += "-" * 50 + "\n\n"

        if len(df) > 25:
            message += f"Mostrando 25 de {len(df)} tablas. El Excel incluye el detalle completo.\n"
        else:
            message += f"Total de tablas analizadas: {len(df)}\n"

        return message

    except Exception as exc:
        logger.error("Error al formatear mensaje: %s", exc)
        return "Error al procesar datos."


async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /status - Enviar analisis general como texto y Excel."""
    try:
        await update.message.reply_text(
            "Obteniendo auditoria y analisis inicial de toda la base..."
        )

        df = get_audit_data()
        message = format_audit_message(df)

        await update.message.reply_text(message)

        if df is not None and not df.empty:
            excel_file = create_excel_report(df)
            if excel_file:
                await update.message.reply_document(
                    document=excel_file,
                    filename="Auditoria_Completa.xlsx",
                    caption="Detalle completo de tablas analizadas",
                )

    except Exception as exc:
        logger.error("Error en comando /status: %s", exc)
        await update.message.reply_text(f"Error: {exc}")


async def send_monthly_report(context: ContextTypes.DEFAULT_TYPE):
    """Enviar reporte mensual como Excel el primer dia del mes."""
    try:
        today = date.today()

        if today.day == 1:
            logger.info("Iniciando envio de reporte mensual...")

            df = get_audit_data()

            if df is not None and not df.empty:
                excel_file = create_excel_report(df)

                if excel_file:
                    month_str = datetime.now().strftime("%B_%Y")
                    filename = f"Auditoria_Mes_{month_str}.xlsx"
                    month_label = datetime.now().strftime("%B %Y")

                    await context.bot.send_document(
                        chat_id=CHAT_ID_ADMIN,
                        document=excel_file,
                        filename=filename,
                        caption=f"Reporte de Auditoria - {month_label}",
                    )

                    logger.info("Reporte mensual enviado exitosamente")
                else:
                    logger.error("Error al crear archivo Excel")
                    await context.bot.send_message(
                        chat_id=CHAT_ID_ADMIN,
                        text="Error al generar el reporte Excel",
                    )
            else:
                await context.bot.send_message(
                    chat_id=CHAT_ID_ADMIN,
                    text="No hay datos de auditoria para este periodo",
                )

    except Exception as exc:
        logger.error("Error en envio de reporte mensual: %s", exc)


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Comando /start."""
    welcome_message = (
        "Bienvenido al Bot de Auditoria\n\n"
        "Comandos disponibles:\n"
        "/status - Ver auditoria y analisis inicial de todas las tablas\n"
        "Se enviara reporte Excel automaticamente el 1er dia de cada mes\n\n"
        "El analisis inicial usa auditoria existente y estadisticas de PostgreSQL."
    )
    await update.message.reply_text(welcome_message)


def main():
    """Iniciar bot."""
    global CHAT_ID_ADMIN
    global DB_CONFIG

    try:
        DB_CONFIG = load_db_config()
        bot_config = load_bot_config()
        CHAT_ID_ADMIN = bot_config["chat_id_admin"]
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return

    configure_windows_event_loop()
    preload_initial_snapshot()
    initial_df = get_audit_data()
    if initial_df is not None:
        logger.info("Analisis inicial listo. Tablas detectadas: %s", len(initial_df))
    else:
        logger.warning("No se pudo generar el analisis inicial al arrancar el bot")

    app = Application.builder().token(bot_config["telegram_token"]).build()

    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("status", status_command))

    job_queue = app.job_queue
    if job_queue is not None:
        job_queue.run_repeating(send_monthly_report, interval=3600, first=0)
        logger.info("Programacion mensual activada")
    else:
        logger.warning(
            "JobQueue no disponible. Instala python-telegram-bot[job-queue]."
        )

    logger.info("Bot iniciado...")
    print("Bot de Auditoria ejecutandose. Presiona Ctrl+C para detener.")

    app.run_polling()


if __name__ == "__main__":
    main()
