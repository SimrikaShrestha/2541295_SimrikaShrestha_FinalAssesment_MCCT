import tkinter as tk

from backend.services.auth_service import AuthService
from frontend.admin.screens import AdminWorkspace
from frontend.auth.screens import LoginScreen, RegistrationScreen
from frontend.customer.screens import CustomerWorkspace
from frontend.driver.screens import DriverWorkspace
from frontend.theme import APP_NAME, PAGE_BACKGROUND


class TaxiBookingApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.configure(background=PAGE_BACKGROUND)
        self.minsize(1024, 680)
        self.geometry("1360x860")
        try:
            self.state("zoomed")
        except tk.TclError:
            self.attributes("-zoomed", True)

        self.auth_service = AuthService()
        self.current_user = None
        self.screen = None
        self.show_login()

    def show_login(self, email="", message=""):
        self._show_screen(
            LoginScreen(
                self,
                self.auth_service,
                on_register=self.show_registration,
                on_authenticated=self._on_authenticated,
                initial_email=email,
                message=message,
            )
        )

    def show_registration(self):
        self._show_screen(
            RegistrationScreen(
                self,
                self.auth_service,
                on_login=self.show_login,
                on_registered=self._on_registered,
            )
        )

    def _on_registered(self, user):
        self.show_login(
            email=user.email,
            message="Registered successfully. Please log in.",
        )

    def _show_screen(self, screen):
        if self.screen is not None:
            self.screen.destroy()
        self.screen = screen
        self.screen.pack(fill="both", expand=True)

    def _on_authenticated(self, user):
        self.current_user = user
        workspace_types = {
            "customer": CustomerWorkspace,
            "driver": DriverWorkspace,
            "admin": AdminWorkspace,
        }
        workspace_type = workspace_types[user.role]
        self._show_screen(
            workspace_type(
                self,
                user,
                self.auth_service,
                on_logout=self._logout,
                on_user_updated=self._on_user_updated,
            )
        )

    def _on_user_updated(self, user):
        self.current_user = user

    def _logout(self):
        self.current_user = None
        self.show_login()


def run_app():
    TaxiBookingApp().mainloop()