"""
Lector de documentos PDF.

Responsabilidad única: extraer texto limpio desde archivos PDF.
No hace interpretación semántica del contenido.
"""
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import fitz   # PyMuPDF

logger = logging.getLogger(__name__)


@dataclass
class DocumentText:
    """Resultado de la extracción de texto de un documento."""
    file_path:    str
    file_name:    str
    n_pages:      int
    full_text:    str
    pages_text:   list[str]
    file_size_kb: float
    success:      bool
    error:        Optional[str] = None

    @property
    def is_empty(self) -> bool:
        return not self.full_text.strip()

    @property
    def word_count(self) -> int:
        return len(self.full_text.split())


class PDFReader:
    """
    Extrae texto de archivos PDF usando PyMuPDF.

    Estrategia:
      1. Extracción de texto nativo (PDF con texto seleccionable).
      2. Si el texto es escaso, reporta el PDF como probable imagen
         (requeriría OCR — scope futuro).

    Example:
        reader = PDFReader()
        doc = reader.read(Path("factura.pdf"))
        print(doc.full_text[:500])
    """

    def __init__(self, min_chars_per_page: int = 50):
        """
        Args:
            min_chars_per_page: Mínimo de caracteres por página para
                                considerar que el PDF tiene texto nativo.
        """
        self.min_chars_per_page = min_chars_per_page

    def read(self, file_path: Path) -> DocumentText:
        """
        Extrae todo el texto de un PDF.

        Args:
            file_path: Ruta al archivo PDF.

        Returns:
            DocumentText con el texto extraído y metadatos.
        """
        file_path = Path(file_path)

        if not file_path.exists():
            return DocumentText(
                file_path=str(file_path),
                file_name=file_path.name,
                n_pages=0,
                full_text="",
                pages_text=[],
                file_size_kb=0,
                success=False,
                error=f"Archivo no encontrado: {file_path}",
            )

        if file_path.suffix.lower() != ".pdf":
            return DocumentText(
                file_path=str(file_path),
                file_name=file_path.name,
                n_pages=0,
                full_text="",
                pages_text=[],
                file_size_kb=0,
                success=False,
                error=f"Formato no soportado: {file_path.suffix} (solo .pdf)",
            )

        file_size_kb = file_path.stat().st_size / 1024

        try:
            doc = fitz.open(str(file_path))
            pages_text = []

            for page_num in range(len(doc)):
                page = doc[page_num]
                text = page.get_text("text")
                pages_text.append(text)

            doc.close()

            full_text = "\n\n".join(pages_text)
            full_text = self._clean_text(full_text)

            # Detectar PDFs escaneados
            avg_chars = len(full_text) / max(len(pages_text), 1)
            if avg_chars < self.min_chars_per_page and len(full_text) > 0:
                logger.warning(
                    "%s parece ser un PDF escaneado (%.0f chars/página).",
                    file_path.name, avg_chars,
                )

            result = DocumentText(
                file_path=str(file_path),
                file_name=file_path.name,
                n_pages=len(pages_text),
                full_text=full_text,
                pages_text=pages_text,
                file_size_kb=round(file_size_kb, 2),
                success=True,
            )

            logger.info(
                "PDF leído: %s — %d páginas, %d palabras, %.1f KB",
                file_path.name, result.n_pages,
                result.word_count, file_size_kb,
            )
            return result

        except Exception as e:
            logger.error("Error leyendo %s: %s", file_path.name, e)
            return DocumentText(
                file_path=str(file_path),
                file_name=file_path.name,
                n_pages=0,
                full_text="",
                pages_text=[],
                file_size_kb=round(file_size_kb, 2),
                success=False,
                error=str(e),
            )

    def read_multiple(self, file_paths: list[Path]) -> list[DocumentText]:
        """Lee múltiples PDFs y devuelve lista de resultados."""
        results = []
        for path in file_paths:
            results.append(self.read(path))

        success = sum(1 for r in results if r.success)
        logger.info("Lectura múltiple: %d/%d exitosos", success, len(results))
        return results

    @staticmethod
    def _clean_text(text: str) -> str:
        """Limpia el texto: normaliza espacios, elimina líneas vacías."""
        lines = text.split("\n")
        cleaned = []
        for line in lines:
            stripped = line.strip()
            if stripped:
                cleaned.append(stripped)
            elif cleaned and cleaned[-1] != "":
                cleaned.append("")
        return "\n".join(cleaned).strip()