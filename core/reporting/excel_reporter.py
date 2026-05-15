"""
Generador de reportes Excel para DocFlow.

Responsabilidad única: tomar los datos extraídos y producir
un archivo Excel bien formateado según la configuración del cliente.
"""
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from core.config_loader import ClientConfig

logger = logging.getLogger(__name__)


class ExcelReporter:
    """
    Genera reportes Excel consolidados de documentos procesados.

    El reporte incluye:
      - Hoja principal con todos los campos extraídos
      - Hoja de resumen con métricas
      - Formato profesional con colores y tipografía clara

    Example:
        reporter = ExcelReporter()
        path = reporter.generate(
            config=config,
            records=[{"numero_factura": "FV-001", "total": 1000000}],
            output_dir=Path("outputs"),
        )
    """

    COLOR_HEADER    = "1F3864"
    COLOR_SUBHEADER = "2F5496"
    COLOR_ACCENT    = "D6E4F0"
    COLOR_ERROR     = "FFCCCC"
    COLOR_WARNING   = "FFF2CC"
    COLOR_OK        = "E2EFDA"

    def generate(
        self,
        config:     ClientConfig,
        records:    list[dict[str, Any]],
        output_dir: Path,
        filename:   str = "",
    ) -> Path:
        """
        Genera el archivo Excel.

        Args:
            config:     Configuración del cliente.
            records:    Lista de dicts con los campos extraídos.
            output_dir: Directorio donde guardar el archivo.
            filename:   Nombre del archivo (auto-generado si vacío).

        Returns:
            Path al archivo Excel generado.
        """
        if not filename:
            date_str = datetime.now().strftime("%Y%m%d_%H%M")
            filename = config.reporting.excel.filename_template.format(
                client_id=config.client.id,
                date=date_str,
            )

        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / filename

        wb = Workbook()
        self._build_main_sheet(wb, config, records)
        self._build_summary_sheet(wb, config, records)

        wb.save(str(output_path))
        logger.info(
            "Excel generado: %s (%d registros)",
            output_path.name, len(records),
        )
        return output_path

    def _build_main_sheet(
        self,
        wb:      Workbook,
        config:  ClientConfig,
        records: list[dict[str, Any]],
    ) -> None:
        """Construye la hoja principal con los datos extraídos."""
        ws = wb.active
        ws.title = config.reporting.excel.sheet_name

        columns     = config.reporting.excel.columns or config.field_names
        has_status  = any("validation_status" in r for r in records)
        display_cols = (["validation_status"] + columns) if has_status else columns
        n_cols       = len(display_cols)

        # ── Título ────────────────────────────────────────────────────
        ws.merge_cells(f"A1:{get_column_letter(n_cols)}1")
        cell = ws["A1"]
        cell.value = (
            f"Reporte de {config.client.document_type.upper()} "
            f"— {config.client.name}"
        )
        cell.font      = Font(name="Calibri", size=14, bold=True,
                              color="FFFFFF")
        cell.fill      = PatternFill("solid", fgColor=self.COLOR_HEADER)
        cell.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 25

        # ── Fecha generación ──────────────────────────────────────────
        ws.merge_cells(f"A2:{get_column_letter(n_cols)}2")
        cell = ws["A2"]
        cell.value = (
            f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')} "
            f"— Total: {len(records)} documentos"
        )
        cell.font      = Font(name="Calibri", size=10, italic=True,
                              color="FFFFFF")
        cell.fill      = PatternFill("solid", fgColor=self.COLOR_SUBHEADER)
        cell.alignment = Alignment(horizontal="center")

        # ── Headers ───────────────────────────────────────────────────
        hrow = 3
        for ci, col_name in enumerate(display_cols, start=1):
            cell = ws.cell(row=hrow, column=ci)
            cell.value     = col_name.replace("_", " ").upper()
            cell.font      = Font(name="Calibri", size=10, bold=True,
                                  color="FFFFFF")
            cell.fill      = PatternFill("solid", fgColor=self.COLOR_HEADER)
            cell.alignment = Alignment(horizontal="center",
                                       vertical="center", wrap_text=True)
            cell.border    = self._thin_border()
        ws.row_dimensions[hrow].height = 30

        # ── Datos ─────────────────────────────────────────────────────
        for ri, record in enumerate(records, start=hrow + 1):
            vstatus    = record.get("validation_status", "OK")
            row_color  = {
                "ERROR":   self.COLOR_ERROR,
                "WARNING": self.COLOR_WARNING,
            }.get(vstatus, "FFFFFF" if ri % 2 == 0 else self.COLOR_ACCENT)

            for ci, col_name in enumerate(display_cols, start=1):
                cell        = ws.cell(row=ri, column=ci)
                value       = record.get(col_name)
                cell.value  = value
                cell.font   = Font(name="Calibri", size=9)
                cell.fill   = PatternFill("solid", fgColor=row_color)
                cell.border = self._thin_border()

                if isinstance(value, (int, float)):
                    cell.alignment = Alignment(horizontal="right")
                    if col_name in ("subtotal", "iva", "total"):
                        cell.number_format = "#,##0"
                else:
                    cell.alignment = Alignment(horizontal="left")

        # ── Ajustar anchos ────────────────────────────────────────────
        for ci, col_name in enumerate(display_cols, start=1):
            max_len = max(
                len(col_name),
                max(
                    (len(str(r.get(col_name, "") or "")) for r in records),
                    default=0,
                ),
            )
            ws.column_dimensions[get_column_letter(ci)].width = min(
                max_len + 3, 40
            )

        ws.freeze_panes = ws.cell(row=hrow + 1, column=1)

    def _build_summary_sheet(
        self,
        wb:      Workbook,
        config:  ClientConfig,
        records: list[dict[str, Any]],
    ) -> None:
        """Construye hoja de resumen con métricas."""
        ws      = wb.create_sheet("Resumen")
        total   = len(records)
        errors  = sum(1 for r in records
                      if r.get("validation_status") == "ERROR")
        warnings = sum(1 for r in records
                       if r.get("validation_status") == "WARNING")
        ok_count = total - errors - warnings

        rows = [
            ("RESUMEN DE PROCESAMIENTO", ""),
            ("", ""),
            ("Cliente",                  config.client.name),
            ("Tipo de documento",        config.client.document_type),
            ("Generado",                 datetime.now().strftime("%d/%m/%Y %H:%M")),
            ("", ""),
            ("Total documentos",         total),
            ("Correctos (OK)",           ok_count),
            ("Con advertencias",         warnings),
            ("Con errores",              errors),
        ]

        # Monto total si hay campo numérico de total
        total_field = next(
            (f for f in config.field_names if "total" in f.lower()), None
        )
        if total_field and "total_monto" in config.reporting.summary.metrics:
            monto = sum(
                float(r.get(total_field, 0) or 0) for r in records
            )
            rows.append(("Monto total procesado",
                          f"${monto:,.0f} COP"))

        for ri, (label, value) in enumerate(rows, start=1):
            ca = ws.cell(row=ri, column=1, value=label)
            cb = ws.cell(row=ri, column=2, value=value)

            if label and not value:
                ca.font = Font(name="Calibri", size=12, bold=True,
                               color="FFFFFF")
                ca.fill = PatternFill("solid", fgColor=self.COLOR_HEADER)
                ws.merge_cells(f"A{ri}:B{ri}")
            elif label:
                ca.font = Font(name="Calibri", size=10, bold=True)
                cb.font = Font(name="Calibri", size=10)

        ws.column_dimensions["A"].width = 35
        ws.column_dimensions["B"].width = 25

    @staticmethod
    def _thin_border() -> Border:
        side = Side(style="thin", color="CCCCCC")
        return Border(left=side, right=side, top=side, bottom=side)