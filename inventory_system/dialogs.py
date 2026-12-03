"""Диалоговые окна Toplevel: приход/расход, подробности товара, закупка и отчёт."""

from datetime import date
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Sequence

from .models import (
    DATE_FORMAT,
    OperationRecord,
    Product,
    format_money,
    format_number,
)


BG_DIALOG = "#F8FAFC"
BG_CARD = "#FFFFFF"
TEXT_PRIMARY = "#0F172A"
TEXT_SECONDARY = "#475569"
BORDER_COLOR = "#CBD5E1"
BTN_PRIMARY_BG = "#0284C7"
BTN_PRIMARY_ACTIVE = "#0369A1"
BTN_SUCCESS_BG = "#0F766E"
BTN_SUCCESS_ACTIVE = "#115E59"
BTN_WARN_BG = "#D97706"
BTN_WARN_ACTIVE = "#B45309"
BTN_DANGER_FG = "#B91C1C"
BTN_SECONDARY_BG = "#E2E8F0"
BTN_SECONDARY_ACTIVE = "#CBD5E1"

FONT_TITLE = ("Segoe UI", 13, "bold")
FONT_LABEL = ("Segoe UI", 9, "bold")
FONT_VALUE = ("Segoe UI", 9)
FONT_BUTTON = ("Segoe UI", 9, "bold")
FONT_MONO = ("Consolas", 9)


