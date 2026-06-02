"""Workspace canvas for displaying and interacting with images."""

from __future__ import annotations

from dataclasses import dataclass, field
import tkinter as tk
from tkinter import ttk
from typing import Callable

from core.drawing import draw_circle, draw_line, draw_pen_stroke, draw_rectangle
from utils.constants import CANVAS_BACKGROUND, CANVAS_PLACEHOLDER_TEXT
from utils.image_utils import CvImage, cv_to_tk, describe_array_shape, resize_for_display


Point = tuple[int, int]


@dataclass(slots=True)
class DragSession:
    """Tracks transient interaction state during a mouse-driven drawing action."""

    active: bool = False
    start_image: Point | None = None
    start_display: Point | None = None
    last_image: Point | None = None
    last_display: Point | None = None
    pen_points_image: list[Point] = field(default_factory=list)
    pen_points_display: list[Point] = field(default_factory=list)


class ImageWorkspace:
    """Center workspace used for image rendering and interactive drawing."""

    def __init__(
        self,
        parent: tk.Misc,
        get_preview_style: Callable[[], dict[str, int | float | tuple[int, int, int]]],
        on_shape_commit: Callable[[str, Point, Point], None],
        on_pen_commit: Callable[[list[Point]], None],
        on_text_request: Callable[[Point], None],
        on_cursor_update: Callable[[Point | None], None],
    ) -> None:
        self.frame = ttk.Frame(parent)
        self.frame.rowconfigure(0, weight=1)
        self.frame.columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(
            self.frame,
            background=CANVAS_BACKGROUND,
            highlightthickness=1,
            highlightbackground="#b7c0cc",
        )
        self.canvas.grid(row=0, column=0, sticky="nsew")

        self._get_preview_style = get_preview_style
        self._on_shape_commit = on_shape_commit
        self._on_pen_commit = on_pen_commit
        self._on_text_request = on_text_request
        self._on_cursor_update = on_cursor_update

        self.active_tool = "View"
        self.current_image: CvImage | None = None
        self.preview_image: CvImage | None = None
        self.display_image: CvImage | None = None
        self.drag_preview_image: CvImage | None = None
        self.photo_image: tk.PhotoImage | None = None

        self.image_offset_x = 0
        self.image_offset_y = 0
        self.display_width = 0
        self.display_height = 0
        self.image_width = 0
        self.image_height = 0
        self.scale_x = 1.0
        self.scale_y = 1.0

        self.drag_session = DragSession()

        self.canvas.bind("<Configure>", self._handle_configure)
        self.canvas.bind("<ButtonPress-1>", self._handle_button_press)
        self.canvas.bind("<B1-Motion>", self._handle_mouse_drag)
        self.canvas.bind("<ButtonRelease-1>", self._handle_button_release)
        self.canvas.bind("<Motion>", self._handle_mouse_move)
        self.canvas.bind("<Leave>", self._handle_mouse_leave)

        self._update_cursor()
        self._redraw()

    def set_active_tool(self, tool_name: str) -> None:
        """Update the workspace tool mode and cursor style."""
        self.active_tool = tool_name
        self.cancel_active_interaction()
        self._update_cursor()

    def render_image(self, image: CvImage) -> None:
        """Render the current full-resolution image into the workspace."""
        self.current_image = image
        self.preview_image = None
        self.drag_preview_image = None
        self._redraw()

    def show_preview_image(self, image: CvImage) -> None:
        """Render a temporary full-resolution preview without mutating the committed image."""
        self.preview_image = image
        self.drag_preview_image = None
        self._redraw()

    def clear_preview_image(self) -> None:
        """Clear a temporary preview image and restore the committed image display."""
        if self.preview_image is None and self.drag_preview_image is None:
            return
        self.preview_image = None
        self.drag_preview_image = None
        self._redraw()

    def refresh_image(self) -> None:
        """Refresh the image currently shown in the workspace."""
        self.drag_preview_image = None
        self._redraw()

    def clear_image(self) -> None:
        """Clear the workspace and restore the empty state."""
        self.current_image = None
        self.preview_image = None
        self.display_image = None
        self.drag_preview_image = None
        self.photo_image = None
        self.scale_x = 1.0
        self.scale_y = 1.0
        self._reset_drag_session()
        self._redraw()

    def cancel_active_interaction(self) -> bool:
        """Cancel an active drag interaction and restore the base display."""
        had_interaction = self.drag_session.active or self.drag_preview_image is not None
        self.drag_preview_image = None
        self._reset_drag_session()
        self._redraw()
        return had_interaction

    def _handle_configure(self, _event: tk.Event) -> None:
        self.drag_preview_image = None
        self._reset_drag_session()
        self._redraw()

    def _handle_button_press(self, event: tk.Event) -> None:
        if self.current_image is None:
            return

        display_point = self._canvas_to_display_point(event.x, event.y, clamp=False)
        image_point = self._canvas_to_image_point(event.x, event.y, clamp=False)
        if display_point is None or image_point is None:
            return

        if self.active_tool == "Text":
            self._on_text_request(image_point)
            return

        if self.active_tool not in {"Line", "Rectangle", "Circle", "Pen", "Crop"}:
            return

        self.drag_session = DragSession(
            active=True,
            start_image=image_point,
            start_display=display_point,
            last_image=image_point,
            last_display=display_point,
            pen_points_image=[image_point] if self.active_tool == "Pen" else [],
            pen_points_display=[display_point] if self.active_tool == "Pen" else [],
        )

        if self.active_tool == "Pen" and self.display_image is not None:
            self.drag_preview_image = self.display_image.copy()

    def _handle_mouse_drag(self, event: tk.Event) -> None:
        if not self.drag_session.active or self.current_image is None or self.display_image is None:
            return

        display_point = self._canvas_to_display_point(event.x, event.y, clamp=True)
        image_point = self._canvas_to_image_point(event.x, event.y, clamp=True)
        if display_point is None or image_point is None:
            return

        self._on_cursor_update(image_point)

        if self.active_tool in {"Line", "Rectangle", "Circle", "Crop"}:
            self._render_shape_preview(display_point)
            self.drag_session.last_display = display_point
            self.drag_session.last_image = image_point
            return

        if self.active_tool == "Pen":
            self._render_pen_preview(display_point, image_point)

    def _handle_button_release(self, event: tk.Event) -> None:
        if not self.drag_session.active:
            return

        if self.active_tool in {"Line", "Rectangle", "Circle", "Crop"}:
            end_point = self._canvas_to_image_point(event.x, event.y, clamp=True)
            if end_point is not None and self.drag_session.start_image is not None:
                self._on_shape_commit(self.active_tool, self.drag_session.start_image, end_point)

        elif self.active_tool == "Pen":
            final_point = self._canvas_to_image_point(event.x, event.y, clamp=True)
            if final_point is not None:
                self._append_pen_point(final_point)
            if self.drag_session.pen_points_image:
                self._on_pen_commit(self.drag_session.pen_points_image.copy())

        self._reset_drag_session()
        self.drag_preview_image = None
        self._redraw()

    def _handle_mouse_move(self, event: tk.Event) -> None:
        if self.current_image is None:
            self._on_cursor_update(None)
            return

        image_point = self._canvas_to_image_point(event.x, event.y, clamp=False)
        self._on_cursor_update(image_point)

    def _handle_mouse_leave(self, _event: tk.Event) -> None:
        self._on_cursor_update(None)

    def _render_shape_preview(self, current_display_point: Point) -> None:
        if self.display_image is None or self.drag_session.start_display is None:
            return

        preview_style = self._get_preview_style()
        color = preview_style["color"]
        thickness = preview_style["display_thickness"]
        base_image = self.display_image.copy()

        if self.active_tool == "Line":
            self.drag_preview_image = draw_line(
                base_image,
                self.drag_session.start_display,
                current_display_point,
                color,
                thickness,
            )
        elif self.active_tool in {"Rectangle", "Crop"}:
            self.drag_preview_image = draw_rectangle(
                base_image,
                self.drag_session.start_display,
                current_display_point,
                color,
                thickness,
            )
        elif self.active_tool == "Circle":
            self.drag_preview_image = draw_circle(
                base_image,
                self.drag_session.start_display,
                current_display_point,
                color,
                thickness,
            )

        if self.drag_preview_image is not None:
            self._present_image(self.drag_preview_image)

    def _render_pen_preview(self, display_point: Point, image_point: Point) -> None:
        if self.drag_preview_image is None or self.drag_session.last_display is None:
            return

        if display_point == self.drag_session.last_display:
            return

        preview_style = self._get_preview_style()
        color = preview_style["color"]
        thickness = preview_style["display_thickness"]

        self.drag_preview_image = draw_pen_stroke(
            self.drag_preview_image,
            [self.drag_session.last_display, display_point],
            color,
            thickness,
        )
        self.drag_session.last_display = display_point
        self.drag_session.last_image = image_point
        self.drag_session.pen_points_display.append(display_point)
        self._append_pen_point(image_point)
        self._present_image(self.drag_preview_image)

    def _append_pen_point(self, image_point: Point) -> None:
        if not self.drag_session.pen_points_image or self.drag_session.pen_points_image[-1] != image_point:
            self.drag_session.pen_points_image.append(image_point)

    def _reset_drag_session(self) -> None:
        self.drag_session = DragSession()

    def _redraw(self) -> None:
        self.canvas.delete("all")

        source_image = self.preview_image if self.preview_image is not None else self.current_image
        if source_image is None:
            self.display_image = None
            self._draw_placeholder()
            return

        available_width = max(self.canvas.winfo_width() - 40, 200)
        available_height = max(self.canvas.winfo_height() - 40, 200)
        resized_image, _scale = resize_for_display(
            source_image,
            available_width,
            available_height,
        )

        self.display_image = resized_image

        image_width, image_height, _channels = describe_array_shape(source_image)
        display_width, display_height, _display_channels = describe_array_shape(resized_image)
        if image_width is None or image_height is None or display_width is None or display_height is None:
            self._draw_placeholder()
            return

        self.image_width = image_width
        self.image_height = image_height
        self.display_width = display_width
        self.display_height = display_height
        self.scale_x = self.display_width / self.image_width if self.image_width else 1.0
        self.scale_y = self.display_height / self.image_height if self.image_height else 1.0

        image_to_present = self.drag_preview_image if self.drag_preview_image is not None else self.display_image
        self._present_image(image_to_present)

    def _present_image(self, image: CvImage) -> None:
        self.canvas.delete("all")

        canvas_width = max(self.canvas.winfo_width(), 400)
        canvas_height = max(self.canvas.winfo_height(), 300)
        self.image_offset_x = max((canvas_width - self.display_width) // 2, 0)
        self.image_offset_y = max((canvas_height - self.display_height) // 2, 0)

        self.photo_image = cv_to_tk(image)
        self.canvas.create_image(
            self.image_offset_x,
            self.image_offset_y,
            image=self.photo_image,
            anchor="nw",
        )

    def _draw_placeholder(self) -> None:
        width = max(self.canvas.winfo_width(), 400)
        height = max(self.canvas.winfo_height(), 300)

        self.canvas.create_rectangle(
            20,
            20,
            width - 20,
            height - 20,
            outline="#ced5df",
            dash=(6, 4),
        )
        self.canvas.create_text(
            width / 2,
            height / 2,
            text=CANVAS_PLACEHOLDER_TEXT,
            fill="#52606d",
            font=("Segoe UI", 13),
            justify="center",
        )

    def _canvas_to_display_point(self, x: int, y: int, clamp: bool) -> Point | None:
        if self.display_image is None:
            return None

        local_x = x - self.image_offset_x
        local_y = y - self.image_offset_y

        if clamp:
            clamped_x = min(max(local_x, 0), max(self.display_width - 1, 0))
            clamped_y = min(max(local_y, 0), max(self.display_height - 1, 0))
            return clamped_x, clamped_y

        if 0 <= local_x < self.display_width and 0 <= local_y < self.display_height:
            return local_x, local_y
        return None

    def _canvas_to_image_point(self, x: int, y: int, clamp: bool) -> Point | None:
        display_point = self._canvas_to_display_point(x, y, clamp=clamp)
        if display_point is None or self.image_width <= 0 or self.image_height <= 0:
            return None

        display_x, display_y = display_point
        if self.display_width <= 1:
            image_x = 0
        else:
            image_x = int(round(display_x * (self.image_width - 1) / (self.display_width - 1)))

        if self.display_height <= 1:
            image_y = 0
        else:
            image_y = int(round(display_y * (self.image_height - 1) / (self.display_height - 1)))

        image_x = min(max(image_x, 0), self.image_width - 1)
        image_y = min(max(image_y, 0), self.image_height - 1)
        return image_x, image_y

    def _update_cursor(self) -> None:
        if self.active_tool in {"Line", "Rectangle", "Circle", "Pen", "Text", "Crop"}:
            self.canvas.configure(cursor="crosshair")
            return
        self.canvas.configure(cursor="arrow")
