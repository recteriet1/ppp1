from __future__ import annotations

import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk

import database

TITLE = "Информационная система — Вариант B"


class ShoeStoreApp(tk.Tk):
    def __init__(self):
        super().__init__()
        database.initialize_database()
        self.title(TITLE)
        self.geometry("1380x800")
        self.minsize(1000, 650)
        self.configure(bg="white")
        self.user = None
        self.style = ttk.Style(self)
        self.style.configure(".", font=("Times New Roman", 11))
        self.style.configure("Treeview", rowheight=30)
        self.show_login()

    def clear(self):
        for widget in self.winfo_children():
            widget.destroy()

    def show_login(self):
        self.user = None
        self.clear()
        panel = tk.Frame(self, bg="white", padx=42, pady=32)
        panel.place(relx=0.5, rely=0.5, anchor="center")
        tk.Label(panel, text="Вход в информационную систему", bg="white", font=("Times New Roman", 15)).grid(
            row=0, column=0, columnspan=2, pady=(0, 24)
        )
        tk.Label(panel, text="Логин", bg="white").grid(row=1, column=0, sticky="w", pady=6)
        login = ttk.Entry(panel, width=34)
        login.grid(row=1, column=1, pady=6)
        tk.Label(panel, text="Пароль", bg="white").grid(row=2, column=0, sticky="w", pady=6)
        password = ttk.Entry(panel, width=34, show="*")
        password.grid(row=2, column=1, pady=6)

        def submit():
            user = database.authenticate(login.get(), password.get())
            if not user:
                messagebox.showerror("Ошибка авторизации", "Неверный логин или пароль. Проверьте данные и повторите вход.")
                return
            self.user = dict(user)
            self.show_main()

        ttk.Button(panel, text="Войти", command=submit).grid(
            row=3, column=0, columnspan=2, sticky="ew", pady=(18, 6)
        )
        ttk.Button(panel, text="Продолжить как гость", command=lambda: self.enter_guest()).grid(
            row=4, column=0, columnspan=2, sticky="ew"
        )
        login.focus_set()

    def enter_guest(self):
        self.user = {"full_name": "Гость", "role": "Гость"}
        self.show_main()

    def show_main(self):
        self.clear()
        header = tk.Frame(self, bg="white", padx=18, pady=13)
        header.pack(fill="x")
        tk.Label(header, text="Рабочая панель", bg="white", font=("Times New Roman", 20, "bold")).pack(side="left")
        ttk.Button(header, text="Выход из системы", command=self.show_login).pack(side="right")
        tk.Label(
            header,
            text=f'{self.user["full_name"]} · {self.user["role"]}',
            bg="white",
            font=("Times New Roman", 11, "bold"),
        ).pack(side="right", padx=16)

        workspace = tk.Frame(self, bg="white")
        workspace.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        navigation = tk.Frame(workspace, bg="white", padx=8, pady=8)
        navigation.pack(side="left", fill="y", padx=(0, 14))
        self.content = tk.Frame(workspace, bg="white")
        self.content.pack(side="left", fill="both", expand=True)

        self.product_page = tk.Frame(self.content, bg="white")
        self.build_products()
        ttk.Button(
            navigation,
            text="Товары",
            command=lambda: self.show_section(self.product_page),
            width=18,
        ).pack(fill="x", pady=4)
        if self.user["role"] in ("Менеджер", "Администратор"):
            self.order_page = tk.Frame(self.content, bg="white")
            self.build_orders()
            ttk.Button(
                navigation,
                text="Заказы",
                command=lambda: self.show_section(self.order_page),
                width=18,
            ).pack(fill="x", pady=4)
        ttk.Separator(navigation).pack(fill="x", pady=12)
        ttk.Button(navigation, text="Обновить", command=self.refresh_current_section, width=18).pack(fill="x", pady=4)
        self.show_section(self.product_page)

    def show_section(self, page):
        for child in self.content.winfo_children():
            child.pack_forget()
        page.pack(fill="both", expand=True)
        self.current_page = page

    def refresh_current_section(self):
        if self.current_page == self.product_page:
            self.refresh_products()
        elif self.current_page == self.order_page:
            self.refresh_orders()

    def build_products(self):
        role = self.user["role"]
        controls = tk.Frame(self.product_page, bg="white", pady=8)
        controls.pack(fill="x")
        self.search_var = tk.StringVar()
        self.supplier_var = tk.StringVar(value="Все поставщики")
        self.sort_var = tk.StringVar(value="Без сортировки")
        if role in ("Менеджер", "Администратор"):
            tk.Label(controls, text="Поиск:", bg="white").pack(side="left")
            search = ttk.Entry(controls, textvariable=self.search_var, width=28)
            search.pack(side="left", padx=(4, 14))
            ttk.Combobox(
                controls,
                textvariable=self.supplier_var,
                values=["Все поставщики"] + database.reference_values("suppliers"),
                state="readonly",
                width=22,
            ).pack(side="left", padx=4)
            ttk.Combobox(
                controls,
                textvariable=self.sort_var,
                values=["Без сортировки", "Остаток по возрастанию", "Остаток по убыванию"],
                state="readonly",
                width=24,
            ).pack(side="left", padx=4)
            self.search_var.trace_add("write", lambda *_: self.refresh_products())
            self.supplier_var.trace_add("write", lambda *_: self.refresh_products())
            self.sort_var.trace_add("write", lambda *_: self.refresh_products())
        table_area = tk.Frame(self.product_page, bg="white")
        table_area.pack(fill="both", expand=True)
        columns = ("article", "name", "category", "manufacturer", "supplier", "price", "stock", "discount", "description")
        self.product_tree = ttk.Treeview(table_area, columns=columns, show="headings", selectmode="browse")
        headings = ("Артикул", "Товар", "Категория", "Производитель", "Поставщик", "Цена", "Остаток", "Скидка", "Описание")
        widths = (90, 110, 130, 120, 120, 145, 70, 70, 340)
        for column, heading, width in zip(columns, headings, widths):
            self.product_tree.heading(column, text=heading)
            self.product_tree.column(column, width=width, minwidth=60)
        self.product_tree.pack(side="left", fill="both", expand=True)
        if role == "Администратор":
            actions = tk.Frame(table_area, bg="white", padx=12)
            actions.pack(side="right", fill="y")
            tk.Label(actions, text="Действия", bg="white", font=("Times New Roman", 11, "bold")).pack(pady=(0, 10))
            ttk.Button(actions, text="Добавить товар", command=lambda: self.open_product_form(), width=20).pack(fill="x", pady=4)
            ttk.Button(actions, text="Редактировать", command=self.edit_product, width=20).pack(fill="x", pady=4)
            ttk.Button(actions, text="Удалить товар", command=self.remove_product, width=20).pack(fill="x", pady=4)
        if role == "Администратор":
            self.product_tree.bind("<Double-1>", lambda _: self.edit_product())
        self.product_status = tk.Label(self.product_page, bg="white", anchor="w")
        self.product_status.pack(fill="x", pady=6)
        self.refresh_products()

    def refresh_products(self):
        if not hasattr(self, "product_tree"):
            return
        self.product_tree.delete(*self.product_tree.get_children())
        rows = database.products(self.search_var.get(), self.supplier_var.get(), self.sort_var.get())
        for row in rows:
            final_price = row["price"] * (100 - row["discount"]) / 100
            price = f'{row["price"]:.2f} ₽'
            if row["discount"]:
                price += f' → {final_price:.2f} ₽'
            self.product_tree.insert(
                "", "end", iid=str(row["id"]), values=(
                    row["article"], row["name"], row["category"], row["manufacturer"],
                    row["supplier"], price, row["stock"], f'{row["discount"]}%', row["description"],
                )
            )
        self.product_status.config(text=f"Показано товаров: {len(rows)}")

    def selected_id(self, tree):
        selection = tree.selection()
        if not selection:
            messagebox.showwarning("Не выбран объект", "Сначала выберите строку в списке.")
            return None
        return int(selection[0])

    def edit_product(self):
        product_id = self.selected_id(self.product_tree)
        if product_id:
            self.open_product_form(product_id)

    def remove_product(self):
        product_id = self.selected_id(self.product_tree)
        if not product_id or not messagebox.askyesno("Удаление товара", "Удалить выбранный товар? Операцию нельзя отменить."):
            return
        try:
            database.delete_product(product_id)
            self.refresh_products()
        except ValueError as error:
            messagebox.showerror("Удаление запрещено", str(error))

    def open_product_form(self, product_id=None):
        row = next((dict(item) for item in database.products() if item["id"] == product_id), {})
        window = tk.Toplevel(self)
        window.title("Редактирование товара" if product_id else "Добавление товара")
        window.configure(bg="white")
        window.transient(self)
        window.grab_set()
        window.geometry("660x650")
        fields = [
            ("Артикул", "article"), ("Наименование", "name"), ("Единица измерения", "unit"),
            ("Цена", "price"), ("Поставщик", "supplier"), ("Производитель", "manufacturer"),
            ("Категория", "category"), ("Скидка", "discount"), ("Количество на складе", "stock"),
            ("Описание", "description"),
        ]
        entries = {}
        for index, (label, key) in enumerate(fields):
            tk.Label(window, text=label, bg="white", font=("Times New Roman", 11)).grid(row=index, column=0, sticky="w", padx=16, pady=6)
            if key in ("supplier", "manufacturer", "category"):
                values = database.reference_values(key + "s" if key != "category" else "categories")
                widget = ttk.Combobox(window, values=values, width=47)
            else:
                widget = ttk.Entry(window, width=50)
            widget.grid(row=index, column=1, sticky="ew", padx=16, pady=6)
            if row.get(key) is not None:
                widget.insert(0, row[key])
            entries[key] = widget

        def save():
            try:
                data = {key: widget.get().strip() for key, widget in entries.items()}
                if any(not value for value in data.values()):
                    raise ValueError("Заполните все обязательные поля.")
                data["price"] = float(data["price"].replace(",", "."))
                data["discount"] = int(data["discount"])
                data["stock"] = int(data["stock"])
                database.save_product(data, product_id)
                window.destroy()
                self.refresh_products()
            except (ValueError, sqlite3.IntegrityError) as error:
                messagebox.showerror("Ошибка сохранения", f"Не удалось сохранить товар.\n{error}", parent=window)

        ttk.Button(window, text="Сохранить", command=save).grid(
            row=len(fields) + 1, column=0, columnspan=2, pady=20
        )

    def build_orders(self):
        tk.Label(self.order_page, text="Список заказов", bg="white", font=("Times New Roman", 14, "bold"), anchor="w").pack(fill="x", pady=(8, 12))
        table_area = tk.Frame(self.order_page, bg="white")
        table_area.pack(fill="both", expand=True)
        columns = ("items", "date", "delivery", "address", "customer", "code", "status")
        self.order_tree = ttk.Treeview(table_area, columns=columns, show="headings")
        for column, heading, width in zip(columns, ("Состав", "Дата заказа", "Дата выдачи", "Пункт выдачи", "Получатель", "Код", "Статус"), (250, 100, 100, 300, 210, 70, 100)):
            self.order_tree.heading(column, text=heading)
            self.order_tree.column(column, width=width)
        self.order_tree.pack(side="left", fill="both", expand=True)
        if self.user["role"] == "Администратор":
            actions = tk.Frame(table_area, bg="white", padx=12)
            actions.pack(side="right", fill="y")
            tk.Label(actions, text="Действия", bg="white", font=("Times New Roman", 11, "bold")).pack(pady=(0, 10))
            ttk.Button(actions, text="Добавить заказ", command=lambda: self.open_order_form(), width=20).pack(fill="x", pady=4)
            ttk.Button(actions, text="Редактировать", command=self.edit_order, width=20).pack(fill="x", pady=4)
            ttk.Button(actions, text="Удалить заказ", command=self.remove_order, width=20).pack(fill="x", pady=4)
        self.refresh_orders()

    def refresh_orders(self):
        self.order_tree.delete(*self.order_tree.get_children())
        for row in database.orders():
            self.order_tree.insert("", "end", iid=str(row["id"]), values=(row["items"], row["order_date"], row["delivery_date"], row["address"], row["customer_name"], row["receive_code"], row["status"]))

    def edit_order(self):
        order_id = self.selected_id(self.order_tree)
        if order_id:
            self.open_order_form(order_id)

    def remove_order(self):
        order_id = self.selected_id(self.order_tree)
        if order_id and messagebox.askyesno("Удаление заказа", "Удалить выбранный заказ?"):
            database.delete_order(order_id)
            self.refresh_orders()

    def open_order_form(self, order_id=None):
        available_products = database.products()
        if not available_products:
            messagebox.showinfo("Нет товаров", "Сначала добавьте хотя бы один товар.")
            return
        row = dict(database.order_by_id(order_id)) if order_id else {}
        window = tk.Toplevel(self)
        window.title("Редактирование заказа" if order_id else "Добавление заказа")
        window.configure(bg="white")
        window.transient(self)
        window.grab_set()
        window.geometry("650x590")
        product_by_label = {f'{p["article"]} — {p["name"]}': p["article"] for p in available_products}
        selected_items = []
        tk.Label(window, text="Товары в заказе", bg="white", font=("Times New Roman", 11, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=14, pady=(14, 6))
        product_var = tk.StringVar(value=next(iter(product_by_label)))
        ttk.Combobox(window, textvariable=product_var, values=list(product_by_label), state="readonly", width=38).grid(row=1, column=0, padx=(14, 6), pady=5)
        quantity_var = tk.IntVar(value=1)
        ttk.Spinbox(window, from_=1, to=9999, textvariable=quantity_var, width=8).grid(row=1, column=1, padx=6, pady=5)
        item_list = tk.Listbox(window, height=7)
        item_list.grid(row=2, column=0, columnspan=3, padx=14, pady=6, sticky="nsew")

        def refresh_items():
            item_list.delete(0, "end")
            for article, name, quantity in selected_items:
                item_list.insert("end", f"{article} — {name} × {quantity}")

        def add_item():
            try:
                quantity = int(quantity_var.get())
                if quantity <= 0:
                    raise ValueError
            except (ValueError, tk.TclError):
                messagebox.showerror("Некорректное количество", "Введите целое число больше нуля.", parent=window)
                return
            article = product_by_label[product_var.get()]
            product = next(p for p in available_products if p["article"] == article)
            selected_items[:] = [item for item in selected_items if item[0] != article]
            selected_items.append((article, product["name"], quantity))
            refresh_items()

        def remove_item():
            if item_list.curselection():
                selected_items.pop(item_list.curselection()[0])
                refresh_items()

        ttk.Button(window, text="Добавить в заказ", command=add_item).grid(row=1, column=2, padx=(6, 14), pady=5)
        ttk.Button(window, text="Удалить выбранное", command=remove_item).grid(row=3, column=0, columnspan=3, pady=(0, 10))
        fields = [
            ("Дата заказа (ГГГГ-ММ-ДД)", "order_date", None),
            ("Дата выдачи (ГГГГ-ММ-ДД)", "delivery_date", None),
            ("Пункт выдачи", "address", database.reference_values("pickup_points")),
            ("Получатель", "customer_name", None),
            ("Код получения", "receive_code", None),
            ("Статус", "status", ["Новый", "Завершен"]),
        ]
        entries = {}
        if row:
            visible = next(item for item in database.orders() if item["id"] == order_id)
            row["address"] = visible["address"]
            selected_items.extend((item["article"], item["name"], item["quantity"]) for item in database.order_items(order_id))
            refresh_items()
        for index, (label, key, values) in enumerate(fields):
            form_row = index + 4
            tk.Label(window, text=label, bg="white").grid(row=form_row, column=0, sticky="w", padx=14, pady=8)
            widget = ttk.Combobox(window, values=values, width=46) if values else ttk.Entry(window, width=49)
            widget.grid(row=form_row, column=1, columnspan=2, padx=14, pady=8)
            if row.get(key) is not None:
                widget.set(str(row[key])) if values else widget.insert(0, row[key])
            entries[key] = widget

        def save():
            try:
                data = {key: widget.get().strip() for key, widget in entries.items()}
                if any(not value for value in data.values()):
                    raise ValueError("Заполните все поля.")
                data["items"] = [(article, quantity) for article, _, quantity in selected_items]
                data["receive_code"] = int(data["receive_code"])
                database.save_order(data, order_id)
                window.destroy()
                self.refresh_orders()
            except (ValueError, sqlite3.Error) as error:
                messagebox.showerror("Ошибка сохранения", str(error), parent=window)

        ttk.Button(window, text="Сохранить заказ", command=save).grid(row=len(fields) + 4, column=0, columnspan=3, pady=18)


if __name__ == "__main__":
    ShoeStoreApp().mainloop()
