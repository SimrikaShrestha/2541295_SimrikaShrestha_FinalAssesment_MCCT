import tkinter as tk
from tkinter import ttk

from frontend.components.password_field import password_control
from frontend.theme import (
    ACCENT,
    ACCENT_SOFT,
    BORDER,
    BUTTON_HOVER,
    ERROR,
    ERROR_SOFT,
    FONT_BODY,
    FONT_BODY_BOLD,
    FONT_METRIC,
    FONT_SIDEBAR_LOGO,
    FONT_SMALL,
    FONT_TITLE,
    MUTED,
    NAVY,
    NAVY_DARK,
    NAVY_LIGHT,
    PAGE_BACKGROUND,
    SIDEBAR_MUTED,
    SIDEBAR_WIDTH,
    SUCCESS_SOFT,
    TABLE_HEADING,
    TABLE_SELECTED,
    TEXT,
    WHITE,
    YELLOW,
    YELLOW_HOVER,
)


def configure_styles(root):
    """Apply the shared ttk theme after a root window exists."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(
        "Taxi.Treeview",
        font=FONT_SMALL,
        rowheight=34,
        background=WHITE,
        fieldbackground=WHITE,
        foreground=TEXT,
        borderwidth=0,
        relief="flat",
    )
    style.configure(
        "Taxi.Treeview.Heading",
        font=FONT_BODY_BOLD,
        background=TABLE_HEADING,
        foreground=MUTED,
        padding=(10, 10),
        relief="flat",
    )
    style.map(
        "Taxi.Treeview",
        background=[("selected", TABLE_SELECTED)],
        foreground=[("selected", TEXT)],
    )
    style.map(
        "Taxi.Treeview.Heading",
        background=[("active", TABLE_HEADING)],
        foreground=[("active", NAVY)],
    )
    style.configure(
        "Taxi.TCombobox",
        font=FONT_BODY,
        fieldbackground=WHITE,
        background=WHITE,
        foreground=TEXT,
        padding=7,
        arrowsize=13,
    )
    style.map(
        "Taxi.TCombobox",
        fieldbackground=[("readonly", WHITE)],
        foreground=[("readonly", TEXT)],
        selectbackground=[("readonly", WHITE)],
        selectforeground=[("readonly", TEXT)],
    )


class Sidebar(tk.Frame):
    def __init__(self, master, user, role_title, items, on_navigate, on_logout):
        super().__init__(master, background=NAVY, width=SIDEBAR_WIDTH)
        self.grid_propagate(False)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2 + len(items), weight=1)
        self.buttons = {}

        logo = tk.Frame(self, background=NAVY, padx=14, pady=22)
        logo.grid(row=0, column=0, sticky="ew")
        tk.Label(
            logo,
            text="T",
            width=2,
            height=1,
            background=YELLOW,
            foreground=NAVY_DARK,
            font=FONT_SIDEBAR_LOGO,
            padx=3,
            pady=3,
        ).pack(side="left", padx=(0, 7))
        brand = tk.Frame(logo, background=NAVY)
        brand.pack(side="left")
        tk.Label(
            brand,
            text="TAXI BOOKING SYSTEM",
            background=NAVY,
            foreground=WHITE,
            font=(FONT_BODY_BOLD[0], 9, "bold"),
        ).pack(anchor="w")
        tk.Label(
            brand,
            text="{} workspace".format(role_title),
            background=NAVY,
            foreground=SIDEBAR_MUTED,
            font=FONT_SMALL,
        ).pack(anchor="w", pady=(2, 0))

        tk.Label(
            self,
            text="MENU",
            background=NAVY,
            foreground=SIDEBAR_MUTED,
            font=(FONT_BODY_BOLD[0], 8),
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=22, pady=(13, 8))

        for index, (key, label) in enumerate(items):
            item = tk.Frame(self, background=NAVY, height=44)
            item.grid(row=index + 2, column=0, sticky="ew", padx=10, pady=3)
            item.grid_columnconfigure(1, weight=1)
            marker = tk.Frame(item, background=NAVY, width=3)
            marker.grid(row=0, column=0, sticky="nsw", padx=(0, 8))
            button = tk.Label(
                item,
                text=label,
                anchor="w",
                padx=12,
                pady=11,
                background=NAVY,
                foreground=NAVY_LIGHT,
                font=FONT_BODY,
                relief="flat",
                bd=0,
                cursor="hand2",
            )
            button.grid(row=0, column=1, sticky="nsew")
            button.bind("<Button-1>", lambda _event, selected=key: on_navigate(selected))
            button.bind("<Enter>", lambda _event, widget=button: widget.configure(background="#20385a", foreground=WHITE))
            button.bind(
                "<Leave>",
                lambda _event, widget=button, selected=key: widget.configure(
                    background="#243d61" if selected == self.active_key else NAVY,
                    foreground=WHITE if selected == self.active_key else NAVY_LIGHT,
                ),
            )
            self.buttons[key] = (button, item, marker)

        profile = tk.Frame(
            self,
            background=NAVY_DARK,
            padx=12,
            pady=12,
            highlightbackground="#2b4160",
            highlightthickness=1,
        )
        profile.grid(
            row=3 + len(items), column=0, sticky="ew", padx=12, pady=(0, 8)
        )
        profile.grid_columnconfigure(1, weight=1)
        self.avatar = tk.Label(
            profile,
            text=self._initials(user.full_name),
            width=3,
            background="#2b4160",
            foreground=WHITE,
            font=FONT_BODY_BOLD,
            pady=8,
        )
        self.avatar.grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, 10))
        details = tk.Frame(profile, background=NAVY_DARK)
        details.grid(row=0, column=1, sticky="ew")
        details.grid_columnconfigure(0, weight=1)
        self.user_name_label = tk.Label(
            details,
            text=user.full_name,
            background=NAVY_DARK,
            foreground=WHITE,
            font=FONT_BODY_BOLD,
            anchor="w",
        )
        self.user_name_label.grid(row=0, column=0, sticky="ew")
        self.user_email_label = tk.Label(
            details,
            text=user.email,
            background=NAVY_DARK,
            foreground=SIDEBAR_MUTED,
            font=FONT_SMALL,
            anchor="w",
            wraplength=SIDEBAR_WIDTH - 72,
        )
        self.user_email_label.grid(row=1, column=0, sticky="ew", pady=(3, 0))

        self.logout_button = tk.Label(
            self,
            text="↪   Sign out",
            background=NAVY_DARK,
            foreground=NAVY_LIGHT,
            font=FONT_BODY,
            relief="flat",
            bd=0,
            cursor="hand2",
        )
        self.logout_button.bind("<Button-1>", lambda _event: on_logout())
        self.logout_button.bind("<Enter>", lambda _event: self.logout_button.configure(background="#243d61", foreground=WHITE))
        self.logout_button.bind("<Leave>", lambda _event: self.logout_button.configure(background=NAVY_DARK, foreground=NAVY_LIGHT))
        self.logout_button.grid(
            row=4 + len(items), column=0, sticky="ew", padx=12, pady=(2, 14)
        )
        self.active_key = None

    @staticmethod
    def _initials(full_name):
        return "".join(part[0] for part in full_name.split()[:2]).upper() or "U"

    def select(self, key):
        self.active_key = key
        for item, (button, container, marker) in self.buttons.items():
            active = item == key
            container.configure(background="#243d61" if active else NAVY)
            marker.configure(background=YELLOW if active else NAVY)
            button.configure(
                background="#243d61" if active else NAVY,
                foreground=WHITE if active else NAVY_LIGHT,
            )

    def update_user(self, user):
        self.user_name_label.configure(text=user.full_name)
        self.user_email_label.configure(text=user.email)
        self.avatar.configure(text=self._initials(user.full_name))


class WorkspaceScreen(tk.Frame):
    def __init__(self, master, user, role_title, items, on_logout, page_titles):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.user = user
        self.page_titles = page_titles
        self.page_factories = {}
        self.current_page = None

        configure_styles(master)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.sidebar = Sidebar(self, user, role_title, items, self.navigate, on_logout)
        self.sidebar.grid(row=0, column=0, sticky="nsew")
        self.main_area = tk.Frame(self, background=PAGE_BACKGROUND)
        self.main_area.grid(row=0, column=1, sticky="nsew")
        self.main_area.grid_columnconfigure(0, weight=1)
        self.main_area.grid_rowconfigure(1, weight=1)

        self.header = tk.Frame(
            self.main_area,
            background=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=28,
            pady=15,
        )
        self.header.grid(row=0, column=0, sticky="ew")
        self.header.grid_columnconfigure(0, weight=1)
        self.header_title = tk.Label(
            self.header,
            text="",
            background=WHITE,
            foreground=TEXT,
            font=FONT_TITLE,
            anchor="w",
        )
        self.header_title.grid(row=0, column=0, sticky="w")
        user_badge = tk.Frame(self.header, background=ACCENT_SOFT, padx=12, pady=8)
        user_badge.grid(row=0, column=1, sticky="e")
        self.header_user = tk.Label(
            user_badge,
            text="{}  ·  {}".format(user.full_name, role_title),
            background=ACCENT_SOFT,
            foreground=NAVY,
            font=FONT_BODY_BOLD,
        )
        self.header_user.pack()
        self.page_area = tk.Frame(
            self.main_area, background=PAGE_BACKGROUND, padx=26, pady=24
        )
        self.page_area.grid(row=1, column=0, sticky="nsew")
        self.page_area.grid_columnconfigure(0, weight=1)
        self.page_area.grid_rowconfigure(0, weight=1)

    def update_user(self, user):
        self.user = user
        self.header_user.configure(
            text="{}  ·  {}".format(user.full_name, user.role.title())
        )
        self.sidebar.update_user(user)

    def register_page(self, key, factory):
        self.page_factories[key] = factory

    def navigate(self, key):
        factory = self.page_factories.get(key)
        if factory is None:
            return
        if self.current_page is not None:
            self.current_page.destroy()
        self.header_title.configure(text=self.page_titles[key])
        self.sidebar.select(key)
        try:
            self.current_page = factory(self.page_area)
        except Exception as error:
            print("Unable to open {} page: {}".format(key, error))
            for child in self.page_area.winfo_children():
                child.destroy()
            self.current_page = tk.Frame(
                self.page_area, background=PAGE_BACKGROUND, padx=32, pady=32
            )
            self.current_page.grid_columnconfigure(0, weight=1)
            panel = tk.Frame(
                self.current_page,
                background=WHITE,
                highlightbackground=BORDER,
                highlightthickness=1,
                padx=28,
                pady=26,
            )
            panel.grid(row=0, column=0, sticky="new")
            tk.Label(
                panel,
                text="This page couldn’t be opened",
                background=WHITE,
                foreground=TEXT,
                font=FONT_TITLE,
                anchor="w",
            ).pack(anchor="w")
            tk.Label(
                panel,
                text="Please try again. Your saved information has not been changed.",
                background=WHITE,
                foreground=MUTED,
                font=FONT_BODY,
                anchor="w",
            ).pack(anchor="w", pady=(8, 18))
            retry = tk.Label(
                panel,
                text="↻  Try again",
                background=YELLOW,
                foreground=NAVY_DARK,
                font=FONT_BODY_BOLD,
                padx=18,
                pady=10,
                cursor="hand2",
            )
            retry.pack(anchor="w")
            retry.bind("<Button-1>", lambda _event: self.navigate(key))
        self.current_page.grid(row=0, column=0, sticky="nsew")


class Card(tk.Frame):
    def __init__(self, master, title=None, **kwargs):
        super().__init__(
            master,
            background=WHITE,
            highlightbackground=BORDER,
            highlightthickness=1,
            padx=20,
            pady=18,
            **kwargs
        )
        self.grid_columnconfigure(0, weight=1)
        if title:
            tk.Label(
                self,
                text=title,
                background=WHITE,
                foreground=TEXT,
                font=FONT_BODY_BOLD,
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", pady=(0, 14))


class MetricCard(Card):
    def __init__(self, master, title, value, subtitle=""):
        super().__init__(master)
        self.configure(padx=18, pady=16)
        tk.Frame(self, background=ACCENT, height=3).grid(
            row=0, column=0, sticky="ew", pady=(0, 12)
        )
        tk.Label(
            self,
            text=title,
            background=WHITE,
            foreground=MUTED,
            font=FONT_SMALL,
            anchor="w",
        ).grid(row=1, column=0, sticky="ew")
        tk.Label(
            self,
            text=str(value),
            background=WHITE,
            foreground=TEXT,
            font=FONT_METRIC,
            anchor="w",
        ).grid(row=2, column=0, sticky="ew", pady=(5, 0))
        if subtitle:
            tk.Label(
                self,
                text=subtitle,
                background=WHITE,
                foreground=MUTED,
                font=FONT_SMALL,
                anchor="w",
            ).grid(row=3, column=0, sticky="ew", pady=(3, 0))


class DataTable(ttk.Treeview):
    def __init__(self, master, columns, height=10):
        style = ttk.Style(master)
        style.configure(
            "Taxi.Treeview",
            font=FONT_SMALL,
            rowheight=34,
            background=WHITE,
            fieldbackground=WHITE,
            foreground=TEXT,
            borderwidth=0,
            relief="flat",
        )
        style.configure(
            "Taxi.Treeview.Heading",
            font=FONT_BODY_BOLD,
            background=TABLE_HEADING,
            foreground=MUTED,
            padding=(10, 10),
            relief="flat",
        )
        style.map(
            "Taxi.Treeview",
            background=[("selected", TABLE_SELECTED)],
            foreground=[("selected", TEXT)],
        )
        keys = [column[0] for column in columns]
        super().__init__(
            master,
            columns=keys,
            show="headings",
            height=height,
            style="Taxi.Treeview",
            selectmode="browse",
        )
        self.column_keys = keys
        for key, title, width in columns:
            self.heading(key, text=title)
            self.column(key, width=width, minwidth=60, stretch=True, anchor="w")

    def set_rows(self, rows):
        self.delete(*self.get_children())
        status_styles = {
            "Pending": ("#fff7e2", "#76570c"),
            "Assigned": ("#edf3ff", NAVY),
            "Confirmed": ("#edf3ff", NAVY),
            "Completed": (SUCCESS_SOFT, "#176246"),
            "Cancelled": (ERROR_SOFT, "#9f3441"),
        }
        for index, row in enumerate(rows):
            status = next(
                (str(value) for value in row if str(value) in status_styles), None
            )
            if status:
                tag = "status_{}".format(status.lower())
                background, foreground = status_styles[status]
                self.tag_configure(tag, background=background, foreground=foreground)
            else:
                tag = "stripe" if index % 2 else "plain"
            self.insert(
                "",
                "end",
                values=row,
                tags=(tag,),
            )
        self.tag_configure("plain", background=WHITE)
        self.tag_configure("stripe", background="#f8fafd")


def field(parent, label, variable=None, show=None, width=None):
    wrapper = tk.Frame(parent, background=WHITE)
    wrapper.grid_columnconfigure(0, weight=1)
    tk.Label(
        wrapper,
        text=label,
        background=WHITE,
        foreground=TEXT,
        font=FONT_SMALL,
        anchor="w",
    ).grid(row=0, column=0, sticky="ew", pady=(0, 6))
    if show:
        control, entry = password_control(
            wrapper,
            background=WHITE,
            font=FONT_BODY,
            textvariable=variable,
            width=width or 20,
            foreground=TEXT,
        )
        control.grid(row=1, column=0, sticky="ew")
    else:
        entry = tk.Entry(
            wrapper,
            textvariable=variable,
            width=width or 20,
            font=FONT_BODY,
            background=WHITE,
            foreground=TEXT,
            insertbackground=TEXT,
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
        )
        entry.grid(row=1, column=0, sticky="ew", ipady=8, padx=1)
    return wrapper, entry


def primary_button(parent, text, command):
    button = tk.Label(
        parent,
        text=text,
        background=YELLOW,
        foreground=NAVY_DARK,
        font=FONT_BODY_BOLD,
        relief="flat",
        bd=0,
        padx=17,
        pady=10,
        cursor="hand2",
        anchor="center",
    )
    button.bind("<Button-1>", lambda _event: (command(), "break")[1])
    button.bind("<Enter>", lambda _event: button.configure(background=YELLOW_HOVER))
    button.bind("<Leave>", lambda _event: button.configure(background=YELLOW))
    return button


def secondary_button(parent, text, command):
    button = tk.Label(
        parent,
        text=text,
        background=WHITE,
        foreground=NAVY,
        font=FONT_BODY_BOLD,
        relief="flat",
        bd=0,
        padx=14,
        pady=9,
        cursor="hand2",
        anchor="center",
    )
    button.bind("<Button-1>", lambda _event: (command(), "break")[1])
    button.bind("<Enter>", lambda _event: button.configure(background=BUTTON_HOVER))
    button.bind("<Leave>", lambda _event: button.configure(background=WHITE))
    return button


def message_label(parent):
    return tk.Label(
        parent,
        text="",
        background=WHITE,
        foreground=ERROR,
        font=FONT_SMALL,
        anchor="w",
        justify="left",
        wraplength=650,
    )
