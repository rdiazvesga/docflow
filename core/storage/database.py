"""
Gestor de base de datos para DocFlow.

Responsabilidad única: persistir y recuperar documentos,
extracciones y logs de procesamiento.
"""
import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Optional

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from core.storage.models import Base, Document, Extraction, ProcessingLog

logger = logging.getLogger(__name__)


class DatabaseManager:
    """
    Gestiona todas las operaciones de base de datos de DocFlow.

    Example:
        db = DatabaseManager(db_url="postgresql://...")
        db.create_tables()
        doc_id = db.save_document(client_id="demo", ...)
    """

    def __init__(self, db_url: str):
        self._engine  = create_engine(
            db_url,
            pool_size=5,
            max_overflow=2,
            pool_pre_ping=True,
        )
        self._Session = sessionmaker(bind=self._engine)

    def create_tables(self) -> None:
        """Crea todas las tablas si no existen."""
        Base.metadata.create_all(self._engine)
        logger.info("Tablas DocFlow creadas/verificadas")

    @contextmanager
    def _session(self):
        """Context manager con commit/rollback automático."""
        session = self._Session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    # ── Escritura ──────────────────────────────────────────────────────

    def save_document(
        self,
        client_id:     str,
        document_type: str,
        file_name:     str,
        file_path:     str   = "",
        file_size_kb:  float = 0,
        n_pages:       int   = 0,
        status:        str   = "pending",
    ) -> int:
        """
        Guarda o actualiza el registro de un documento.
        Idempotente: si ya existe (client_id + file_name), actualiza.

        Returns:
            ID del documento en base de datos.
        """
        with self._session() as s:
            existing = s.query(Document).filter_by(
                client_id=client_id,
                file_name=file_name,
            ).first()

            if existing:
                existing.status       = status
                existing.file_size_kb = file_size_kb
                existing.n_pages      = n_pages
                existing.updated_at   = datetime.now(timezone.utc)
                doc_id = existing.id
            else:
                doc = Document(
                    client_id=client_id,
                    document_type=document_type,
                    file_name=file_name,
                    file_path=file_path,
                    file_size_kb=file_size_kb,
                    n_pages=n_pages,
                    status=status,
                )
                s.add(doc)
                s.flush()
                doc_id = doc.id

        logger.debug("Documento guardado: id=%d %s", doc_id, file_name)
        return doc_id

    def save_extraction(
        self,
        document_id:       int,
        client_id:         str,
        fields:            dict[str, Any],
        validation_status: str,
        validation_report: dict,
        model_used:        str,
        tokens_used:       int,
        cost_usd:          float,
        warnings:          list[str],
    ) -> int:
        """Guarda los campos extraídos y el reporte de validación."""
        with self._session() as s:
            ext = Extraction(
                document_id=document_id,
                client_id=client_id,
                fields_json=fields,
                validation_status=validation_status,
                validation_json=validation_report,
                model_used=model_used,
                tokens_used=tokens_used,
                cost_usd=cost_usd,
                warnings=warnings,
            )
            s.add(ext)
            s.flush()
            ext_id = ext.id

        logger.debug(
            "Extracción guardada: id=%d doc_id=%d", ext_id, document_id
        )
        return ext_id

    def update_document_status(
        self,
        document_id:   int,
        status:        str,
        error_message: str = "",
    ) -> None:
        """Actualiza el status de un documento."""
        with self._session() as s:
            doc = s.query(Document).filter_by(id=document_id).first()
            if doc:
                doc.status        = status
                doc.error_message = error_message or None
                doc.updated_at    = datetime.now(timezone.utc)

    def log_operation(
        self,
        client_id:   str,
        operation:   str,
        status:      str,
        message:     str   = "",
        document_id: Optional[int] = None,
        duration_ms: float = 0,
    ) -> None:
        """Registra una operación en el log."""
        with self._session() as s:
            s.add(ProcessingLog(
                document_id=document_id,
                client_id=client_id,
                operation=operation,
                status=status,
                message=message,
                duration_ms=duration_ms,
            ))

    # ── Lectura ────────────────────────────────────────────────────────

    def get_extractions(
        self,
        client_id: str,
        limit:     int            = 100,
        status:    Optional[str]  = None,
    ) -> pd.DataFrame:
        """
        Recupera extracciones para un cliente como DataFrame.

        Returns:
            DataFrame con una fila por documento procesado.
        """
        where  = "WHERE e.client_id = :client_id"
        params: dict = {"client_id": client_id}

        if status:
            where += " AND e.validation_status = :status"
            params["status"] = status

        sql = text(f"""
            SELECT
                d.id            AS document_id,
                d.file_name,
                d.file_size_kb,
                d.n_pages,
                d.status        AS doc_status,
                d.created_at,
                e.fields_json,
                e.validation_status,
                e.tokens_used,
                e.cost_usd,
                e.warnings
            FROM extractions e
            JOIN documents d ON d.id = e.document_id
            {where}
            ORDER BY d.created_at DESC
            LIMIT :limit
        """)
        params["limit"] = limit

        with self._engine.connect() as conn:
            df = pd.read_sql(sql, conn, params=params)

        if not df.empty and "fields_json" in df.columns:
            fields_df = pd.json_normalize(df["fields_json"].tolist())
            df = pd.concat(
                [df.drop(columns=["fields_json"]), fields_df],
                axis=1,
            )

        logger.info(
            "get_extractions: %d registros para %s", len(df), client_id
        )
        return df

    def get_summary(self, client_id: str) -> dict:
        """Resumen estadístico de procesamiento para un cliente."""
        sql = text("""
            SELECT
                COUNT(*)                                         AS total_docs,
                COUNT(CASE WHEN d.status = 'error'       THEN 1 END) AS error_docs,
                COUNT(CASE WHEN e.validation_status = 'OK'      THEN 1 END) AS ok_docs,
                COUNT(CASE WHEN e.validation_status = 'WARNING' THEN 1 END) AS warning_docs,
                SUM(e.tokens_used)  AS total_tokens,
                SUM(e.cost_usd)     AS total_cost_usd
            FROM documents d
            LEFT JOIN extractions e ON e.document_id = d.id
            WHERE d.client_id = :client_id
        """)
        with self._engine.connect() as conn:
            row = conn.execute(sql, {"client_id": client_id}).fetchone()

        if not row:
            return {}

        return {
            "total_docs":     int(row[0] or 0),
            "error_docs":     int(row[1] or 0),
            "ok_docs":        int(row[2] or 0),
            "warning_docs":   int(row[3] or 0),
            "total_tokens":   int(row[4] or 0),
            "total_cost_usd": round(float(row[5] or 0), 6),
        }