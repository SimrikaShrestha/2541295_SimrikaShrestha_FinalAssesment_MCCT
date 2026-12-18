from datetime import date, timedelta
import tkinter as tk
from tkinter import ttk

from backend.services.booking_service import BookingService
from backend.services.driver_service import DriverService
from frontend.components.profile import ProfilePage
from frontend.components.workspace import (
    Card,
    DataTable,
    MetricCard,
    WorkspaceScreen,
    field,
    message_label,
    primary_button,
)
from frontend.theme import (
    CHART_AXIS,
    CHART_BACKGROUND,
    ERROR,
    FONT_BODY,
    FONT_CHART,
    FONT_CHART_BOLD,
    FONT_SMALL,
    MUTED,
    NAVY,
    PAGE_BACKGROUND,
    SUCCESS,
    TEXT,
    WHITE,
    YELLOW,
)


NAV_ITEMS = (
    ("dashboard", "Dashboard"),
    ("bookings", "All Bookings"),
    ("drivers", "Drivers"),
    ("profile", "Profile"),
)
PAGE_TITLES = {
    "dashboard": "Admin Dashboard",
    "bookings": "All Bookings",
    "drivers": "Driver Management",
    "profile": "Profile Settings",
}


class AdminWorkspace(WorkspaceScreen):
    def __init__(self, master, user, auth_service, on_logout, on_user_updated):
        super().__init__(master, user, "Admin", NAV_ITEMS, on_logout, PAGE_TITLES)
        self.auth_service = auth_service
        self.on_user_updated = on_user_updated
        self.booking_service = BookingService()
        self.driver_service = DriverService()
        self.register_page("dashboard", lambda parent: AdminDashboard(self, parent))
        self.register_page("bookings", lambda parent: AdminBookingsPage(self, parent))
        self.register_page("drivers", lambda parent: DriverManagementPage(self, parent))
        self.register_page(
            "profile",
            lambda parent: ProfilePage(
                parent, self.user, self.auth_service, self._profile_updated
            ),
        )
        self.navigate("dashboard")

    def _profile_updated(self, user):
        self.user = user
        self.update_user(user)
        self.on_user_updated(user)


class AdminDashboard(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        summary = workspace.booking_service.admin_summary(workspace.user.id)
        for column in range(4):
            self.grid_columnconfigure(column, weight=1, uniform="admin-metric")
        metrics = (
            ("Total Bookings", summary["total"]),
            ("Pending Assignment", summary["pending"]),
            ("Active Drivers", summary["drivers"]),
            ("Registered Customers", summary["customers"]),
        )
        for column, (title, value) in enumerate(metrics):
            MetricCard(self, title, value).grid(
                row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0)
            )

        chart = Card(self, title="Bookings Per Day · Last 7 Days")
        chart.grid(row=1, column=0, columnspan=4, sticky="new", pady=(18, 0))
        chart.grid_columnconfigure(0, weight=1)
        self.chart = tk.Canvas(
            chart, height=230, background=CHART_BACKGROUND, highlightthickness=0
        )
        self.chart.grid(row=1, column=0, sticky="ew")
        self.daily = summary["daily"]
        self.chart.bind("<Configure>", lambda _event: self._draw_chart())
        self._draw_chart()
        primary_button(
            chart, "Open Dispatch Queue", lambda: workspace.navigate("bookings")
        ).grid(row=2, column=0, sticky="e", pady=(12, 0))

    def _draw_chart(self):
        if not hasattr(self, "chart"):
            return
        canvas = self.chart
        canvas.delete("all")
        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 180)
        dates = [date.today() - timedelta(days=offset) for offset in range(6, -1, -1)]
        counts = [self.daily.get(day.isoformat(), 0) for day in dates]
        peak = max(counts) or 1
        slot = width / len(dates)
        bar_width = min(42, slot * 0.48)
        baseline = height - 31
        chart_height = height - 65
        canvas.create_line(20, baseline, width - 18, baseline, fill=CHART_AXIS)
        for index, (day, count) in enumerate(zip(dates, counts)):
            center = slot * (index + 0.5)
            bar_height = chart_height * count / peak if count else 2
            fill = YELLOW if day == date.today() else NAVY
            canvas.create_rectangle(
                center - bar_width / 2,
                baseline - bar_height,
                center + bar_width / 2,
                baseline,
                fill=fill,
                outline=fill,
            )
            canvas.create_text(
                center,
                max(10, baseline - bar_height - 13),
                text=str(count),
                fill=TEXT,
                font=FONT_CHART_BOLD,
            )
            canvas.create_text(
                center,
                baseline + 15,
                text=day.strftime("%a"),
                fill=MUTED,
                font=FONT_CHART,
            )


