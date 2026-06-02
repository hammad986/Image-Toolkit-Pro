"""Dialog helpers for user-facing messages and transform controls."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, simpledialog, ttk
from typing import Callable

from utils.constants import APP_AUTHOR, APP_ICON_PATH, APP_NAME, APP_VERSION, GITHUB_URL, LICENSE_NAME, TECH_STACK
from utils.settings_manager import EXPORT_FORMATS, THEME_OPTIONS, UserPreferences


def show_info_dialog(parent: tk.Misc, title: str, message: str) -> None:
    """Display an informational message."""
    messagebox.showinfo(title=title, message=message, parent=parent)


def show_error_dialog(parent: tk.Misc, title: str, message: str) -> None:
    """Display an error message."""
    messagebox.showerror(title=title, message=message, parent=parent)


def show_about_dialog(parent: tk.Misc) -> None:
    """Display the application about dialog."""
    AboutDialog.show(parent)


def show_shortcuts_dialog(parent: tk.Misc) -> None:
    """Display supported keyboard shortcuts."""
    shortcuts = [
        ("Ctrl+O", "Open image"),
        ("Ctrl+S", "Save image"),
        ("Ctrl+Shift+S", "Save image as"),
        ("Ctrl+W", "Close current image"),
        ("Ctrl+Z", "Undo"),
        ("Ctrl+Y", "Redo"),
        ("Ctrl+E", "Export using default preference"),
        ("Esc", "Cancel active crop/preview interaction"),
    ]
    message = "\n".join(f"{shortcut:<14} {description}" for shortcut, description in shortcuts)
    messagebox.showinfo(title="Keyboard Shortcuts", message=message, parent=parent)


class AboutDialog(tk.Toplevel):
    """Professional product About window."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.title(f"About {APP_NAME}")
        self.resizable(False, False)
        self.transient(parent)

        if APP_ICON_PATH.exists():
            try:
                self.iconbitmap(str(APP_ICON_PATH))
            except tk.TclError:
                pass

        body = ttk.Frame(self, padding=18)
        body.grid(row=0, column=0, sticky="nsew")

        logo = tk.Canvas(body, width=76, height=76, highlightthickness=0)
        logo.grid(row=0, column=0, rowspan=4, sticky="n", padx=(0, 16))
        logo.create_rectangle(8, 8, 68, 68, fill="#168475", outline="#22d3c5", width=2)
        logo.create_polygon(8, 68, 68, 8, 68, 68, fill="#0e6075", outline="")
        logo.create_text(38, 38, text="ITP", fill="#f5f8fa", font=("Segoe UI", 18, "bold"))

        ttk.Label(body, text=APP_NAME, font=("Segoe UI", 16, "bold")).grid(row=0, column=1, sticky="w")
        ttk.Label(body, text=f"Version {APP_VERSION}").grid(row=1, column=1, sticky="w", pady=(2, 8))
        ttk.Label(
            body,
            text="A polished local desktop computer vision toolkit for image editing, analysis, webcam workflows, and batch processing.",
            wraplength=430,
        ).grid(row=2, column=1, sticky="w", pady=(0, 12))

        details = [
            ("Author", APP_AUTHOR),
            ("Technology Stack", TECH_STACK),
            ("GitHub URL", GITHUB_URL),
            ("License", LICENSE_NAME),
        ]
        for row_index, (label, value) in enumerate(details, start=4):
            ttk.Label(body, text=f"{label}:").grid(row=row_index, column=0, sticky="w", pady=3)
            ttk.Label(body, text=value, wraplength=430).grid(row=row_index, column=1, sticky="w", pady=3)

        button_row = ttk.Frame(body)
        button_row.grid(row=8, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(button_row, text="Close", command=self.destroy).grid(row=0, column=0)

        self.bind("<Escape>", lambda _event: self.destroy())
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.grab_set()

    @classmethod
    def show(cls, parent: tk.Misc) -> None:
        dialog = cls(parent)
        dialog.wait_window()


def prompt_for_text(parent: tk.Misc) -> str | None:
    """Prompt the user to enter text for canvas insertion."""
    return simpledialog.askstring(
        title="Insert Text",
        prompt="Enter text to place on the image:",
        parent=parent,
    )


class UnsavedChangesDialog(tk.Toplevel):
    """Modal prompt with Save, Don't Save, and Cancel actions."""

    def __init__(self, parent: tk.Misc, filename: str) -> None:
        super().__init__(parent)
        self.title("Unsaved Changes")
        self.resizable(False, False)
        self.transient(parent)
        self.result: str = "cancel"

        body = ttk.Frame(self, padding=14)
        body.grid(row=0, column=0, sticky="nsew")
        ttk.Label(
            body,
            text=f"Save changes to {filename} before continuing?",
            wraplength=360,
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 12))

        button_row = ttk.Frame(body)
        button_row.grid(row=1, column=0, columnspan=3, sticky="e")
        ttk.Button(button_row, text="Save", command=lambda: self._finish("save")).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(button_row, text="Don't Save", command=lambda: self._finish("dont_save")).grid(row=0, column=1, padx=(0, 6))
        ttk.Button(button_row, text="Cancel", command=lambda: self._finish("cancel")).grid(row=0, column=2)

        self.bind("<Escape>", lambda _event: self._finish("cancel"))
        self.protocol("WM_DELETE_WINDOW", lambda: self._finish("cancel"))
        self.grab_set()

    @classmethod
    def show(cls, parent: tk.Misc, filename: str) -> str:
        dialog = cls(parent, filename)
        dialog.wait_window()
        return dialog.result

    def _finish(self, result: str) -> None:
        self.result = result
        self.destroy()


