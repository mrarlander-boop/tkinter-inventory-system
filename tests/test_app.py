"""Интеграционные тесты Tkinter-интерфейса «Система учёта товаров»."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from inventory_system.app import MIN_HEIGHT, MIN_WIDTH, WINDOW_TITLE, create_app
from inventory_system.models import CATEGORIES


class TestInventorySystemApp(unittest.TestCase):
    """Тесты основных пользовательских сценариев графического интерфейса."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.products_file = Path(self.tmp_dir.name) / "products.csv"
        self.operations_file = Path(self.tmp_dir.name) / "operations.csv"
        self.root, self.app = create_app(
            products_file=self.products_file,
            operations_file=self.operations_file,
        )
        self.root.withdraw()
        self.root.update_idletasks()

    def tearDown(self) -> None:
        if self.root.winfo_exists():
            self.root.destroy()
        self.tmp_dir.cleanup()

    def _fill_product(
        self,
        sku: str = "SKU-100",
        name: str = "Бумага А4",
        category: str = "Канцелярские товары",
        manufacturer: str = "SvetoCopy",
        price: str = "2200",
        quantity: str = "15",
        unit: str = "уп.",
        arrival_date: str = "03.12.2026",
        min_stock: str = "5",
    ) -> None:
        self.app.sku_var.set(sku)
        self.app.name_var.set(name)
        self.app.category_var.set(category)
        self.app.manufacturer_var.set(manufacturer)
        self.app.price_var.set(price)
        self.app.quantity_var.set(quantity)
        self.app.unit_var.set(unit)
        self.app.arrival_date_var.set(arrival_date)
        self.app.min_stock_var.set(min_stock)

    def test_window_columns_and_categories(self) -> None:
        self.assertEqual(self.root.title(), WINDOW_TITLE)
        self.assertGreaterEqual(MIN_WIDTH, 900)
        self.assertGreaterEqual(MIN_HEIGHT, 650)
        self.assertEqual(tuple(self.app.category_combobox["values"]), CATEGORIES)

        product_headings = [
            self.app.products_tree.heading(col, "text")
            for col in self.app.products_tree["columns"]
        ]
        self.assertEqual(
            product_headings,
            ["Артикул", "Название", "Категория", "Производитель", "Цена", "Количество", "Стоимость"],
        )

        op_headings = [
            self.app.operations_tree.heading(col, "text")
            for col in self.app.operations_tree["columns"]
        ]
        self.assertEqual(
            op_headings,
            ["Дата", "Артикул", "Название", "Операция", "Количество", "Остаток"],
        )

    @patch("inventory_system.app.messagebox.showerror")
    def test_duplicate_sku_and_negative_stock_blocked(self, mock_error) -> None:
        with patch("inventory_system.app.messagebox.showinfo"):
            self._fill_product()
            self.assertTrue(self.app.submit_product_form())

        # Повторный артикул
        self._fill_product(sku="SKU-100", name="Другая бумага")
        self.assertFalse(self.app.submit_product_form())
        self.assertEqual(mock_error.call_count, 1)

        # Расход больше остатка
        self.assertFalse(self.app.process_stock_out("SKU-100", "50", "03.12.2026"))
        self.assertEqual(mock_error.call_count, 2)

    @patch("inventory_system.app.messagebox.showwarning")
    @patch("inventory_system.app.messagebox.showinfo")
    def test_full_flow_stock_ops_low_warning_dialogs_and_persistence(
        self,
        mock_info,
        mock_warn,
    ) -> None:
        # 1. Добавление товара
        self._fill_product(sku="SKU-100", price="2000", quantity="10", min_stock="5")
        self.assertTrue(self.app.submit_product_form())
        mock_info.assert_called_once()
        self.assertEqual(len(self.app.products), 1)
        self.assertEqual(len(self.app.operations), 1)
        self.assertTrue(self.products_file.exists())
        self.assertTrue(self.operations_file.exists())

        # 2. Приход (+5 -> 15)
        self.assertTrue(self.app.process_stock_in("SKU-100", "5", "03.12.2026"))
        self.assertEqual(self.app.products[0].quantity, 15)

        # 3. Расход (-12 -> 3 < min 5 -> красное выделение + предупреждение)
        self.assertTrue(self.app.process_stock_out("SKU-100", "12", "03.12.2026"))
        self.assertEqual(self.app.products[0].quantity, 3)
        self.assertEqual(self.app.products_tree.item("SKU-100", "tags"), ("low_stock",))
        mock_warn.assert_called()

        # 4. Окна Toplevel: Подробности, Список закупки, Отчёт
        self.app.products_tree.selection_set("SKU-100")
        d1 = self.app.open_details_dialog()
        self.assertIsNotNone(d1)
        d1.destroy()

        d2 = self.app.open_purchase_list_dialog()
        d2.destroy()

        d3 = self.app.open_report_dialog()
        d3.destroy()

        # 5. Редактирование товара
        self.assertTrue(self.app.start_edit_product())
        self.app.price_var.set("2500")
        self.assertTrue(self.app.submit_product_form())
        self.assertEqual(self.app.products[0].price, 2500)
        self.assertEqual(self.app.products[0].total_cost, 7500)

        # 6. Автозагрузка из двух CSV при новом запуске
        root2, app2 = create_app(
            products_file=self.products_file,
            operations_file=self.operations_file,
        )
        root2.withdraw()
        try:
            self.assertEqual(len(app2.products), 1)
            self.assertEqual(app2.products[0].quantity, 3)
            self.assertEqual(app2.products[0].total_cost, 7500)
            self.assertEqual(len(app2.operations), 4)
        finally:
            root2.destroy()

    @patch("inventory_system.app.messagebox.askyesno", return_value=True)
    @patch("inventory_system.app.messagebox.showinfo")
    def test_search_sort_reset_and_delete(self, _mock_info, mock_confirm) -> None:
        self._fill_product(sku="A-1", name="Яблоки", category="Продукты", manufacturer="Сад", price="700", quantity="20", unit="кг")
        self.app.submit_product_form()

        self._fill_product(sku="B-2", name="Блендер", category="Бытовая техника", manufacturer="Braun", price="35000", quantity="6", unit="шт.")
        self.app.submit_product_form()

        self.app.search_query_var.set("braun")
        self.assertEqual(len(self.app.products_tree.get_children()), 1)

        self.app.reset_filters()
        self.assertEqual(len(self.app.products_tree.get_children()), 2)

        self.app.products_tree.selection_set("A-1")
        self.assertTrue(self.app.delete_selected_product())
        mock_confirm.assert_called_once()
        self.assertEqual(len(self.app.products), 1)


if __name__ == "__main__":
    unittest.main()
