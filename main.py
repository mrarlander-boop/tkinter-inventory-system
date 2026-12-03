"""Точка входа приложения «Система учёта товаров»."""

from inventory_system.app import run_app


def main() -> None:
    """Запускает графическое приложение системы учёта товаров."""
    run_app()


if __name__ == "__main__":
    main()
