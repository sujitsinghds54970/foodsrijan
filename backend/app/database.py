"""
Unified Database Configuration for VaidyaVihar Diagnostic ERP
This is the single source of truth for database configuration
"""
from __future__ import annotations

import logging
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError, SQLAlchemyError
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# Database configuration
raw_database_url = os.getenv("DATABASE_URL")
if not raw_database_url:
    raise RuntimeError("DATABASE_URL must be configured for PostgreSQL.")

try:
    database_url = make_url(raw_database_url)
except ArgumentError as error:
    raise RuntimeError("DATABASE_URL is not a valid SQLAlchemy database URL.") from error

if database_url.get_backend_name() != "postgresql":
    raise RuntimeError("This application requires PostgreSQL; SQLite is not supported.")

DATABASE_URL = raw_database_url
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Create SessionLocal class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Create Base class for models - SINGLE SOURCE OF TRUTH
Base = declarative_base()

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Database connection test
def test_connection():
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        logger.exception("Database connection check failed")
        return False
