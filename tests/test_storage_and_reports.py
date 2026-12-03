"""Модульные тесты CSV-хранилища, списка закупки и текстового отчёта."""

from datetime import datetime
from pathlib import Path
import tempfile
import unittest

from inventory_system.models import OperationRecord, Product
from inventory_system.service import (
    generate_inventory_report,
    generate_purchase_list_text,
)
from inventory_system.storage import (
    StorageError,
    load_operations_from_csv,
    load_products_from_csv,
    save_operations_to_csv,
    save_products_to_csv,
)


class TestStorageAndReports(unittest.TestCase):
    """Тесты раздельного CSV-хранения и формирования отчётов."""

    def setUp(self) -> None:
        self.products = [
            Product("P-01", "Хлеб", "Продукты", "Хлебзавод", 220, 30, "шт.", "03.12.2026", 10),
            Product("P-02", "Утюг", "Бытовая техника", "Philips", 25000, 2, "шт.", "03.12.2026", 5),
            Product("P-03", "Краска белая", "Строительные материалы", "Tikkurila", 6400, 0, "л", "03.12.2026", 4),
        ]
        self.operations = [
            OperationRecord(1, "03.12.2026", "P-01", "Хлеб", "Добавление", 30, "шт.", 30),
            OperationRecord(2, "03.12.2026", "P-03", "Краска белая", "Расход", 4, "л", 0),
        ]

    def test_separate_csv_roundtrip_and_cost_recalculation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            products_csv = Path(tmp_dir) / "products.csv"
            ops_csv = Path(tmp_dir) / "operations.csv"

            save_products_to_csv(products_csv, self.products)
            save_operations_to_csv(ops_csv, self.operations)

            loaded_products = load_products_from_csv(products_csv)
            loaded_ops = load_operations_from_csv(ops_csv)

            self.assertEqual(len(loaded_products), 3)
            self.assertEqual(loaded_products[0].total_cost, 6600)
            self.assertEqual(loaded_products[1].total_cost, 50000)
            self.assertEqual(loaded_products[2].quantity, 0)
            self.assertEqual(len(loaded_ops), 2)
            self.assertEqual(loaded_ops[1].operation, "Расход")

            # Повреждённый CSV вызывает StorageError
            broken = Path(tmp_dir) / "broken.csv"
            broken.write_text("sku;name;price;quantity\nX-1;Тест;ошибка;5\n", encoding="utf-8")
            with self.assertRaises(StorageError):
                load_products_from_csv(broken)

    def test_inventory_report_and_purchase_list_contents(self) -> None:
        report = generate_inventory_report(
            self.products, generated_at=datetime(2026, 12, 3, 16, 45)
        )
        self.assertIn("03.12.2026 16:45", report)
        self.assertIn("Количество наименований: 3", report)
        self.assertIn("Общее количество единиц: 32", report)
        self.assertIn("56 600 ₸", report)
        self.assertIn("[P-02] Утюг", report)
        self.assertIn("[P-03] Краска белая", report)

        purchase = generate_purchase_list_text(self.products)
        self.assertIn("[P-02] Утюг", purchase)
        self.assertIn("[P-03] Краска белая", purchase)
        self.assertNotIn("[P-01] Хлеб", purchase)


if __name__ == "__main__":
    unittest.main()
