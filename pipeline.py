"""
Pipeline principal de DocFlow.

Orquesta el flujo completo:
  1. Leer PDF
  2. Extraer campos con LLM
  3. Validar campos
  4. Guardar en PostgreSQL
  5. Generar reporte Excel

No contiene lógica de negocio: delega en los módulos especializados.
"""
import logging
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from core.config_loader import ConfigLoader
from core.ingestion.pdf_reader import PDFReader
from core.extraction.llm_extractor import LLMExtractor
from core.validation.rules_engine import RulesEngine, ValidationReport
from core.storage.database import DatabaseManager

logger = logging.getLogger(__name__)


@dataclass
class ProcessingResult:
    """Resultado completo del procesamiento de un documento."""
    file_name:         str
    success:           bool
    document_id:       Optional[int]
    extracted_fields:  dict
    validation_status: str
    validation_report: Optional[ValidationReport]
    tokens_used:       int
    cost_usd:          float
    duration_ms:       float
    error:             Optional[str] = None

    def summary(self) -> str:
        icon = "✓" if self.success else "✗"
        return (
            f"{icon} {self.file_name} | "
            f"validación={self.validation_status} | "
            f"tokens={self.tokens_used} | "
            f"costo=${self.cost_usd:.5f} | "
            f"tiempo={self.duration_ms:.0f}ms"
        )