def center_dialog(dialog: tk.Toplevel, parent: tk.Misc, width: int, height: int) -> None:
    """Центрирует диалоговое окно относительно родительского окна."""
    dialog.update_idletasks()
    px = parent.winfo_rootx()
    py = parent.winfo_rooty()
    pw = parent.winfo_width()
    ph = parent.winfo_height()
    pos_x = max(0, px + (pw - width) // 2)
    pos_y = max(0, py + (ph - height) // 2)
    dialog.geometry(f"{width}x{height}+{pos_x}+{pos_y}")


def show_stock_operation_dialog(
    parent: tk.Tk,
    products: Sequence[Product],
    initial_sku: str | None,
    mode: str,
    on_submit: Callable[[str, str, str], bool],
) -> tk.Toplevel:
    """Открывает окно Toplevel для регистрации прихода ('in') или расхода ('out') товара."""
    is_incoming = mode == "in"
    title = "Приход товара на склад" if is_incoming else "Расход / продажа товара"
    accent_bg = BTN_SUCCESS_BG if is_incoming else BTN_WARN_BG
    accent_active = BTN_SUCCESS_ACTIVE if is_incoming else BTN_WARN_ACTIVE
    action_text = "Оформить приход" if is_incoming else "Оформить расход"

    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.configure(bg=BG_DIALOG)
    dialog.resizable(False, False)
    dialog.transient(parent)

    labels_to_sku: dict[str, str] = {}
    product_map: dict[str, Product] = {}
    combo_values: list[str] = []
    initial_label = ""
    for item in products:
        label = f"[{item.sku}] {item.name}"
        labels_to_sku[label] = item.sku
        product_map[item.sku] = item
        combo_values.append(label)
        if initial_sku and item.sku.casefold() == initial_sku.casefold():
            initial_label = label

    if not initial_label and combo_values:
        initial_label = combo_values[0]

    selected_label_var = tk.StringVar(value=initial_label)
    amount_var = tk.StringVar()
    date_var = tk.StringVar(value=date.today().strftime(DATE_FORMAT))
    stock_info_var = tk.StringVar()

    footer = tk.Frame(dialog, bg=BG_DIALOG)
    footer.pack(side="bottom", fill="x", padx=16, pady=(0, 14))

    tk.Label(
        dialog,
        text=title,
        font=FONT_TITLE,
        bg=BG_DIALOG,
        fg=TEXT_PRIMARY,
        anchor="w",
    ).pack(fill="x", padx=16, pady=(12, 8))

    card = tk.Frame(dialog, bg=BG_CARD, relief="groove", bd=1, padx=14, pady=12)
    card.pack(fill="both", expand=True, padx=16, pady=(0, 10))
    card.columnconfigure(1, weight=1)

    tk.Label(
        card, text="Товар: *", font=FONT_LABEL, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
    ).grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)

    product_combo = ttk.Combobox(
        card,
        textvariable=selected_label_var,
        values=combo_values,
        state="readonly",
        font=FONT_VALUE,
    )
    product_combo.grid(row=0, column=1, sticky="ew", pady=4)

    info_lbl = tk.Label(
        card,
        textvariable=stock_info_var,
        font=FONT_VALUE,
        bg="#F1F5F9",
        fg=TEXT_PRIMARY,
        anchor="w",
        padx=8,
        pady=5,
        relief="solid",
        bd=1,
    )
    info_lbl.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 8))

    tk.Label(
        card, text="Количество: *", font=FONT_LABEL, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
    ).grid(row=2, column=0, sticky="w", padx=(0, 10), pady=4)

    amount_entry = tk.Entry(
        card,
        textvariable=amount_var,
        font=FONT_VALUE,
        bg="#FFFFFF",
        fg=TEXT_PRIMARY,
        relief="solid",
        bd=1,
        highlightthickness=1,
        highlightcolor=BTN_PRIMARY_BG,
        highlightbackground=BORDER_COLOR,
    )
    amount_entry.grid(row=2, column=1, sticky="ew", pady=4, ipady=2)

    tk.Label(
        card, text="Дата (ДД.ММ.ГГГГ): *", font=FONT_LABEL, bg=BG_CARD, fg=TEXT_PRIMARY, anchor="w"
    ).grid(row=3, column=0, sticky="w", padx=(0, 10), pady=4)

    date_entry = tk.Entry(
        card,
        textvariable=date_var,
        font=FONT_VALUE,
        bg="#FFFFFF",
        fg=TEXT_PRIMARY,
        relief="solid",
        bd=1,
        highlightthickness=1,
        highlightcolor=BTN_PRIMARY_BG,
        highlightbackground=BORDER_COLOR,
    )
    date_entry.grid(row=3, column=1, sticky="ew", pady=4, ipady=2)

    def update_stock_banner(*_args: object) -> None:
        sku = labels_to_sku.get(selected_label_var.get())
        item = product_map.get(sku or "")
        if item is None:
            stock_info_var.set("Выберите товар из списка")
            return
        stock_info_var.set(
            f"Текущий остаток: {format_number(item.quantity)} {item.unit}  |  "
            f"Минимум: {format_number(item.min_stock)} {item.unit}  |  "
            f"Цена: {format_money(item.price)}"
        )

    selected_label_var.trace_add("write", update_stock_banner)
    update_stock_banner()

    def handle_submit() -> None:
        sku = labels_to_sku.get(selected_label_var.get(), "")
        if not sku:
            messagebox.showerror("Ошибка", "Выберите товар.", parent=dialog)
            return
        if on_submit(sku, amount_var.get(), date_var.get()):
            dialog.destroy()

    tk.Button(
        footer,
        text="Отмена",
        command=dialog.destroy,
        font=FONT_BUTTON,
        bg=BTN_SECONDARY_BG,
        fg=TEXT_PRIMARY,
        activebackground=BTN_SECONDARY_ACTIVE,
        relief="flat",
        padx=14,
        pady=6,
        cursor="hand2",
    ).pack(side="right", padx=(8, 0))

    tk.Button(
        footer,
        text=action_text,
        command=handle_submit,
        font=FONT_BUTTON,
        bg=accent_bg,
        fg="#FFFFFF",
        activebackground=accent_active,
        activeforeground="#FFFFFF",
        relief="flat",
        padx=16,
        pady=6,
        cursor="hand2",
    ).pack(side="right")

    center_dialog(dialog, parent, 500, 310)
    dialog.grab_set()
    amount_entry.focus_set()
    return dialog


