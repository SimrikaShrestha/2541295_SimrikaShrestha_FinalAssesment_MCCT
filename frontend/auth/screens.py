import tkinter as tk
from tkinter import ttk

from frontend.theme import (
    ACCENT,
    ACCENT_SOFT,
    BORDER,
    BUTTON_HOVER,
    CONTENT_WIDTH,
    ERROR,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_HERO,
    FONT_LINK,
    FONT_LOGO,
    FONT_SMALL,
    FONT_SUBTITLE,
    FONT_TITLE,
    MUTED,
    NAVY,
    NAVY_DARK,
    NAVY_BORDER,
    NAVY_LIGHT,
    PAGE_BACKGROUND,
    SUCCESS,
    TEXT,
    WHITE,
    YELLOW,
    YELLOW_HOVER,
)
from frontend.components.password_field import password_control
from frontend.components.workspace import configure_styles


class AuthScreen(tk.Frame):
    def __init__(self, master):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.grid_columnconfigure(0, weight=1, uniform="auth")
        self.grid_columnconfigure(1, weight=1, uniform="auth")
        self.grid_rowconfigure(0, weight=1)
        configure_styles(master)
        self._build_brand_panel()

        self.form_panel = tk.Frame(self, background=PAGE_BACKGROUND)
        self.form_panel.grid(row=0, column=1, sticky="nsew")
        self.form_panel.grid_columnconfigure(0, weight=1)
        self.form_panel.grid_rowconfigure(0, weight=1)

    def _build_brand_panel(self):
        panel = tk.Frame(self, background=NAVY, padx=42, pady=34)
        panel.grid(row=0, column=0, sticky="nsew")
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(0, weight=1)

        brand = tk.Frame(panel, background=NAVY)
        brand.grid(row=0, column=0)
        tk.Label(
            brand,
            text="T",
            width=3,
            height=2,
            background=YELLOW,
            foreground=NAVY_DARK,
            font=(FONT_LOGO[0], 26, "bold"),
            padx=8,
            pady=6,
        ).pack(side="left", padx=(0, 14))
        brand_text = tk.Frame(brand, background=NAVY)
        brand_text.pack(side="left")
        tk.Label(
            brand_text,
            text="TAXI BOOKING SYSTEM",
            background=NAVY,
            foreground=WHITE,
            font=(FONT_BODY_BOLD[0], 22, "bold"),
        ).pack(anchor="w")
        tk.Label(
            brand_text,
            text="RIDE BOOKING & DISPATCH",
            background=NAVY,
            foreground=NAVY_LIGHT,
            font=(FONT_BODY[0], 15, "bold"),
        ).pack(anchor="w", pady=(5, 0))

    def _build_card(self, width=CONTENT_WIDTH, height=None):
        card = tk.Frame(
            self.form_panel,
            background=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=32,
            pady=30,
            width=width,
        )
        if height is not None:
            card.configure(height=height)
        card.grid(row=0, column=0, padx=32, pady=40)
        card.grid_columnconfigure(0, weight=1)
        return card

    @staticmethod
    def _label(parent, text, font=FONT_BODY_BOLD):
        return tk.Label(
            parent,
            text=text,
            background=WHITE,
            foreground=TEXT,
            font=font,
            anchor="w",
        )

    def _entry(self, parent, show=None):
        entry = tk.Entry(
            parent,
            font=FONT_BODY,
            foreground=TEXT,
            background=WHITE,
            relief="solid",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            insertbackground=TEXT,
            show=show or "",
        )
        entry.configure(highlightthickness=1)
        return entry

    @staticmethod
    def _button(parent, text, command, primary=True):
        if primary:
            background, foreground, active = YELLOW, NAVY_DARK, YELLOW_HOVER
        else:
            background, foreground, active = WHITE, NAVY, BUTTON_HOVER
        button = tk.Label(
            parent,
            text=text,
            background=background,
            foreground=foreground,
            font=FONT_BODY_BOLD,
            relief="flat",
            bd=0,
            padx=14,
            pady=11,
            cursor="hand2",
            anchor="center",
        )
        button.bind("<Button-1>", lambda _event: command())
        button.bind("<Enter>", lambda _event: button.configure(background=active))
        button.bind("<Leave>", lambda _event: button.configure(background=background))
        return button

    @staticmethod
    def _link(parent, text, command):
        link = tk.Label(
            parent,
            text=text,
            background=WHITE,
            foreground=ACCENT,
            font=FONT_LINK,
            relief="flat",
            bd=0,
            cursor="hand2",
            anchor="w",
        )
        link.bind("<Button-1>", lambda _event: command())
        link.bind("<Enter>", lambda _event: link.configure(foreground=NAVY))
        link.bind("<Leave>", lambda _event: link.configure(foreground=ACCENT))
        return link


