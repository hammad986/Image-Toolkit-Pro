"""Branded startup splash screen for Image Toolkit Pro."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from utils.constants import APP_ICON_PATH, APP_NAME, APP_VERSION


class SplashScreen:
    """Small product splash window displayed during startup."""

    def __init__(self, root: tk.Tk) -> None:
        self.window = tk.Toplevel(root)
        self.window.overrideredirect(True)
        self.window.configure(bg="#14212d")
        self.window.attributes("-topmost", True)
        self.status_var = tk.StringVar(value="Loading application workspace...")

        if APP_ICON_PATH.exists():
            try:
                self.window.iconbitmap(str(APP_ICON_PATH))
            except tk.TclError:
                pass

        width = 460
        height = 280
        screen_width = self.window.winfo_screenwidth()
        screen_height = self.window.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        self.window.geometry(f"{width}x{height}+{x}+{y}")

        frame = ttk.Frame(self.window, padding=24)
        frame.pack(fill="both", expand=True)

        canvas = tk.Canvas(frame, width=88, height=88, bg="#14212d", highlightthickness=0)
        canvas.pack(pady=(2, 14))
        canvas.create_rectangle(10, 10, 78, 78, fill="#168475", outline="#22d3c5", width=2)
        canvas.create_polygon(10, 78, 78, 10, 78, 78, fill="#0e6075", outline="")
        canvas.create_text(44, 44, text="ITP", fill="#f5f8fa", font=("Segoe UI", 22, "bold"))

        ttk.Label(
            frame,
            text=APP_NAME,
            font=("Segoe UI", 20, "bold"),
            anchor="center",
        ).pack(fill="x")
        ttk.Label(
            frame,
            text=APP_VERSION,
            font=("Segoe UI", 10),
            anchor="center",
        ).pack(fill="x", pady=(4, 14))
        ttk.Label(
            frame,
            textvariable=self.status_var,
            anchor="center",
        ).pack(fill="x", pady=(0, 10))
        progress = ttk.Progressbar(frame, mode="indeterminate", length=280)
        progress.pack()
        progress.start(12)

        self.window.update_idletasks()

    def set_status(self, message: str) -> None:
        """Update the splash loading status."""
        self.status_var.set(message)
        self.window.update_idletasks()

    def close(self) -> None:
        """Destroy the splash screen."""
        if self.window.winfo_exists():
            self.window.attributes("-topmost", False)
            self.window.destroy()
