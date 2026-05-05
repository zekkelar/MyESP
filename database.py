import sqlite3
import os
import sys

# Deteksi folder EXE
if getattr(sys, 'frozen', False):
    # Jalan sebagai EXE
    BASE_DIR = os.path.dirname(sys.executable)
else:
    # Jalan sebagai script
    BASE_DIR = os.path.dirname(__file__)

DB_DIR = os.path.join(BASE_DIR, 'data')
DB_PATH = os.path.join(DB_DIR, 'stanESP.db')

os.makedirs(DB_DIR, exist_ok=True)

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn