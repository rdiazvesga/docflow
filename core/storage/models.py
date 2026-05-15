"""
Schema de base de datos para DocFlow.

Tablas:
  - documents:       registro de cada documento procesado
  - extractions:     campos extraídos por documento
  - processing_log:  historial de cada operación
"""
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger, Boolean, Column, DateTime, Float,
    ForeignKey, Integer, JSON, String, Text, UniqueConstraint,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def _now():
    return datetime.now(timezone.utc)


class Document(Base):
    """Registro de cada documento procesado."""
    __tablename__ = "documents"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    client_id     = Column(String(50),  nullable=False, index=True)
    document_type = Column(String(50),  nullable=False)
    file_name     = Column(String(255), nullable=False)
    file_path     = Column(Text)
    file_size_kb  = Column(Float)
    n_pages       = Column(Integer)
    status        = Column(String(20), default="pending")
    # pending | processing | extracted | validated | error
    error_message = Column(Text)
    created_at    = Column(DateTime, default=_now)
    updated_at    = Column(DateTime, default=_now, onupdate=_now)

    __table_args__ = (
        UniqueConstraint("client_id", "file_name", name="uq_client_file"),
    )


class Extraction(Base):
    """Campos extraídos de un documento."""
    __tablename__ = "extractions"

    id                = Column(Integer, primary_key=True, autoincrement=True)
    document_id       = Column(Integer, ForeignKey("documents.id"), nullable=False)
    client_id         = Column(String(50), nullable=False, index=True)
    fields_json       = Column(JSON,  nullable=False)
    validation_status = Column(String(20))
    validation_json   = Column(JSON)
    model_used        = Column(String(50))
    tokens_used       = Column(Integer)
    cost_usd          = Column(Float)
    warnings          = Column(JSON)
    created_at        = Column(DateTime, default=_now)


class ProcessingLog(Base):
    """Log de cada operación del pipeline."""
    __tablename__ = "processing_log"

    id          = Column(Integer, primary_key=True, autoincrement=True)
    document_id = Column(Integer, ForeignKey("documents.id"))
    client_id   = Column(String(50), index=True)
    operation   = Column(String(50))   # read_pdf | extract | validate | report
    status      = Column(String(20))   # ok | error
    message     = Column(Text)
    duration_ms = Column(Float)
    created_at  = Column(DateTime, default=_now)