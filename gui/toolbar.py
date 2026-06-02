"""Toolbar and tool panel widgets."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import Callable

from utils.constants import FONT_SIZE_OPTIONS, STROKE_THICKNESS_OPTIONS


class TopToolbar:
    """Top toolbar containing action buttons and drawing controls."""

    def __init__(
        self,
        parent: tk.Misc,
        actions: list[str],
        color_var: tk.StringVar,
        thickness_var: tk.IntVar,
        font_size_var: tk.IntVar,
        on_action: Callable[[str], None],
    ) -> None:
        self.frame = ttk.Frame(parent, padding=(10, 8))
        self._on_action = on_action
        self._color_var = color_var
        self._action_buttons: dict[str, ttk.Button] = {}

        for column_index, action_name in enumerate(actions):
            button = ttk.Button(
                self.frame,
                text=action_name,
                command=lambda name=action_name: self._on_action(name),
            )
            button.grid(row=0, column=column_index, padx=(0, 6))
            self._action_buttons[action_name] = button

        control_offset = len(actions)

        ttk.Separator(self.frame, orient="vertical").grid(
            row=0,
            column=control_offset,
            sticky="ns",
            padx=8,
        )

        ttk.Label(self.frame, text="Color").grid(row=0, column=control_offset + 1, padx=(0, 4))
        self.color_swatch = tk.Label(
            self.frame,
            width=3,
            relief="solid",
            borderwidth=1,
            background=color_var.get(),
        )
        self.color_swatch.grid(row=0, column=control_offset + 2, padx=(0, 6))
        ttk.Button(
            self.frame,
            text="Pick",
            command=lambda: self._on_action("Color"),
        ).grid(row=0, column=control_offset + 3, padx=(0, 10))

        ttk.Label(self.frame, text="Thickness").grid(
            row=0,
            column=control_offset + 4,
            padx=(0, 4),
        )
        thickness_combo = ttk.Combobox(
            self.frame,
            textvariable=thickness_var,
            values=STROKE_THICKNESS_OPTIONS,
            width=5,
            state="readonly",
        )
        thickness_combo.grid(row=0, column=control_offset + 5, padx=(0, 10))
        thickness_combo.current(STROKE_THICKNESS_OPTIONS.index(thickness_var.get()))

        ttk.Label(self.frame, text="Font Size").grid(
            row=0,
            column=control_offset + 6,
            padx=(0, 4),
        )
        font_size_combo = ttk.Combobox(
            self.frame,
            textvariable=font_size_var,
            values=FONT_SIZE_OPTIONS,
            width=6,
            state="readonly",
        )
        font_size_combo.grid(row=0, column=control_offset + 7)
        font_size_combo.current(FONT_SIZE_OPTIONS.index(font_size_var.get()))

        self._color_var.trace_add("write", self._update_color_swatch)

    def _update_color_swatch(self, *_args: str) -> None:
        self.color_swatch.configure(background=self._color_var.get())

    def set_action_enabled(self, action_name: str, enabled: bool) -> None:
        """Enable or disable a toolbar action button."""
        button = self._action_buttons.get(action_name)
        if button is None:
            return
        button.configure(state="normal" if enabled else "disabled")


class LeftToolPanel:
    """Left-side vertical tool selection panel."""

    def __init__(
        self,
        parent: tk.Misc,
        items: list[str],
        active_tool_var: tk.StringVar,
        on_tool_selected: Callable[[str], None],
    ) -> None:
        self.frame = ttk.LabelFrame(parent, text="Tools", padding=10)
        self._active_tool_var = active_tool_var
        self._on_tool_selected = on_tool_selected

        for row_index, item_name in enumerate(items):
            button = ttk.Button(
                self.frame,
                text=item_name,
                width=16,
                command=lambda name=item_name: self._select_tool(name),
            )
            button.grid(row=row_index, column=0, sticky="ew", pady=4)

        ttk.Label(self.frame, text="Active Tool").grid(
            row=len(items),
            column=0,
            sticky="w",
            pady=(12, 2),
        )
        ttk.Label(self.frame, textvariable=self._active_tool_var).grid(
            row=len(items) + 1,
            column=0,
            sticky="w",
        )

    def _select_tool(self, tool_name: str) -> None:
        self._on_tool_selected(tool_name)
