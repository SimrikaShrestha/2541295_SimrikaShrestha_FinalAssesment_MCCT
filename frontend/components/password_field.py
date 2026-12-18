import tkinter as tk

from frontend.theme import BORDER, BUTTON_HOVER, FONT_BODY, NAVY, WHITE


def password_control(parent, background=WHITE, font=FONT_BODY, **entry_options):
    wrapper = tk.Frame(parent, background=background)
    wrapper.grid_columnconfigure(0, weight=1)
    entry = tk.Entry(
        wrapper,
        font=font,
        show="*",
        relief="solid",
        bd=1,
        highlightthickness=1,
        highlightbackground=BORDER,
        highlightcolor=NAVY,
        background=background,
        **entry_options
    )
    entry.grid(row=0, column=0, sticky="ew", ipady=6)

    eye = tk.Canvas(
        wrapper,
        width=34,
        height=32,
        background=background,
        highlightthickness=0,
        cursor="hand2",
        takefocus=True,
    )
    eye.grid(row=0, column=1, padx=(4, 0))
    state = {"visible": False}

    def draw_eye():
        eye.delete("all")
        eye.create_oval(5, 8, 29, 24, outline=NAVY, width=1.5)
        eye.create_oval(13, 11, 21, 21, outline=NAVY, fill=NAVY)
        if not state["visible"]:
            eye.create_line(5, 26, 29, 5, fill=NAVY, width=2)

    def toggle(_event=None):
        state["visible"] = not state["visible"]
        entry.configure(show="" if state["visible"] else "*")
        draw_eye()
        return "break"

    eye.bind("<Button-1>", toggle)
    eye.bind("<space>", toggle)
    eye.bind("<Return>", toggle)
    eye.bind("<Enter>", lambda _event: eye.configure(background=BUTTON_HOVER))
    eye.bind("<Leave>", lambda _event: eye.configure(background=background))
    draw_eye()
    return wrapper, entry