class PreferencesDialog(tk.Toplevel):
    """Modal dialog for persistent user preferences."""

    def __init__(self, parent: tk.Misc, preferences: UserPreferences) -> None:
        super().__init__(parent)
        self.title("Preferences")
        self.resizable(False, False)
        self.transient(parent)
        self.result: UserPreferences | None = None

        self.export_format_var = tk.StringVar(value=preferences.default_export_format)
        self.theme_var = tk.StringVar(value=preferences.theme_preference)
        self.recent_limit_var = tk.IntVar(value=preferences.recent_files_limit)

        body = ttk.Frame(self, padding=14)
        body.grid(row=0, column=0, sticky="nsew")

        ttk.Label(body, text="Default Export Format").grid(row=0, column=0, sticky="w", pady=(0, 8), padx=(0, 12))
        ttk.Combobox(
            body,
            textvariable=self.export_format_var,
            values=list(EXPORT_FORMATS),
            state="readonly",
            width=12,
        ).grid(row=0, column=1, sticky="w", pady=(0, 8))

        ttk.Label(body, text="Theme Preference").grid(row=1, column=0, sticky="w", pady=(0, 8), padx=(0, 12))
        ttk.Combobox(
            body,
            textvariable=self.theme_var,
            values=list(THEME_OPTIONS),
            state="readonly",
            width=12,
        ).grid(row=1, column=1, sticky="w", pady=(0, 8))

        ttk.Label(body, text="Recent Files Limit").grid(row=2, column=0, sticky="w", pady=(0, 10), padx=(0, 12))
        ttk.Spinbox(
            body,
            from_=1,
            to=20,
            textvariable=self.recent_limit_var,
            width=6,
        ).grid(row=2, column=1, sticky="w", pady=(0, 10))

        button_row = ttk.Frame(body)
        button_row.grid(row=3, column=0, columnspan=2, sticky="e")
        ttk.Button(button_row, text="Cancel", command=self._cancel).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(button_row, text="Save", command=self._save).grid(row=0, column=1)

        self.bind("<Return>", self._save)
        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.grab_set()

    @classmethod
    def show(cls, parent: tk.Misc, preferences: UserPreferences) -> UserPreferences | None:
        dialog = cls(parent, preferences)
        dialog.wait_window()
        return dialog.result

    def _save(self, _event: tk.Event | None = None) -> None:
        self.result = UserPreferences(
            default_export_format=self.export_format_var.get(),
            theme_preference=self.theme_var.get(),
            recent_files_limit=int(self.recent_limit_var.get()),
        )
        self.destroy()

    def _cancel(self, _event: tk.Event | None = None) -> None:
        self.result = None
        self.destroy()