class DocFlowPipeline:
    """
    Orquestador del pipeline de procesamiento de documentos.

    Reutilizable por cliente: cada llamada recibe el client_id
    y el sistema carga su configuración automáticamente.

    Example:
        pipeline = DocFlowPipeline(
            clients_dir=Path("clients"),
            openai_api_key="sk-...",
            db_url="postgresql://...",
        )
        result = pipeline.process_file(
            file_path=Path("factura.pdf"),
            client_id="demo",
        )
    """

    def __init__(
        self,
        clients_dir:    Path,
        openai_api_key: str,
        db_url:         str,
        openai_model:   str  = "gpt-4o-mini",
        output_dir:     Path = Path("outputs"),
    ):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.config_loader = ConfigLoader(clients_dir)
        self.pdf_reader    = PDFReader()
        self.extractor     = LLMExtractor(
            api_key=openai_api_key,
            model=openai_model,
        )
        self.validator = RulesEngine()
        self.db        = DatabaseManager(db_url)
        self.db.create_tables()

    def process_file(
        self,
        file_path: Path,
        client_id: str,
    ) -> ProcessingResult:
        """
        Procesa un documento PDF completo.

        Args:
            file_path: Ruta al archivo PDF.
            client_id: ID del cliente (directorio en clients/).

        Returns:
            ProcessingResult con todos los resultados.
        """
        start_time = time.time()
        file_path  = Path(file_path)
        logger.info("Procesando: %s (cliente: %s)", file_path.name, client_id)

        # Cargar configuración del cliente
        try:
            config = self.config_loader.load(client_id)
        except (FileNotFoundError, ValueError) as e:
            return self._error_result(
                file_path.name, None, str(e),
                time.time() - start_time,
            )

        # Registrar documento como pending
        doc_id = self.db.save_document(
            client_id=client_id,
            document_type=config.client.document_type,
            file_name=file_path.name,
            file_path=str(file_path),
            status="processing",
        )

        # ── Paso 1: Leer PDF ──────────────────────────────────────────
        t0       = time.time()
        doc_text = self.pdf_reader.read(file_path)
        self.db.log_operation(
            client_id=client_id, document_id=doc_id,
            operation="read_pdf",
            status="ok" if doc_text.success else "error",
            message=doc_text.error or f"{doc_text.word_count} palabras",
            duration_ms=(time.time() - t0) * 1000,
        )

        if not doc_text.success:
            self.db.update_document_status(doc_id, "error", doc_text.error)
            return self._error_result(
                file_path.name, doc_id,
                doc_text.error or "Error leyendo PDF",
                time.time() - start_time,
            )

        self.db.save_document(
            client_id=client_id,
            document_type=config.client.document_type,
            file_name=file_path.name,
            file_size_kb=doc_text.file_size_kb,
            n_pages=doc_text.n_pages,
            status="extracted",
        )

        # ── Paso 2: Extraer campos ────────────────────────────────────
        t0         = time.time()
        extraction = self.extractor.extract(config, doc_text.full_text)
        self.db.log_operation(
            client_id=client_id, document_id=doc_id,
            operation="extract",
            status="ok" if extraction.success else "error",
            message=extraction.error or f"{extraction.extracted_count} campos",
            duration_ms=(time.time() - t0) * 1000,
        )

        if not extraction.success:
            self.db.update_document_status(doc_id, "error", extraction.error)
            return self._error_result(
                file_path.name, doc_id,
                extraction.error or "Error en extracción",
                time.time() - start_time,
            )

        # ── Paso 3: Validar campos ────────────────────────────────────
        t0         = time.time()
        validation = self.validator.validate(config, extraction.fields)
        self.db.log_operation(
            client_id=client_id, document_id=doc_id,
            operation="validate",
            status="ok",
            message=validation.summary(),
            duration_ms=(time.time() - t0) * 1000,
        )

        # ── Paso 4: Guardar extracción ────────────────────────────────
        validation_dict = {
            "status":           validation.status,
            "error_count":      validation.error_count,
            "warning_count":    validation.warning_count,
            "missing_required": validation.missing_required,
            "fields": [
                {
                    "field_name": fv.field_name,
                    "status":     fv.status,
                    "messages":   fv.messages,
                }
                for fv in validation.fields
            ],
        }

        self.db.save_extraction(
            document_id=doc_id,
            client_id=client_id,
            fields=extraction.fields,
            validation_status=validation.status,
            validation_report=validation_dict,
            model_used=extraction.model_used,
            tokens_used=extraction.tokens_used,
            cost_usd=extraction.cost_usd,
            warnings=extraction.warnings,
        )
        self.db.update_document_status(doc_id, "validated")

        duration_ms = (time.time() - start_time) * 1000
        result = ProcessingResult(
            file_name=file_path.name,
            success=True,
            document_id=doc_id,
            extracted_fields=extraction.fields,
            validation_status=validation.status,
            validation_report=validation,
            tokens_used=extraction.tokens_used,
            cost_usd=extraction.cost_usd,
            duration_ms=duration_ms,
        )

        logger.info(result.summary())
        return result

    def process_directory(
        self,
        directory: Path,
        client_id: str,
    ) -> list[ProcessingResult]:
        """
        Procesa todos los PDFs en un directorio.

        Returns:
            Lista de ProcessingResult, uno por archivo.
        """
        pdf_files = sorted(Path(directory).glob("*.pdf"))
        if not pdf_files:
            logger.warning("No se encontraron PDFs en %s", directory)
            return []

        logger.info(
            "Procesando %d PDFs en %s para cliente %s",
            len(pdf_files), directory, client_id,
        )

        results    = [self.process_file(p, client_id) for p in pdf_files]
        success    = sum(1 for r in results if r.success)
        total_cost = sum(r.cost_usd for r in results)

        logger.info(
            "Batch completado: %d/%d exitosos | Costo: $%.5f USD",
            success, len(results), total_cost,
        )
        return results

    @staticmethod
    def _error_result(
        file_name:   str,
        document_id: Optional[int],
        error:       str,
        duration_s:  float,
    ) -> ProcessingResult:
        return ProcessingResult(
            file_name=file_name,
            success=False,
            document_id=document_id,
            extracted_fields={},
            validation_status="ERROR",
            validation_report=None,
            tokens_used=0,
            cost_usd=0,
            duration_ms=duration_s * 1000,
            error=error,
        )