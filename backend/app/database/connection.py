import os
from sqlalchemy.orm import sessionmaker, Session
from backend.app.config.config import DATABASE_URL
from sqlalchemy import create_engine


DATABASE_URL = DATABASE_URL

engine = create_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False
)


def get_db():
    db: Session = SessionLocal()

    try:
        yield db
    finally:
        db.close()