class ResizeDialog(tk.Toplevel):
    """Modal dialog for resize dimensions with optional aspect locking."""

    def __init__(self, parent: tk.Misc, initial_width: int, initial_height: int) -> None:
        super().__init__(parent)
        self.title("Resize Image")
        self.resizable(False, False)
        self.transient(parent)

        self.result: tuple[int, int] | None = None
        self._aspect_ratio = initial_width / initial_height if initial_height else 1.0
        self._is_updating = False

        self.width_var = tk.StringVar(value=str(initial_width))
        self.height_var = tk.StringVar(value=str(initial_height))
        self.keep_aspect_var = tk.BooleanVar(value=True)
        self.preview_var = tk.StringVar(value=f"Preview: {initial_width} x {initial_height}")

        body = ttk.Frame(self, padding=12)
        body.grid(row=0, column=0, sticky="nsew")

        ttk.Label(body, text="Width").grid(row=0, column=0, sticky="w", pady=(0, 8))
        width_entry = ttk.Entry(body, textvariable=self.width_var, width=12)
        width_entry.grid(row=0, column=1, sticky="ew", pady=(0, 8))

        ttk.Label(body, text="Height").grid(row=1, column=0, sticky="w", pady=(0, 8))
        height_entry = ttk.Entry(body, textvariable=self.height_var, width=12)
        height_entry.grid(row=1, column=1, sticky="ew", pady=(0, 8))

        keep_aspect = ttk.Checkbutton(
            body,
            text="Keep Aspect Ratio",
            variable=self.keep_aspect_var,
        )
        keep_aspect.grid(row=2, column=0, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Label(body, textvariable=self.preview_var).grid(
            row=3,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 10),
        )

        button_row = ttk.Frame(body)
        button_row.grid(row=4, column=0, columnspan=2, sticky="e")
        ttk.Button(button_row, text="Cancel", command=self._cancel).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(button_row, text="Apply", command=self._apply).grid(row=0, column=1)

        width_entry.bind("<KeyRelease>", self._handle_width_change)
        height_entry.bind("<KeyRelease>", self._handle_height_change)
        self.bind("<Return>", self._apply)
        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.grab_set()
        width_entry.focus_set()

    @classmethod
    def show(
        cls,
        parent: tk.Misc,
        initial_width: int,
        initial_height: int,
    ) -> tuple[int, int] | None:
        dialog = cls(parent, initial_width, initial_height)
        dialog.wait_window()
        return dialog.result

    def _handle_width_change(self, _event: tk.Event) -> None:
        if self._is_updating:
            return
        self._sync_dimensions(changed_field="width")

    def _handle_height_change(self, _event: tk.Event) -> None:
        if self._is_updating:
            return
        self._sync_dimensions(changed_field="height")

    def _sync_dimensions(self, changed_field: str) -> None:
        width = self._parse_positive_int(self.width_var.get())
        height = self._parse_positive_int(self.height_var.get())

        if self.keep_aspect_var.get():
            self._is_updating = True
            if changed_field == "width" and width is not None and self._aspect_ratio > 0:
                synced_height = max(1, int(round(width / self._aspect_ratio)))
                self.height_var.set(str(synced_height))
                height = synced_height
            elif changed_field == "height" and height is not None and self._aspect_ratio > 0:
                synced_width = max(1, int(round(height * self._aspect_ratio)))
                self.width_var.set(str(synced_width))
                width = synced_width
            self._is_updating = False

        if width is not None and height is not None:
            self.preview_var.set(f"Preview: {width} x {height}")
        else:
            self.preview_var.set("Preview: enter valid positive dimensions")

    def _apply(self, _event: tk.Event | None = None) -> None:
        width = self._parse_positive_int(self.width_var.get())
        height = self._parse_positive_int(self.height_var.get())
        if width is None or height is None:
            show_error_dialog(self, "Invalid Resize Values", "Width and height must be positive integers.")
            return

        self.result = (width, height)
        self.destroy()

    def _cancel(self, _event: tk.Event | None = None) -> None:
        self.result = None
        self.destroy()

    @staticmethod
    def _parse_positive_int(value: str) -> int | None:
        try:
            parsed = int(value)
        except ValueError:
            return None
        return parsed if parsed > 0 else None