class AdminBookingsPage(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        self.selected_id = None
        self.grid_columnconfigure(0, weight=3, uniform="admin-bookings")
        self.grid_columnconfigure(1, weight=2, uniform="admin-bookings")

        list_card = Card(self, title="All Bookings")
        list_card.grid(row=0, column=0, sticky="new", padx=(0, 10))
        list_card.grid_columnconfigure(0, weight=1)
        controls = tk.Frame(list_card, background=WHITE)
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        controls.grid_columnconfigure(0, weight=1)
        self.search_var = tk.StringVar()
        self.search_var.trace_add("write", lambda *_args: self._load())
        tk.Entry(
            controls,
            textvariable=self.search_var,
            font=FONT_BODY,
            relief="solid",
            bd=1,
        ).grid(row=0, column=0, sticky="ew", ipady=5, padx=(0, 8))
        self.status_var = tk.StringVar(value="All Statuses")
        status_filter = ttk.Combobox(
            controls,
            textvariable=self.status_var,
            values=("All Statuses", "Pending", "Assigned", "Completed", "Cancelled"),
            state="readonly",
            width=14,
            style="Taxi.TCombobox",
        )
        status_filter.grid(row=0, column=1, sticky="e")
        status_filter.bind("<<ComboboxSelected>>", lambda _event: self._load())
        self.table = DataTable(
            list_card,
            (
                ("id", "ID", 75),
                ("customer", "Customer", 115),
                ("phone", "Phone", 90),
                ("pickup", "Pickup", 120),
                ("dropoff", "Drop-off", 120),
                ("datetime", "Date & Time", 120),
                ("driver", "Driver", 95),
                ("status", "Status", 85),
            ),
            height=15,
        )
        self.table.grid(row=2, column=0, sticky="ew")
        self.table.bind("<<TreeviewSelect>>", self._selected)

        assign = Card(self, title="Assign Driver")
        assign.grid(row=0, column=1, sticky="new", padx=(10, 0))
        assign.grid_columnconfigure(0, weight=1)
        self.selected_label = tk.Label(
            assign,
            text="Select a booking to view trip details.",
            background=WHITE,
            foreground=MUTED,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=280,
        )
        self.selected_label.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.conflict_message = message_label(assign)
        self.conflict_message.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        tk.Label(
            assign,
            text="Available Driver",
            background=WHITE,
            foreground=TEXT,
            font=FONT_SMALL,
            anchor="w",
        ).grid(row=3, column=0, sticky="ew", pady=(0, 4))
        self.driver_var = tk.StringVar()
        self.driver_combo = ttk.Combobox(
            assign,
            textvariable=self.driver_var,
            state="readonly",
            style="Taxi.TCombobox",
        )
        self.driver_combo.grid(row=4, column=0, sticky="ew", ipady=5, pady=(0, 12))
        self._load_drivers()
        primary_button(assign, "Assign Driver", self._assign).grid(
            row=5, column=0, sticky="ew"
        )
        self._load()

    def _load_drivers(self):
        self.drivers = self.workspace.driver_service.list_drivers(
            self.workspace.user.id
        )
        self.driver_options = [
            "{} · {} · {}".format(driver.id, driver.full_name, driver.car_number)
            for driver in self.drivers
        ]
        self.driver_combo.configure(values=self.driver_options)
        if self.driver_options:
            self.driver_combo.current(0)

    def _load(self):
        self.bookings = self.workspace.booking_service.list_all_bookings(
            self.workspace.user.id
        )
        status = self.status_var.get()
        query = self.search_var.get().strip().casefold()
        self.visible = []
        rows = []
        for booking in self.bookings:
            if status != "All Statuses" and booking.status != status:
                continue
            values = (
                "BK-{}".format(booking.id),
                booking.customer_name,
                booking.customer_phone,
                booking.pickup_location,
                booking.dropoff_location,
                "{} {}".format(booking.booking_date, booking.booking_time),
                booking.driver_name or "Unassigned",
                booking.status,
            )
            if query and query not in " ".join(values).casefold():
                continue
            self.visible.append(booking)
            rows.append(values)
        self.table.set_rows(rows)

    def _selected(self, _event=None):
        selection = self.table.selection()
        if not selection:
            self.selected_id = None
            return
        booking_id = int(
            self.table.item(selection[0], "values")[0].replace("BK-", "")
        )
        self.selected_id = booking_id
        booking = next(item for item in self.visible if item.id == booking_id)
        self.selected_label.configure(
            text="BK-{} · {}\nPassenger: {} ({})\nPickup: {}\nDrop-off: {}\nDate & Time: {} {}".format(
                booking.id,
                booking.status,
                booking.customer_name,
                booking.customer_phone,
                booking.pickup_location,
                booking.dropoff_location,
                booking.booking_date,
                booking.booking_time,
            )
        )
        if booking.driver_id:
            for index, driver in enumerate(self.drivers):
                if driver.id == booking.driver_id:
                    self.driver_combo.current(index)
                    break

    def _assign(self):
        if self.selected_id is None:
            self.conflict_message.configure(
                text="Select a booking first.", foreground=ERROR
            )
            return
        if not self.driver_combo.get():
            self.conflict_message.configure(
                text="Add a driver before assigning trips.", foreground=ERROR
            )
            return
        selected_index = self.driver_combo.current()
        driver = self.drivers[selected_index]
        try:
            self.workspace.booking_service.assign_driver(
                self.workspace.user.id, self.selected_id, driver.id
            )
        except ValueError as error:
            self.conflict_message.configure(text=str(error), foreground=ERROR)
            return
        self.conflict_message.configure(
            text="Driver assigned successfully.", foreground=SUCCESS
        )
        self._load()


class DriverManagementPage(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        self.grid_columnconfigure(0, weight=3, uniform="drivers")
        self.grid_columnconfigure(1, weight=2, uniform="drivers")
        listing = Card(self, title="Registered Drivers")
        listing.grid(row=0, column=0, sticky="new", padx=(0, 10))
        listing.grid_columnconfigure(0, weight=1)
        self.table = DataTable(
            listing,
            (
                ("id", "Driver ID", 75),
                ("name", "Name", 135),
                ("phone", "Phone", 105),
                ("car", "Car No.", 90),
                ("plate", "License Plate", 115),
                ("email", "Email", 170),
            ),
            height=14,
        )
        self.table.grid(row=1, column=0, sticky="ew")

        editor = Card(self, title="Add Driver")
        editor.grid(row=0, column=1, sticky="new", padx=(10, 0))
        editor.grid_columnconfigure(0, weight=1)
        self.vars = {
            "name": tk.StringVar(),
            "phone": tk.StringVar(),
            "email": tk.StringVar(),
            "password": tk.StringVar(),
            "car": tk.StringVar(),
            "plate": tk.StringVar(),
        }
        inputs = (
            ("Full Name", "name", None),
            ("Phone", "phone", None),
            ("Email", "email", None),
            ("Temporary Password (8+ chars; A-Z, a-z, 0-9, symbol)", "password", "*"),
            ("Car Number", "car", None),
            ("License Plate", "plate", None),
        )
        self.entries = {}
        for row, (label, key, show) in enumerate(inputs, start=1):
            widget, entry = field(editor, label, self.vars[key], show=show)
            widget.grid(row=row, column=0, sticky="ew", pady=(0, 9))
            self.entries[key] = entry
        self.feedback = message_label(editor)
        self.feedback.grid(row=7, column=0, sticky="ew", pady=(0, 8))
        primary_button(editor, "Save Driver", self._save_driver).grid(
            row=8, column=0, sticky="ew"
        )
        self._load()

    def _load(self):
        drivers = self.workspace.driver_service.list_drivers(
            self.workspace.user.id
        )
        self.table.set_rows(
            [
                (
                    "DRV-{}".format(driver.id),
                    driver.full_name,
                    driver.phone,
                    driver.car_number,
                    driver.license_plate,
                    driver.email,
                )
                for driver in drivers
            ]
        )

    def _save_driver(self):
        try:
            self.workspace.driver_service.add_driver(
                self.workspace.user.id,
                self.vars["name"].get(),
                self.vars["phone"].get(),
                self.vars["email"].get(),
                self.vars["password"].get(),
                self.vars["car"].get(),
                self.vars["plate"].get(),
            )
        except ValueError as error:
            self.feedback.configure(text=str(error), foreground=ERROR)
            return
        for variable in self.vars.values():
            variable.set("")
        self.feedback.configure(text="Driver added successfully.", foreground=SUCCESS)
        self._load()
