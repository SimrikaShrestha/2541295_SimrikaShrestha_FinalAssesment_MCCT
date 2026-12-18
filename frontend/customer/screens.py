from datetime import date, datetime, timedelta
import tkinter as tk
from tkinter import messagebox, ttk

from backend.services.booking_service import BookingService
from frontend.components.profile import ProfilePage
from frontend.formatters import format_distance, format_npr
from frontend.components.workspace import (
    Card,
    MetricCard,
    WorkspaceScreen,
    field,
    message_label,
    primary_button,
    secondary_button,
)
from frontend.theme import (
    ACCENT,
    ACCENT_SOFT,
    BORDER,
    DANGER_HOVER,
    ERROR,
    ERROR_SOFT,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_LARGE_VALUE,
    FONT_SMALL,
    MUTED,
    PAGE_BACKGROUND,
    SUCCESS,
    TEXT,
    WHITE,
    NAVY,
    SUCCESS_SOFT,
)
from backend.utils.validators import (
    FARE_RATE_PER_KM,
    estimate_trip,
    parse_trip_datetime,
    validate_trip_locations,
)


NAV_ITEMS = (
    ("dashboard", "Dashboard"),
    ("book", "Book a Taxi"),
    ("bookings", "My Bookings"),
    ("profile", "Profile"),
)
PAGE_TITLES = {
    "dashboard": "Customer Dashboard",
    "book": "Book a Taxi",
    "bookings": "My Bookings",
    "profile": "Profile Settings",
}


class CustomerWorkspace(WorkspaceScreen):
    def __init__(self, master, user, auth_service, on_logout, on_user_updated):
        super().__init__(
            master, user, "Customer", NAV_ITEMS, on_logout, PAGE_TITLES
        )
        self.auth_service = auth_service
        self.on_user_updated = on_user_updated
        self.booking_service = BookingService()
        self.register_page(
            "dashboard", lambda parent: CustomerDashboard(self, parent)
        )
        self.register_page("book", lambda parent: BookTaxiPage(self, parent))
        self.register_page(
            "bookings", lambda parent: MyBookingsPage(self, parent)
        )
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

    def open_bookings(self):
        self.navigate("bookings")


class CustomerDashboard(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        summary = workspace.booking_service.customer_summary(workspace.user.id)
        for column in range(4):
            self.grid_columnconfigure(column, weight=1, uniform="metric")
        values = (
            ("Total Bookings", summary["total"]),
            ("Upcoming / Assigned", summary["upcoming"]),
            ("Completed", summary["completed"]),
            ("Cancelled", summary["cancelled"]),
        )
        for column, (title, value) in enumerate(values):
            MetricCard(self, title, value).grid(
                row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0)
            )

        next_trip = summary["next_trip"]
        details = Card(self, title="Next Upcoming Trip")
        details.grid(row=1, column=0, columnspan=3, sticky="new", pady=(18, 0), padx=(0, 8))
        details.grid_columnconfigure(0, weight=1)
        details.grid_columnconfigure(1, weight=1)
        if next_trip is None:
            description = "No upcoming trips. Schedule your next ride when you are ready."
            tk.Label(
                details,
                text=description,
                background=WHITE,
                foreground=MUTED,
                font=FONT_BODY,
                anchor="w",
            ).grid(row=1, column=0, columnspan=2, sticky="ew")
        else:
            details_text = (
                ("Pickup", next_trip.pickup_location),
                ("Drop-off", next_trip.dropoff_location),
                ("Date & Time", "{}  {}".format(next_trip.booking_date, next_trip.booking_time)),
                ("Driver", next_trip.driver_name or "Awaiting dispatch"),
                ("Status", next_trip.status),
            )
            for index, (label, value) in enumerate(details_text):
                row, column = divmod(index, 2)
                tk.Label(
                    details,
                    text="{}: {}".format(label, value),
                    background=WHITE,
                    foreground=TEXT,
                    font=FONT_SMALL,
                    anchor="w",
                ).grid(row=row + 1, column=column, sticky="ew", padx=(0, 10), pady=4)
        secondary_button(details, "Manage Bookings", workspace.open_bookings).grid(
            row=4, column=1, sticky="e", pady=(12, 0)
        )

        action = Card(self, title="Need a Ride?")
        action.grid(row=1, column=3, sticky="new", pady=(18, 0), padx=(8, 0))
        tk.Label(
            action,
            text="Schedule a new pickup in seconds with your saved address and contact profile.",
            background=WHITE,
            foreground=MUTED,
            font=FONT_SMALL,
            justify="left",
            wraplength=220,
        ).grid(row=1, column=0, sticky="ew", pady=(0, 14))
        primary_button(
            action, "Book a Taxi", lambda: workspace.navigate("book")
        ).grid(row=2, column=0, sticky="ew")


