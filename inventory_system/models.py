"""Модели данных и справочники приложения «Система учёта товаров»."""

from dataclasses import dataclass


DATE_FORMAT = "%d.%m.%Y"

CATEGORIES: tuple[str, ...] = (
    "Продукты",
    "Бытовая техника",
    "Канцелярские товары",
    "Одежда",
    "Строительные материалы",
    "Другие товары",
)

UNITS: tuple[str, ...] = (
    "шт.",
    "кг",
    "л",
    "уп.",
    "м",
    "кор.",
)

OP_ADD = "Добавление"
OP_IN = "Поступление"
OP_OUT = "Расход"
OP_EDIT = "Изменение"
OP_DELETE = "Удаление"

OPERATION_TYPES: tuple[str, ...] = (
    OP_ADD,
    OP_IN,
    OP_OUT,
    OP_EDIT,
    OP_DELETE,
)

SEARCH_FIELDS: tuple[str, ...] = (
    "Везде",
    "По артикулу",
    "По названию",
    "По производителю",
)

AVAILABILITY_FILTERS: tuple[str, ...] = (
    "Все товары",
    "В наличии",
    "Ниже минимума",
    "Отсутствуют (0)",
)

SORT_OPTIONS: tuple[str, ...] = (
    "Без сортировки",
    "Название (А–Я)",
    "Название (Я–А)",
    "Цена (по возрастанию)",
    "Цена (по убыванию)",
    "Количество (по возрастанию)",
    "Количество (по убыванию)",
)


def format_number(value: float) -> str:
    """Форматирует число без лишних нулей после запятой (10.0 -> '10', 2.5 -> '2.5')."""
    if float(value).is_integer():
        return f"{int(round(value)):,}".replace(",", " ")
    return f"{value:,.2f}".replace(",", " ").rstrip("0").rstrip(".")


def format_money(value: float) -> str:
    """Форматирует денежную сумму в тенге."""
    if abs(value - round(value)) < 1e-9:
        return f"{int(round(value)):,} ₸".replace(",", " ")
    return f"{value:,.2f} ₸".replace(",", " ")


@dataclass
class Product:
    """Представляет товарную позицию в каталоге склада."""

    sku: str
    name: str
    category: str
    manufacturer: str
    price: float
    quantity: float
    unit: str
    arrival_date: str
    min_stock: float = 5.0

    @property
    def total_cost(self) -> float:
        """Общая стоимость позиции (цена * количество)."""
        return round(self.price * self.quantity, 2)

    @property
    def is_out_of_stock(self) -> bool:
        """Истина, если товар полностью отсутствует на складе."""
        return self.quantity <= 0

    @property
    def is_low_stock(self) -> bool:
        """Истина, если остаток товара строго ниже минимального запаса."""
        return self.quantity < self.min_stock

    @property
    def deficit(self) -> float:
        """Недостающее количество до минимального остатка."""
        return round(max(0.0, self.min_stock - self.quantity), 3)

    def stock_status_text(self) -> str:
        """Текстовое описание состояния остатка."""
        if self.is_out_of_stock:
            return "Отсутствует (0)"
        if self.is_low_stock:
            return "Ниже минимума"
        return "В норме"

    def to_table_row(self) -> tuple[str, str, str, str, str, str, str]:
        """Возвращает 7 столбцов для таблицы товаров Treeview."""
        return (
            self.sku,
            self.name,
            self.category,
            self.manufacturer,
            format_money(self.price),
            f"{format_number(self.quantity)} {self.unit}",
            format_money(self.total_cost),
        )


@dataclass
class OperationRecord:
    """Представляет запись в журнале складских операций."""

    op_id: int
    op_date: str
    sku: str
    product_name: str
    operation: str
    quantity_delta: float
    unit: str
    remaining_stock: float

    def to_table_row(self) -> tuple[str, str, str, str, str, str]:
        """Возвращает 6 столбцов для таблицы журнала операций Treeview."""
        qty_str = f"{format_number(self.quantity_delta)} {self.unit}"
        if self.operation == OP_IN and self.quantity_delta > 0:
            qty_str = f"+{qty_str}"
        elif self.operation == OP_OUT and self.quantity_delta > 0:
            qty_str = f"-{qty_str}"

        return (
            self.op_date,
            self.sku,
            self.product_name,
            self.operation,
            qty_str,
            f"{format_number(self.remaining_stock)} {self.unit}",
        )
