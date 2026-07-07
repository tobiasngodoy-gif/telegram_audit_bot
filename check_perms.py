import psycopg2
from config import load_db_config

DB_CONFIG = load_db_config()

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()
    
    print("🔍 REVISIÓN DE PERMISOS PARA AUDITORÍA 🔍\n")
    
    # 1. Revisar permisos de la tabla auditoria.auditoria
    print("--- 1. Permisos sobre la tabla auditoria.auditoria ---")
    cur.execute("""
        SELECT grantee, privilege_type 
        FROM information_schema.role_table_grants 
        WHERE table_schema = 'auditoria' AND table_name = 'auditoria';
    """)
    grants = cur.fetchall()
    if not grants:
        print("Ningún permiso especial (Seguro).")
    else:
        for g in grants:
            print(f"👤 Rol: {g[0]} -> 🔑 Permiso: {g[1]}")
            
    # 2. Revisar si la función es SECURITY DEFINER
    print("\n--- 2. Configuración de la función del trigger ---")
    cur.execute("""
        SELECT proname, prosecdef 
        FROM pg_proc 
        WHERE proname = 'fn_auditar_cambios' AND pronamespace = (SELECT oid FROM pg_namespace WHERE nspname = 'auditoria');
    """)
    funcs = cur.fetchall()
    if not funcs:
        print("❌ No se encontró la función auditoria.fn_auditar_cambios")
    else:
        for f in funcs:
            estado = "✅ SECURITY DEFINER (¡Perfecto!)" if f[1] else "❌ SECURITY INVOKER (Aún no se le aplicó el cambio)"
            print(f"⚙️ Función: {f[0]} -> {estado}")

    # 3. Revisar permisos de la secuencia (por las dudas)
    print("\n--- 3. Permisos sobre la secuencia ---")
    cur.execute("""
        SELECT relname, relacl 
        FROM pg_class 
        WHERE relname = 'auditoria_id_auditoria_seq';
    """)
    seqs = cur.fetchall()
    for s in seqs:
        print(f"🔢 Secuencia: {s[0]} -> ACL: {s[1]}")

    cur.close()
    conn.close()
except Exception as e:
    print("❌ Error de conexión o consulta:", e)
