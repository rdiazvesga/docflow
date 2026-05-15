"""
Motor de validación de campos extraídos.

Aplica las reglas definidas en config.yaml y produce
un reporte con status por campo.
"""
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

from core.config_loader import ClientConfig

logger = logging.getLogger(__name__)


@dataclass
class FieldValidation:
    """Resultado de validación de un campo individual."""
    field_name: str
    value:      Any
    status:     str           # OK | WARNING | ERROR | MISSING
    messages:   list[str] = field(default_factory=list)


@dataclass
class ValidationReport:
    """Reporte completo de validación de un documento."""
    is_valid:          bool
    status:            str                   # OK | WARNING | ERROR
    fields:            list[FieldValidation]
    error_count:       int
    warning_count:     int
    missing_required:  list[str]

    def summary(self) -> str:
        return (
            f"status={self.status} | "
            f"errors={self.error_count} | "
            f"warnings={self.warning_count} | "
            f"missing={self.missing_required}"
        )


class RulesEngine:
    """
    Valida campos extraídos contra las reglas del config.yaml.

    Variables disponibles en cada expresión de regla:
      - 'value': el valor del campo que se valida
      - nombre de cualquier otro campo: su valor extraído

    Example:
        engine = RulesEngine()
        report = engine.validate(config, extracted_fields)
        print(report.summary())
    """

    def validate(
        self,
        config:           ClientConfig,
        extracted_fields: dict[str, Any],
    ) -> ValidationReport:
        """
        Valida todos los campos contra las reglas de configuración.

        Args:
            config:           Configuración del cliente.
            extracted_fields: Campos extraídos por el LLM.

        Returns:
            ValidationReport con status por campo y resumen global.
        """
        field_validations: list[FieldValidation] = []
        missing_required:  list[str]             = []

        # Validar presencia de campos requeridos
        for f_def in config.extraction.fields:
            value  = extracted_fields.get(f_def.name)
            status = "OK"
            msgs   = []

            if value is None and f_def.required:
                status = "MISSING"
                msgs.append("Campo requerido no encontrado en el documento")
                missing_required.append(f_def.name)

            field_validations.append(FieldValidation(
                field_name=f_def.name,
                value=value,
                status=status,
                messages=msgs,
            ))

        # Aplicar reglas de validación del config
        for rule in config.validation_rules:
            fv = next(
                (v for v in field_validations if v.field_name == rule.field),
                None,
            )
            if fv is None or fv.value is None:
                continue

            if rule.depends_on:
                if extracted_fields.get(rule.depends_on) is None:
                    continue

            passed, error = self._eval_rule(
                rule.rule, fv.value, extracted_fields
            )

            if not passed:
                fv.status = "WARNING" if not error else "ERROR"
                fv.messages.append(
                    f"Error al evaluar regla: {error}" if error else rule.message
                )

        # Calcular status global
        errors   = sum(1 for v in field_validations
                       if v.status in ("ERROR", "MISSING"))
        warnings = sum(1 for v in field_validations
                       if v.status == "WARNING")

        global_status = (
            "ERROR"   if errors   > 0 else
            "WARNING" if warnings > 0 else
            "OK"
        )

        report = ValidationReport(
            is_valid=errors == 0,
            status=global_status,
            fields=field_validations,
            error_count=errors,
            warning_count=warnings,
            missing_required=missing_required,
        )

        logger.info(
            "Validación: %s — %d errores, %d warnings",
            global_status, errors, warnings,
        )
        return report

    @staticmethod
    def _eval_rule(
        rule_expr:  str,
        value:      Any,
        all_fields: dict[str, Any],
    ) -> tuple[bool, Optional[str]]:
        """Evalúa expresión de regla de forma segura."""
        context = {"value": value, **all_fields}
        safe_builtins = {
            "len": len, "str": str, "int": int,
            "float": float, "abs": abs, "round": round,
            "True": True, "False": False, "None": None,
        }
        try:
            result = eval(rule_expr,                    # noqa: S307
                          {"__builtins__": safe_builtins},
                          context)
            return bool(result), None
        except Exception as e:
            return False, str(e)