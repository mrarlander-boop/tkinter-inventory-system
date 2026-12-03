"""Функции проверки данных формы товара и складских операций."""

from datetime import datetime
from typing import Iterable

from .models import CATEGORIES, DATE_FORMAT, UNITS, Product


class ValidationError(ValueError):
    """Исключение для ошибок валидации данных товара или операции."""


def parse_positive_float(
    raw_value: str,
    field_name: str,
    allow_zero: bool = False,
) -> float:
    """Преобразует строку в число с проверкой знака через try/except."""
    cleaned = raw_value.strip().replace(" ", "").replace(",", ".")
    if not cleaned:
        raise ValidationError(f"Поле «{field_name}» обязательно для заполнения.")

    try:
        value = float(cleaned)
    except ValueError as exc:
        raise ValidationError(f"Поле «{field_name}» должно содержать число.") from exc

    if allow_zero:
        if value < 0:
            raise ValidationError(
                f"Поле «{field_name}» не может быть отрицательным числом."
            )
    else:
        if value <= 0:
            raise ValidationError(
                f"Поле «{field_name}» должно быть положительным числом (больше 0)."
            )

    return round(value, 3)


def validate_date_string(date_raw: str, field_name: str = "Дата поступления") -> str:
    """Проверяет формат даты ДД.ММ.ГГГГ с помощью try/except."""
    cleaned = date_raw.strip()
    if not cleaned:
        raise ValidationError(f"Поле «{field_name}» обязательно для заполнения.")

    try:
        parsed = datetime.strptime(cleaned, DATE_FORMAT).date()
    except ValueError as exc:
        raise ValidationError(
            f"Поле «{field_name}» должно быть в формате ДД.ММ.ГГГГ (например, 03.12.2026)."
        ) from exc

    return parsed.strftime(DATE_FORMAT)


def validate_product_data(
    sku_raw: str,
    name_raw: str,
    category_raw: str,
    manufacturer_raw: str,
    price_raw: str,
    quantity_raw: str,
    unit_raw: str,
    arrival_date_raw: str,
    min_stock_raw: str,
    existing_products: Iterable[Product],
    editing_sku: str | None = None,
) -> dict:
    """Проверяет все поля формы товара перед добавлением или редактированием."""
    sku = sku_raw.strip()
    name = name_raw.strip()
    category = category_raw.strip()
    manufacturer = manufacturer_raw.strip()
    unit = unit_raw.strip()

    if not sku:
        raise ValidationError("Поле «Артикул» обязательно для заполнения.")
    if not name:
        raise ValidationError("Поле «Название» обязательно для заполнения.")
    if not category or category not in CATEGORIES:
        raise ValidationError("Выберите категорию товара из списка.")
    if not manufacturer:
        raise ValidationError("Поле «Производитель» обязательно для заполнения.")
    if not unit or unit not in UNITS:
        raise ValidationError("Выберите единицу измерения из списка.")

    # Проверка уникальности артикула
    normalized_sku = sku.casefold()
    editing_norm = editing_sku.casefold() if editing_sku else None
    for item in existing_products:
        if item.sku.casefold() == normalized_sku and item.sku.casefold() != editing_norm:
            raise ValidationError(
                f"Товар с артикулом «{sku}» уже существует. Артикул не должен повторяться."
            )

    price = round(parse_positive_float(price_raw, "Цена", allow_zero=False), 2)
    # При добавлении количество строго > 0; при редактировании допускается 0 (отсутствующий товар)
    quantity = parse_positive_float(
        quantity_raw,
        "Количество",
        allow_zero=editing_sku is not None,
    )
    min_stock = parse_positive_float(
        min_stock_raw,
        "Минимальный остаток",
        allow_zero=True,
    )
    arrival_date = validate_date_string(arrival_date_raw, "Дата поступления")

    return {
        "sku": sku,
        "name": name,
        "category": category,
        "manufacturer": manufacturer,
        "price": price,
        "quantity": quantity,
        "unit": unit,
        "arrival_date": arrival_date,
        "min_stock": min_stock,
    }
