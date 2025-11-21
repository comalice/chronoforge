"""Database module."""

from app.services.database import Base, get_db, init_db, close_db

# Import models to ensure they're registered with SQLAlchemy
from app.routers.repos import RepoModel
from app.routers.benchmarks import BenchmarkModel, EvaluationRunModel

__all__ = [
    "Base",
    "get_db",
    "init_db",
    "close_db",
    "RepoModel",
    "BenchmarkModel",
    "EvaluationRunModel",
]
