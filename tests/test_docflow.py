"""
Tests unitarios de DocFlow — Semana 2.

Ejecutar: pytest tests/test_docflow.py -v
"""
import sys
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))


# ── Fixtures ───────────────────────────────────────────────────────────

@pytest.fixture
def demo_config_path(tmp_path):
    """Config YAML de prueba en directorio temporal."""
    client_dir = tmp_path / "test_client"
    client_dir.mkdir()
    config_content = """
client:
  name: "Test Client"
  id: "test_client"
  document_type: "factura"
  language: "es"
  description: "Facturas de prueba"

extraction:
  document_description: "Factura de venta con número, fecha y total"
  fields:
    - name: numero_factura
      description: "Número de la factura"
      type: string
      required: true
      example: "FV-001"
    - name: total
      description: "Total a pagar"
      type: number
      required: true
      example: 1000000
    - name: nombre_emisor
      description: "Nombre del emisor"
      type: string
      required: false

validation:
  rules:
    - field: total
      rule: "value >= 0"
      message: "El total no puede ser negativo"

reporting:
  excel:
    enabled: true
    filename_template: "facturas_{client_id}_{date}.xlsx"
    columns:
      - numero_factura
      - total
      - nombre_emisor
"""
    (client_dir / "config.yaml").write_text(config_content, encoding="utf-8")
    return tmp_path


@pytest.fixture
def loaded_config(demo_config_path):
    from core.config_loader import ConfigLoader
    return ConfigLoader(demo_config_path).load("test_client")


@pytest.fixture
def sample_pdf_path(tmp_path):
    """PDF simple de prueba."""
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.platypus import SimpleDocTemplate, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        pdf_path = tmp_path / "test_factura.pdf"
        doc = SimpleDocTemplate(str(pdf_path), pagesize=letter)
        styles = getSampleStyleSheet()
        content = [
            Paragraph("FACTURA No. FV-TEST-001", styles["Heading1"]),
            Paragraph("Fecha: 01/01/2024", styles["Normal"]),
            Paragraph("NIT Emisor: 900123456-7", styles["Normal"]),
            Paragraph("Nombre Emisor: Empresa Test S.A.S.", styles["Normal"]),
            Paragraph("Total: $5.000.000", styles["Normal"]),
        ]
        doc.build(content)
        return pdf_path
    except ImportError:
        pytest.skip("reportlab no disponible")


# ── Tests ConfigLoader ─────────────────────────────────────────────────

class TestConfigLoader:

    def test_load_valid_config(self, demo_config_path):
        from core.config_loader import ConfigLoader
        config = ConfigLoader(demo_config_path).load("test_client")
        assert config.client.name == "Test Client"
        assert config.client.id == "test_client"

    def test_config_has_correct_fields(self, loaded_config):
        assert len(loaded_config.extraction.fields) == 3
        assert loaded_config.field_names == [
            "numero_factura", "total", "nombre_emisor"
        ]

    def test_required_fields(self, loaded_config):
        assert "numero_factura" in loaded_config.required_fields
        assert "total" in loaded_config.required_fields
        assert "nombre_emisor" not in loaded_config.required_fields

    def test_validation_rules_parsed(self, loaded_config):
        rules = loaded_config.validation_rules
        assert len(rules) == 1
        assert rules[0].field == "total"

    def test_config_not_found_raises(self, demo_config_path):
        from core.config_loader import ConfigLoader
        with pytest.raises(FileNotFoundError):
            ConfigLoader(demo_config_path).load("nonexistent")

    def test_config_cached(self, demo_config_path):
        from core.config_loader import ConfigLoader
        loader = ConfigLoader(demo_config_path)
        c1 = loader.load("test_client")
        c2 = loader.load("test_client")
        assert c1 is c2

    def test_list_clients(self, demo_config_path):
        from core.config_loader import ConfigLoader
        clients = ConfigLoader(demo_config_path).list_clients()
        assert "test_client" in clients


# ── Tests PDFReader ────────────────────────────────────────────────────

class TestPDFReader:

    def test_read_valid_pdf(self, sample_pdf_path):
        from core.ingestion.pdf_reader import PDFReader
        result = PDFReader().read(sample_pdf_path)
        assert result.success is True
        assert result.n_pages >= 1
        assert result.word_count > 0
        assert "FV-TEST-001" in result.full_text

    def test_read_nonexistent_file(self, tmp_path):
        from core.ingestion.pdf_reader import PDFReader
        result = PDFReader().read(tmp_path / "no_existe.pdf")
        assert result.success is False
        assert result.error is not None

    def test_read_non_pdf_file(self, tmp_path):
        from core.ingestion.pdf_reader import PDFReader
        txt = tmp_path / "doc.txt"
        txt.write_text("contenido de prueba", encoding="utf-8")
        result = PDFReader().read(txt)
        assert result.success is False
        assert "formato" in result.error.lower()

    def test_clean_text_removes_empty_lines(self):
        from core.ingestion.pdf_reader import PDFReader
        raw   = "Línea 1\n\n\n\nLínea 2\n   \nLínea 3"
        clean = PDFReader._clean_text(raw)
        assert "Línea 1" in clean
        assert "Línea 2" in clean
        assert "   " not in clean

    def test_word_count_property(self, sample_pdf_path):
        from core.ingestion.pdf_reader import PDFReader
        result = PDFReader().read(sample_pdf_path)
        assert result.word_count == len(result.full_text.split())

    def test_is_empty_false_for_valid_pdf(self, sample_pdf_path):
        from core.ingestion.pdf_reader import PDFReader
        result = PDFReader().read(sample_pdf_path)
        assert result.is_empty is False