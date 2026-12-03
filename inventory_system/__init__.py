"""Пакет приложения «Система учёта товаров»."""

from .models import (
    CATEGORIES,
    OP_ADD,
    OP_DELETE,
    OP_EDIT,
    OP_IN,
    OP_OUT,
    UNITS,
    OperationRecord,
    Product,
)

__all__ = [
    "CATEGORIES",
    "OP_ADD",
    "OP_DELETE",
    "OP_EDIT",
    "OP_IN",
    "OP_OUT",
    "OperationRecord",
    "Product",
    "UNITS",
]
