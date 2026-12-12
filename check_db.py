"""Rýchly test: vie sa backend pripojiť na Neon? — spusti: python check_db.py"""

from sqlalchemy import text

from database import engine

with engine.connect() as conn:
    version = conn.execute(text("select version()")).scalar()
    print("Pripojenie OK —", version.split(",")[0])