"""Бизнес-логика учёта товаров: CRUD, приход, расход, поиск, фильтрация, сортировка и отчёты."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Iterable, Sequence

from .models import (
    DATE_FORMAT,
    OP_ADD,
    OP_DELETE,
    OP_EDIT,
    OP_IN,
    OP_OUT,
    OperationRecord,
    Product,
    format_money,
    format_number,
)
from .validation import ValidationError, parse_positive_float, validate_date_string


@dataclass(frozen=True)
class InventorySummary:
    """Общие показатели склада."""

    item_count: int
    total_units: float
    total_value: float
    low_stock_count: int
    out_of_stock_count: int


def find_product_by_sku(products: Iterable[Product], sku: str) -> Product | None:
    """Находит товар по артикулу (без учёта регистра)."""
    norm = sku.strip().casefold()
    for item in products:
        if item.sku.casefold() == norm:
            return item
    return None


def next_operation_id(operations: Iterable[OperationRecord]) -> int:
    """Вычисляет следующий идентификатор записи журнала операций."""
    return max((op.op_id for op in operations), default=0) + 1


def record_operation(
    operations: list[OperationRecord],
    sku: str,
    product_name: str,
    operation: str,
    quantity_delta: float,
    unit: str,
    remaining_stock: float,
    op_date: str | None = None,
) -> OperationRecord:
    """Добавляет новую запись в журнал складских операций."""
    entry = OperationRecord(
        op_id=next_operation_id(operations),
        op_date=op_date or date.today().strftime(DATE_FORMAT),
        sku=sku,
        product_name=product_name,
        operation=operation,
        quantity_delta=quantity_delta,
        unit=unit,
        remaining_stock=remaining_stock,
    )
    operations.append(entry)
    return entry


def add_product(
    products: list[Product],
    operations: list[OperationRecord],
    validated_data: dict,
) -> Product:
    """Добавляет новый товар и регистрирует операцию добавления в журнале."""
    product = Product(**validated_data)
    products.append(product)
    record_operation(
        operations=operations,
        sku=product.sku,
        product_name=product.name,
        operation=OP_ADD,
        quantity_delta=product.quantity,
        unit=product.unit,
        remaining_stock=product.quantity,
        op_date=product.arrival_date,
    )
    return product


def update_product(
    products: list[Product],
    operations: list[OperationRecord],
    original_sku: str,
    validated_data: dict,
) -> Product:
    """Обновляет существующий товар, пересчитывает стоимость и пишет запись в журнал."""
    target_idx = None
    norm = original_sku.strip().casefold()
    for idx, item in enumerate(products):
        if item.sku.casefold() == norm:
            target_idx = idx
            break

    if target_idx is None:
        raise ValidationError("Выбранный товар не найден в каталоге.")

    updated = Product(**validated_data)
    products[target_idx] = updated
    record_operation(
        operations=operations,
        sku=updated.sku,
        product_name=updated.name,
        operation=OP_EDIT,
        quantity_delta=updated.quantity,
        unit=updated.unit,
        remaining_stock=updated.quantity,
    )
    return updated


def delete_product(
    products: list[Product],
    operations: list[OperationRecord],
    sku: str,
) -> Product:
    """Удаляет товар из каталога и регистрирует операцию удаления в журнале."""
    target_idx = None
    norm = sku.strip().casefold()
    for idx, item in enumerate(products):
        if item.sku.casefold() == norm:
            target_idx = idx
            break

    if target_idx is None:
        raise ValidationError("Выбранный товар не найден в каталоге.")

    removed = products.pop(target_idx)
    record_operation(
        operations=operations,
        sku=removed.sku,
        product_name=removed.name,
        operation=OP_DELETE,
        quantity_delta=removed.quantity,
        unit=removed.unit,
        remaining_stock=0.0,
    )
    return removed


def register_stock_in(
    products: list[Product],
    operations: list[OperationRecord],
    sku: str,
    amount_raw: str,
    op_date_raw: str,
) -> tuple[Product, OperationRecord]:
    """Оформляет приход товара на склад и увеличивает текущий остаток."""
    product = find_product_by_sku(products, sku)
    if product is None:
        raise ValidationError("Выбранный товар не найден в каталоге.")

    amount = parse_positive_float(amount_raw, "Количество поступления", allow_zero=False)
    op_date = validate_date_string(op_date_raw, "Дата операции")

    product.quantity = round(product.quantity + amount, 3)
    op = record_operation(
        operations=operations,
        sku=product.sku,
        product_name=product.name,
        operation=OP_IN,
        quantity_delta=amount,
        unit=product.unit,
        remaining_stock=product.quantity,
        op_date=op_date,
    )
    return product, op


def register_stock_out(
    products: list[Product],
    operations: list[OperationRecord],
    sku: str,
    amount_raw: str,
    op_date_raw: str,
) -> tuple[Product, OperationRecord]:
    """Оформляет расход/продажу товара с проверкой остатка и запретом отрицательного остатка."""
    product = find_product_by_sku(products, sku)
    if product is None:
        raise ValidationError("Выбранный товар не найден в каталоге.")

    amount = parse_positive_float(amount_raw, "Количество расхода", allow_zero=False)
    op_date = validate_date_string(op_date_raw, "Дата операции")

    if amount > product.quantity + 1e-9:
        raise ValidationError(
            f"Недостаточно товара на складе!\n"
            f"Запрошено к списанию: {format_number(amount)} {product.unit}, "
            f"доступный остаток: {format_number(product.quantity)} {product.unit}.\n"
            "Отрицательный остаток запрещён."
        )

    new_qty = round(max(0.0, product.quantity - amount), 3)
    product.quantity = new_qty
    op = record_operation(
        operations=operations,
        sku=product.sku,
        product_name=product.name,
        operation=OP_OUT,
        quantity_delta=amount,
        unit=product.unit,
        remaining_stock=product.quantity,
        op_date=op_date,
    )
    return product, op


def calculate_summary(products: Sequence[Product]) -> InventorySummary:
    """Рассчитывает общие показатели: наименования, единицы, стоимость, дефицит."""
    total_units = round(sum(p.quantity for p in products), 3)
    total_value = round(sum(p.total_cost for p in products), 2)
    low_stock_count = sum(1 for p in products if p.is_low_stock)
    out_of_stock_count = sum(1 for p in products if p.is_out_of_stock)
    return InventorySummary(
        item_count=len(products),
        total_units=total_units,
        total_value=total_value,
        low_stock_count=low_stock_count,
        out_of_stock_count=out_of_stock_count,
    )


def get_purchase_list(products: Iterable[Product]) -> list[Product]:
    """Возвращает товары, у которых текущий остаток ниже минимального."""
    return [item for item in products if item.is_low_stock]


def get_product_operations(
    operations: Iterable[OperationRecord],
    sku: str,
    limit: int = 15,
) -> list[OperationRecord]:
    """Возвращает последние операции для выбранного товара (от новых к старым)."""
    norm = sku.strip().casefold()
    matched = [op for op in operations if op.sku.casefold() == norm]
    matched.reverse()
    return matched[:limit]


def filter_and_sort_products(
    products: Iterable[Product],
    search_query: str = "",
    search_field: str = "Везде",
    category_filter: str = "Все категории",
    availability_filter: str = "Все товары",
    sort_option: str = "Без сортировки",
) -> list[Product]:
    """Выполняет поиск, фильтрацию по категории и наличию и сортировку списка товаров."""
    query = search_query.strip().casefold()
    result: list[Product] = []

    for item in products:
        if query:
            if search_field == "По артикулу":
                if query not in item.sku.casefold():
                    continue
            elif search_field == "По названию":
                if query not in item.name.casefold():
                    continue
            elif search_field == "По производителю":
                if query not in item.manufacturer.casefold():
                    continue
            else:
                if not (
                    query in item.sku.casefold()
                    or query in item.name.casefold()
                    or query in item.manufacturer.casefold()
                ):
                    continue

        if category_filter and category_filter != "Все категории":
            if item.category != category_filter:
                continue

        if availability_filter == "В наличии" and item.is_out_of_stock:
            continue
        if availability_filter == "Ниже минимума" and not item.is_low_stock:
            continue
        if availability_filter == "Отсутствуют (0)" and not item.is_out_of_stock:
            continue

        result.append(item)

    if sort_option == "Название (А–Я)":
        result.sort(key=lambda p: p.name.casefold())
    elif sort_option == "Название (Я–А)":
        result.sort(key=lambda p: p.name.casefold(), reverse=True)
    elif sort_option == "Цена (по возрастанию)":
        result.sort(key=lambda p: p.price)
    elif sort_option == "Цена (по убыванию)":
        result.sort(key=lambda p: p.price, reverse=True)
    elif sort_option == "Количество (по возрастанию)":
        result.sort(key=lambda p: p.quantity)
    elif sort_option == "Количество (по убыванию)":
        result.sort(key=lambda p: p.quantity, reverse=True)

    return result


def generate_purchase_list_text(products: Sequence[Product]) -> str:
    """Формирует текстовый список товаров к закупке."""
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
    low_items = get_purchase_list(products)
    lines = [
        "СПИСОК ТОВАРОВ ДЛЯ ЗАКУПКИ",
        f"Дата формирования: {now_str}",
        "=" * 64,
    ]
    if not low_items:
        lines.append("Все товары на складе соответствуют минимальному запасу.")
        return "\n".join(lines) + "\n"

    total_estimated = 0.0
    for idx, item in enumerate(low_items, start=1):
        deficit = item.deficit
        est_cost = round(deficit * item.price, 2)
        total_estimated += est_cost
        lines.append(
            f"{idx}. [{item.sku}] {item.name} ({item.manufacturer})\n"
            f"   Остаток: {format_number(item.quantity)} {item.unit} | "
            f"Минимум: {format_number(item.min_stock)} {item.unit} | "
            f"К закупке: {format_number(deficit)} {item.unit} "
            f"(~{format_money(est_cost)})"
        )
    lines.append("-" * 64)
    lines.append(f"Всего позиций к закупке: {len(low_items)}")
    lines.append(f"Ориентировочная сумма закупки: {format_money(total_estimated)}")
    return "\n".join(lines) + "\n"


def generate_inventory_report(
    products: Sequence[Product],
    generated_at: datetime | None = None,
) -> str:
    """Формирует подробный текстовый отчёт по состоянию склада (Задание 17)."""
    timestamp = (generated_at or datetime.now()).strftime("%d.%m.%Y %H:%M")
    summary = calculate_summary(products)
    low_items = [p for p in products if p.is_low_stock and not p.is_out_of_stock]
    missing_items = [p for p in products if p.is_out_of_stock]

    lines = [
        "ОТЧЁТ ПО УЧЁТУ ТОВАРОВ НА СКЛАДЕ",
        f"Дата формирования: {timestamp}",
        "=" * 64,
        "",
        "1. ОБЩИЕ ПОКАЗАТЕЛИ",
        f"   Количество наименований: {summary.item_count}",
        f"   Общее количество единиц: {format_number(summary.total_units)}",
        f"   Общая стоимость товаров: {format_money(summary.total_value)}",
        "",
        f"2. ТОВАРЫ С НИЗКИМ ОСТАТКОМ (ниже минимума): {len(low_items)}",
    ]

    if low_items:
        for idx, item in enumerate(low_items, start=1):
            lines.append(
                f"   {idx}. [{item.sku}] {item.name} — остаток: "
                f"{format_number(item.quantity)} {item.unit} "
                f"(мин.: {format_number(item.min_stock)} {item.unit}, "
                f"нехватка: {format_number(item.deficit)} {item.unit})"
            )
    else:
        lines.append("   Нет товаров с критически низким (ненулевым) остатком.")

    lines.append("")
    lines.append(f"3. ОТСУТСТВУЮЩИЕ ТОВАРЫ (остаток = 0): {len(missing_items)}")
    if missing_items:
        for idx, item in enumerate(missing_items, start=1):
            lines.append(
                f"   {idx}. [{item.sku}] {item.name} ({item.category}, {item.manufacturer}) — "
                f"мин. запас: {format_number(item.min_stock)} {item.unit}"
            )
    else:
        lines.append("   Отсутствующих товаров нет.")

    lines.append("")
    lines.append("=" * 64)
    return "\n".join(lines) + "\n"
