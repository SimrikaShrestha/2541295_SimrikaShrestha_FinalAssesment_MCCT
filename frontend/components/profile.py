import tkinter as tk

from frontend.components.workspace import Card, field, message_label, primary_button
from frontend.theme import ERROR, FONT_SMALL, MUTED, PAGE_BACKGROUND, SUCCESS, WHITE


class ProfilePage(tk.Frame):
    def __init__(self, master, user, auth_service, on_updated):
        super().__init__(master, background=PAGE_BACKGROUND)
        self.user = user
        self.auth_service = auth_service
        self.on_updated = on_updated
        self.grid_columnconfigure(0, weight=3, uniform="profile")
        self.grid_columnconfigure(1, weight=2, uniform="profile")

        personal = Card(self, title="Personal Details")
        personal.grid(row=0, column=0, sticky="new", padx=(0, 10))
        personal.grid_columnconfigure(0, weight=1)
        password = Card(self, title="Change Password")
        password.grid(row=0, column=1, sticky="new", padx=(10, 0))
        password.grid_columnconfigure(0, weight=1)

        self.name_var = tk.StringVar(value=user.full_name)
        self.address_var = tk.StringVar(value=user.address)
        self.phone_var = tk.StringVar(value=user.phone)
        for row, (label, variable) in enumerate(
            (
                ("Full Name", self.name_var),
                ("Address", self.address_var),
                ("Phone", self.phone_var),
            ),
            start=1,
        ):
            widget, _entry = field(personal, label, variable)
            widget.grid(row=row, column=0, sticky="ew", pady=(0, 11))
        tk.Label(
            personal,
            text="Email: {}".format(user.email),
            background=WHITE,
            foreground=MUTED,
            font=FONT_SMALL,
            anchor="w",
        ).grid(row=4, column=0, sticky="ew", pady=(0, 12))
        self.profile_message = message_label(personal)
        self.profile_message.grid(row=5, column=0, sticky="ew", pady=(0, 8))
        self._profile_save_button = primary_button(
            personal, "Save Changes", self._save_profile
        )
        self._profile_save_button.grid(row=6, column=0, sticky="e")

        self.current_password = self._password_field(password, "Current Password", 1)
        self.new_password = self._password_field(
            password, "New Password (8+ chars; A-Z, a-z, 0-9, symbol)", 2
        )
        self.confirm_password = self._password_field(password, "Confirm New Password", 3)
        self.password_message = message_label(password)
        self.password_message.grid(row=4, column=0, sticky="ew", pady=(0, 8))
        primary_button(password, "Update Password", self._change_password).grid(
            row=5, column=0, sticky="e"
        )

    @staticmethod
    def _password_field(parent, label, row):
        widget, entry = field(parent, label, show="*")
        widget.grid(row=row, column=0, sticky="ew", pady=(0, 11))
        return entry

    def _save_profile(self):
        try:
            user = self.auth_service.update_profile(
                self.user.id,
                self.name_var.get(),
                self.address_var.get(),
                self.phone_var.get(),
            )
        except ValueError as error:
            self.profile_message.configure(text=str(error), foreground=ERROR)
            return
        self.profile_message.configure(
            text="Profile updated successfully.", foreground=SUCCESS
        )
        self.on_updated(user)

    def _change_password(self):
        try:
            self.auth_service.change_password(
                self.user.id,
                self.current_password.get(),
                self.new_password.get(),
                self.confirm_password.get(),
            )
        except ValueError as error:
            self.password_message.configure(text=str(error), foreground=ERROR)
            return
        for entry in (self.current_password, self.new_password, self.confirm_password):
            entry.delete(0, "end")
        self.password_message.configure(
            text="Password updated successfully.", foreground=SUCCESS
        )
