from datetime import date
import tkinter as tk
from tkinter import messagebox

from backend.services.booking_service import BookingService
from backend.services.driver_service import DriverService
from frontend.components.profile import ProfilePage
from frontend.formatters import format_distance, format_npr
from frontend.components.workspace import (
    Card,
    MetricCard,
    WorkspaceScreen,
    message_label,
    primary_button,
    secondary_button,
)
from frontend.theme import (
    ACCENT,
    BORDER,
    ERROR,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_LARGE_VALUE,
    FONT_SMALL,
    MUTED,
    NAVY,
    PAGE_BACKGROUND,
    SUCCESS,
    SUCCESS_SOFT,
    TEXT,
    WHITE,
    YELLOW,
)


NAV_ITEMS = (
    ("dashboard", "Dashboard"),
    ("offers", "Ride Offers"),
    ("trips", "My Trips"),
    ("profile", "Profile"),
)
PAGE_TITLES = {
        "offers": "Available Ride Offers",
    "dashboard": "Driver Dashboard",
    "trips": "My Trips",
    "profile": "Profile Settings",
}


class DriverWorkspace(WorkspaceScreen):
    def __init__(self, master, user, auth_service, on_logout, on_user_updated):
        super().__init__(master, user, "Driver", NAV_ITEMS, on_logout, PAGE_TITLES)
        self.auth_service = auth_service
        self.on_user_updated = on_user_updated
        self.driver_service = DriverService()
        self.booking_service = BookingService()
        self.register_page("dashboard", lambda parent: DriverDashboard(self, parent))
        self.register_page("offers", lambda parent: DriverOffersPage(self, parent))
        self.register_page("trips", lambda parent: DriverTripsPage(self, parent))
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


class DriverDashboard(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        trips = workspace.driver_service.list_assigned_trips(workspace.user.id)
        offers = workspace.driver_service.list_available_bookings(workspace.user.id)
        today = date.today().strftime("%Y-%m-%d")
        upcoming = [
            trip for trip in trips if trip.booking_date >= today and trip.status == "Assigned"
        ]
        upcoming.sort(key=lambda trip: (trip.booking_date, trip.booking_time))
        for column in range(3):
            self.grid_columnconfigure(column, weight=1, uniform="driver-metric")
        for column, (title, value) in enumerate(
            (
                ("Open ride offers", len(offers)),
                ("Your upcoming trips", len(upcoming)),
                (
                    "Earned from completed rides",
                    format_npr(sum(
                            trip.fare
                            for trip in trips
                            if trip.status == "Completed"
                        )),
                ),
            )
        ):
            MetricCard(self, title, value).grid(
                row=0, column=column, sticky="ew", padx=(0 if column == 0 else 8, 0)
            )

        welcome = Card(self)
        welcome.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(18, 0))
        tk.Label(
            welcome,
            text="Choose the rides that work for you.",
            background=WHITE,
            foreground=TEXT,
            font=(FONT_BODY_BOLD[0], 18, "bold"),
            anchor="w",
        ).grid(row=0, column=0, sticky="ew")
        tk.Label(
            welcome,
            text="Browse customer requests, check the route and payout, then accept a ride that fits your schedule.",
            background=WHITE,
            foreground=MUTED,
            font=FONT_BODY,
            anchor="w",
            wraplength=800,
        ).grid(row=1, column=0, sticky="ew", pady=(6, 14))
        primary_button(
            welcome,
            "Browse ride offers  →",
            lambda: workspace.navigate("offers"),
        ).grid(row=2, column=0, sticky="w")

        card = Card(self, title="Your next accepted ride")
        card.grid(row=2, column=0, columnspan=3, sticky="new", pady=(18, 0))
        card.grid_columnconfigure(0, weight=1)
        if not upcoming:
            tk.Label(
                card,
                text="No accepted ride scheduled for today. Your next trip will be shown here.",
                background=WHITE,
                foreground=MUTED,
                font=FONT_BODY,
                anchor="w",
            ).grid(row=1, column=0, sticky="ew", pady=(0, 14))
        else:
            self._ride_summary(card, upcoming[0], row=1)
        secondary_button(
            card, "Open my trips", lambda: workspace.navigate("trips")
        ).grid(row=2, column=0, sticky="e", pady=(12, 0))

    @staticmethod
    def _ride_summary(parent, trip, row):
        route = tk.Frame(parent, background=WHITE)
        route.grid(row=row, column=0, sticky="ew")
        route.grid_columnconfigure(0, weight=1)
        for column, (label, value) in enumerate((
            ("PICKUP", trip.pickup_location),
            ("DROP-OFF", trip.dropoff_location),
        )):
            block = tk.Frame(route, background=WHITE)
            block.grid(row=0, column=column, sticky="ew", padx=(0, 18))
            tk.Label(block, text=label, background=WHITE, foreground=MUTED,
                     font=(FONT_SMALL[0], 8, "bold")).pack(anchor="w")
            tk.Label(block, text=value, background=WHITE, foreground=TEXT,
                     font=FONT_BODY_BOLD, wraplength=360, justify="left").pack(anchor="w", pady=(4, 0))
        tk.Label(
            parent,
            text="BK-{}   ·   {}   ·   {}   ·   Driver receives {}".format(
                trip.id,
                trip.booking_date,
                trip.booking_time,
                format_npr(trip.fare),
            ),
            background=WHITE, foreground=SUCCESS, font=FONT_BODY_BOLD, anchor="w"
        ).grid(row=row + 1, column=0, sticky="ew", pady=(12, 0))


