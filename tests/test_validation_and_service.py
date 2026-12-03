"""Модульные тесты валидации, складских операций, поиска, фильтрации и сортировки."""

import unittest

from inventory_system.models import (
    CATEGORIES,
    OP_ADD,
    OP_DELETE,
    OP_EDIT,
    OP_IN,
    OP_OUT,
)
from inventory_system.service import (
    add_product,
    calculate_summary,
    delete_product,
    filter_and_sort_products,
    get_product_operations,
    get_purchase_list,
    register_stock_in,
    register_stock_out,
    update_product,
)
from inventory_system.validation import ValidationError, validate_product_data


class TestValidationAndService(unittest.TestCase):
    """Тесты проверки данных и бизнес-логики учёта товаров."""

    def setUp(self) -> None:
        self.products = []
        self.operations = []

    def _add_sample(
        self,
        sku: str = "ART-001",
        name: str = "Молоко 3.2%",
        category: str = "Продукты",
        manufacturer: str = "ФудМастер",
        price: str = "550",
        quantity: str = "20",
        unit: str = "л",
        arrival_date: str = "03.12.2026",
        min_stock: str = "5",
    ):
        validated = validate_product_data(
            sku_raw=sku,
            name_raw=name,
            category_raw=category,
            manufacturer_raw=manufacturer,
            price_raw=price,
            quantity_raw=quantity,
            unit_raw=unit,
            arrival_date_raw=arrival_date,
            min_stock_raw=min_stock,
            existing_products=self.products,
        )
        return add_product(self.products, self.operations, validated)

    def test_categories_and_validation_rules(self) -> None:
        self.assertEqual(
            CATEGORIES,
            (
                "Продукты",
                "Бытовая техника",
                "Канцелярские товары",
                "Одежда",
                "Строительные материалы",
                "Другие товары",
            ),
        )
        self._add_sample()

        # Дубликат артикула (в том числе в другом регистре) запрещён
        with self.assertRaises(ValidationError):
            self._add_sample(sku="art-001")

        # Отрицательная или нулевая цена / количество запрещены
        for bad_price in ("0", "-100", "abc"):
            with self.assertRaises(ValidationError):
                self._add_sample(sku="ART-002", price=bad_price)
        for bad_qty in ("0", "-5", "xyz"):
            with self.assertRaises(ValidationError):
                self._add_sample(sku="ART-003", quantity=bad_qty)

        # Неверная дата или невыбранная единица измерения
        with self.assertRaises(ValidationError):
            self._add_sample(sku="ART-004", arrival_date="2026-12-03")
        with self.assertRaises(ValidationError):
            self._add_sample(sku="ART-005", unit="")

    def test_stock_in_out_negative_prevention_and_journal(self) -> None:
        product = self._add_sample(price="1000", quantity="10", min_stock="5")
        self.assertEqual(product.total_cost, 10000)
        self.assertEqual(self.operations[-1].operation, OP_ADD)

        # Приход (+5 -> остаток 15)
        register_stock_in(self.products, self.operations, "ART-001", "5", "03.12.2026")
        self.assertEqual(product.quantity, 15)
        self.assertEqual(product.total_cost, 15000)
        self.assertEqual(self.operations[-1].operation, OP_IN)

        # Расход больше остатка запрещён (отрицательный остаток)
        with self.assertRaises(ValidationError):
            register_stock_out(self.products, self.operations, "ART-001", "20", "03.12.2026")
        self.assertEqual(product.quantity, 15)

        # Расход 12 -> остаток 3 (< min_stock 5)
        register_stock_out(self.products, self.operations, "ART-001", "12", "03.12.2026")
        self.assertEqual(product.quantity, 3)
        self.assertTrue(product.is_low_stock)
        self.assertEqual(product.deficit, 2)
        self.assertEqual(self.operations[-1].operation, OP_OUT)
        self.assertEqual(len(get_purchase_list(self.products)), 1)

        # Редактирование + удаление фиксируются в журнале
        edit_data = validate_product_data(
            sku_raw="ART-001",
            name_raw="Молоко Отборное",
            category_raw="Продукты",
            manufacturer_raw="ФудМастер",
            price_raw="600",
            quantity_raw="3",
            unit_raw="л",
            arrival_date_raw="03.12.2026",
            min_stock_raw="5",
            existing_products=self.products,
            editing_sku="ART-001",
        )
        updated = update_product(self.products, self.operations, "ART-001", edit_data)
        self.assertEqual(updated.total_cost, 1800)
        self.assertEqual(self.operations[-1].operation, OP_EDIT)

        recent = get_product_operations(self.operations, "ART-001")
        self.assertEqual(len(recent), 4)

        delete_product(self.products, self.operations, "ART-001")
        self.assertEqual(len(self.products), 0)
        self.assertEqual(self.operations[-1].operation, OP_DELETE)

    def test_search_filter_sort_and_summary(self) -> None:
        self._add_sample(sku="A-10", name="Ручка синяя", category="Канцелярские товары", manufacturer="BIC", price="150", quantity="100", unit="шт.", min_stock="20")
        self._add_sample(sku="B-20", name="Чайник", category="Бытовая техника", manufacturer="Bosch", price="18000", quantity="2", unit="шт.", min_stock="5")
        self._add_sample(sku="C-30", name="Цемент М400", category="Строительные материалы", manufacturer="КазЦемент", price="2500", quantity="10", unit="уп.", min_stock="3")
        register_stock_out(self.products, self.operations, "C-30", "10", "03.12.2026")

        summary = calculate_summary(self.products)
        self.assertEqual(summary.item_count, 3)
        self.assertEqual(summary.total_units, 102)
        self.assertEqual(summary.total_value, 15000 + 36000)
        self.assertEqual(summary.low_stock_count, 2)
        self.assertEqual(summary.out_of_stock_count, 1)

        # Поиск по артикулу, названию и производителю
        self.assertEqual(len(filter_and_sort_products(self.products, search_query="B-20", search_field="По артикулу")), 1)
        self.assertEqual(len(filter_and_sort_products(self.products, search_query="чайник", search_field="По названию")), 1)
        self.assertEqual(len(filter_and_sort_products(self.products, search_query="bic", search_field="По производителю")), 1)

        # Фильтрация по категории и наличию
        self.assertEqual(len(filter_and_sort_products(self.products, category_filter="Бытовая техника")), 1)
        self.assertEqual(len(filter_and_sort_products(self.products, availability_filter="Ниже минимума")), 2)
        self.assertEqual(len(filter_and_sort_products(self.products, availability_filter="Отсутствуют (0)")), 1)
        self.assertEqual(len(filter_and_sort_products(self.products, availability_filter="В наличии")), 2)

        # Сортировка по названию, цене и количеству
        by_price = filter_and_sort_products(self.products, sort_option="Цена (по убыванию)")
        self.assertEqual(by_price[0].sku, "B-20")
        by_qty = filter_and_sort_products(self.products, sort_option="Количество (по возрастанию)")
        self.assertEqual(by_qty[0].sku, "C-30")
        by_name = filter_and_sort_products(self.products, sort_option="Название (А–Я)")
        self.assertEqual(by_name[0].sku, "A-10")


if __name__ == "__main__":
    unittest.main()
