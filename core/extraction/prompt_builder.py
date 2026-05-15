"""
Constructor de prompts para extracción de campos con LLM.

Responsabilidad única: construir el prompt que se envía a OpenAI
a partir de la configuración del cliente y el texto del documento.
"""
import json
import logging

from core.config_loader import ClientConfig

logger = logging.getLogger(__name__)


class PromptBuilder:
    """
    Construye prompts optimizados para extracción estructurada.

    Example:
        builder = PromptBuilder()
        system_msg, user_msg = builder.build(config, document_text)
    """

    SYSTEM_TEMPLATE = """Eres un experto en extracción de información \
estructurada de documentos empresariales en español.
Tu tarea es leer el texto de un documento y extraer campos específicos \
con alta precisión.

REGLAS ESTRICTAS:
1. Responde ÚNICAMENTE con un objeto JSON válido, sin texto adicional.
2. Si un campo no aparece en el documento, usa null (no inventes valores).
3. Para campos numéricos, extrae solo el número sin símbolos de moneda \
ni puntos de miles.
4. Mantén el formato exacto pedido para fechas y textos.
5. Si hay ambigüedad, elige el valor más probable según el contexto.

TIPO DE DOCUMENTO: {document_type}
DESCRIPCIÓN: {document_description}"""

    USER_TEMPLATE = """Extrae los siguientes campos del documento:

{fields_description}

ESQUEMA DE RESPUESTA JSON:
{json_schema}

TEXTO DEL DOCUMENTO:
---
{document_text}
---

Responde con el JSON de extracción:"""

    def build(
        self,
        config:         ClientConfig,
        document_text:  str,
        max_text_chars: int = 8000,
    ) -> tuple[str, str]:
        """
        Construye el par (system_message, user_message) para OpenAI.

        Args:
            config:         Configuración del cliente.
            document_text:  Texto extraído del PDF.
            max_text_chars: Límite de caracteres para evitar tokens excesivos.

        Returns:
            Tuple (system_message, user_message).
        """
        if len(document_text) > max_text_chars:
            document_text = document_text[:max_text_chars]
            logger.warning(
                "Texto truncado a %d caracteres", max_text_chars
            )

        system_msg = self.SYSTEM_TEMPLATE.format(
            document_type=config.client.document_type,
            document_description=config.extraction.document_description.strip(),
        )

        user_msg = self.USER_TEMPLATE.format(
            fields_description=self._build_fields_description(config),
            json_schema=self._build_json_schema(config),
            document_text=document_text,
        )

        logger.debug(
            "Prompt: %d chars system, %d chars user",
            len(system_msg), len(user_msg),
        )
        return system_msg, user_msg

    def _build_fields_description(self, config: ClientConfig) -> str:
        """Descripción legible de los campos a extraer."""
        lines = []
        for field in config.extraction.fields:
            req  = "REQUERIDO" if field.required else "opcional"
            line = f"- {field.name} ({field.type}, {req}): {field.description}"
            if field.example is not None:
                line += f" | Ejemplo: {field.example}"
            lines.append(line)
        return "\n".join(lines)

    def _build_json_schema(self, config: ClientConfig) -> str:
        """Esquema JSON esperado con tipos y ejemplos."""
        schema = {}
        for field in config.extraction.fields:
            if field.type == "number":
                schema[field.name] = field.example if field.example is not None else 0
            elif field.type == "boolean":
                schema[field.name] = True
            else:
                schema[field.name] = field.example or f"<{field.name}>"
        return json.dumps(schema, ensure_ascii=False, indent=2)