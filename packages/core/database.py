"""Database utilities and initialization"""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

# Import all models from models.py
from packages.core.models import (
    Base,
    Paper,
    PaperChunk,
    ResearchRun,
    RunMetric,
    RunPaper,
    RunReport,
    enable_pgvector_if_available,
)

# Re-export for convenience
__all__ = [
    "Base",
    "ResearchRun",
    "Paper",
    "RunPaper",
    "PaperChunk",
    "RunReport",
    "RunMetric",
    "init_db",
    "check_db_health",
    "check_pgvector_available",
]


async def check_pgvector_available(engine: AsyncEngine) -> bool:
    """Check if pgvector extension is available in the database"""
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT 1 FROM pg_available_extensions WHERE name = 'vector'")
            )
            return result.fetchone() is not None
    except Exception as e:
        print(f"⚠️  Could not check pgvector availability: {e}")
        return False


async def init_db(engine: AsyncEngine, enable_pgvector: bool = True):
    """
    Initialize database connection.

    Note: Schema management is handled by Alembic migrations.
    Tables are NOT auto-created here.
    Run 'make migrate' or 'alembic upgrade head' to create/update schema.
    
    Args:
        engine: SQLAlchemy async engine
        enable_pgvector: Kept for compatibility but not used
    """
    print("🔧 Initializing database...")
    
    # Test connection
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    
    print("✅ Database connection established")
    print("ℹ️  Run migrations with: alembic upgrade head")


async def check_db_health(engine: AsyncEngine) -> bool:
    """Check if database is accessible"""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
