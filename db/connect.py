import os
from pathlib import Path

import sqlite_vec
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DB_PATH = Path(os.environ.get("MARKETSWELL_DB", Path(__file__).resolve().with_name("db.sqlite3")))
DB_URL = f"sqlite:///{DB_PATH.resolve()}"

engine = create_engine(DB_URL)


@event.listens_for(engine, "connect")
def load_vector_extension(connection, _record):
    # Embeddings are stored as blobs. Only vector SQL functions need the extension.
    if not hasattr(connection, "enable_load_extension"):
        return

    connection.enable_load_extension(True)
    try:
        sqlite_vec.load(connection)
    finally:
        connection.enable_load_extension(False)


SessionLocal = sessionmaker(autoflush=False, bind=engine)
Base = declarative_base()


def ensure_topic_columns(engine):
    """create_all does not add columns to existing SQLite tables."""
    with engine.begin() as conn:
        columns = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(articles)")}
        if "topic" not in columns:
            conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN topic TEXT")
        if "topic_score" not in columns:
            conn.exec_driver_sql("ALTER TABLE articles ADD COLUMN topic_score FLOAT")
