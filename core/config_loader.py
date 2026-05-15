"""
Cargador de configuración de clientes.

Lee el config.yaml de un cliente y lo expone como objeto
tipado con Pydantic. El motor de extracción nunca accede
directamente al YAML; solo trabaja con ClientConfig.
"""
import logging
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel

logger = logging.getLogger(__name__)


# ── Modelos Pydantic ──────────────────────────────────────────────────

class FieldDefinition(BaseModel):
    """Define un campo a extraer del documento."""
    name:        str
    description: str
    type:        str              # string | number | date | boolean
    required:    bool  = True
    example:     Optional[Any] = None   # puede ser str, int, float, etc.


class ValidationRule(BaseModel):
    """Regla de validación para un campo."""
    field:      str
    rule:       str               # expresión Python evaluable
    message:    str
    depends_on: Optional[str] = None


class ExcelReportConfig(BaseModel):
    enabled:           bool       = True
    filename_template: str        = "reporte_{client_id}_{date}.xlsx"
    sheet_name:        str        = "Documentos"
    columns:           list[str]  = []


class SummaryConfig(BaseModel):
    enabled: bool      = True
    metrics: list[str] = []


class ReportingConfig(BaseModel):
    excel:   ExcelReportConfig = ExcelReportConfig()
    summary: SummaryConfig     = SummaryConfig()


class ExtractionConfig(BaseModel):
    document_description: str
    fields:               list[FieldDefinition]


class ClientInfo(BaseModel):
    name:          str
    id:            str
    document_type: str
    language:      str = "es"
    description:   str = ""


class ClientConfig(BaseModel):
    """Configuración completa de un cliente. Inmutable una vez cargada."""
    client:     ClientInfo
    extraction: ExtractionConfig
    validation: dict              = {}   # raw dict para el rules engine
    reporting:  ReportingConfig   = ReportingConfig()

    @property
    def field_names(self) -> list[str]:
        return [f.name for f in self.extraction.fields]

    @property
    def required_fields(self) -> list[str]:
        return [f.name for f in self.extraction.fields if f.required]

    @property
    def validation_rules(self) -> list[ValidationRule]:
        raw_rules = self.validation.get("rules", [])
        return [ValidationRule(**r) for r in raw_rules]


# ── Loader ─────────────────────────────────────────────────────────────

class ConfigLoader:
    """
    Carga y cachea configuraciones de clientes desde archivos YAML.

    Example:
        loader = ConfigLoader(clients_dir=Path("clients"))
        config = loader.load("demo")
        print(config.client.name)
    """

    def __init__(self, clients_dir: Path):
        self.clients_dir = Path(clients_dir)
        self._cache: dict[str, ClientConfig] = {}

    def load(self, client_id: str) -> ClientConfig:
        """
        Carga la configuración de un cliente.

        Args:
            client_id: Nombre del directorio del cliente dentro de clients_dir.

        Returns:
            ClientConfig tipado y validado.

        Raises:
            FileNotFoundError: si el directorio o config.yaml no existe.
            ValueError: si el YAML tiene estructura inválida.
        """
        if client_id in self._cache:
            return self._cache[client_id]

        config_path = self.clients_dir / client_id / "config.yaml"

        if not config_path.exists():
            raise FileNotFoundError(
                f"Configuración no encontrada: {config_path}\n"
                f"Crea el directorio clients/{client_id}/ con un config.yaml"
            )

        with open(config_path, encoding="utf-8") as f:
            raw = yaml.safe_load(f)

        try:
            config = ClientConfig(**raw)
        except Exception as e:
            raise ValueError(
                f"Error en config.yaml del cliente '{client_id}': {e}"
            ) from e

        self._cache[client_id] = config
        logger.info(
            "Config cargada: %s (%s) — %d campos a extraer",
            config.client.name,
            client_id,
            len(config.extraction.fields),
        )
        return config

    def list_clients(self) -> list[str]:
        """Lista los clientes disponibles en clients_dir."""
        if not self.clients_dir.exists():
            return []
        return [
            d.name for d in self.clients_dir.iterdir()
            if d.is_dir() and (d / "config.yaml").exists()
        ]

    def reload(self, client_id: str) -> ClientConfig:
        """Recarga la configuración descartando el caché."""
        self._cache.pop(client_id, None)
        return self.load(client_id)
