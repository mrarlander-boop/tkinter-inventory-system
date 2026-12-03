"""Сохранение и загрузка товаров и журнала операций в отдельных CSV-файлах."""

import csv
from pathlib import Path
from typing import Sequence

from .models import OperationRecord, Product


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DEFAULT_PRODUCTS_FILE = DATA_DIR / "products.csv"
DEFAULT_OPERATIONS_FILE = DATA_DIR / "operations.csv"

PRODUCT_FIELDS: tuple[str, ...] = (
    "sku",
    "name",
    "category",
    "manufacturer",
    "price",
    "quantity",
    "unit",
    "arrival_date",
    "min_stock",
    "total_cost",
)

OPERATION_FIELDS: tuple[str, ...] = (
    "op_id",
    "op_date",
    "sku",
    "product_name",
    "operation",
    "quantity_delta",
    "unit",
    "remaining_stock",
)


class StorageError(RuntimeError):
    """Исключение при ошибках чтения или записи CSV-файлов."""


def save_products_to_csv(file_path: str | Path, products: Sequence[Product]) -> None:
    """Сохраняет каталог товаров в отдельный CSV-файл (UTF-8 с BOM)."""
    target = Path(file_path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=PRODUCT_FIELDS, delimiter=";")
            writer.writeheader()
            for item in products:
                writer.writerow(
                    {
                        "sku": item.sku,
                        "name": item.name,
                        "category": item.category,
                        "manufacturer": item.manufacturer,
                        "price": item.price,
                        "quantity": item.quantity,
                        "unit": item.unit,
                        "arrival_date": item.arrival_date,
                        "min_stock": item.min_stock,
                        "total_cost": item.total_cost,
                    }
                )
    except (OSError, csv.Error, ValueError) as exc:
        raise StorageError(
            f"Не удалось сохранить каталог товаров в «{target}»: {exc}"
        ) from exc


def load_products_from_csv(file_path: str | Path) -> list[Product]:
    """Загружает каталог товаров из CSV, восстанавливая остатки и пересчитывая стоимость."""
    target = Path(file_path)
    if not target.exists():
        return []

    products: list[Product] = []
    try:
        with target.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, delimiter=";")
            if reader.fieldnames is None:
                return []

            for row_num, row in enumerate(reader, start=2):
                if not row or not any((val or "").strip() for val in row.values()):
                    continue
                try:
                    price = round(float((row.get("price") or "0").strip()), 2)
                    quantity = round(float((row.get("quantity") or "0").strip()), 3)
                    min_stock = round(float((row.get("min_stock") or "0").strip()), 3)
                except ValueError as exc:
                    raise StorageError(
                        f"Повреждены числовые данные в строке {row_num} файла «{target}»."
                    ) from exc

                products.append(
                    Product(
                        sku=(row.get("sku") or "").strip(),
                        name=(row.get("name") or "").strip(),
                        category=(row.get("category") or "").strip(),
                        manufacturer=(row.get("manufacturer") or "").strip(),
                        price=price,
                        quantity=quantity,
                        unit=(row.get("unit") or "шт.").strip(),
                        arrival_date=(row.get("arrival_date") or "").strip(),
                        min_stock=min_stock,
                    )
                )
    except StorageError:
        raise
    except (OSError, csv.Error, UnicodeError) as exc:
        raise StorageError(
            f"Не удалось загрузить каталог товаров из «{target}»: {exc}"
        ) from exc

    return products


def save_operations_to_csv(
    file_path: str | Path,
    operations: Sequence[OperationRecord],
) -> None:
    """Сохраняет журнал складских операций в отдельный CSV-файл (UTF-8 с BOM)."""
    target = Path(file_path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=OPERATION_FIELDS, delimiter=";")
            writer.writeheader()
            for op in operations:
                writer.writerow(
                    {
                        "op_id": op.op_id,
                        "op_date": op.op_date,
                        "sku": op.sku,
                        "product_name": op.product_name,
                        "operation": op.operation,
                        "quantity_delta": op.quantity_delta,
                        "unit": op.unit,
                        "remaining_stock": op.remaining_stock,
                    }
                )
    except (OSError, csv.Error, ValueError) as exc:
        raise StorageError(
            f"Не удалось сохранить журнал операций в «{target}»: {exc}"
        ) from exc


def load_operations_from_csv(file_path: str | Path) -> list[OperationRecord]:
    """Загружает журнал складских операций из отдельного CSV-файла."""
    target = Path(file_path)
    if not target.exists():
        return []

    operations: list[OperationRecord] = []
    try:
        with target.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file, delimiter=";")
            if reader.fieldnames is None:
                return []

            for row_num, row in enumerate(reader, start=2):
                if not row or not any((val or "").strip() for val in row.values()):
                    continue
                try:
                    op_id = int((row.get("op_id") or str(row_num - 1)).strip())
                    qty_delta = round(float((row.get("quantity_delta") or "0").strip()), 3)
                    remaining = round(float((row.get("remaining_stock") or "0").strip()), 3)
                except ValueError as exc:
                    raise StorageError(
                        f"Повреждены числовые данные в строке {row_num} файла «{target}»."
                    ) from exc

                operations.append(
                    OperationRecord(
                        op_id=op_id,
                        op_date=(row.get("op_date") or "").strip(),
                        sku=(row.get("sku") or "").strip(),
                        product_name=(row.get("product_name") or "").strip(),
                        operation=(row.get("operation") or "").strip(),
                        quantity_delta=qty_delta,
                        unit=(row.get("unit") or "шт.").strip(),
                        remaining_stock=remaining,
                    )
                )
    except StorageError:
        raise
    except (OSError, csv.Error, UnicodeError) as exc:
        raise StorageError(
            f"Не удалось загрузить журнал операций из «{target}»: {exc}"
        ) from exc

    return operations