class LoginScreen(AuthScreen):
    hero_title = "Reliable dispatch for customers, drivers, and fleet admins."
    hero_description = (
        "Manage ride reservations, driver schedules, and conflict-free trip "
        "assignments from one desktop workspace."
    )
    features = (
        (
            "Customer Portal",
            "Book rides, track driver assignments, and update or cancel trips.",
        ),
        (
            "Driver Schedule",
            "View today's pickups, passenger details, and mark trips completed.",
        ),
        (
            "Admin Dispatch",
            "Assign available drivers with automatic overlap detection.",
        ),
    )

    def __init__(
        self,
        master,
        auth_service,
        on_register,
        on_authenticated,
        initial_email="",
        message="",
    ):
        self.auth_service = auth_service
        self.on_register = on_register
        self.on_authenticated = on_authenticated
        self.initial_message = message
        super().__init__(master)
        self._build_form(initial_email)

    def _build_form(self, initial_email):
        card = self._build_card()
        tk.Label(
            card,
            text="Sign in",
            background=WHITE,
            foreground=TEXT,
            font=FONT_TITLE,
            anchor="w",
        ).grid(row=0, column=0, sticky="ew")
        tk.Label(
            card,
            text="Enter your email and password to open your role workspace.",
            background=WHITE,
            foreground=MUTED,
            font=FONT_SMALL,
            anchor="w",
            wraplength=CONTENT_WIDTH - 60,
        ).grid(row=1, column=0, sticky="ew", pady=(5, 16))
        tk.Frame(card, background=BORDER, height=1).grid(
            row=2, column=0, sticky="ew", pady=(0, 16)
        )

        self.email_entry = self._field(card, "Email", 3)
        self.email_entry.insert(0, initial_email)
        self.password_entry = self._field(card, "Password", 5, show="*")
        self.password_entry.bind("<Return>", lambda _event: self._submit())

        self.message_label = tk.Label(
            card,
            text=self.initial_message,
            background=WHITE,
            foreground=SUCCESS if self.initial_message else ERROR,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=CONTENT_WIDTH - 60,
        )
        self.message_label.grid(row=7, column=0, sticky="ew", pady=(2, 10))
        self._button(card, "Login", self._submit).grid(
            row=8, column=0, sticky="ew", pady=(2, 14)
        )
        tk.Frame(card, background=BORDER, height=1).grid(
            row=9, column=0, sticky="ew", pady=(0, 10)
        )
        self._link(card, "New customer or driver? Create Account", self.on_register).grid(
            row=10, column=0, sticky="w", pady=(2, 0)
        )

    def _field(self, parent, label, row, show=None):
        self._label(parent, label, FONT_SMALL).grid(
            row=row, column=0, sticky="w", pady=(0, 5)
        )
        if show:
            control, entry = password_control(
                parent,
                background=WHITE,
                font=FONT_BODY,
                foreground=TEXT,
                insertbackground=TEXT,
            )
            control.grid(
                row=row + 1, column=0, sticky="ew", ipady=1, pady=(0, 12)
            )
        else:
            entry = self._entry(parent)
            entry.grid(row=row + 1, column=0, sticky="ew", ipady=9, pady=(0, 14))
        return entry

    def _submit(self):
        password = self.password_entry.get()
        if not password:
            self.message_label.configure(text="Password is empty.", foreground=ERROR)
            self.password_entry.focus_set()
            return
        try:
            user = self.auth_service.authenticate(
                self.email_entry.get(), password
            )
            if user is None:
                raise ValueError("Email or password is wrong.")
        except ValueError as error:
            self.message_label.configure(text=str(error), foreground=ERROR)
            self.password_entry.delete(0, "end")
            self.password_entry.focus_set()
            return
        self.on_authenticated(user)


