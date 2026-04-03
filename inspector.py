import sqlite3
from datetime import datetime

DB_PATH = "sorter_metadata.sqlite"

def get_stats():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Total de autores
        cursor.execute("SELECT COUNT(*) FROM autores")
        total = cursor.fetchone()[0]
        
        # Autores por categoría
        cursor.execute("SELECT categoria, COUNT(*) FROM autores GROUP BY categoria")
        cats = cursor.fetchall()
        
        # Últimos 5 registros
        cursor.execute("SELECT nombre, categoria, fecha_registro FROM autores ORDER BY fecha_registro DESC LIMIT 5")
        ultimos = cursor.fetchall()
        
        print("\n" + "═"*50)
        print(f"📊   SORTER DASHBOARD - v0.6")
        print("═"*50)
        print(f"📁 Total de autores en base de datos: {total}")
        print("-" * 50)
        
        print("📁 Distribución por Categorías:")
        dict_nombres = {
            "01": "Técnico y Programación",
            "02": "Kindle y Ficción",
            "03": "Cursos y Formación",
            "04": "Audiobooks / Multimedia"
        }
        for cat, count in cats:
            nombre = dict_nombres.get(cat, "Desconocida")
            print(f"   [{cat}] {nombre:25} : {count} autores")
        
        print("-" * 50)
        print("🕒 Últimos autores clasificados:")
        for nom, cat, fecha in ultimos:
            print(f"   • {nom[:30]:30} -> {cat} ({fecha[:16]})")
        
        print("═"*50 + "\n")
        
        conn.close()
    except Exception as e:
        print(f"⚠️ No se encontró la base de datos o está vacía: {e}")

if __name__ == "__main__":
    get_stats()
