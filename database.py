import sqlite3
import os
import contextlib
from models import ListingCreate

class DatabaseManager:
    def __init__(self, db_name='listings.db'):
        self.db_path = os.path.join(os.path.dirname(__file__), db_name)
        self.init_db()

    @contextlib.contextmanager
    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
        finally:
            conn.close()

    def init_db(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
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
                    data           TEXT,
                    scraped_at     TEXT,
                    status         TEXT DEFAULT 'pending'
                );
            ''')
            conn.commit()

    def upsert_listing(self, listing: ListingCreate):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO listings (
                    zpid, url, listing_status, property_type, latitude, longitude,
                    price, bedrooms, bathrooms, living_area, address, description,
                    photo_url, data, scraped_at, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(zpid) DO UPDATE SET
                    url=excluded.url,
                    listing_status=excluded.listing_status,
                    property_type=excluded.property_type,
                    latitude=excluded.latitude,
                    longitude=excluded.longitude,
                    price=excluded.price,
                    bedrooms=excluded.bedrooms,
                    bathrooms=excluded.bathrooms,
                    living_area=excluded.living_area,
                    address=excluded.address,
                    description=excluded.description,
                    photo_url=excluded.photo_url,
                    data=excluded.data,
                    scraped_at=excluded.scraped_at,
                    status=excluded.status
            ''', (
                listing.zpid, listing.url, listing.listing_status, listing.property_type,
                listing.latitude, listing.longitude, listing.price, listing.bedrooms,
                listing.bathrooms, listing.living_area, listing.address, listing.description,
                listing.photo_url, listing.data, listing.scraped_at, listing.status
            ))
            conn.commit()

    def get_all_listings(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM listings')
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def get_listing(self, zpid: str):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM listings WHERE zpid = ?', (zpid,))
            row = cursor.fetchone()
            return dict(row) if row else None

    def get_pending_listings(self):
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM listings WHERE status = "pending"')
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