class DriverOffersPage(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        self.index = 0
        self.grid_columnconfigure(0, weight=1)
        intro = tk.Frame(self, background=PAGE_BACKGROUND)
        intro.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        tk.Label(intro, text="Choose your next ride", background=PAGE_BACKGROUND,
                 foreground=TEXT, font=(FONT_BODY_BOLD[0], 18, "bold")).pack(anchor="w")
        tk.Label(intro, text="Review one request at a time. Accept only the trips that fit your schedule.",
                 background=PAGE_BACKGROUND, foreground=MUTED, font=FONT_BODY).pack(anchor="w", pady=(4, 0))

        card = Card(self)
        card.grid(row=1, column=0, sticky="new")
        card.grid_columnconfigure(0, weight=1)
        top = tk.Frame(card, background=WHITE)
        top.grid(row=0, column=0, sticky="ew")
        top.grid_columnconfigure(0, weight=1)
        self.ride_number = tk.Label(top, text="RIDE OFFER", background=WHITE,
                                    foreground=ACCENT, font=FONT_BODY_BOLD)
        self.ride_number.grid(row=0, column=0, sticky="w")
        self.counter = tk.Label(top, text="", background=WHITE, foreground=MUTED,
                                font=FONT_SMALL)
        self.counter.grid(row=0, column=1, sticky="e")

        self.route = tk.Frame(card, background=WHITE)
        self.route.grid(row=1, column=0, sticky="ew", pady=(24, 20))
        self.route.grid_columnconfigure(1, weight=1)
        self.pickup = self._route_block(self.route, 0, "PICKUP")
        self.dropoff = self._route_block(self.route, 2, "DROP-OFF")
        tk.Label(self.route, text="●", background=WHITE, foreground=ACCENT,
                 font=FONT_BODY_BOLD).grid(row=1, column=0, sticky="w")
        tk.Frame(self.route, background=BORDER, height=2).grid(row=1, column=1, sticky="ew", padx=14)
        tk.Label(self.route, text="●", background=WHITE, foreground=SUCCESS,
                 font=FONT_BODY_BOLD).grid(row=1, column=2, sticky="e")

        self.meta = tk.Frame(card, background=PAGE_BACKGROUND, padx=16, pady=14)
        self.meta.grid(row=2, column=0, sticky="ew")
        for column in range(3):
            self.meta.grid_columnconfigure(column, weight=1, uniform="offer-meta")
        self.meta_values = {}
        for column, label in enumerate(("WHEN", "DISTANCE", "CUSTOMER")):
            block = tk.Frame(self.meta, background=PAGE_BACKGROUND)
            block.grid(row=0, column=column, sticky="ew", padx=(0, 12))
            tk.Label(block, text=label, background=PAGE_BACKGROUND, foreground=MUTED,
                     font=(FONT_SMALL[0], 8, "bold")).pack(anchor="w")
            value = tk.Label(block, text="—", background=PAGE_BACKGROUND, foreground=TEXT,
                             font=FONT_BODY_BOLD, wraplength=190, justify="left")
            value.pack(anchor="w", pady=(5, 0))
            self.meta_values[label] = value

        footer = tk.Frame(card, background=WHITE)
        footer.grid(row=3, column=0, sticky="ew", pady=(18, 0))
        footer.grid_columnconfigure(0, weight=1)
        earnings = tk.Frame(footer, background=SUCCESS_SOFT, padx=16, pady=12)
        earnings.grid(row=0, column=0, sticky="w")
        tk.Label(earnings, text="DRIVER RECEIVES · FULL FARE", background=SUCCESS_SOFT,
                 foreground=SUCCESS, font=(FONT_BODY_BOLD[0], 8, "bold")).pack(anchor="w")
        self.payout_label = tk.Label(earnings, text="NPR —", background=SUCCESS_SOFT,
                                     foreground=SUCCESS, font=FONT_LARGE_VALUE)
        self.payout_label.pack(anchor="w", pady=(3, 0))
        self.fare_label = tk.Label(footer, text="Customer fare: NPR —", background=WHITE,
                                   foreground=MUTED, font=FONT_BODY)
        self.fare_label.grid(row=0, column=1, sticky="e", padx=(12, 0))

        self.message = message_label(card)
        self.message.grid(row=4, column=0, sticky="ew", pady=(18, 8))
        controls = tk.Frame(card, background=WHITE)
        controls.grid(row=5, column=0, sticky="ew")
        controls.grid_columnconfigure(1, weight=1)
        secondary_button(controls, "← Previous", lambda: self._move(-1)).grid(row=0, column=0, sticky="w")
        secondary_button(controls, "Next →", lambda: self._move(1)).grid(row=0, column=1, sticky="e")
        self.accept_button = primary_button(controls, "Accept this ride", self._accept)
        self.accept_button.grid(row=0, column=2, sticky="e")
        secondary_button(card, "Refresh offers", self._load).grid(row=6, column=0, sticky="e", pady=(12, 0))
        self._load()

    @staticmethod
    def _route_block(parent, column, title):
        block = tk.Frame(parent, background=WHITE)
        block.grid(row=0, column=column, sticky="ew")
        tk.Label(block, text=title, background=WHITE, foreground=MUTED,
                 font=(FONT_SMALL[0], 8, "bold")).pack(anchor="w")
        value = tk.Label(block, text="", background=WHITE, foreground=TEXT,
                         font=(FONT_BODY_BOLD[0], 16, "bold"), wraplength=380,
                         justify="left", anchor="w")
        value.pack(anchor="w", pady=(7, 0))
        return value

    def _load(self):
        self.offers = self.workspace.driver_service.list_available_bookings(
            self.workspace.user.id
        )
        self.index = min(self.index, max(0, len(self.offers) - 1))
        self._show_offer()

    def _show_offer(self):
        if not self.offers:
            self.ride_number.configure(text="NO OPEN OFFERS")
            self.counter.configure(text="0 rides")
            self.pickup.configure(text="No requests at the moment")
            self.dropoff.configure(text="Check back soon")
            for value in self.meta_values.values():
                value.configure(text="—")
            self.payout_label.configure(text="NPR —")
            self.fare_label.configure(text="")
            self.message.configure(text="New customer requests will appear here.", foreground=MUTED)
            self.accept_button.configure(state="disabled")
            return
        ride = self.offers[self.index]
        self.selected_id = ride.id
        self.ride_number.configure(text="RIDE BK-{}".format(ride.id))
        self.counter.configure(text="{} of {} available".format(self.index + 1, len(self.offers)))
        self.pickup.configure(text=ride.pickup_location)
        self.dropoff.configure(text=ride.dropoff_location)
        self.meta_values["WHEN"].configure(text="{}\n{}".format(ride.booking_date, ride.booking_time))
        self.meta_values["DISTANCE"].configure(text=format_distance(ride.distance_km))
        self.meta_values["CUSTOMER"].configure(text="{}\n{}".format(ride.customer_name, ride.customer_phone))
        self.payout_label.configure(text=format_npr(ride.fare))
        self.fare_label.configure(text="Customer fare: {}".format(format_npr(ride.fare)))
        self.message.configure(text="Review the route and fare. The driver receives the full fare.", foreground=MUTED)
        self.accept_button.configure(state="normal")

    def _move(self, offset):
        if self.offers:
            self.index = (self.index + offset) % len(self.offers)
            self._show_offer()

    def _accept(self):
        if not self.offers:
            return
        ride = self.offers[self.index]
        confirmed = messagebox.askyesno(
            "Accept ride BK-{}?".format(ride.id),
            "Accept this trip?\n\n{} → {}\n{} at {}\nFull fare received by you: {}".format(
                ride.pickup_location,
                ride.dropoff_location,
                ride.booking_date,
                ride.booking_time,
                format_npr(ride.fare),
            ),
            parent=self,
        )
        if not confirmed:
            return
        try:
            self.workspace.driver_service.accept_booking(
                self.workspace.user.id, self.selected_id
            )
        except (ValueError, PermissionError) as error:
            self.message.configure(text=str(error), foreground=ERROR)
            self._load()
            return
        self._load()


class DriverTripsPage(tk.Frame):
    def __init__(self, workspace, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.workspace = workspace
        self.selected_id = None
        self.trips = []
        self.grid_columnconfigure(0, weight=1)
        intro = tk.Frame(self, background=PAGE_BACKGROUND)
        intro.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        tk.Label(
            intro, text="Your trips, beautifully organized",
            background=PAGE_BACKGROUND, foreground=TEXT,
            font=(FONT_BODY_BOLD[0], 18, "bold"), anchor="w"
        ).pack(anchor="w")
        tk.Label(
            intro, text="Move between accepted rides and update each trip when it’s finished.",
            background=PAGE_BACKGROUND, foreground=MUTED, font=FONT_BODY, anchor="w"
        ).pack(anchor="w", pady=(4, 0))

        card = Card(self)
        card.grid(row=1, column=0, sticky="new")
        card.grid_columnconfigure(0, weight=1)
        header = tk.Frame(card, background=WHITE)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 20))
        header.grid_columnconfigure(0, weight=1)
        self.counter = tk.Label(
            header, text="", background=WHITE, foreground=ACCENT,
            font=FONT_BODY_BOLD, anchor="w"
        )
        self.counter.grid(row=0, column=0, sticky="w")
        self.status_pill = tk.Label(
            header, text="", background=SUCCESS_SOFT, foreground=SUCCESS,
            font=FONT_BODY_BOLD, padx=12, pady=7
        )
        self.status_pill.grid(row=0, column=1, sticky="e")

        self.route_card = tk.Frame(card, background=PAGE_BACKGROUND, padx=20, pady=20)
        self.route_card.grid(row=1, column=0, sticky="ew")
        self.route_card.grid_columnconfigure(0, weight=1, uniform="trip-route")
        self.route_card.grid_columnconfigure(2, weight=1, uniform="trip-route")
        self.pickup = self._route_point(self.route_card, 0, "PICKUP")
        self.dropoff = self._route_point(self.route_card, 2, "DESTINATION")
        tk.Label(
            self.route_card, text="●  ─────────  ●", background=PAGE_BACKGROUND,
            foreground=ACCENT, font=FONT_BODY_BOLD
        ).grid(row=0, column=1, rowspan=2, padx=18)

        facts = tk.Frame(card, background=WHITE)
        facts.grid(row=2, column=0, sticky="ew", pady=(18, 0))
        for column in range(3):
            facts.grid_columnconfigure(column, weight=1, uniform="trip-facts")
        self.fact_values = {}
        for column, title in enumerate(("SCHEDULE", "CUSTOMER", "DISTANCE", "TOTAL FARE")):
            facts.grid_columnconfigure(column, weight=1, uniform="trip-facts")
            block = tk.Frame(facts, background=WHITE)
            block.grid(row=0, column=column, sticky="ew", padx=(0, 14))
            tk.Label(
                block, text=title, background=WHITE, foreground=MUTED,
                font=(FONT_SMALL[0], 8, "bold"), anchor="w"
            ).pack(anchor="w")
            is_fare = title == "TOTAL FARE"
            value = tk.Label(
                block,
                text="—",
                background=WHITE,
                foreground=SUCCESS if is_fare else TEXT,
                font=FONT_LARGE_VALUE if is_fare else FONT_BODY_BOLD,
                anchor="w",
                justify="left",
                wraplength=230,
            )
            value.pack(anchor="w", pady=(6, 0))
            self.fact_values[title] = value

        self.payout = tk.Label(
            card, text="", background=SUCCESS_SOFT, foreground=SUCCESS,
            font=FONT_LARGE_VALUE, padx=18, pady=14, anchor="w"
        )
        self.payout.grid(row=3, column=0, sticky="ew", pady=(20, 0))
        self.message = message_label(card)
        self.message.grid(row=4, column=0, sticky="ew", pady=(12, 4))

        controls = tk.Frame(card, background=WHITE)
        controls.grid(row=5, column=0, sticky="ew", pady=(12, 0))
        controls.grid_columnconfigure(1, weight=1)
        self.previous_button = self._action_button(
            controls, "←  Previous trip", lambda: self._move(-1), secondary=True
        )
        self.previous_button.grid(row=0, column=0, sticky="w")
        self.position_label = tk.Label(
            controls, text="", background=WHITE, foreground=MUTED, font=FONT_SMALL
        )
        self.position_label.grid(row=0, column=1)
        self.next_button = self._action_button(
            controls, "Next trip  →", lambda: self._move(1), secondary=True
        )
        self.next_button.grid(row=0, column=2, sticky="e")

        footer = tk.Frame(card, background=WHITE)
        footer.grid(row=6, column=0, sticky="ew", pady=(18, 0))
        footer.grid_columnconfigure(0, weight=1)
        self.refresh_button = self._action_button(
            footer, "↻  Refresh trips", self._load, secondary=True
        )
        self.refresh_button.grid(row=0, column=0, sticky="w")
        self.complete_button = self._action_button(
            footer, "✓  Mark ride completed", self._complete, secondary=False
        )
        self.complete_button.grid(row=0, column=1, sticky="e")
        self._load()

    @staticmethod
    def _route_point(parent, column, title):
        point = tk.Frame(parent, background=PAGE_BACKGROUND)
        point.grid(row=0, column=column, sticky="ew")
        tk.Label(
            point, text=title, background=PAGE_BACKGROUND, foreground=MUTED,
            font=(FONT_SMALL[0], 8, "bold"), anchor="w"
        ).pack(anchor="w")
        value = tk.Label(
            point, text="", background=PAGE_BACKGROUND, foreground=TEXT,
            font=(FONT_BODY_BOLD[0], 16, "bold"), wraplength=340,
            justify="left", anchor="w"
        )
        value.pack(anchor="w", pady=(7, 0))
        return value

    @staticmethod
    def _action_button(parent, text, command, secondary):
        button = tk.Label(
            parent, text=text,
            background=WHITE if secondary else YELLOW,
            foreground=NAVY if secondary else "#101f37",
            font=FONT_BODY_BOLD, padx=16, pady=11,
            cursor="hand2", relief="flat"
        )
        button.command = command
        button.secondary = secondary
        button.bind(
            "<Button-1>",
            lambda _event: button.command()
            if str(button.cget("state")) != "disabled"
            else "break",
        )
        button.bind("<Enter>", lambda _event: button.configure(
            background="#f0f3f8" if button.secondary else "#eab52e"
        ) if str(button.cget("state")) != "disabled" else None)
        button.bind("<Leave>", lambda _event: button.configure(
            background=WHITE if button.secondary else YELLOW
        ) if str(button.cget("state")) != "disabled" else None)
        return button

    @staticmethod
    def _set_button_enabled(button, enabled):
        button.configure(
            state="normal" if enabled else "disabled",
            foreground=(NAVY if button.secondary else "#101f37") if enabled else "#aab3c0",
            background=(WHITE if button.secondary else YELLOW) if enabled else "#edf0f4",
            cursor="hand2" if enabled else "arrow",
        )

    def _load(self):
        current_id = self.selected_id
        try:
            self.trips = self.workspace.driver_service.list_assigned_trips(
                self.workspace.user.id
            )
        except Exception:
            self.message.configure(
                text="Couldn't refresh trips. Check your connection and try again.",
                foreground=ERROR,
            )
            return
        if current_id is not None:
            self.index = next(
                (index for index, trip in enumerate(self.trips) if trip.id == current_id),
                min(getattr(self, "index", 0), max(0, len(self.trips) - 1)),
            )
        else:
            self.index = min(getattr(self, "index", 0), max(0, len(self.trips) - 1))
        if not self.trips:
            self.counter.configure(text="NO ACCEPTED RIDES")
            self.status_pill.configure(text="NO TRIPS", background=PAGE_BACKGROUND, foreground=MUTED)
            self.pickup.configure(text="Your accepted rides will appear here")
            self.dropoff.configure(text="Browse Ride Offers to find a trip")
            for value in self.fact_values.values():
                value.configure(text="—")
            self.payout.configure(text="Driver receives full fare  ·  NPR —")
            self.message.configure(text="Accept an offer to see your trip details here.", foreground=MUTED)
            self.position_label.configure(text="0 trips")
            self._set_button_enabled(self.previous_button, False)
            self._set_button_enabled(self.next_button, False)
            self._set_button_enabled(self.complete_button, False)
            self.selected_id = None
            return
        self._render_trip()

    def _move(self, offset):
        target = self.index + offset
        if 0 <= target < len(self.trips):
            self.index = target
            self.message.configure(text="", foreground=MUTED)
            self._render_trip()

    def _render_trip(self):
        trip = self.trips[self.index]
        self.selected_id = trip.id
        self.counter.configure(text="RIDE  BK-{}".format(trip.id))
        self.status_pill.configure(
            text=trip.status.upper(),
            background=SUCCESS_SOFT if trip.status == "Completed" else "#eaf1fc",
            foreground=SUCCESS if trip.status == "Completed" else ACCENT,
        )
        self.pickup.configure(text=trip.pickup_location)
        self.dropoff.configure(text=trip.dropoff_location)
        self.fact_values["SCHEDULE"].configure(
            text="{}\n{}".format(trip.booking_date, trip.booking_time)
        )
        self.fact_values["CUSTOMER"].configure(
            text="{}\n{}".format(trip.customer_name, trip.customer_phone)
        )
        self.fact_values["DISTANCE"].configure(text=format_distance(trip.distance_km))
        self.fact_values["TOTAL FARE"].configure(
            text=format_npr(trip.fare)
        )
        self.payout.configure(
            text="Driver receives full fare  ·  {}".format(format_npr(trip.fare))
        )
        self.position_label.configure(text="Trip {} of {}".format(self.index + 1, len(self.trips)))
        self._set_button_enabled(self.previous_button, self.index > 0)
        self._set_button_enabled(self.next_button, self.index < len(self.trips) - 1)
        can_complete = trip.status == "Assigned"
        self._set_button_enabled(self.complete_button, can_complete)
        self.complete_button.configure(
            text="✓  Mark ride completed" if can_complete else "✓  Ride completed"
        )
        if trip.status == "Completed":
            self.message.configure(text="This ride is complete. Nice work!", foreground=SUCCESS)
        elif not self.message.cget("text"):
            self.message.configure(text="Confirm completion after finishing the ride.", foreground=MUTED)

    def _complete(self):
        if self.selected_id is None or not self.trips:
            return
        trip = self.trips[self.index]
        if trip.status != "Assigned":
            self.message.configure(text="Only an assigned ride can be marked complete.", foreground=ERROR)
            return
        if not messagebox.askyesno(
            "Complete this ride?",
            "Mark ride BK-{} as completed? This will update the customer’s booking status.".format(trip.id),
            parent=self,
        ):
            return
        try:
            self.workspace.driver_service.mark_trip_completed(
                self.workspace.user.id, self.selected_id
            )
        except (ValueError, PermissionError) as error:
            self.message.configure(text=str(error), foreground=ERROR)
            return
        except Exception as error:
            print("Unable to complete ride {}: {}".format(self.selected_id, error))
            self.message.configure(
                text="Couldn't update this ride. Refresh and retry; contact support if it continues.",
                foreground=ERROR,
            )
            return
        self.message.configure(text="Ride completed successfully.", foreground=SUCCESS)
        self._load()