class RegistrationScreen(AuthScreen):
    hero_title = "Create your account in one step."
    hero_description = (
        "Register as a customer to book rides, or as a driver to manage your "
        "assigned trips."
    )
    features = (
        (
            "Instant Scheduling",
            "Request rides for immediate or future dates and times.",
        ),
        (
            "Flexible Changes",
            "Update pickup details or cancel reservations from My Bookings.",
        ),
    )

    def __init__(self, master, auth_service, on_login, on_registered):
        self.auth_service = auth_service
        self.on_login = on_login
        self.on_registered = on_registered
        super().__init__(master)
        self._build_form()

    def _build_form(self):
        card = self._build_card(width=CONTENT_WIDTH + 24)
        tk.Label(
            card,
            text="Create Account",
            background=WHITE,
            foreground=TEXT,
            font=FONT_TITLE,
            anchor="w",
        ).grid(row=0, column=0, sticky="ew")
        tk.Label(
            card,
            text="Choose an account type and enter your details.",
            background=WHITE,
            foreground=MUTED,
            font=FONT_SMALL,
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", pady=(5, 14))

        self._label(card, "Account Type", FONT_SMALL).grid(
            row=2, column=0, sticky="w", pady=(0, 5)
        )
        self.role_var = tk.StringVar(value="Customer")
        role_picker = ttk.Combobox(
            card,
            textvariable=self.role_var,
            values=("Customer", "Driver"),
            state="readonly",
            style="Taxi.TCombobox",
        )
        role_picker.grid(row=3, column=0, sticky="ew", ipady=4, pady=(0, 10))
        role_picker.bind("<<ComboboxSelected>>", self._role_changed)

        self.name_entry = self._field(card, "Full Name", 4)
        self.address_field = tk.Frame(card, background=WHITE)
        self.address_field.grid(row=6, column=0, sticky="ew")
        self.address_field.grid_columnconfigure(0, weight=1)
        self.address_entry = self._field(
            self.address_field, "Address", 0
        )
        self.vehicle_row = tk.Frame(card, background=WHITE)
        self.vehicle_row.grid(row=6, column=0, sticky="ew")
        self.vehicle_row.grid_columnconfigure(0, weight=1, uniform="vehicle")
        self.vehicle_row.grid_columnconfigure(1, weight=1, uniform="vehicle")
        self.car_entry = self._field(self.vehicle_row, "Car Number", 0, column=0)
        self.license_entry = self._field(
            self.vehicle_row, "License Plate", 0, column=1
        )
        self.vehicle_row.grid_remove()

        contact_row = tk.Frame(card, background=WHITE)
        contact_row.grid(row=8, column=0, sticky="ew")
        contact_row.grid_columnconfigure(0, weight=1, uniform="contact")
        contact_row.grid_columnconfigure(1, weight=1, uniform="contact")
        self.phone_entry = self._field(contact_row, "Phone", 0)
        self.email_entry = self._field(contact_row, "Email", 0, column=1)
        self.password_entry = self._field(
            card, "Password (8+ chars; A-Z, a-z, 0-9, symbol)", 10, show="*"
        )
        self.password_entry.bind("<Return>", lambda _event: self._submit())

        self.message_label = tk.Label(
            card,
            text="",
            background=WHITE,
            foreground=ERROR,
            font=FONT_SMALL,
            anchor="w",
            justify="left",
            wraplength=CONTENT_WIDTH,
        )
        self.message_label.grid(row=12, column=0, sticky="ew", pady=(0, 7))

        footer = tk.Frame(card, background=WHITE)
        footer.grid(row=13, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        self._link(footer, "Already have an account? Login", self.on_login).grid(
            row=0, column=0, sticky="w"
        )
        self._button(footer, "Register", self._submit).grid(
            row=0, column=1, sticky="e"
        )
        self.name_entry.focus_set()

    def _role_changed(self, _event=None):
        if self.role_var.get() == "Driver":
            self.address_field.grid_remove()
            self.vehicle_row.grid()
        else:
            self.vehicle_row.grid_remove()
            self.address_field.grid()

    def _field(self, parent, label, row, show=None, column=0):
        self._label(parent, label, FONT_SMALL).grid(
            row=row, column=column, sticky="w", pady=(0, 5), padx=(0, 10) if column == 0 else (10, 0)
        )
        padx = (0, 10) if column == 0 else (10, 0)
        if show:
            control, entry = password_control(
                parent,
                background=WHITE,
                font=FONT_BODY,
                foreground=TEXT,
                insertbackground=TEXT,
            )
            control.grid(
                row=row + 1,
                column=column,
                sticky="ew",
                pady=(0, 9),
                padx=padx,
            )
        else:
            entry = self._entry(parent)
            entry.grid(
                row=row + 1,
                column=column,
                sticky="ew",
                ipady=6,
                pady=(0, 9),
                padx=padx,
            )
        return entry

    def _submit(self):
        try:
            if self.role_var.get() == "Driver":
                user = self.auth_service.register_driver(
                    self.name_entry.get(),
                    self.phone_entry.get(),
                    self.email_entry.get(),
                    self.password_entry.get(),
                    self.car_entry.get(),
                    self.license_entry.get(),
                )
            else:
                user = self.auth_service.register_customer(
                    self.name_entry.get(),
                    self.address_entry.get(),
                    self.phone_entry.get(),
                    self.email_entry.get(),
                    self.password_entry.get(),
                )
        except ValueError as error:
            self.message_label.configure(text=str(error), foreground=ERROR)
            return
        self.on_registered(user)
