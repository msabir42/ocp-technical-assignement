from pathlib import Path

import sqlite_vec
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DB_URL = f"sqlite:///{Path(__file__).resolve().with_name('db.sqlite3')}"

engine = create_engine(DB_URL)


@event.listens_for(engine, "connect")
def load_vector_extension(connection, _record):
    connection.enable_load_extension(True)
    try:
        sqlite_vec.load(connection)
    finally:
        connection.enable_load_extension(False)


SessionLocal = sessionmaker(autoflush=False, bind=engine)
Base = declarative_base()
