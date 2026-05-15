"""
Extractor de campos con OpenAI LLM.

Responsabilidad única: llamar a la API de OpenAI con el prompt
construido por PromptBuilder y parsear la respuesta JSON.
"""
import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from openai import OpenAI, RateLimitError, APIError

from core.config_loader import ClientConfig
from core.extraction.prompt_builder import PromptBuilder

logger = logging.getLogger(__name__)

# Costo aproximado gpt-4o-mini (USD por 1K tokens)
COST_PER_1K_INPUT  = 0.00015
COST_PER_1K_OUTPUT = 0.00060


@dataclass
class ExtractionResult:
    """Resultado de la extracción de campos de un documento."""
    success:       bool
    fields:        dict[str, Any]
    raw_response:  str
    model_used:    str
    tokens_used:   int
    cost_usd:      float
    error:         Optional[str]  = None
    warnings:      list[str]      = field(default_factory=list)

    @property
    def extracted_count(self) -> int:
        return sum(1 for v in self.fields.values() if v is not None)


class LLMExtractor:
    """
    Extrae campos estructurados de texto usando OpenAI.

    Usa gpt-4o-mini por defecto: costo ~$0.002 por documento.

    Example:
        extractor = LLMExtractor(api_key="sk-...")
        result = extractor.extract(config, document_text)
        print(result.fields)
    """

    def __init__(
        self,
        api_key:     str,
        model:       str   = "gpt-4o-mini",
        max_retries: int   = 3,
        retry_delay: float = 2.0,
    ):
        self.client      = OpenAI(api_key=api_key)
        self.model       = model
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.builder     = PromptBuilder()

    def extract(
        self,
        config:        ClientConfig,
        document_text: str,
    ) -> ExtractionResult:
        """
        Extrae campos del documento usando el LLM.

        Args:
            config:        Configuración del cliente.
            document_text: Texto limpio extraído del PDF.

        Returns:
            ExtractionResult con los campos y metadatos.
        """
        if not document_text.strip():
            return ExtractionResult(
                success=False,
                fields={},
                raw_response="",
                model_used=self.model,
                tokens_used=0,
                cost_usd=0.0,
                error="El texto del documento está vacío",
            )

        system_msg, user_msg = self.builder.build(config, document_text)

        for attempt in range(1, self.max_retries + 1):
            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_msg},
                        {"role": "user",   "content": user_msg},
                    ],
                    temperature=0.0,
                    response_format={"type": "json_object"},
                )

                raw        = response.choices[0].message.content or ""
                tokens_in  = response.usage.prompt_tokens
                tokens_out = response.usage.completion_tokens
                cost = (
                    tokens_in  / 1000 * COST_PER_1K_INPUT +
                    tokens_out / 1000 * COST_PER_1K_OUTPUT
                )

                fields, warnings = self._parse_response(raw, config)

                result = ExtractionResult(
                    success=True,
                    fields=fields,
                    raw_response=raw,
                    model_used=self.model,
                    tokens_used=tokens_in + tokens_out,
                    cost_usd=round(cost, 6),
                    warnings=warnings,
                )
                logger.info(
                    "Extracción OK: %d campos (%d no-null), "
                    "%d tokens, $%.5f USD",
                    len(fields), result.extracted_count,
                    result.tokens_used, result.cost_usd,
                )
                return result

            except RateLimitError:
                logger.warning(
                    "Rate limit (intento %d/%d). Esperando %.1fs...",
                    attempt, self.max_retries, self.retry_delay * attempt,
                )
                time.sleep(self.retry_delay * attempt)

            except APIError as e:
                logger.error("Error API (intento %d): %s", attempt, e)
                if attempt == self.max_retries:
                    return ExtractionResult(
                        success=False, fields={}, raw_response="",
                        model_used=self.model, tokens_used=0, cost_usd=0.0,
                        error=f"Error API después de {self.max_retries} intentos: {e}",
                    )
                time.sleep(self.retry_delay)

            except Exception as e:
                logger.error("Error inesperado: %s", e)
                return ExtractionResult(
                    success=False, fields={}, raw_response="",
                    model_used=self.model, tokens_used=0, cost_usd=0.0,
                    error=str(e),
                )

        return ExtractionResult(
            success=False, fields={}, raw_response="",
            model_used=self.model, tokens_used=0, cost_usd=0.0,
            error="Todos los reintentos fallaron",
        )

    def _parse_response(
        self,
        raw:    str,
        config: ClientConfig,
    ) -> tuple[dict[str, Any], list[str]]:
        """Parsea el JSON de respuesta y normaliza tipos."""
        warnings = []

        try:
            extracted = json.loads(raw)
        except json.JSONDecodeError:
            # Intentar extraer JSON si viene con texto alrededor
            match = re.search(r'\{.*\}', raw, re.DOTALL)
            if match:
                try:
                    extracted = json.loads(match.group())
                    warnings.append("JSON extraído de respuesta con texto adicional")
                except Exception:
                    extracted = {}
            else:
                extracted = {}

        fields: dict[str, Any] = {}
        field_defs = {f.name: f for f in config.extraction.fields}

        for name, f_def in field_defs.items():
            value = extracted.get(name)

            if value is not None:
                if f_def.type == "number":
                    value = self._to_number(value, name, warnings)
                elif f_def.type == "string":
                    value = str(value).strip() if value else None
                elif f_def.type == "boolean":
                    value = bool(value)

            fields[name] = value

            if f_def.required and value is None:
                warnings.append(f"Campo requerido '{name}' no extraído")

        return fields, warnings

    @staticmethod
    def _to_number(
        value:    Any,
        name:     str,
        warnings: list[str],
    ) -> Optional[float]:
        """Convierte valor a número limpiando formato colombiano."""
        if value is None:
            return None
        if isinstance(value, (int, float)):
            return float(value)
        clean = str(value).replace("$", "").replace(".", "").replace(",", ".").strip()
        try:
            return float(clean)
        except ValueError:
            warnings.append(f"No se pudo convertir '{value}' a número para '{name}'")
            return None