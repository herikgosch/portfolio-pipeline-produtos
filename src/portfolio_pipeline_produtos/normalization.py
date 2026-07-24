from __future__ import annotations

import math
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from .errors import StructuralError


EMPTY_VALUES = (None, "")
BOOLEAN_TRUE = {"true", "1", "yes", "sim"}
BOOLEAN_FALSE = {"false", "0", "no", "nao", "não"}
IDENTIFIER_SEPARATORS = re.compile(r"[-_ ]")


def collapse_spaces(value: Any) -> str:
    if value is None:
        return ""
    return " ".join(str(value).strip().split())


def fold_text(value: Any) -> str:
    text = collapse_spaces(value).casefold()
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def normalize_identifier(value: Any) -> str:
    text = collapse_spaces(value)
    if not text:
        return ""
    normalized = IDENTIFIER_SEPARATORS.sub("", text.upper())
    if not normalized or not re.fullmatch(r"[A-Z0-9]+", normalized):
        raise ValueError("O identificador contém caracteres incompatíveis.")
    return normalized


def parse_boolean(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        raise ValueError("O booleano está vazio.")
    normalized = fold_text(value)
    if normalized in BOOLEAN_TRUE:
        return True
    if normalized in BOOLEAN_FALSE:
        return False
    raise ValueError("O valor booleano deve ser explícito.")


def parse_decimal(value: Any, *, nonnegative: bool = True) -> Decimal:
    if isinstance(value, bool):
        raise ValueError("Booleanos não são números.")
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("NaN e infinito não são aceitos.")
        text = str(value)
    elif isinstance(value, Decimal):
        number = value
        if not number.is_finite():
            raise ValueError("NaN e infinito não são aceitos.")
        if nonnegative and number < 0:
            raise ValueError("Valores negativos não são aceitos.")
        return number
    elif isinstance(value, int):
        text = str(value)
    else:
        text = collapse_spaces(value)
    if not text:
        raise ValueError("O valor numérico está vazio.")
    if "," in text and "." in text:
        raise ValueError("O formato numérico é ambíguo.")
    if text.count(",") > 1 or text.count(".") > 1:
        raise ValueError("Separadores de milhar não são aceitos.")
    if not re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?", text):
        raise ValueError("O formato numérico é incompatível.")
    try:
        number = Decimal(text.replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError("O formato numérico é incompatível.") from exc
    if not number.is_finite():
        raise ValueError("NaN e infinito não são aceitos.")
    if nonnegative and number < 0:
        raise ValueError("Valores negativos não são aceitos.")
    return number


def parse_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = collapse_spaces(value)
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ValueError("A data deve usar o formato ISO yyyy-mm-dd.") from exc


def parse_datetime(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value.replace(tzinfo=None)
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    text = collapse_spaces(value)
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValueError("A data e hora devem usar formato ISO.") from exc
    return parsed.replace(tzinfo=None)


def normalize_value(
    value: Any,
    data_type: str,
    *,
    allowed_values: tuple[str, ...] = (),
) -> Any:
    if value in EMPTY_VALUES or collapse_spaces(value) == "":
        return None
    if data_type == "identifier":
        return normalize_identifier(value)
    if data_type == "text":
        return collapse_spaces(value)
    if data_type == "boolean":
        return parse_boolean(value)
    if data_type == "date":
        return parse_date(value)
    if data_type == "datetime":
        return parse_datetime(value)
    if data_type == "decimal":
        return parse_decimal(value)
    if data_type == "enum":
        normalized = collapse_spaces(value).upper()
        if normalized not in allowed_values:
            raise ValueError("O valor não pertence à enumeração permitida.")
        return normalized
    raise StructuralError("O contrato contém um tipo desconhecido.")


def values_equivalent(left: Any, right: Any, tolerance: Decimal | None = None) -> bool:
    if left is None or right is None:
        return left is right
    if isinstance(left, Decimal) and isinstance(right, Decimal):
        if tolerance is None:
            return left == right
        return abs(left - right) <= tolerance
    if isinstance(left, (date, datetime)) and isinstance(right, type(left)):
        return left == right
    if isinstance(left, bool) and isinstance(right, bool):
        return left is right
    return fold_text(left) == fold_text(right)

