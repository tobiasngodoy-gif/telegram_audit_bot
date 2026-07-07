import psycopg2
from config import load_db_config

DB_CONFIG = load_db_config()

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    cur.execute("""
        SELECT p.proname, r.rolname as owner
        FROM pg_proc p
        JOIN pg_roles r ON r.oid = p.proowner
        WHERE p.proname = 'fn_auditar_cambios';
    """)
    owner = cur.fetchone()
    print(f"Dueño: {owner}")

    cur.close()
    conn.close()
except Exception as e:
    print("Error:", e)
