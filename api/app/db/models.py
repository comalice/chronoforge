"""SQLAlchemy models for ChronoForge."""

import uuid
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text, Index
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.sql import func as sql_func

from app.services.database import Base


class RepoModel(Base):
    """Repository metadata."""

    __tablename__ = "repos"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    url = Column(String, nullable=False, unique=True)
    owner = Column(String, nullable=False)
    name = Column(String, nullable=False)
    default_branch = Column(String, nullable=False, default="main")
    last_ingested_commit = Column(String, nullable=True)
    lakefs_repo_name = Column(String, nullable=True)
    git_path = Column(String, nullable=True)  # Local path to bare repo
    status = Column(String, nullable=False, default="pending")  # pending, indexing, ready, error
    created_at = Column(DateTime(timezone=True), server_default=sql_func.now())
    updated_at = Column(DateTime(timezone=True), server_default=sql_func.now(), onupdate=sql_func.now())


class SymbolModel(Base):
    """Code symbols extracted via tree-sitter."""

    __tablename__ = "symbols"

    id = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repo_id = Column(PG_UUID(as_uuid=True), ForeignKey("repos.id", ondelete="CASCADE"), nullable=False)
    commit_hash = Column(String, nullable=False)

    name = Column(String, nullable=False)
    qualified_name = Column(String, nullable=False)
    kind = Column(String, nullable=False)  # function, method, class, const

    file_path = Column(String, nullable=False)
    start_line = Column(Integer, nullable=False)
    end_line = Column(Integer, nullable=False)

    signature = Column(Text, nullable=True)

    __table_args__ = (
        Index("idx_symbols_repo_name", "repo_id", "name"),
        Index("idx_symbols_repo_file", "repo_id", "file_path"),
        Index("idx_symbols_repo_commit", "repo_id", "commit_hash"),
    )