class PreviewSliderDialog(tk.Toplevel):
    """Modal slider dialog with debounced preview, apply, and cancel callbacks."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        label: str,
        from_value: float,
        to_value: float,
        resolution: float,
        initial_value: float,
        formatter: Callable[[float], str],
        on_preview: Callable[[float], None],
        on_apply: Callable[[float], None],
        on_cancel: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)

        self._formatter = formatter
        self._on_preview = on_preview
        self._on_apply = on_apply
        self._on_cancel = on_cancel
        self._preview_after_id: str | None = None
        self._result_applied = False

        self.value_var = tk.DoubleVar(value=initial_value)
        self.display_var = tk.StringVar(value=self._formatter(initial_value))

        body = ttk.Frame(self, padding=12)
        body.grid(row=0, column=0, sticky="nsew")

        ttk.Label(body, text=label).grid(row=0, column=0, sticky="w")
        ttk.Label(body, textvariable=self.display_var).grid(row=0, column=1, sticky="e", padx=(12, 0))

        slider = tk.Scale(
            body,
            from_=from_value,
            to=to_value,
            resolution=resolution,
            orient="horizontal",
            variable=self.value_var,
            length=320,
            showvalue=False,
            command=self._handle_slider_change,
        )
        slider.grid(row=1, column=0, columnspan=2, pady=(8, 10))

        button_row = ttk.Frame(body)
        button_row.grid(row=2, column=0, columnspan=2, sticky="e")
        ttk.Button(button_row, text="Cancel", command=self._cancel).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(button_row, text="Apply", command=self._apply).grid(row=0, column=1)

        self.bind("<Return>", self._apply)
        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.grab_set()
        slider.focus_set()
        self._schedule_preview()

    @classmethod
    def show(
        cls,
        parent: tk.Misc,
        title: str,
        label: str,
        from_value: float,
        to_value: float,
        resolution: float,
        initial_value: float,
        formatter: Callable[[float], str],
        on_preview: Callable[[float], None],
        on_apply: Callable[[float], None],
        on_cancel: Callable[[], None],
    ) -> None:
        dialog = cls(
            parent=parent,
            title=title,
            label=label,
            from_value=from_value,
            to_value=to_value,
            resolution=resolution,
            initial_value=initial_value,
            formatter=formatter,
            on_preview=on_preview,
            on_apply=on_apply,
            on_cancel=on_cancel,
        )
        dialog.wait_window()

    def _handle_slider_change(self, _value: str) -> None:
        current_value = self.value_var.get()
        self.display_var.set(self._formatter(current_value))
        self._schedule_preview()

    def _schedule_preview(self) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
        self._preview_after_id = self.after(40, self._run_preview)

    def _run_preview(self) -> None:
        self._preview_after_id = None
        self._on_preview(self.value_var.get())

    def _apply(self, _event: tk.Event | None = None) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
            self._preview_after_id = None
        value = self.value_var.get()
        self._on_apply(value)
        self._result_applied = True
        self.destroy()

    def _cancel(self, _event: tk.Event | None = None) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
            self._preview_after_id = None
        if not self._result_applied:
            self._on_cancel()
        self.destroy()


class OptionSelectionDialog(tk.Toplevel):
    """Modal option selector used for preset-based operations."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        label: str,
        options: list[str],
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)

        self.result: str | None = None
        self.option_var = tk.StringVar(value=options[0] if options else "")

        body = ttk.Frame(self, padding=12)
        body.grid(row=0, column=0, sticky="nsew")

        ttk.Label(body, text=label).grid(row=0, column=0, sticky="w", pady=(0, 8))
        combo = ttk.Combobox(
            body,
            textvariable=self.option_var,
            values=options,
            state="readonly",
            width=18,
        )
        combo.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        if options:
            combo.current(0)

        button_row = ttk.Frame(body)
        button_row.grid(row=2, column=0, sticky="e")
        ttk.Button(button_row, text="Cancel", command=self._cancel).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(button_row, text="Apply", command=self._apply).grid(row=0, column=1)

        self.bind("<Return>", self._apply)
        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.grab_set()
        combo.focus_set()

    @classmethod
    def show(
        cls,
        parent: tk.Misc,
        title: str,
        label: str,
        options: list[str],
    ) -> str | None:
        dialog = cls(parent=parent, title=title, label=label, options=options)
        dialog.wait_window()
        return dialog.result

    def _apply(self, _event: tk.Event | None = None) -> None:
        self.result = self.option_var.get()
        self.destroy()

    def _cancel(self, _event: tk.Event | None = None) -> None:
        self.result = None
        self.destroy()


