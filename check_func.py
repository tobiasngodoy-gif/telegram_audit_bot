import psycopg2
from config import load_db_config

DB_CONFIG = load_db_config()

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    # Obtener el dueño de la función
    cur.execute("""
        SELECT p.proname, u.usename as owner
        FROM pg_proc p
        JOIN pg_user u ON u.usesysid = p.proowner
        WHERE p.proname = 'fn_auditar_cambios';
    """)
    owner = cur.fetchone()
    print(f"Dueño de la función: {owner}")

    # Obtener el código fuente de la función
    cur.execute("""
        SELECT pg_get_functiondef(p.oid)
        FROM pg_proc p
        WHERE p.proname = 'fn_auditar_cambios';
    """)
    code = cur.fetchone()
    print("\n--- Código de la Función ---")
    print(code[0])

    cur.close()
    conn.close()
except Exception as e:
    print("Error:", e)