def show_product_details_dialog(
    parent: tk.Tk,
    product: Product,
    recent_operations: Sequence[OperationRecord],
) -> tk.Toplevel:
    """Открывает окно Toplevel с полными сведениями о товаре и последними операциями."""
    dialog = tk.Toplevel(parent)
    dialog.title(f"Подробности товара — {product.sku}")
    dialog.configure(bg=BG_DIALOG)
    dialog.resizable(True, True)
    dialog.transient(parent)

    footer = tk.Frame(dialog, bg=BG_DIALOG)
    footer.pack(side="bottom", fill="x", padx=16, pady=(0, 14))

    tk.Button(
        footer,
        text="Закрыть",
        command=dialog.destroy,
        font=FONT_BUTTON,
        bg=BTN_PRIMARY_BG,
        fg="#FFFFFF",
        activebackground=BTN_PRIMARY_ACTIVE,
        activeforeground="#FFFFFF",
        relief="flat",
        padx=18,
        pady=6,
        cursor="hand2",
    ).pack(side="right")

    header = tk.Frame(dialog, bg=BG_DIALOG)
    header.pack(fill="x", padx=16, pady=(12, 8))

    tk.Label(
        header,
        text=f"{product.name} ({product.sku})",
        font=FONT_TITLE,
        bg=BG_DIALOG,
        fg=TEXT_PRIMARY,
    ).pack(side="left")

    badge_bg = "#FEE2E2" if product.is_low_stock else "#DCFCE7"
    badge_fg = "#991B1B" if product.is_low_stock else "#166534"
    tk.Label(
        header,
        text=f"  {product.stock_status_text()}  ",
        font=FONT_LABEL,
        bg=badge_bg,
        fg=badge_fg,
        relief="solid",
        bd=1,
        pady=2,
    ).pack(side="right")

    info_card = tk.LabelFrame(
        dialog,
        text=" Сведения о товаре ",
        font=FONT_LABEL,
        bg=BG_CARD,
        fg=TEXT_PRIMARY,
        padx=12,
        pady=8,
    )
    info_card.pack(fill="x", padx=16, pady=(0, 10))
    info_card.columnconfigure(1, weight=1)
    info_card.columnconfigure(3, weight=1)

    pairs = (
        ("Артикул:", product.sku, "Категория:", product.category),
        ("Производитель:", product.manufacturer, "Дата поступления:", product.arrival_date),
        ("Цена за ед.:", format_money(product.price), "Общая стоимость:", format_money(product.total_cost)),
        (
            "Текущий остаток:",
            f"{format_number(product.quantity)} {product.unit}",
            "Минимальный запас:",
            f"{format_number(product.min_stock)} {product.unit}",
        ),
    )
    for row_idx, (l1, v1, l2, v2) in enumerate(pairs):
        tk.Label(info_card, text=l1, font=FONT_LABEL, bg=BG_CARD, fg=TEXT_SECONDARY).grid(
            row=row_idx, column=0, sticky="w", padx=(0, 8), pady=3
        )
        tk.Label(info_card, text=v1, font=FONT_VALUE, bg=BG_CARD, fg=TEXT_PRIMARY).grid(
            row=row_idx, column=1, sticky="w", padx=(0, 16), pady=3
        )
        tk.Label(info_card, text=l2, font=FONT_LABEL, bg=BG_CARD, fg=TEXT_SECONDARY).grid(
            row=row_idx, column=2, sticky="w", padx=(0, 8), pady=3
        )
        tk.Label(info_card, text=v2, font=FONT_VALUE, bg=BG_CARD, fg=TEXT_PRIMARY).grid(
            row=row_idx, column=3, sticky="w", pady=3
        )

    ops_frame = tk.LabelFrame(
        dialog,
        text=" Последние операции по товару ",
        font=FONT_LABEL,
        bg=BG_CARD,
        fg=TEXT_PRIMARY,
        padx=10,
        pady=8,
    )
    ops_frame.pack(fill="both", expand=True, padx=16, pady=(0, 10))
    ops_frame.rowconfigure(0, weight=1)
    ops_frame.columnconfigure(0, weight=1)

    cols = ("date", "operation", "qty", "remaining")
    tree = ttk.Treeview(ops_frame, columns=cols, show="headings", height=7)
    for col_id, col_text, width, anchor in (
        ("date", "Дата", 100, "center"),
        ("operation", "Операция", 140, "center"),
        ("qty", "Количество", 130, "e"),
        ("remaining", "Остаток после", 130, "e"),
    ):
        tree.heading(col_id, text=col_text, anchor=anchor)
        tree.column(col_id, width=width, anchor=anchor)

    for op in recent_operations:
        row = op.to_table_row()
        tree.insert("", "end", values=(row[0], row[3], row[4], row[5]))

    scroll_y = ttk.Scrollbar(ops_frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll_y.set)
    tree.grid(row=0, column=0, sticky="nsew")
    scroll_y.grid(row=0, column=1, sticky="ns")

    center_dialog(dialog, parent, 660, 480)
    dialog.grab_set()
    return dialog