class BookTaxiPage(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        self.grid_columnconfigure(0, weight=3, uniform="booking")
        self.grid_columnconfigure(1, weight=2, uniform="booking")

        form = Card(self, title="Trip Details")
        form.grid(row=0, column=0, sticky="new", padx=(0, 10))
        form.grid_columnconfigure(0, weight=1)
        summary = Card(self, title="Booking Summary")
        summary.grid(row=0, column=1, sticky="new", padx=(10, 0))
        summary.grid_columnconfigure(0, weight=1)

        self.pickup_var = tk.StringVar(value=workspace.user.address)
        self.dropoff_var = tk.StringVar()
        tomorrow = date.today() + timedelta(days=1)
        self.date_var = tk.StringVar(value=tomorrow.strftime("%Y-%m-%d"))
        self.time_var = tk.StringVar(value="09:30")
        self.fare_var = tk.StringVar(value="Add both locations")
        self.distance_var = tk.StringVar(value="—")
        for row, (label, variable) in enumerate(
            (
                ("Pickup Location", self.pickup_var),
                ("Drop-off Location", self.dropoff_var),
            ),
            start=1,
        ):
            widget, entry = field(form, label, variable)
            widget.grid(row=row, column=0, sticky="ew", pady=(0, 12))
            entry.bind("<KeyRelease>", self._refresh_summary)

        date_time = tk.Frame(form, background=WHITE)
        date_time.grid(row=3, column=0, sticky="ew", pady=(0, 12))
        date_time.grid_columnconfigure(0, weight=1, uniform="dt")
        date_time.grid_columnconfigure(1, weight=1, uniform="dt")
        date_widget, date_entry = field(date_time, "Date (YYYY-MM-DD)", self.date_var)
        time_widget, time_entry = field(date_time, "Time (HH:MM)", self.time_var)
        date_widget.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        time_widget.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        date_entry.bind("<KeyRelease>", self._refresh_summary)
        time_entry.bind("<KeyRelease>", self._refresh_summary)

        self.feedback = message_label(form)
        self.feedback.grid(row=4, column=0, sticky="ew", pady=(0, 7))
        action_row = tk.Frame(form, background=WHITE)
        action_row.grid(row=5, column=0, sticky="e")
        secondary_button(action_row, "Clear", self._clear).pack(side="left", padx=(0, 8))
        primary_button(action_row, "Book Taxi", self._book).pack(side="left")

        self.summary_labels = {}
        for index, label in enumerate(
            ("Passenger", "Pickup Location", "Drop-off Location", "Date", "Time"),
            start=1,
        ):
            holder = tk.Frame(summary, background=WHITE)
            holder.grid(row=index, column=0, sticky="ew", pady=(0, 9))
            holder.grid_columnconfigure(0, weight=1)
            tk.Label(
                holder,
                text=label,
                background=WHITE,
                foreground=MUTED,
                font=FONT_SMALL,
                anchor="w",
            ).grid(row=0, column=0, sticky="ew")
            value = tk.Label(
                holder,
                text="",
                background=WHITE,
                foreground=TEXT,
                font=FONT_BODY,
                anchor="w",
                wraplength=250,
            )
            value.grid(row=1, column=0, sticky="ew", pady=(3, 0))
            self.summary_labels[label] = value
        fare = tk.Frame(summary, background=WHITE)
        fare.grid(row=6, column=0, sticky="ew", pady=(6, 0))
        fare.grid_columnconfigure(0, weight=1)
        tk.Label(
            fare, text="ESTIMATED FARE", background=WHITE, foreground=MUTED, font=FONT_SMALL
        ).grid(row=0, column=0, sticky="w")
        tk.Label(
            fare,
            textvariable=self.fare_var,
            background=WHITE,
            foreground=TEXT,
            font=FONT_LARGE_VALUE,
        ).grid(row=0, column=1, sticky="e")
        tk.Label(
            summary,
            textvariable=self.distance_var,
            background=WHITE,
            foreground=MUTED,
            font=FONT_SMALL,
            anchor="w",
        ).grid(row=7, column=0, sticky="ew", pady=(8, 0))
        tk.Label(
            summary,
            text="Approximate route estimate · NPR {:g} per km · the saved fare is the same for your driver".format(FARE_RATE_PER_KM),
            background=WHITE,
            foreground=MUTED,
            font=(FONT_SMALL[0], 9),
            wraplength=270,
            justify="left",
        ).grid(row=8, column=0, sticky="ew", pady=(10, 0))
        self.estimated_distance = None
        self.estimated_fare = None
        self._refresh_summary()

    def _refresh_summary(self, _event=None):
        try:
            pickup, dropoff = validate_trip_locations(
                self.pickup_var.get(), self.dropoff_var.get()
            )
            self.estimated_distance, self.estimated_fare = estimate_trip(pickup, dropoff)
            self.fare_var.set(format_npr(self.estimated_fare))
            self.distance_var.set("Estimated distance: {:.1f} km".format(self.estimated_distance))
        except ValueError:
            self.estimated_distance = None
            self.estimated_fare = None
            self.fare_var.set("Add both locations")
            self.distance_var.set("—")
        values = {
            "Passenger": "{} ({})".format(self.workspace.user.full_name, self.workspace.user.phone),
            "Pickup Location": self.pickup_var.get() or "Not entered",
            "Drop-off Location": self.dropoff_var.get() or "Not entered",
            "Date": self.date_var.get() or "Not entered",
            "Time": self.time_var.get() or "Not entered",
        }
        for label, value in values.items():
            self.summary_labels[label].configure(text=value)

    def _clear(self):
        self.pickup_var.set("")
        self.dropoff_var.set("")
        self.date_var.set((date.today() + timedelta(days=1)).strftime("%Y-%m-%d"))
        self.time_var.set("09:30")
        self.feedback.configure(text="")
        self._refresh_summary()

    def _book(self):
        try:
            pickup, dropoff = validate_trip_locations(
                self.pickup_var.get(), self.dropoff_var.get()
            )
            parse_trip_datetime(self.date_var.get(), self.time_var.get(), datetime.now())
            distance_km, fare = estimate_trip(pickup, dropoff)
        except ValueError as error:
            self.feedback.configure(text=str(error), foreground=ERROR)
            return

        confirmation = messagebox.askyesno(
            "Confirm your ride",
            "Please check your trip before sending it to drivers.\n\n"
            "Pickup: {}\nDrop-off: {}\nDate and time: {} at {}\n"
            "Approximate distance: {}\nEstimated fare: {}\n\n"
            "Create this booking?".format(
                pickup,
                dropoff,
                self.date_var.get().strip(),
                self.time_var.get().strip(),
                format_distance(distance_km),
                format_npr(fare),
            ),
            parent=self,
        )
        if not confirmation:
            return

        try:
            booking = self.workspace.booking_service.create_booking(
                self.workspace.user.id,
                pickup,
                dropoff,
                self.date_var.get().strip(),
                self.time_var.get().strip(),
                fare,
                distance_km,
            )
        except ValueError as error:
            self.feedback.configure(text=str(error), foreground=ERROR)
            return
        except Exception:
            self.feedback.configure(
                text="We couldn't save the booking. Check your connection and try again.",
                foreground=ERROR,
            )
            return
        self.feedback.configure(
            text="Ride request sent. A driver can now accept your trip.",
            foreground=SUCCESS,
        )
        self.workspace.focus_booking_id = booking.id
        self.workspace.navigate("bookings")


class MyBookingsPage(tk.Frame):
    """A calm, single-ride view with history tucked into a simple selector."""

    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        self.selected_booking_id = None
        self.grid_columnconfigure(0, weight=1)

        intro = tk.Frame(self, background=PAGE_BACKGROUND)
        intro.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        tk.Label(
            intro,
            text="Your ride, at a glance",
            background=PAGE_BACKGROUND,
            foreground=TEXT,
            font=(FONT_BODY_BOLD[0], 18, "bold"),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            intro,
            text="One clear view for your next trip. Your driver and trip status appear here as soon as they are available.",
            background=PAGE_BACKGROUND,
            foreground=MUTED,
            font=FONT_BODY,
            anchor="w",
            wraplength=850,
        ).pack(anchor="w", pady=(4, 0))

        self.card = Card(self)
        self.card.grid(row=1, column=0, sticky="new")
        self.card.grid_columnconfigure(0, weight=1)
        self.status_label = tk.Label(
            self.card, text="", background=ACCENT_SOFT, foreground=NAVY,
            font=FONT_BODY_BOLD, padx=12, pady=7, anchor="w"
        )
        self.status_label.grid(row=0, column=0, sticky="w", pady=(0, 18))
        self.route = tk.Frame(self.card, background=WHITE)
        self.route.grid(row=1, column=0, sticky="ew")
        self.route.grid_columnconfigure(1, weight=1)
        self.pickup_label = self._route_point(self.route, 0, "PICKUP", "")
        self.dropoff_label = self._route_point(self.route, 2, "DROP-OFF", "")
        route_line = tk.Frame(self.route, background=BORDER, height=2)
        route_line.grid(row=1, column=1, sticky="ew", padx=18)
        tk.Label(
            self.route, text="●", background=WHITE, foreground=ACCENT,
            font=FONT_BODY_BOLD
        ).grid(row=1, column=0, sticky="w")
        tk.Label(
            self.route, text="●", background=WHITE, foreground=SUCCESS,
            font=FONT_BODY_BOLD
        ).grid(row=1, column=2, sticky="e")

        divider = tk.Frame(self.card, background=BORDER, height=1)
        divider.grid(row=2, column=0, sticky="ew", pady=20)
        self.info = tk.Frame(self.card, background=WHITE)
        self.info.grid(row=3, column=0, sticky="ew")
        for column in range(4):
            self.info.grid_columnconfigure(column, weight=1, uniform="ride-info")
        self.info_values = {}
        for column, label in enumerate(("DATE & TIME", "DRIVER", "DISTANCE", "ESTIMATED FARE")):
            block = tk.Frame(self.info, background=WHITE)
            block.grid(row=0, column=column, sticky="ew", padx=(0, 12))
            tk.Label(block, text=label, background=WHITE, foreground=MUTED,
                     font=(FONT_SMALL[0], 8, "bold"), anchor="w").pack(anchor="w")
            is_fare = label == "ESTIMATED FARE"
            value = tk.Label(
                block,
                text="—",
                background=WHITE,
                foreground=SUCCESS if is_fare else TEXT,
                font=FONT_BODY_BOLD if not is_fare else FONT_LARGE_VALUE,
                anchor="w",
                wraplength=180,
            )
            value.pack(anchor="w", pady=(6, 0))
            self.info_values[label] = value

        self.feedback = message_label(self.card)
        self.feedback.grid(row=4, column=0, sticky="ew", pady=(18, 8))
        actions = tk.Frame(self.card, background=WHITE)
        actions.grid(row=5, column=0, sticky="ew")
        actions.grid_columnconfigure(0, weight=1)
        self.history_var = tk.StringVar(value="Your ride history")
        self.history = ttk.Combobox(
            actions, textvariable=self.history_var, state="readonly", width=24,
            style="Taxi.TCombobox"
        )
        self.history.grid(row=0, column=0, sticky="w")
        self.history.bind("<<ComboboxSelected>>", self._history_selected)
        secondary_button(actions, "↻ Refresh", self._load).grid(
            row=0, column=2, sticky="e", padx=(10, 0)
        )
        primary_button(self.card, "Book another ride", lambda: workspace.navigate("book")).grid(
            row=6, column=0, sticky="e", pady=(14, 0)
        )
        self.cancel_button = tk.Label(
            actions, text="Cancel this ride", background=ERROR, foreground=WHITE,
            relief="flat", font=FONT_BODY_BOLD, padx=13, pady=8, cursor="hand2"
        )
        self.cancel_button.grid(row=0, column=1, sticky="e", padx=(10, 0))
        self.cancel_button.bind("<Button-1>", lambda _event: self._cancel())
        self.cancel_button.bind("<Enter>", lambda _event: self.cancel_button.configure(background=DANGER_HOVER))
        self.cancel_button.bind("<Leave>", lambda _event: self.cancel_button.configure(background=ERROR))
        self._load()

    @staticmethod
    def _route_point(parent, column, title, value):
        block = tk.Frame(parent, background=WHITE)
        block.grid(row=0, column=column, sticky="ew")
        tk.Label(block, text=title, background=WHITE, foreground=MUTED,
                 font=(FONT_SMALL[0], 8, "bold"), anchor="w").pack(anchor="w")
        value_label = tk.Label(block, text=value, background=WHITE, foreground=TEXT,
                               font=(FONT_BODY_BOLD[0], 15, "bold"), anchor="w",
                               wraplength=330, justify="left")
        value_label.pack(anchor="w", pady=(6, 0))
        return value_label

    def _load(self, preferred_id=None):
        preferred_id = (
            preferred_id
            or getattr(self.workspace, "focus_booking_id", None)
            or self.selected_booking_id
        )
        try:
            self.bookings = self.workspace.booking_service.list_customer_bookings(
                self.workspace.user.id
            )
        except Exception:
            self.selected_booking_id = None
            self.status_label.configure(
                text="BOOKINGS UNAVAILABLE", background=ERROR_SOFT, foreground=ERROR
            )
            self.feedback.configure(
                text="We couldn't load your rides. Check your connection, then use Refresh.",
                foreground=ERROR,
            )
            return
        active = [booking for booking in self.bookings if booking.status in ("Pending", "Assigned", "Confirmed")]
        active.sort(key=lambda booking: booking.id, reverse=True)
        history = active + [booking for booking in self.bookings if booking not in active]
        self._booking_by_label = {
            "BK-{} · {}".format(booking.id, booking.status): booking for booking in history
        }
        labels = list(self._booking_by_label)
        self.history.configure(values=labels)
        if preferred_id is not None:
            booking = next((item for item in self.bookings if item.id == preferred_id), None)
        else:
            booking = active[0] if active else (self.bookings[0] if self.bookings else None)
        if preferred_id == getattr(self.workspace, "focus_booking_id", None):
            self.workspace.focus_booking_id = None
        if booking is None:
            self.selected_booking_id = None
            self.status_label.configure(text="NO RIDES YET", background=ACCENT_SOFT, foreground=NAVY)
            self.pickup_label.configure(text="Ready when you are")
            self.dropoff_label.configure(text="Book your first taxi")
            for value in self.info_values.values():
                value.configure(text="—")
            self.feedback.configure(text="Your active ride will appear here after you book.", foreground=MUTED)
            self.cancel_button.grid_remove()
            self.history_var.set("Your ride history")
            return
        self._show_booking(booking)

    def _show_booking(self, booking):
        self.selected_booking_id = booking.id
        self.history_var.set("BK-{} · {}".format(booking.id, booking.status))
        status_color = SUCCESS if booking.status in ("Assigned", "Confirmed") else MUTED
        status_bg = SUCCESS_SOFT if status_color == SUCCESS else ACCENT_SOFT
        self.status_label.configure(
            text="  {}  ·  RIDE BK-{}".format(booking.status.upper(), booking.id),
            background=status_bg, foreground=status_color
        )
        self.pickup_label.configure(text=booking.pickup_location)
        self.dropoff_label.configure(text=booking.dropoff_location)
        self.info_values["DATE & TIME"].configure(text="{}  ·  {}".format(booking.booking_date, booking.booking_time))
        self.info_values["DRIVER"].configure(text=booking.driver_name or "Finding your driver")
        self.info_values["DISTANCE"].configure(text=format_distance(booking.distance_km))
        self.info_values["ESTIMATED FARE"].configure(text=format_npr(booking.fare))
        if booking.status in ("Pending", "Assigned", "Confirmed"):
            self.cancel_button.grid()
            self.feedback.configure(
                text=(
                    "Your driver is confirmed. Your ride is ready to go."
                    if booking.driver_name
                    else "Ride request received. Drivers can now accept this trip."
                ),
                foreground=SUCCESS if booking.driver_name else MUTED
            )
        else:
            self.cancel_button.grid_remove()
            self.feedback.configure(text="This ride is {}. Choose another from your history anytime.".format(booking.status.lower()), foreground=MUTED)

    def _history_selected(self, _event=None):
        booking = self._booking_by_label.get(self.history_var.get())
        if booking:
            self._show_booking(booking)

    def _cancel(self):
        if self.selected_booking_id is None:
            return
        if not messagebox.askyesno(
            "Cancel this ride?",
            "Cancel ride BK-{}? This cannot be undone.".format(self.selected_booking_id),
            parent=self,
        ):
            return
        try:
            self.workspace.booking_service.cancel_booking(
                self.selected_booking_id, self.workspace.user.id
            )
        except ValueError as error:
            self.feedback.configure(text=str(error), foreground=ERROR)
            return
        self._load(preferred_id=self.selected_booking_id)
