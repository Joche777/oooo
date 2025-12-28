import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
from datetime import datetime, timedelta
import csv
import calendar

DB_NAME = "streaming_manager_v2.db"

# ---------------------- UTILIDAD FECHAS ---------------------- #

def add_months_to_date(date_str, months):
    """
    Suma 'months' meses a una fecha en formato YYYY-MM-DD.
    Si la fecha es inválida, devuelve la original sin cambios.
    """
    if not date_str:
        return date_str
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return date_str

    month = dt.month - 1 + months
    year = dt.year + month // 12
    month = month % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    new_dt = dt.replace(year=year, month=month, day=day)
    return new_dt.strftime("%Y-%m-%d")

# ---------------------- BASE DE DATOS ---------------------- #

def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        """
        CREATE TABLE IF NOT EXISTS subscriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_name TEXT NOT NULL,
            contact TEXT,
            service_name TEXT NOT NULL,
            provider TEXT,
            plan_type TEXT,
            months INTEGER,
            start_date TEXT,
            end_date TEXT,
            code TEXT,
            cost_price REAL,
            price_paid REAL,
            status TEXT,
            notes TEXT
        )
        """
    )
    conn.commit()
    conn.close()

def insert_subscription(data):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        """
        INSERT INTO subscriptions (
            client_name, contact, service_name, provider,
            plan_type, months, start_date, end_date, code,
            cost_price, price_paid, status, notes
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        data,
    )
    conn.commit()
    conn.close()

def update_subscription(sub_id, data):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        """
        UPDATE subscriptions SET
            client_name = ?,
            contact = ?,
            service_name = ?,
            provider = ?,
            plan_type = ?,
            months = ?,
            start_date = ?,
            end_date = ?,
            code = ?,
            cost_price = ?,
            price_paid = ?,
            status = ?,
            notes = ?
        WHERE id = ?
        """,
        (*data, sub_id),
    )
    conn.commit()
    conn.close()

def delete_subscription(sub_id):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("DELETE FROM subscriptions WHERE id = ?", (sub_id,))
    conn.commit()
    conn.close()

def fetch_subscriptions(search_text=None, status_filter=None):
    """
    Devuelve las suscripciones desde BD con filtros básicos
    """
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    query = """
        SELECT
            id, client_name, contact, service_name, provider,
            plan_type, months, start_date, end_date, code,
            cost_price, price_paid, status, notes
        FROM subscriptions
        WHERE 1=1
    """
    params = []

    if status_filter and status_filter != "Todos":
        query += " AND status = ?"
        params.append(status_filter)

    if search_text:
        like = f"%{search_text}%"
        query += """
            AND (
                client_name LIKE ?
                OR contact LIKE ?
                OR service_name LIKE ?
                OR provider LIKE ?
                OR notes LIKE ?
            )
        """
        params.extend([like, like, like, like, like])

    query += " ORDER BY date(start_date) DESC, id DESC"

    c.execute(query, params)
    rows = c.fetchall()
    conn.close()
    return rows

# ---------------------- APLICACIÓN TKINTER ---------------------- #

class StreamingApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Gestor de Suscripciones Streaming - v2")
        self.root.geometry("1200x650")
        self.root.configure(padx=10, pady=10)

        self.selected_id = None
        self.only_soon = tk.BooleanVar(value=False)

        self._build_form()
        self._build_filters()
        self._build_tree()
        self._build_buttons()
        self.load_data()

    # -------- UI: FORMULARIO -------- #

    def _build_form(self):
        form = ttk.LabelFrame(self.root, text="Datos de la suscripción")
        form.pack(fill="x", pady=5)

        # Fila 0
        ttk.Label(form, text="Cliente:").grid(row=0, column=0, sticky="w", padx=5, pady=3)
        self.entry_client = ttk.Entry(form, width=25)
        self.entry_client.grid(row=0, column=1, padx=5, pady=3)

        ttk.Label(form, text="Contacto (WhatsApp/Email):").grid(row=0, column=2, sticky="w", padx=5, pady=3)
        self.entry_contact = ttk.Entry(form, width=25)
        self.entry_contact.grid(row=0, column=3, padx=5, pady=3)

        ttk.Label(form, text="Servicio (Netflix, Spotify, etc.):").grid(row=0, column=4, sticky="w", padx=5, pady=3)
        self.entry_service = ttk.Entry(form, width=20)
        self.entry_service.grid(row=0, column=5, padx=5, pady=3)

        # Fila 1
        ttk.Label(form, text="Proveedor:").grid(row=1, column=0, sticky="w", padx=5, pady=3)
        self.entry_provider = ttk.Entry(form, width=25)
        self.entry_provider.grid(row=1, column=1, padx=5, pady=3)

        ttk.Label(form, text="Tipo de plan:").grid(row=1, column=2, sticky="w", padx=5, pady=3)
        self.combo_plan_type = ttk.Combobox(
            form,
            values=["Código", "Gestión suscripción", "Otro"],
            state="readonly",
            width=22,
        )
        self.combo_plan_type.grid(row=1, column=3, padx=5, pady=3)
        self.combo_plan_type.set("Código")

        ttk.Label(form, text="Meses:").grid(row=1, column=4, sticky="w", padx=5, pady=3)
        self.entry_months = ttk.Entry(form, width=5)
        self.entry_months.grid(row=1, column=5, padx=5, pady=3)
        self.entry_months.insert(0, "1")

        # Fila 2
        ttk.Label(form, text="Costo (lo que te cuesta):").grid(row=2, column=0, sticky="w", padx=5, pady=3)
        self.entry_cost = ttk.Entry(form, width=10)
        self.entry_cost.grid(row=2, column=1, padx=5, pady=3)

        ttk.Label(form, text="Precio de venta:").grid(row=2, column=2, sticky="w", padx=5, pady=3)
        self.entry_price = ttk.Entry(form, width=10)
        self.entry_price.grid(row=2, column=3, padx=5, pady=3)

        ttk.Label(form, text="Estado:").grid(row=2, column=4, sticky="w", padx=5, pady=3)
        self.combo_status = ttk.Combobox(
            form,
            values=["Activo", "Pendiente", "Vencido", "Cancelado"],
            state="readonly",
            width=22,
        )
        self.combo_status.grid(row=2, column=5, padx=5, pady=3)
        self.combo_status.set("Activo")

        # Fila 3
        ttk.Label(form, text="Inicio (YYYY-MM-DD):").grid(row=3, column=0, sticky="w", padx=5, pady=3)
        self.entry_start = ttk.Entry(form, width=15)
        self.entry_start.grid(row=3, column=1, padx=5, pady=3)
        self.entry_start.insert(0, datetime.now().strftime("%Y-%m-%d"))

        ttk.Label(form, text="Fin (YYYY-MM-DD):").grid(row=3, column=2, sticky="w", padx=5, pady=3)
        self.entry_end = ttk.Entry(form, width=15)
        self.entry_end.grid(row=3, column=3, padx=5, pady=3)

        ttk.Label(form, text="Código entregado:").grid(row=3, column=4, sticky="w", padx=5, pady=3)
        self.entry_code = ttk.Entry(form, width=20)
        self.entry_code.grid(row=3, column=5, padx=5, pady=3)

        # Fila 4 - Notas
        ttk.Label(form, text="Notas:").grid(row=4, column=0, sticky="nw", padx=5, pady=3)
        self.text_notes = tk.Text(form, width=90, height=3)
        self.text_notes.grid(row=4, column=1, columnspan=5, padx=5, pady=3, sticky="w")

    # -------- UI: FILTROS Y RESUMEN -------- #

    def _build_filters(self):
        filter_frame = ttk.LabelFrame(self.root, text="Filtros y resumen")
        filter_frame.pack(fill="x", pady=5)

        ttk.Label(filter_frame, text="Buscar (cliente, contacto, servicio, proveedor, notas):").grid(
            row=0, column=0, sticky="w", padx=5, pady=3
        )
        self.entry_search = ttk.Entry(filter_frame, width=35)
        self.entry_search.grid(row=0, column=1, padx=5, pady=3)

        ttk.Label(filter_frame, text="Estado:").grid(row=0, column=2, sticky="w", padx=5, pady=3)
        self.combo_filter_status = ttk.Combobox(
            filter_frame,
            values=["Todos", "Activo", "Pendiente", "Vencido", "Cancelado"],
            state="readonly",
            width=15,
        )
        self.combo_filter_status.grid(row=0, column=3, padx=5, pady=3)
        self.combo_filter_status.set("Todos")

        ttk.Checkbutton(
            filter_frame,
            text="Solo vencen en los próximos 7 días",
            variable=self.only_soon,
            command=self.load_data,
        ).grid(row=0, column=4, padx=5, pady=3, sticky="w")

        ttk.Button(filter_frame, text="Aplicar filtros", command=self.load_data).grid(
            row=0, column=5, padx=5, pady=3
        )

        self.label_summary = ttk.Label(
            filter_frame,
            text="Suscripciones: 0 | Ingresos: 0.00 | Costos: 0.00 | Ganancia: 0.00",
        )
        self.label_summary.grid(row=1, column=0, columnspan=6, sticky="w", padx=5, pady=3)

    # -------- UI: TABLA -------- #

    def _build_tree(self):
        frame = ttk.Frame(self.root)
        frame.pack(fill="both", expand=True, pady=5)

        columns = (
            "id",
            "client_name",
            "contact",
            "service_name",
            "provider",
            "plan_type",
            "months",
            "start_date",
            "end_date",
            "code",
            "cost_price",
            "price_paid",
            "profit",
            "status",
            "notes",
        )

        self.tree = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            height=15,
        )

        self.tree.heading("id", text="ID")
        self.tree.column("id", width=40, anchor="center")

        self.tree.heading("client_name", text="Cliente")
        self.tree.column("client_name", width=130)

        self.tree.heading("contact", text="Contacto")
        self.tree.column("contact", width=150)

        self.tree.heading("service_name", text="Servicio")
        self.tree.column("service_name", width=100)

        self.tree.heading("provider", text="Proveedor")
        self.tree.column("provider", width=100)

        self.tree.heading("plan_type", text="Tipo")
        self.tree.column("plan_type", width=110)

        self.tree.heading("months", text="Meses")
        self.tree.column("months", width=50, anchor="center")

        self.tree.heading("start_date", text="Inicio")
        self.tree.column("start_date", width=90, anchor="center")

        self.tree.heading("end_date", text="Fin")
        self.tree.column("end_date", width=90, anchor="center")

        self.tree.heading("code", text="Código")
        self.tree.column("code", width=140)

        self.tree.heading("cost_price", text="Costo")
        self.tree.column("cost_price", width=70, anchor="e")

        self.tree.heading("price_paid", text="Precio")
        self.tree.column("price_paid", width=70, anchor="e")

        self.tree.heading("profit", text="Ganancia")
        self.tree.column("profit", width=80, anchor="e")

        self.tree.heading("status", text="Estado")
        self.tree.column("status", width=80)

        self.tree.heading("notes", text="Notas")
        self.tree.column("notes", width=200)

        vsb = ttk.Scrollbar(frame, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(frame, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscroll=vsb.set, xscroll=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")

        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        # Colores por estado
        self.tree.tag_configure("Activo", background="#e6ffe6")      # Verde suave
        self.tree.tag_configure("Pendiente", background="#fffbe6")   # Amarillo suave
        self.tree.tag_configure("Vencido", background="#ffe6e6")     # Rojo suave
        self.tree.tag_configure("Cancelado", background="#f0f0f0")   # Gris suave

        self.tree.bind("<<TreeviewSelect>>", self.on_tree_select)

    # -------- UI: BOTONES -------- #

    def _build_buttons(self):
        btn_frame = ttk.Frame(self.root)
        btn_frame.pack(fill="x", pady=5)

        ttk.Button(btn_frame, text="Nuevo / Limpiar", command=self.clear_form).pack(
            side="left", padx=5
        )
        ttk.Button(btn_frame, text="Guardar nuevo", command=self.save_new).pack(
            side="left", padx=5
        )
        ttk.Button(btn_frame, text="Actualizar seleccionado", command=self.update_existing).pack(
            side="left", padx=5
        )
        ttk.Button(btn_frame, text="Eliminar seleccionado", command=self.delete_selected).pack(
            side="left", padx=5
        )
        ttk.Button(btn_frame, text="Exportar tabla a CSV", command=self.export_csv).pack(
            side="right", padx=5
        )

    # ---------------------- LÓGICA ---------------------- #

    def get_form_data(self):
        client = self.entry_client.get().strip()
        contact = self.entry_contact.get().strip()
        service = self.entry_service.get().strip()
        provider = self.entry_provider.get().strip()
        plan_type = self.combo_plan_type.get()
        months = self.entry_months.get().strip()
        cost = self.entry_cost.get().strip().replace(",", ".")
        price = self.entry_price.get().strip().replace(",", ".")
        status = self.combo_status.get()
        start_date = self.entry_start.get().strip()
        end_date = self.entry_end.get().strip()
        code = self.entry_code.get().strip()
        notes = self.text_notes.get("1.0", tk.END).strip()

        if not client or not service:
            messagebox.showerror("Error", "Los campos Cliente y Servicio son obligatorios.")
            return None

        try:
            months_int = int(months) if months else 1
        except ValueError:
            messagebox.showerror("Error", "Meses debe ser un número entero.")
            return None

        try:
            cost_float = float(cost) if cost else 0.0
        except ValueError:
            messagebox.showerror("Error", "Costo debe ser un número válido.")
            return None

        try:
            price_float = float(price) if price else 0.0
        except ValueError:
            messagebox.showerror("Error", "Precio debe ser un número válido.")
            return None

        # Validación básica de fechas
        for label, date_str in [("inicio", start_date), ("fin", end_date)]:
            if date_str:
                try:
                    datetime.strptime(date_str, "%Y-%m-%d")
                except ValueError:
                    messagebox.showerror(
                        "Error",
                        f"La fecha de {label} debe tener formato YYYY-MM-DD.",
                    )
                    return None

        # Si no hay fecha fin, la calculamos con meses
        if start_date and not end_date and months_int > 0:
            end_date = add_months_to_date(start_date, months_int)
            self.entry_end.delete(0, tk.END)
            self.entry_end.insert(0, end_date)

        return (
            client,
            contact,
            service,
            provider,
            plan_type,
            months_int,
            start_date,
            end_date,
            code,
            cost_float,
            price_float,
            status,
            notes,
        )

    def load_data(self):
        # Limpia la tabla
        for row in self.tree.get_children():
            self.tree.delete(row)

        search_text = self.entry_search.get().strip()
        status_filter = self.combo_filter_status.get()

        db_rows = fetch_subscriptions(
            search_text=search_text if search_text else None,
            status_filter=status_filter if status_filter else None,
        )

        filtered_rows = []
        if self.only_soon.get():
            today = datetime.now().date()
            limit = today + timedelta(days=7)
            for r in db_rows:
                end_str = r[8]  # end_date en el SELECT
                if not end_str:
                    continue
                try:
                    end_dt = datetime.strptime(end_str, "%Y-%m-%d").date()
                except ValueError:
                    continue
                if today <= end_dt <= limit:
                    filtered_rows.append(r)
        else:
            filtered_rows = db_rows

        total_count = 0
        total_cost = 0.0
        total_price = 0.0

        for r in filtered_rows:
            # r: id, client_name, contact, service_name, provider,
            #    plan_type, months, start_date, end_date, code,
            #    cost_price, price_paid, status, notes
            cost = r[10] if r[10] is not None else 0.0
            price = r[11] if r[11] is not None else 0.0
            profit = price - cost

            display_row = (
                r[0],   # id
                r[1],   # client_name
                r[2],   # contact
                r[3],   # service_name
                r[4],   # provider
                r[5],   # plan_type
                r[6],   # months
                r[7],   # start_date
                r[8],   # end_date
                r[9],   # code
                cost,   # cost_price
                price,  # price_paid
                profit, # profit
                r[12],  # status
                r[13],  # notes
            )

            status_tag = r[12] if r[12] in ["Activo", "Pendiente", "Vencido", "Cancelado"] else ""
            self.tree.insert("", "end", values=display_row, tags=(status_tag,))

            total_count += 1
            total_cost += cost
            total_price += price

        total_profit = total_price - total_cost
        self.label_summary.config(
            text=(
                f"Suscripciones: {total_count} | "
                f"Ingresos: {total_price:.2f} | "
                f"Costos: {total_cost:.2f} | "
                f"Ganancia: {total_profit:.2f}"
            )
        )

    def clear_form(self):
        self.selected_id = None
        self.entry_client.delete(0, tk.END)
        self.entry_contact.delete(0, tk.END)
        self.entry_service.delete(0, tk.END)
        self.entry_provider.delete(0, tk.END)
        self.combo_plan_type.set("Código")
        self.entry_months.delete(0, tk.END)
        self.entry_months.insert(0, "1")
        self.entry_cost.delete(0, tk.END)
        self.entry_price.delete(0, tk.END)
        self.combo_status.set("Activo")
        self.entry_start.delete(0, tk.END)
        self.entry_start.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.entry_end.delete(0, tk.END)
        self.entry_code.delete(0, tk.END)
        self.text_notes.delete("1.0", tk.END)
        self.tree.selection_remove(self.tree.selection())

    def save_new(self):
        data = self.get_form_data()
        if data is None:
            return
        insert_subscription(data)
        self.load_data()
        self.clear_form()
        messagebox.showinfo("OK", "Suscripción guardada.")

    def on_tree_select(self, event):
        selection = self.tree.selection()
        if not selection:
            return
        item = self.tree.item(selection[0])
        values = item["values"]
        if not values:
            return

        # Valores en display_row:
        # 0 id, 1 client, 2 contact, 3 service, 4 provider,
        # 5 plan_type, 6 months, 7 start, 8 end, 9 code,
        # 10 cost, 11 price, 12 profit, 13 status, 14 notes
        self.selected_id = values[0]

        self.entry_client.delete(0, tk.END)
        self.entry_client.insert(0, values[1])

        self.entry_contact.delete(0, tk.END)
        self.entry_contact.insert(0, values[2])

        self.entry_service.delete(0, tk.END)
        self.entry_service.insert(0, values[3])

        self.entry_provider.delete(0, tk.END)
        self.entry_provider.insert(0, values[4] or "")

        self.combo_plan_type.set(values[5] or "Código")

        self.entry_months.delete(0, tk.END)
        self.entry_months.insert(0, str(values[6] if values[6] is not None else ""))

        self.entry_start.delete(0, tk.END)
        self.entry_start.insert(0, values[7] or "")

        self.entry_end.delete(0, tk.END)
        self.entry_end.insert(0, values[8] or "")

        self.entry_code.delete(0, tk.END)
        self.entry_code.insert(0, values[9] or "")

        self.entry_cost.delete(0, tk.END)
        self.entry_cost.insert(0, str(values[10] if values[10] is not None else ""))

        self.entry_price.delete(0, tk.END)
        self.entry_price.insert(0, str(values[11] if values[11] is not None else ""))

        self.combo_status.set(values[13] or "Activo")

        self.text_notes.delete("1.0", tk.END)
        self.text_notes.insert("1.0", values[14] or "")

    def update_existing(self):
        if self.selected_id is None:
            messagebox.showwarning("Atención", "No hay ninguna suscripción seleccionada.")
            return
        data = self.get_form_data()
        if data is None:
            return
        update_subscription(self.selected_id, data)
        self.load_data()
        messagebox.showinfo("OK", "Suscripción actualizada.")

    def delete_selected(self):
        if self.selected_id is None:
            messagebox.showwarning("Atención", "No hay ninguna suscripción seleccionada.")
            return
        if not messagebox.askyesno("Confirmar", "¿Seguro que deseas eliminar esta suscripción?"):
            return
        delete_subscription(self.selected_id)
        self.load_data()
        self.clear_form()
        messagebox.showinfo("OK", "Suscripción eliminada.")

    def export_csv(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            title="Guardar como CSV",
        )
        if not filename:
            return

        headers = [
            "id",
            "cliente",
            "contacto",
            "servicio",
            "proveedor",
            "tipo_plan",
            "meses",
            "inicio",
            "fin",
            "codigo",
            "costo",
            "precio",
            "ganancia",
            "estado",
            "notas",
        ]

        try:
            with open(filename, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f, delimiter=";")
                writer.writerow(headers)
                for item_id in self.tree.get_children():
                    values = self.tree.item(item_id)["values"]
                    writer.writerow(values)
            messagebox.showinfo("OK", f"Datos exportados a {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar el archivo:\n{e}")

def main():
    init_db()
    root = tk.Tk()
    app = StreamingApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