def show_text_viewer_dialog(
    parent: tk.Tk,
    title: str,
    heading: str,
    text_content: str,
    default_filename: str,
) -> tk.Toplevel:
    """Открывает окно Toplevel для просмотра и сохранения текстового отчёта или списка закупки."""
    dialog = tk.Toplevel(parent)
    dialog.title(title)
    dialog.configure(bg=BG_DIALOG)
    dialog.resizable(True, True)
    dialog.transient(parent)

    footer = tk.Frame(dialog, bg=BG_DIALOG)
    footer.pack(side="bottom", fill="x", padx=16, pady=(0, 14))

    tk.Label(
        dialog,
        text=heading,
        font=FONT_TITLE,
        bg=BG_DIALOG,
        fg=TEXT_PRIMARY,
        anchor="w",
    ).pack(fill="x", padx=16, pady=(12, 8))

    text_container = tk.Frame(dialog, bg=BG_CARD, relief="groove", bd=1)
    text_container.pack(fill="both", expand=True, padx=16, pady=(0, 10))
    text_container.rowconfigure(0, weight=1)
    text_container.columnconfigure(0, weight=1)

    text_box = tk.Text(
        text_container,
        font=FONT_MONO,
        bg="#FFFFFF",
        fg=TEXT_PRIMARY,
        wrap="word",
        padx=10,
        pady=8,
        relief="flat",
    )
    text_box.insert("1.0", text_content)
    text_box.configure(state="disabled")

    scroll_y = ttk.Scrollbar(text_container, orient="vertical", command=text_box.yview)
    text_box.configure(yscrollcommand=scroll_y.set)
    text_box.grid(row=0, column=0, sticky="nsew")
    scroll_y.grid(row=0, column=1, sticky="ns")

    def save_to_txt() -> None:
        file_path = filedialog.asksaveasfilename(
            parent=dialog,
            title="Сохранить текстовый файл",
            defaultextension=".txt",
            initialfile=default_filename,
            filetypes=[("Текстовые файлы (*.txt)", "*.txt"), ("Все файлы (*.*)", "*.*")],
        )
        if not file_path:
            return
        try:
            Path(file_path).write_text(text_content, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror(
                "Ошибка сохранения",
                f"Не удалось сохранить файл:\n{exc}",
                parent=dialog,
            )
            return
        messagebox.showinfo(
            "Файл сохранён",
            f"Документ успешно сохранён:\n{file_path}",
            parent=dialog,
        )

    tk.Button(
        footer,
        text="Закрыть",
        command=dialog.destroy,
        font=FONT_BUTTON,
        bg=BTN_SECONDARY_BG,
        fg=TEXT_PRIMARY,
        activebackground=BTN_SECONDARY_ACTIVE,
        relief="flat",
        padx=16,
        pady=6,
        cursor="hand2",
    ).pack(side="right", padx=(8, 0))

    tk.Button(
        footer,
        text="Сохранить в файл (.txt)",
        command=save_to_txt,
        font=FONT_BUTTON,
        bg=BTN_PRIMARY_BG,
        fg="#FFFFFF",
        activebackground=BTN_PRIMARY_ACTIVE,
        activeforeground="#FFFFFF",
        relief="flat",
        padx=16,
        pady=6,
        cursor="hand2",
    ).pack(side="right")

    center_dialog(dialog, parent, 700, 500)
    dialog.grab_set()
    return dialog