class DualPreviewSliderDialog(tk.Toplevel):
    """Modal dual-slider dialog with shared live preview and apply/cancel callbacks."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        first_label: str,
        second_label: str,
        from_value: int,
        to_value: int,
        initial_first: int,
        initial_second: int,
        formatter: Callable[[int, int], str],
        on_preview: Callable[[int, int], None],
        on_apply: Callable[[int, int], None],
        on_cancel: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)

        self._formatter = formatter
        self._on_preview = on_preview
        self._on_apply = on_apply
        self._on_cancel = on_cancel
        self._preview_after_id: str | None = None
        self._result_applied = False

        self.first_var = tk.IntVar(value=initial_first)
        self.second_var = tk.IntVar(value=initial_second)
        self.display_var = tk.StringVar(value=self._formatter(initial_first, initial_second))

        body = ttk.Frame(self, padding=12)
        body.grid(row=0, column=0, sticky="nsew")

        ttk.Label(body, textvariable=self.display_var).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(body, text=first_label).grid(row=1, column=0, sticky="w", pady=(8, 2))
        first_scale = tk.Scale(
            body,
            from_=from_value,
            to=to_value,
            resolution=1,
            orient="horizontal",
            variable=self.first_var,
            length=320,
            showvalue=False,
            command=self._handle_slider_change,
        )
        first_scale.grid(row=2, column=0, columnspan=2)

        ttk.Label(body, text=second_label).grid(row=3, column=0, sticky="w", pady=(8, 2))
        second_scale = tk.Scale(
            body,
            from_=from_value,
            to=to_value,
            resolution=1,
            orient="horizontal",
            variable=self.second_var,
            length=320,
            showvalue=False,
            command=self._handle_slider_change,
        )
        second_scale.grid(row=4, column=0, columnspan=2, pady=(0, 10))

        button_row = ttk.Frame(body)
        button_row.grid(row=5, column=0, columnspan=2, sticky="e")
        ttk.Button(button_row, text="Cancel", command=self._cancel).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(button_row, text="Apply", command=self._apply).grid(row=0, column=1)

        self.bind("<Return>", self._apply)
        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.grab_set()
        first_scale.focus_set()
        self._schedule_preview()

    @classmethod
    def show(
        cls,
        parent: tk.Misc,
        title: str,
        first_label: str,
        second_label: str,
        from_value: int,
        to_value: int,
        initial_first: int,
        initial_second: int,
        formatter: Callable[[int, int], str],
        on_preview: Callable[[int, int], None],
        on_apply: Callable[[int, int], None],
        on_cancel: Callable[[], None],
    ) -> None:
        dialog = cls(
            parent=parent,
            title=title,
            first_label=first_label,
            second_label=second_label,
            from_value=from_value,
            to_value=to_value,
            initial_first=initial_first,
            initial_second=initial_second,
            formatter=formatter,
            on_preview=on_preview,
            on_apply=on_apply,
            on_cancel=on_cancel,
        )
        dialog.wait_window()

    def _handle_slider_change(self, _value: str) -> None:
        first = self.first_var.get()
        second = self.second_var.get()
        self.display_var.set(self._formatter(first, second))
        self._schedule_preview()

    def _schedule_preview(self) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
        self._preview_after_id = self.after(40, self._run_preview)

    def _run_preview(self) -> None:
        self._preview_after_id = None
        self._on_preview(self.first_var.get(), self.second_var.get())

    def _apply(self, _event: tk.Event | None = None) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
            self._preview_after_id = None
        self._on_apply(self.first_var.get(), self.second_var.get())
        self._result_applied = True
        self.destroy()

    def _cancel(self, _event: tk.Event | None = None) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
            self._preview_after_id = None
        if not self._result_applied:
            self._on_cancel()
        self.destroy()


class MixedPreviewSliderDialog(tk.Toplevel):
    """Modal two-slider dialog where each slider can have independent ranges and resolution."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        first_label: str,
        second_label: str,
        first_from: float,
        first_to: float,
        first_resolution: float,
        second_from: float,
        second_to: float,
        second_resolution: float,
        initial_first: float,
        initial_second: float,
        formatter: Callable[[float, float], str],
        on_preview: Callable[[float, float], None],
        on_apply: Callable[[float, float], None],
        on_cancel: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)

        self._formatter = formatter
        self._on_preview = on_preview
        self._on_apply = on_apply
        self._on_cancel = on_cancel
        self._preview_after_id: str | None = None
        self._result_applied = False

        self.first_var = tk.DoubleVar(value=initial_first)
        self.second_var = tk.DoubleVar(value=initial_second)
        self.display_var = tk.StringVar(value=self._formatter(initial_first, initial_second))

        body = ttk.Frame(self, padding=12)
        body.grid(row=0, column=0, sticky="nsew")

        ttk.Label(body, textvariable=self.display_var).grid(row=0, column=0, columnspan=2, sticky="w")

        ttk.Label(body, text=first_label).grid(row=1, column=0, sticky="w", pady=(8, 2))
        first_scale = tk.Scale(
            body,
            from_=first_from,
            to=first_to,
            resolution=first_resolution,
            orient="horizontal",
            variable=self.first_var,
            length=320,
            showvalue=False,
            command=self._handle_slider_change,
        )
        first_scale.grid(row=2, column=0, columnspan=2)

        ttk.Label(body, text=second_label).grid(row=3, column=0, sticky="w", pady=(8, 2))
        second_scale = tk.Scale(
            body,
            from_=second_from,
            to=second_to,
            resolution=second_resolution,
            orient="horizontal",
            variable=self.second_var,
            length=320,
            showvalue=False,
            command=self._handle_slider_change,
        )
        second_scale.grid(row=4, column=0, columnspan=2, pady=(0, 10))

        button_row = ttk.Frame(body)
        button_row.grid(row=5, column=0, columnspan=2, sticky="e")
        ttk.Button(button_row, text="Cancel", command=self._cancel).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(button_row, text="Apply", command=self._apply).grid(row=0, column=1)

        self.bind("<Return>", self._apply)
        self.bind("<Escape>", self._cancel)
        self.protocol("WM_DELETE_WINDOW", self._cancel)

        self.grab_set()
        first_scale.focus_set()
        self._schedule_preview()

    @classmethod
    def show(
        cls,
        parent: tk.Misc,
        title: str,
        first_label: str,
        second_label: str,
        first_from: float,
        first_to: float,
        first_resolution: float,
        second_from: float,
        second_to: float,
        second_resolution: float,
        initial_first: float,
        initial_second: float,
        formatter: Callable[[float, float], str],
        on_preview: Callable[[float, float], None],
        on_apply: Callable[[float, float], None],
        on_cancel: Callable[[], None],
    ) -> None:
        dialog = cls(
            parent=parent,
            title=title,
            first_label=first_label,
            second_label=second_label,
            first_from=first_from,
            first_to=first_to,
            first_resolution=first_resolution,
            second_from=second_from,
            second_to=second_to,
            second_resolution=second_resolution,
            initial_first=initial_first,
            initial_second=initial_second,
            formatter=formatter,
            on_preview=on_preview,
            on_apply=on_apply,
            on_cancel=on_cancel,
        )
        dialog.wait_window()

    def _handle_slider_change(self, _value: str) -> None:
        first = self.first_var.get()
        second = self.second_var.get()
        self.display_var.set(self._formatter(first, second))
        self._schedule_preview()

    def _schedule_preview(self) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
        self._preview_after_id = self.after(40, self._run_preview)

    def _run_preview(self) -> None:
        self._preview_after_id = None
        self._on_preview(self.first_var.get(), self.second_var.get())

    def _apply(self, _event: tk.Event | None = None) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
            self._preview_after_id = None
        self._on_apply(self.first_var.get(), self.second_var.get())
        self._result_applied = True
        self.destroy()

    def _cancel(self, _event: tk.Event | None = None) -> None:
        if self._preview_after_id is not None:
            self.after_cancel(self._preview_after_id)
            self._preview_after_id = None
        if not self._result_applied:
            self._on_cancel()
        self.destroy()
