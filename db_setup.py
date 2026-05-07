import sqlite3
import os

def init_db():
    db_path = os.path.join(os.path.dirname(__file__), 'listings.db')
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Crear la tabla según el schema solicitado
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS listings (
            zpid           TEXT PRIMARY KEY,
            url            TEXT,
            listing_status TEXT,
            property_type  TEXT,
            latitude       REAL,
            longitude      REAL,
            price          INTEGER,
            bedrooms       INTEGER,
            bathrooms      REAL,
            living_area    INTEGER,
            address        TEXT,
            description    TEXT,
            photo_url      TEXT,
            data           TEXT,       -- JSON completo de la propiedad
            scraped_at     TEXT,
            status         TEXT DEFAULT 'pending'
        );
    ''')
    
    conn.commit()
    conn.close()
    print(f"Base de datos inicializada correctamente en {db_path}")

if __name__ == '__main__':
    init_db()
