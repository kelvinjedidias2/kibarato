"""Validação sintática, não comprovação de inscrição ou enquadramento fiscal."""
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from django.core.exceptions import ValidationError


def normalize_cnpj(value):
    # Preservar letras e zeros à esquerda. Aceitar máscara oficial.
    value = value.strip()
    if not value.isascii():
        raise ValidationError("CNPJ deve conter somente caracteres ASCII.")
    value = value.upper()
    if re.fullmatch(r"[0-9A-Z]{2}\.[0-9A-Z]{3}\.[0-9A-Z]{3}/[0-9A-Z]{4}-[0-9]{2}", value):
        value = value.replace(".", "").replace("/", "").replace("-", "")
    if not re.fullmatch(r"[0-9A-Z]{12}[0-9]{2}", value) or len(set(value)) == 1:
        raise ValidationError("CNPJ inválido: informe 12 caracteres alfanuméricos e 2 dígitos.")
    return value


def validate_cnpj(value):
    value = normalize_cnpj(value)
    def digit(body, weights):
        remainder = sum((ord(char) - 48) * weight for char, weight in zip(body, weights)) % 11
        return str(0 if remainder < 2 else 11 - remainder)
    first = digit(value[:12], (5,4,3,2,9,8,7,6,5,4,3,2))
    second = digit(value[:12] + first, (6,5,4,3,2,9,8,7,6,5,4,3,2))
    if value[-2:] != first + second:
        raise ValidationError("Dígitos verificadores do CNPJ inválidos.")


def validate_timezone(value):
    try:
        ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError):
        raise ValidationError("Informe um fuso horário IANA válido, por exemplo America/Boa_Vista.")
