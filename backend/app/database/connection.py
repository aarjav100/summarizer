from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.config.settings import settings
from app.database.models import Base
import ssl

# ──────────────────────────────────────────────────────────────────────
# SQLAlchemy Engine using pg8000 (pure Python PostgreSQL driver)
#
# Why pg8000 instead of psycopg2/psycopg?
#   - Supabase's Connection Pooler (Supavisor) requires TLS with SNI
#   - psycopg2/psycopg use libpq (C library) for TLS, and the bundled
#     libpq on Render does NOT send SNI → ENOIDENTIFIER error
#   - pg8000 uses Python's native `ssl` module which ALWAYS sends SNI
#     via ssl.wrap_socket(server_hostname=host)
#   - The pooler endpoint (pooler.supabase.com:6543) is IPv4-compatible,
#     avoiding Render's IPv6 connectivity issues with direct connections
# ──────────────────────────────────────────────────────────────────────

db_url = settings.DATABASE_URL

# Validate DATABASE_URL is configured
if not db_url or db_url == "postgresql://postgres:postgres@localhost:5432/summarizer":
    print("WARNING: DATABASE_URL is not configured — using localhost fallback.")

# Set SQLAlchemy to use the pg8000 driver
# Convert: postgresql:// → postgresql+pg8000://
if db_url.startswith("postgresql://"):
    db_url = db_url.replace("postgresql://", "postgresql+pg8000://", 1)
elif db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+pg8000://", 1)

# Configure SSL context for pg8000 — Python's ssl module sends SNI natively
# This is what makes the Supabase pooler connection work from Render
connect_args = {"timeout": 5}
if "supabase" in settings.DATABASE_URL:
    ssl_ctx = ssl.create_default_context()
    ssl_ctx.check_hostname = False
    ssl_ctx.verify_mode = ssl.CERT_NONE
    connect_args["ssl_context"] = ssl_ctx

IS_SQLITE = db_url.startswith("sqlite")
if IS_SQLITE:
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
else:
    engine = create_engine(
        db_url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=60,
        pool_size=3,
        max_overflow=5
    )
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as conn_err:
        print(f"[DB WARNING] Primary database unreachable ({conn_err}). Falling back to local SQLite (./summarizer_local.db).")
        IS_SQLITE = True
        engine = create_engine(
            "sqlite:///./summarizer_local.db",
            connect_args={"check_same_thread": False}
        )

# Session Local class
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    """FastAPI database session dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Initializes schema tables in Supabase Postgres on startup and ensures retention columns exist."""
    try:
        if not IS_SQLITE:
            # Enable pgvector extension before creating tables
            with engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
        
        # Create all tables defined in models.py
        Base.metadata.create_all(bind=engine)
        
        if not IS_SQLITE:
            # Ensure 15-day data retention columns and auth columns exist on existing databases
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS password_hash VARCHAR;"))
                conn.execute(text("ALTER TABLE summary_results ADD COLUMN IF NOT EXISTS version INTEGER DEFAULT 1;"))
                conn.execute(text("ALTER TABLE document_knowledge_bases ADD COLUMN IF NOT EXISTS retry_count INTEGER DEFAULT 0;"))
                conn.execute(text("ALTER TABLE document_knowledge_bases ADD COLUMN IF NOT EXISTS model_used VARCHAR;"))
                conn.execute(text("ALTER TABLE document_knowledge_bases ADD COLUMN IF NOT EXISTS batch_cache JSONB DEFAULT '{}'::jsonb;"))
                conn.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS uploaded_at TIMESTAMP WITH TIME ZONE DEFAULT NOW();"))
                conn.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS expires_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() + INTERVAL '15 days';"))
                conn.execute(text("ALTER TABLE files ADD COLUMN IF NOT EXISTS cleanup_status VARCHAR DEFAULT 'active';"))

        print(f"Database tables successfully initialized ({'SQLite local' if IS_SQLITE else 'Supabase PostgreSQL'}).")
    except Exception as e:
        print(f"Database initialization warning: {e}")
