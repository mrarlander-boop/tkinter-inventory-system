"""Главное окно и логика взаимодействия приложения «Система учёта товаров»."""

from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk

from .dialogs import (
    show_product_details_dialog,
    show_stock_operation_dialog,
    show_text_viewer_dialog,
)
from .models import (
    AVAILABILITY_FILTERS,
    CATEGORIES,
    DATE_FORMAT,
    OP_ADD,
    OP_DELETE,
    OP_EDIT,
    OP_IN,
    OP_OUT,
    SEARCH_FIELDS,
    SORT_OPTIONS,
    UNITS,
    OperationRecord,
    Product,
    format_money,
    format_number,
)
from .service import (
    add_product,
    calculate_summary,
    delete_product,
    filter_and_sort_products,
    find_product_by_sku,
    generate_inventory_report,
    generate_purchase_list_text,
    get_product_operations,
    register_stock_in,
    register_stock_out,
    update_product,
)
from .storage import (
    DEFAULT_OPERATIONS_FILE,
    DEFAULT_PRODUCTS_FILE,
    StorageError,
    load_operations_from_csv,
    load_products_from_csv,
    save_operations_to_csv,
    save_products_to_csv,
)
from .validation import ValidationError, parse_positive_float, validate_product_data


WINDOW_TITLE = "Система учёта товаров"
WINDOW_WIDTH = 1380
WINDOW_HEIGHT = 840
MIN_WIDTH = 900
MIN_HEIGHT = 650

BG_MAIN = "#F1F5F9"
BG_CARD = "#FFFFFF"
BG_SUMMARY = "#F8FAFC"
BG_INPUT = "#FFFFFF"
BG_TABLE_HEAD = "#E2E8F0"
BORDER_COLOR = "#CBD5E1"

TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#475569"

BTN_PRIMARY_BG = "#0284C7"
BTN_PRIMARY_ACTIVE = "#0369A1"
BTN_SUCCESS_BG = "#0F766E"
BTN_SUCCESS_ACTIVE = "#115E59"
BTN_WARN_BG = "#D97706"
BTN_WARN_ACTIVE = "#B45309"
BTN_DANGER_BG = "#DC2626"
BTN_DANGER_ACTIVE = "#B91C1C"
BTN_SECONDARY_BG = "#E2E8F0"
BTN_SECONDARY_ACTIVE = "#CBD5E1"

FONT_TITLE = ("Segoe UI", 15, "bold")
FONT_SUBTITLE = ("Segoe UI", 9)
FONT_SECTION = ("Segoe UI", 9, "bold")
FONT_BASE = ("Segoe UI", 9)
FONT_BUTTON = ("Segoe UI", 9, "bold")
FONT_SMALL = ("Segoe UI", 8)


def configure_styles(root: tk.Tk) -> ttk.Style:
    """Настраивает светлую тему и стили виджетов ttk."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(
        "Inv.TCombobox",
        fieldbackground=BG_INPUT,
        background=BTN_SECONDARY_BG,
        foreground=TEXT_PRIMARY,
        arrowcolor=TEXT_PRIMARY,
        bordercolor=BORDER_COLOR,
        padding=3,
    )
    style.map(
        "Inv.TCombobox",
        fieldbackground=[("readonly", BG_INPUT)],
        selectbackground=[("readonly", BG_INPUT)],
        selectforeground=[("readonly", TEXT_PRIMARY)],
    )

    style.configure(
        "Inv.Treeview",
        background=BG_CARD,
        fieldbackground=BG_CARD,
        foreground=TEXT_PRIMARY,
        rowheight=24,
        font=FONT_BASE,
        bordercolor=BORDER_COLOR,
    )
    style.configure(
        "Inv.Treeview.Heading",
        background=BG_TABLE_HEAD,
        foreground=TEXT_PRIMARY,
        font=FONT_SECTION,
        relief="flat",
        padding=(5, 5),
    )
    style.map(
        "Inv.Treeview",
        background=[("selected", "#BAE6FD")],
        foreground=[("selected", TEXT_PRIMARY)],
    )
    style.map(
        "Inv.Treeview.Heading",
        background=[("active", "#CBD5E1")],
    )
    return style


def center_window(root: tk.Tk, width: int, height: int) -> None:
    """Устанавливает размер окна и центрирует его на экране."""
    root.update_idletasks()
    screen_w = root.winfo_screenwidth()
    screen_h = root.winfo_screenheight()
    final_w = min(width, max(MIN_WIDTH, screen_w - 40))
    final_h = min(height, max(MIN_HEIGHT, screen_h - 70))
    pos_x = max(0, (screen_w - final_w) // 2)
    pos_y = max(0, (screen_h - final_h) // 2)
    root.geometry(f"{final_w}x{final_h}+{pos_x}+{pos_y}")


def create_entry(
    parent: tk.Widget,
    variable: tk.StringVar,
    width: int | None = None,
) -> tk.Entry:
    """Создаёт стилизованное поле ввода Entry."""
    kwargs: dict = {
        "textvariable": variable,
        "font": FONT_BASE,
        "bg": BG_INPUT,
        "fg": TEXT_PRIMARY,
        "insertbackground": TEXT_PRIMARY,
        "relief": "solid",
        "bd": 1,
        "highlightthickness": 1,
        "highlightcolor": BTN_PRIMARY_BG,
        "highlightbackground": BORDER_COLOR,
    }
    if width is not None:
        kwargs["width"] = width
    return tk.Entry(parent, **kwargs)


class InventorySystemApp:
    """Главное окно приложения «Система учёта товаров»."""

    def __init__(
        self,
        root: tk.Tk,
        products_file: str | Path | None = None,
        operations_file: str | Path | None = None,
    ) -> None:
        self.root = root
        self.products_file = (
            Path(products_file) if products_file is not None else DEFAULT_PRODUCTS_FILE
        )
        self.operations_file = (
            Path(operations_file)
            if operations_file is not None
            else DEFAULT_OPERATIONS_FILE
        )

        self.products: list[Product] = []
        self.operations: list[OperationRecord] = []
        self.editing_sku: str | None = None

        # Переменные формы товара
        self.sku_var = tk.StringVar()
        self.name_var = tk.StringVar()
        self.category_var = tk.StringVar(value="")
        self.manufacturer_var = tk.StringVar()
        self.price_var = tk.StringVar()
        self.quantity_var = tk.StringVar()
        self.unit_var = tk.StringVar(value="")
        self.arrival_date_var = tk.StringVar(value=date.today().strftime(DATE_FORMAT))
        self.min_stock_var = tk.StringVar(value="5")
        self.item_cost_preview_var = tk.StringVar(value="0 ₸")
        self.edit_banner_var = tk.StringVar(value="")

        # Переменные сводки
        self.summary_items_var = tk.StringVar(value="Наименований: 0")
        self.summary_units_var = tk.StringVar(value="Всего единиц: 0")
        self.summary_value_var = tk.StringVar(value="Общая стоимость: 0 ₸")
        self.summary_low_var = tk.StringVar(value="Ниже минимума: 0")

        # Переменные поиска, фильтрации и сортировки
        self.search_query_var = tk.StringVar()
        self.search_field_var = tk.StringVar(value=SEARCH_FIELDS[0])
        self.filter_category_var = tk.StringVar(value="Все категории")
        self.filter_availability_var = tk.StringVar(value=AVAILABILITY_FILTERS[0])
        self.sort_option_var = tk.StringVar(value=SORT_OPTIONS[0])
        self.table_count_var = tk.StringVar(value="Показано: 0 из 0")

        self._configure_window()
        self._build_interface()
        self._bind_events()
        self.load_initial_data()

    def _configure_window(self) -> None:
        """Настраивает заголовок, минимальные и начальные размеры окна."""
        self.root.title(WINDOW_TITLE)
        self.root.configure(bg=BG_MAIN)
        self.root.minsize(MIN_WIDTH, MIN_HEIGHT)
        center_window(self.root, WINDOW_WIDTH, WINDOW_HEIGHT)
        self.style = configure_styles(self.root)

    def _build_interface(self) -> None:
        """Собирает все области: заголовок со сводкой, форму, поиск, каталог и журнал."""
        self._build_header_and_summary()

        body = tk.Frame(self.root, bg=BG_MAIN)
        body.pack(fill="both", expand=True, padx=12, pady=(0, 10))

        self.left_panel = tk.Frame(body, bg=BG_MAIN, width=420)
        self.left_panel.pack(side="left", fill="y", padx=(0, 10))
        self.left_panel.pack_propagate(False)

        self.right_panel = tk.Frame(body, bg=BG_MAIN)
        self.right_panel.pack(side="left", fill="both", expand=True)

        self._build_left_panel(self.left_panel)
        self._build_right_panel(self.right_panel)

    def _build_header_and_summary(self) -> None:
        """Создаёт верхний заголовок и панель общих показателей склада."""
        top_bar = tk.Frame(self.root, bg=BG_MAIN)
        top_bar.pack(fill="x", padx=12, pady=(8, 6))

        tk.Label(
            top_bar,
            text=WINDOW_TITLE,
            font=FONT_TITLE,
            bg=BG_MAIN,
            fg=TEXT_PRIMARY,
            anchor="w",
        ).pack(side="left")

        stats_bar = tk.Frame(top_bar, bg=BG_MAIN)
        stats_bar.pack(side="right")

        for var, bg_col, fg_col in (
            (self.summary_items_var, "#E0F2FE", "#075985"),
            (self.summary_units_var, "#E2E8F0", "#1E293B"),
            (self.summary_value_var, "#DCFCE7", "#166534"),
        ):
            tk.Label(
                stats_bar,
                textvariable=var,
                font=FONT_SECTION,
                bg=bg_col,
                fg=fg_col,
                padx=10,
                pady=4,
                relief="solid",
                bd=1,
            ).pack(side="left", padx=(6, 0))

        self.summary_low_label = tk.Label(
            stats_bar,
            textvariable=self.summary_low_var,
            font=FONT_SECTION,
            bg="#E2E8F0",
            fg="#334155",
            padx=10,
            pady=4,
            relief="solid",
            bd=1,
        )
        self.summary_low_label.pack(side="left", padx=(6, 0))

    def _build_left_panel(self, parent: tk.Widget) -> None:
        """Собирает левую колонку: карточка товара, кнопки формы, складские операции и отчёты."""
        # Блок складских операций и отчётов (side="bottom" чтобы никогда не обрезался)
        ops_card = tk.LabelFrame(
            parent,
            text=" Складские операции и отчёты ",
            font=FONT_SECTION,
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            relief="groove",
            bd=1,
            padx=8,
            pady=8,
        )
        ops_card.pack(side="bottom", fill="x", pady=(6, 0))
        ops_card.columnconfigure(0, weight=1)
        ops_card.columnconfigure(1, weight=1)

        self.stock_in_button = tk.Button(
            ops_card,
            text="Приход товара (+)",
            command=self.open_stock_in_dialog,
            font=FONT_BUTTON,
            bg=BTN_SUCCESS_BG,
            fg="#FFFFFF",
            activebackground=BTN_SUCCESS_ACTIVE,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.stock_in_button.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=(0, 6))

        self.stock_out_button = tk.Button(
            ops_card,
            text="Расход товара (-)",
            command=self.open_stock_out_dialog,
            font=FONT_BUTTON,
            bg=BTN_WARN_BG,
            fg="#FFFFFF",
            activebackground=BTN_WARN_ACTIVE,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.stock_out_button.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=(0, 6))

        self.purchase_list_button = tk.Button(
            ops_card,
            text="Список для закупки",
            command=self.open_purchase_list_dialog,
            font=FONT_BUTTON,
            bg=BTN_SECONDARY_BG,
            fg=TEXT_PRIMARY,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat",
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.purchase_list_button.grid(row=1, column=0, sticky="ew", padx=(0, 4))

        self.report_button = tk.Button(
            ops_card,
            text="Сформировать отчёт",
            command=self.open_report_dialog,
            font=FONT_BUTTON,
            bg=BTN_PRIMARY_BG,
            fg="#FFFFFF",
            activebackground=BTN_PRIMARY_ACTIVE,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.report_button.grid(row=1, column=1, sticky="ew", padx=(4, 0))

        # Карточка ввода данных товара
        form_frame = tk.LabelFrame(
            parent,
            text=" Карточка товара ",
            font=FONT_SECTION,
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            relief="groove",
            bd=1,
            padx=10,
            pady=8,
        )
        form_frame.pack(fill="both", expand=True)
        form_frame.columnconfigure(1, weight=1)

        tk.Label(
            form_frame, text="Артикул: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
        ).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        self.sku_entry = create_entry(form_frame, self.sku_var)
        self.sku_entry.grid(row=0, column=1, sticky="ew", pady=4, ipady=2)

        tk.Label(
            form_frame, text="Название: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
        ).grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.name_entry = create_entry(form_frame, self.name_var)
        self.name_entry.grid(row=1, column=1, sticky="ew", pady=4, ipady=2)

        tk.Label(
            form_frame, text="Категория: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
        ).grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        self.category_combobox = ttk.Combobox(
            form_frame,
            textvariable=self.category_var,
            values=CATEGORIES,
            state="readonly",
            font=FONT_BASE,
            style="Inv.TCombobox",
        )
        self.category_combobox.grid(row=2, column=1, sticky="ew", pady=4)

        tk.Label(
            form_frame, text="Производитель: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
        ).grid(row=3, column=0, sticky="w", padx=(0, 8), pady=4)
        self.manufacturer_entry = create_entry(form_frame, self.manufacturer_var)
        self.manufacturer_entry.grid(row=3, column=1, sticky="ew", pady=4, ipady=2)

        tk.Label(
            form_frame, text="Цена (₸): *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
        ).grid(row=4, column=0, sticky="w", padx=(0, 8), pady=4)

        price_unit_row = tk.Frame(form_frame, bg=BG_CARD)
        price_unit_row.grid(row=4, column=1, sticky="ew", pady=4)
        price_unit_row.columnconfigure(0, weight=1)

        self.price_entry = create_entry(price_unit_row, self.price_var)
        self.price_entry.grid(row=0, column=0, sticky="ew", ipady=2)

        tk.Label(
            price_unit_row, text="Ед.: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY
        ).grid(row=0, column=1, padx=(8, 4))

        self.unit_combobox = ttk.Combobox(
            price_unit_row,
            textvariable=self.unit_var,
            values=UNITS,
            state="readonly",
            width=7,
            font=FONT_BASE,
            style="Inv.TCombobox",
        )
        self.unit_combobox.grid(row=0, column=2)

        tk.Label(
            form_frame, text="Количество: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
        ).grid(row=5, column=0, sticky="w", padx=(0, 8), pady=4)

        qty_min_row = tk.Frame(form_frame, bg=BG_CARD)
        qty_min_row.grid(row=5, column=1, sticky="ew", pady=4)
        qty_min_row.columnconfigure(0, weight=1)
        qty_min_row.columnconfigure(2, weight=1)

        self.quantity_entry = create_entry(qty_min_row, self.quantity_var, width=9)
        self.quantity_entry.grid(row=0, column=0, sticky="ew", ipady=2)

        tk.Label(
            qty_min_row, text="Мин. остаток: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY
        ).grid(row=0, column=1, padx=(8, 4))

        self.min_stock_entry = create_entry(qty_min_row, self.min_stock_var, width=7)
        self.min_stock_entry.grid(row=0, column=2, sticky="ew", ipady=2)

        tk.Label(
            form_frame, text="Дата поступления: *", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
        ).grid(row=6, column=0, sticky="w", padx=(0, 8), pady=4)

        date_row = tk.Frame(form_frame, bg=BG_CARD)
        date_row.grid(row=6, column=1, sticky="ew", pady=4)
        date_row.columnconfigure(0, weight=1)

        self.arrival_date_entry = create_entry(date_row, self.arrival_date_var)
        self.arrival_date_entry.grid(row=0, column=0, sticky="ew", ipady=2)

        tk.Button(
            date_row,
            text="Сегодня",
            command=self.set_today_date,
            font=FONT_SMALL,
            bg=BTN_SECONDARY_BG,
            fg=TEXT_PRIMARY,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat",
            padx=8,
            pady=3,
            cursor="hand2",
        ).grid(row=0, column=1, padx=(6, 0))

        # Превью расчёта стоимости позиции
        cost_box = tk.Frame(form_frame, bg=BG_SUMMARY, relief="solid", bd=1, padx=10, pady=8)
        cost_box.grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 8))
        tk.Label(
            cost_box,
            text="Стоимость позиции (Цена × Кол-во):",
            font=FONT_BASE,
            bg=BG_SUMMARY,
            fg=TEXT_SECONDARY,
        ).pack(side="left")
        tk.Label(
            cost_box,
            textvariable=self.item_cost_preview_var,
            font=("Segoe UI", 11, "bold"),
            bg=BG_SUMMARY,
            fg=BTN_PRIMARY_BG,
        ).pack(side="right")

        tk.Label(
            form_frame,
            textvariable=self.edit_banner_var,
            font=FONT_SMALL,
            bg=BG_CARD,
            fg=BTN_WARN_BG,
            anchor="w",
        ).grid(row=8, column=0, columnspan=2, sticky="w", pady=(0, 4))

        form_btns = tk.Frame(form_frame, bg=BG_CARD)
        form_btns.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(2, 2))

        self.submit_button = tk.Button(
            form_btns,
            text="Добавить товар",
            command=self.submit_product_form,
            font=FONT_BUTTON,
            bg=BTN_PRIMARY_BG,
            fg="#FFFFFF",
            activebackground=BTN_PRIMARY_ACTIVE,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
        )
        self.submit_button.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.clear_button = tk.Button(
            form_btns,
            text="Очистить",
            command=self.clear_form,
            font=FONT_BUTTON,
            bg=BTN_SECONDARY_BG,
            fg=TEXT_PRIMARY,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
        )
        self.clear_button.pack(side="left")

    def _build_right_panel(self, parent: tk.Widget) -> None:
        """Собирает правую колонку: поиск/фильтры/сортировка, каталог, журнал, кнопки CRUD."""
        # Панель поиска, фильтрации и сортировки
        filter_frame = tk.LabelFrame(
            parent,
            text=" Поиск, фильтрация и сортировка ",
            font=FONT_SECTION,
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            relief="groove",
            bd=1,
            padx=10,
            pady=6,
        )
        filter_frame.pack(fill="x", pady=(0, 6))
        filter_frame.columnconfigure(1, weight=2)
        filter_frame.columnconfigure(3, weight=1)
        filter_frame.columnconfigure(5, weight=1)

        tk.Label(
            filter_frame, text="Поиск:", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY
        ).grid(row=0, column=0, sticky="w", padx=(0, 6), pady=3)
        self.search_entry = create_entry(filter_frame, self.search_query_var)
        self.search_entry.grid(row=0, column=1, sticky="ew", padx=(0, 8), pady=3, ipady=1)

        tk.Label(
            filter_frame, text="Поле:", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY
        ).grid(row=0, column=2, sticky="w", padx=(0, 6), pady=3)
        self.search_field_combobox = ttk.Combobox(
            filter_frame,
            textvariable=self.search_field_var,
            values=SEARCH_FIELDS,
            state="readonly",
            font=FONT_BASE,
            style="Inv.TCombobox",
        )
        self.search_field_combobox.grid(row=0, column=3, sticky="ew", padx=(0, 8), pady=3)

        self.search_button = tk.Button(
            filter_frame,
            text="Найти",
            command=self.refresh_products_table,
            font=FONT_BUTTON,
            bg=BTN_PRIMARY_BG,
            fg="#FFFFFF",
            activebackground=BTN_PRIMARY_ACTIVE,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=14,
            pady=3,
            cursor="hand2",
        )
        self.search_button.grid(row=0, column=4, columnspan=2, sticky="ew", pady=3)

        tk.Label(
            filter_frame, text="Категория:", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY
        ).grid(row=1, column=0, sticky="w", padx=(0, 6), pady=3)
        self.filter_category_combobox = ttk.Combobox(
            filter_frame,
            textvariable=self.filter_category_var,
            values=("Все категории", *CATEGORIES),
            state="readonly",
            font=FONT_BASE,
            style="Inv.TCombobox",
        )
        self.filter_category_combobox.grid(row=1, column=1, sticky="ew", padx=(0, 8), pady=3)

        tk.Label(
            filter_frame, text="Наличие:", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY
        ).grid(row=1, column=2, sticky="w", padx=(0, 6), pady=3)
        self.filter_availability_combobox = ttk.Combobox(
            filter_frame,
            textvariable=self.filter_availability_var,
            values=AVAILABILITY_FILTERS,
            state="readonly",
            font=FONT_BASE,
            style="Inv.TCombobox",
        )
        self.filter_availability_combobox.grid(row=1, column=3, sticky="ew", padx=(0, 8), pady=3)

        tk.Label(
            filter_frame, text="Сортировка:", font=FONT_BASE, bg=BG_CARD, fg=TEXT_PRIMARY
        ).grid(row=1, column=4, sticky="w", padx=(0, 6), pady=3)
        self.sort_combobox = ttk.Combobox(
            filter_frame,
            textvariable=self.sort_option_var,
            values=SORT_OPTIONS,
            state="readonly",
            font=FONT_BASE,
            style="Inv.TCombobox",
        )
        self.sort_combobox.grid(row=1, column=5, sticky="ew", pady=3)

        # Нижняя панель кнопок управления товарами (side="bottom" ДО расширяемых таблиц!)
        controls = tk.Frame(parent, bg=BG_MAIN)
        controls.pack(side="bottom", fill="x", pady=(6, 0))

        self.details_button = tk.Button(
            controls,
            text="Подробности",
            command=self.open_details_dialog,
            font=FONT_BUTTON,
            bg=BTN_SECONDARY_BG,
            fg=TEXT_PRIMARY,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat",
            padx=12,
            pady=7,
            cursor="hand2",
        )
        self.details_button.pack(side="left", padx=(0, 6))

        self.edit_button = tk.Button(
            controls,
            text="Изменить товар",
            command=self.start_edit_product,
            font=FONT_BUTTON,
            bg=BTN_PRIMARY_BG,
            fg="#FFFFFF",
            activebackground=BTN_PRIMARY_ACTIVE,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=7,
            cursor="hand2",
        )
        self.edit_button.pack(side="left", padx=(0, 6))

        self.delete_button = tk.Button(
            controls,
            text="Удалить товар",
            command=self.delete_selected_product,
            font=FONT_BUTTON,
            bg=BTN_DANGER_BG,
            fg="#FFFFFF",
            activebackground=BTN_DANGER_ACTIVE,
            activeforeground="#FFFFFF",
            relief="flat",
            padx=12,
            pady=7,
            cursor="hand2",
        )
        self.delete_button.pack(side="left", padx=(0, 6))

        self.show_all_button = tk.Button(
            controls,
            text="Показать все товары",
            command=self.reset_filters,
            font=FONT_BUTTON,
            bg=BTN_SECONDARY_BG,
            fg=TEXT_PRIMARY,
            activebackground=BTN_SECONDARY_ACTIVE,
            relief="flat",
            padx=12,
            pady=7,
            cursor="hand2",
        )
        self.show_all_button.pack(side="left", padx=(0, 6))

        tk.Label(
            controls,
            textvariable=self.table_count_var,
            font=FONT_SMALL,
            bg=BG_MAIN,
            fg=TEXT_SECONDARY,
        ).pack(side="right")

        # Таблица 1: Каталог товаров (7 обязательных столбцов)
        products_frame = tk.LabelFrame(
            parent,
            text=" Каталог товаров (красным выделены товары ниже минимума; двойной клик — подробности) ",
            font=FONT_SECTION,
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            relief="groove",
            bd=1,
            padx=8,
            pady=5,
        )
        products_frame.pack(fill="both", expand=True, pady=(0, 6))
        products_frame.rowconfigure(0, weight=1)
        products_frame.columnconfigure(0, weight=1)

        product_cols = (
            "sku",
            "name",
            "category",
            "manufacturer",
            "price",
            "quantity",
            "total_cost",
        )
        self.products_tree = ttk.Treeview(
            products_frame,
            columns=product_cols,
            show="headings",
            selectmode="browse",
            height=9,
            style="Inv.Treeview",
        )
        for col_id, text, width, anchor, stretch in (
            ("sku", "Артикул", 95, "center", False),
            ("name", "Название", 180, "w", True),
            ("category", "Категория", 140, "w", True),
            ("manufacturer", "Производитель", 130, "w", True),
            ("price", "Цена", 100, "e", False),
            ("quantity", "Количество", 105, "e", False),
            ("total_cost", "Стоимость", 120, "e", False),
        ):
            self.products_tree.heading(col_id, text=text, anchor=anchor)
            self.products_tree.column(
                col_id, width=width, minwidth=60, anchor=anchor, stretch=stretch
            )

        self.products_tree.tag_configure("normal_even", background="#FFFFFF", foreground=TEXT_PRIMARY)
        self.products_tree.tag_configure("normal_odd", background="#F8FAFC", foreground=TEXT_PRIMARY)
        self.products_tree.tag_configure("low_stock", background="#FEE2E2", foreground="#991B1B")
        self.products_tree.tag_configure("out_of_stock", background="#FECACA", foreground="#7F1D1D")

        prod_y = ttk.Scrollbar(products_frame, orient="vertical", command=self.products_tree.yview)
        prod_x = ttk.Scrollbar(products_frame, orient="horizontal", command=self.products_tree.xview)
        self.products_tree.configure(yscrollcommand=prod_y.set, xscrollcommand=prod_x.set)

        self.products_tree.grid(row=0, column=0, sticky="nsew")
        prod_y.grid(row=0, column=1, sticky="ns")
        prod_x.grid(row=1, column=0, sticky="ew")

        # Таблица 2: Журнал складских операций (6 обязательных столбцов)
        ops_frame = tk.LabelFrame(
            parent,
            text=" Журнал операций ",
            font=FONT_SECTION,
            bg=BG_CARD,
            fg=TEXT_PRIMARY,
            relief="groove",
            bd=1,
            padx=8,
            pady=5,
        )
        ops_frame.pack(fill="both", expand=True)
        ops_frame.rowconfigure(0, weight=1)
        ops_frame.columnconfigure(0, weight=1)

        op_cols = ("date", "sku", "name", "operation", "quantity", "remaining")
        self.operations_tree = ttk.Treeview(
            ops_frame,
            columns=op_cols,
            show="headings",
            selectmode="browse",
            height=6,
            style="Inv.Treeview",
        )
        for col_id, text, width, anchor, stretch in (
            ("date", "Дата", 95, "center", False),
            ("sku", "Артикул", 95, "center", False),
            ("name", "Название", 220, "w", True),
            ("operation", "Операция", 125, "center", False),
            ("quantity", "Количество", 110, "e", False),
            ("remaining", "Остаток", 115, "e", False),
        ):
            self.operations_tree.heading(col_id, text=text, anchor=anchor)
            self.operations_tree.column(
                col_id, width=width, minwidth=60, anchor=anchor, stretch=stretch
            )

        self.operations_tree.tag_configure("op_add", background="#DCFCE7", foreground="#166534")
        self.operations_tree.tag_configure("op_in", background="#DCFCE7", foreground="#166534")
        self.operations_tree.tag_configure("op_out", background="#FEF3C7", foreground="#92400E")
        self.operations_tree.tag_configure("op_edit", background="#DBEAFE", foreground="#1E3A8A")
        self.operations_tree.tag_configure("op_delete", background="#FEE2E2", foreground="#991B1B")

        ops_y = ttk.Scrollbar(ops_frame, orient="vertical", command=self.operations_tree.yview)
        ops_x = ttk.Scrollbar(ops_frame, orient="horizontal", command=self.operations_tree.xview)
        self.operations_tree.configure(yscrollcommand=ops_y.set, xscrollcommand=ops_x.set)

        self.operations_tree.grid(row=0, column=0, sticky="nsew")
        ops_y.grid(row=0, column=1, sticky="ns")
        ops_x.grid(row=1, column=0, sticky="ew")

    def _bind_events(self) -> None:
        """Привязывает обработчики событий формы, поиска, фильтрации и таблиц."""
        self.price_var.trace_add("write", self._update_item_cost_preview)
        self.quantity_var.trace_add("write", self._update_item_cost_preview)

        self.products_tree.bind("<Double-1>", lambda _event: self.open_details_dialog())
        self.search_entry.bind("<Return>", lambda _event: self.refresh_products_table())

        for var in (
            self.search_query_var,
            self.search_field_var,
            self.filter_category_var,
            self.filter_availability_var,
            self.sort_option_var,
        ):
            var.trace_add("write", self._on_filter_changed)

    def load_initial_data(self) -> None:
        """Автоматически загружает каталог товаров и журнал операций из CSV при старте."""
        try:
            self.products = load_products_from_csv(self.products_file)
        except StorageError as exc:
            self.products = []
            messagebox.showerror("Ошибка загрузки товаров", str(exc))

        try:
            self.operations = load_operations_from_csv(self.operations_file)
        except StorageError as exc:
            self.operations = []
            messagebox.showerror("Ошибка загрузки журнала операций", str(exc))

        self.refresh_all()

    def _persist_all(self) -> bool:
        """Сохраняет товары и журнал операций в отдельные CSV-файлы."""
        try:
            save_products_to_csv(self.products_file, self.products)
            save_operations_to_csv(self.operations_file, self.operations)
        except StorageError as exc:
            messagebox.showerror("Ошибка сохранения данных", str(exc))
            return False
        return True

    def set_today_date(self) -> None:
        """Подставляет сегодняшнюю дату в поле даты поступления."""
        self.arrival_date_var.set(date.today().strftime(DATE_FORMAT))

    def _update_item_cost_preview(self, *_args: object) -> None:
        """Автоматически рассчитывает предварительную стоимость позиции в форме."""
        try:
            price = parse_positive_float(self.price_var.get(), "Цена", allow_zero=True)
            qty = parse_positive_float(self.quantity_var.get(), "Количество", allow_zero=True)
            self.item_cost_preview_var.set(format_money(round(price * qty, 2)))
        except ValidationError:
            self.item_cost_preview_var.set("0 ₸")

    def submit_product_form(self) -> bool:
        """Проверяет форму, добавляет или обновляет товар, записывает в журнал и CSV."""
        try:
            validated = validate_product_data(
                sku_raw=self.sku_var.get(),
                name_raw=self.name_var.get(),
                category_raw=self.category_var.get(),
                manufacturer_raw=self.manufacturer_var.get(),
                price_raw=self.price_var.get(),
                quantity_raw=self.quantity_var.get(),
                unit_raw=self.unit_var.get(),
                arrival_date_raw=self.arrival_date_var.get(),
                min_stock_raw=self.min_stock_var.get(),
                existing_products=self.products,
                editing_sku=self.editing_sku,
            )
            if self.editing_sku is None:
                product = add_product(self.products, self.operations, validated)
                title = "Товар добавлен"
                message = (
                    f"Товар «{product.name}» ({product.sku}) успешно добавлен!\n"
                    f"Количество: {format_number(product.quantity)} {product.unit}\n"
                    f"Стоимость позиции: {format_money(product.total_cost)}"
                )
            else:
                product = update_product(
                    self.products, self.operations, self.editing_sku, validated
                )
                title = "Товар изменён"
                message = (
                    f"Данные товара «{product.name}» ({product.sku}) обновлены!\n"
                    f"Новая стоимость позиции: {format_money(product.total_cost)}"
                )
        except ValidationError as exc:
            messagebox.showerror("Ошибка ввода данных", str(exc))
            return False

        self.refresh_all()
        self._persist_all()
        messagebox.showinfo(title, message)
        if product.is_low_stock:
            self._warn_low_stock(product)
        self.clear_form()
        return True

    def clear_form(self) -> None:
        """Очищает поля формы и выходит из режима редактирования."""
        self.editing_sku = None
        self.edit_banner_var.set("")
        self.submit_button.configure(text="Добавить товар", bg=BTN_PRIMARY_BG)
        self.clear_button.configure(text="Очистить")
        self.sku_entry.configure(state="normal")

        self.sku_var.set("")
        self.name_var.set("")
        self.category_var.set("")
        self.manufacturer_var.set("")
        self.price_var.set("")
        self.quantity_var.set("")
        self.unit_var.set("")
        self.arrival_date_var.set(date.today().strftime(DATE_FORMAT))
        self.min_stock_var.set("5")
        self.item_cost_preview_var.set("0 ₸")

    def _get_selected_product(self) -> Product | None:
        selection = self.products_tree.selection()
        if not selection:
            return None
        return find_product_by_sku(self.products, selection[0])

    def start_edit_product(self) -> bool:
        """Переносит выбранный товар из таблицы в форму для редактирования."""
        product = self._get_selected_product()
        if product is None:
            messagebox.showwarning(
                "Товар не выбран",
                "Выберите товар в таблице для редактирования.",
            )
            return False

        self.editing_sku = product.sku
        self.edit_banner_var.set(
            f"Режим редактирования: [{product.sku}] {product.name}"
        )
        self.submit_button.configure(text="Сохранить изменения", bg=BTN_SUCCESS_BG)
        self.clear_button.configure(text="Отмена")

        self.sku_entry.configure(state="normal")
        self.sku_var.set(product.sku)
        self.sku_entry.configure(state="disabled")

        self.name_var.set(product.name)
        self.category_var.set(product.category)
        self.manufacturer_var.set(product.manufacturer)
        self.price_var.set(str(product.price).rstrip("0").rstrip(".") if "." in str(product.price) else str(product.price))
        self.quantity_var.set(str(product.quantity).rstrip("0").rstrip(".") if "." in str(product.quantity) else str(product.quantity))
        self.unit_var.set(product.unit)
        self.arrival_date_var.set(product.arrival_date)
        self.min_stock_var.set(str(product.min_stock).rstrip("0").rstrip(".") if "." in str(product.min_stock) else str(product.min_stock))
        self._update_item_cost_preview()
        return True

    def delete_selected_product(self) -> bool:
        """Удаляет выбранный товар после подтверждения через messagebox.askyesno."""
        product = self._get_selected_product()
        if product is None:
            messagebox.showwarning(
                "Товар не выбран",
                "Выберите товар в таблице для удаления.",
            )
            return False

        confirmed = messagebox.askyesno(
            "Подтверждение удаления",
            f"Вы действительно хотите удалить товар «{product.name}» (артикул {product.sku})?",
        )
        if not confirmed:
            return False

        try:
            delete_product(self.products, self.operations, product.sku)
        except ValidationError as exc:
            messagebox.showerror("Ошибка удаления", str(exc))
            return False

        if self.editing_sku and self.editing_sku.casefold() == product.sku.casefold():
            self.clear_form()

        self.refresh_all()
        self._persist_all()
        return True

    def open_stock_in_dialog(self) -> tk.Toplevel | None:
        """Открывает диалог поступления товара на склад."""
        if not self.products:
            messagebox.showwarning(
                "Каталог пуст",
                "Сначала добавьте хотя бы один товар в каталог.",
            )
            return None
        selected = self._get_selected_product()
        return show_stock_operation_dialog(
            parent=self.root,
            products=self.products,
            initial_sku=selected.sku if selected else None,
            mode="in",
            on_submit=self.process_stock_in,
        )

    def open_stock_out_dialog(self) -> tk.Toplevel | None:
        """Открывает диалог списания или продажи товара со склада."""
        if not self.products:
            messagebox.showwarning(
                "Каталог пуст",
                "Сначала добавьте хотя бы один товар в каталог.",
            )
            return None
        selected = self._get_selected_product()
        return show_stock_operation_dialog(
            parent=self.root,
            products=self.products,
            initial_sku=selected.sku if selected else None,
            mode="out",
            on_submit=self.process_stock_out,
        )

    def process_stock_in(self, sku: str, amount_raw: str, op_date_raw: str) -> bool:
        """Регистрирует приход товара на склад."""
        try:
            product, _op = register_stock_in(
                self.products, self.operations, sku, amount_raw, op_date_raw
            )
        except ValidationError as exc:
            messagebox.showerror("Ошибка прихода товара", str(exc))
            return False

        self.refresh_all()
        self._persist_all()
        messagebox.showinfo(
            "Приход оформлен",
            f"Поступление товара «{product.name}» ({product.sku}) зарегистрировано.\n"
            f"Новый остаток: {format_number(product.quantity)} {product.unit}\n"
            f"Стоимость позиции: {format_money(product.total_cost)}",
        )
        return True

    def process_stock_out(self, sku: str, amount_raw: str, op_date_raw: str) -> bool:
        """Регистрирует расход товара со склада с контролем остатка и минимума."""
        try:
            product, _op = register_stock_out(
                self.products, self.operations, sku, amount_raw, op_date_raw
            )
        except ValidationError as exc:
            messagebox.showerror("Ошибка расхода товара", str(exc))
            return False

        self.refresh_all()
        self._persist_all()
        if product.is_low_stock:
            self._warn_low_stock(product)
        else:
            messagebox.showinfo(
                "Расход оформлен",
                f"Списание товара «{product.name}» ({product.sku}) зарегистрировано.\n"
                f"Остаток на складе: {format_number(product.quantity)} {product.unit}",
            )
        return True

    def _warn_low_stock(self, product: Product) -> None:
        """Выводит предупреждение о падении остатка ниже минимального запаса."""
        messagebox.showwarning(
            "Низкий остаток товара",
            f"Внимание! Остаток товара «{product.name}» ({product.sku}) ниже минимального запаса!\n\n"
            f"Текущий остаток: {format_number(product.quantity)} {product.unit}\n"
            f"Минимальный остаток: {format_number(product.min_stock)} {product.unit}\n"
            f"Рекомендуется к закупке: {format_number(product.deficit)} {product.unit}",
        )

    def open_details_dialog(self) -> tk.Toplevel | None:
        """Открывает окно Toplevel с подробностями выбранного товара и историей операций."""
        product = self._get_selected_product()
        if product is None:
            messagebox.showwarning(
                "Товар не выбран",
                "Выберите товар в таблице для просмотра подробностей.",
            )
            return None
        recent_ops = get_product_operations(self.operations, product.sku)
        return show_product_details_dialog(self.root, product, recent_ops)

    def open_purchase_list_dialog(self) -> tk.Toplevel:
        """Открывает окно списка товаров для закупки (остаток ниже минимума)."""
        text = generate_purchase_list_text(self.products)
        return show_text_viewer_dialog(
            parent=self.root,
            title="Список товаров для закупки",
            heading="Товары ниже минимального остатка",
            text_content=text,
            default_filename="purchase_list.txt",
        )

    def open_report_dialog(self) -> tk.Toplevel:
        """Формирует и открывает текстовый отчёт по состоянию склада."""
        text = generate_inventory_report(self.products)
        return show_text_viewer_dialog(
            parent=self.root,
            title="Текстовый отчёт по складу",
            heading="Отчёт по учёту товаров",
            text_content=text,
            default_filename="inventory_report.txt",
        )

    def reset_filters(self) -> None:
        """Сбрасывает поиск, фильтры и сортировку (кнопка «Показать все товары»)."""
        self.search_query_var.set("")
        self.search_field_var.set(SEARCH_FIELDS[0])
        self.filter_category_var.set("Все категории")
        self.filter_availability_var.set(AVAILABILITY_FILTERS[0])
        self.sort_option_var.set(SORT_OPTIONS[0])
        self.refresh_products_table()

    def _on_filter_changed(self, *_args: object) -> None:
        self.refresh_products_table()

    def refresh_all(self) -> None:
        """Обновляет сводные показатели, таблицу товаров и журнал операций."""
        self.refresh_summary()
        self.refresh_products_table()
        self.refresh_operations_table()

    def refresh_summary(self) -> None:
        """Пересчитывает и обновляет общие показатели склада."""
        summary = calculate_summary(self.products)
        self.summary_items_var.set(f"Наименований: {summary.item_count}")
        self.summary_units_var.set(f"Всего единиц: {format_number(summary.total_units)}")
        self.summary_value_var.set(f"Общая стоимость: {format_money(summary.total_value)}")
        self.summary_low_var.set(f"Ниже минимума: {summary.low_stock_count}")

        if summary.low_stock_count > 0:
            self.summary_low_label.configure(bg="#FEE2E2", fg="#991B1B")
        else:
            self.summary_low_label.configure(bg="#E2E8F0", fg="#334155")

    def refresh_products_table(self) -> None:
        """Перезаполняет таблицу товаров с учётом поиска, фильтров, сортировки и подсветки."""
        sel = self.products_tree.selection()
        selected_sku = sel[0] if sel else None

        for item_id in self.products_tree.get_children():
            self.products_tree.delete(item_id)

        visible = filter_and_sort_products(
            self.products,
            search_query=self.search_query_var.get(),
            search_field=self.search_field_var.get(),
            category_filter=self.filter_category_var.get(),
            availability_filter=self.filter_availability_var.get(),
            sort_option=self.sort_option_var.get(),
        )

        for idx, item in enumerate(visible):
            if item.is_out_of_stock:
                tag = "out_of_stock"
            elif item.is_low_stock:
                tag = "low_stock"
            else:
                tag = "normal_even" if idx % 2 == 0 else "normal_odd"

            self.products_tree.insert(
                "",
                "end",
                iid=item.sku,
                values=item.to_table_row(),
                tags=(tag,),
            )

        if selected_sku and self.products_tree.exists(selected_sku):
            self.products_tree.selection_set(selected_sku)

        self.table_count_var.set(f"Показано товаров: {len(visible)} из {len(self.products)}")

    def refresh_operations_table(self) -> None:
        """Перезаполняет таблицу журнала операций (новые операции сверху)."""
        for item_id in self.operations_tree.get_children():
            self.operations_tree.delete(item_id)

        tag_map = {
            OP_ADD: "op_add",
            OP_IN: "op_in",
            OP_OUT: "op_out",
            OP_EDIT: "op_edit",
            OP_DELETE: "op_delete",
        }
        for op in reversed(self.operations):
            self.operations_tree.insert(
                "",
                "end",
                iid=str(op.op_id),
                values=op.to_table_row(),
                tags=(tag_map.get(op.operation, "op_edit"),),
            )


def create_app(
    products_file: str | Path | None = None,
    operations_file: str | Path | None = None,
) -> tuple[tk.Tk, InventorySystemApp]:
    """Создаёт и возвращает корневое окно и контроллер приложения."""
    root = tk.Tk()
    app = InventorySystemApp(
        root,
        products_file=products_file,
        operations_file=operations_file,
    )
    return root, app


def run_app() -> None:
    """Запускает главный цикл Tkinter."""
    root, _app = create_app()
    root.mainloop()
