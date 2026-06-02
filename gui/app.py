"""Main GUI application controller."""

from __future__ import annotations

import logging
import queue
from pathlib import Path
import threading
import tkinter as tk
from tkinter import colorchooser, filedialog, ttk
from datetime import datetime
from time import perf_counter
from typing import Callable

import numpy as np

from core.batch_processor import (
    BATCH_OPERATIONS,
    DETECTION_BATCH_OPERATIONS,
    BatchFileResult,
    BatchJobConfig,
    BatchProcessingError,
    BatchProcessor,
    BatchProgress,
    BatchReport,
)
from core.detection import DetectionError, detect_all, detect_eyes, detect_faces, detect_smiles
from core.drawing import draw_circle, draw_line, draw_pen_stroke, draw_rectangle, draw_text
from core.filters import (
    apply_adaptive_threshold,
    apply_edge_detection,
    apply_gaussian_blur,
    apply_grayscale,
    apply_histogram_equalization,
    apply_median_blur,
    apply_sharpen,
    apply_threshold,
    convert_to_hsv,
    convert_to_lab,
)
from core.transforms import (
    adjust_brightness,
    adjust_contrast,
    crop_image,
    flip_horizontal,
    flip_vertical,
    resize_image,
    rotate_left,
    rotate_right,
)
from core.webcam import (
    CameraReadError,
    CameraUnavailableError,
    RECORDING_MODES,
    RecordingError,
    ScreenshotError,
    WEBCAM_MODES,
    WebcamEngine,
    WebcamProcessingError,
)
from gui.canvas import ImageWorkspace
from gui.dialogs import (
    DualPreviewSliderDialog,
    MixedPreviewSliderDialog,
    OptionSelectionDialog,
    PreferencesDialog,
    PreviewSliderDialog,
    ResizeDialog,
    UnsavedChangesDialog,
    prompt_for_text,
    show_about_dialog,
    show_error_dialog,
    show_info_dialog,
    show_shortcuts_dialog,
)
from gui.toolbar import LeftToolPanel, TopToolbar
from utils.constants import (
    APP_NAME,
    APP_ICON_PATH,
    APP_VERSION,
    DEFAULT_FONT_SIZE,
    DEFAULT_STATUS_MESSAGE,
    DEFAULT_STROKE_COLOR,
    DEFAULT_STROKE_THICKNESS,
    DETECTION_MENU_ITEMS,
    EDIT_MENU_ITEMS,
    FILE_MENU_ITEMS,
    HELP_MENU_ITEMS,
    HISTORY_LIMIT,
    IMAGE_MENU_ITEMS,
    JPG_EXPORT_DIALOG_TYPES,
    OPEN_FILE_DIALOG_TYPES,
    OUTPUT_RECORDINGS_DIR,
    OUTPUT_SCREENSHOTS_DIR,
    PNG_EXPORT_DIALOG_TYPES,
    SAVE_FILE_DIALOG_TYPES,
    TOOL_PANEL_ITEMS,
    TOOLBAR_ACTIONS,
    WEBCAM_MENU_ITEMS,
    WINDOW_HEIGHT,
    WINDOW_MIN_HEIGHT,
    WINDOW_MIN_WIDTH,
    WINDOW_WIDTH,
)
from utils.settings_manager import SettingsError, SettingsManager
from utils.file_manager import (
    FileOperationError,
    ImageDocument,
    ImageWriteError,
    UnsupportedImageFormatError,
    export_detection_report,
    export_image,
    open_image,
    save_image,
    save_image_as,
)
from utils.image_utils import (
    CvImage,
    ImageMetadata,
    build_empty_metadata,
    build_session_metadata,
    cv_to_tk,
    format_file_size,
    resize_for_display,
)

LOGGER = logging.getLogger(__name__)

Point = tuple[int, int]


class ImageToolkitProApp:
    """Coordinates the top-level desktop application shell."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.settings_manager = SettingsManager()
        self.selected_color = DEFAULT_STROKE_COLOR
        self.stroke_thickness = DEFAULT_STROKE_THICKNESS
        self.font_size = DEFAULT_FONT_SIZE
        self.active_tool = "View"

        self.current_image: CvImage | None = None
        self.preview_image: CvImage | None = None
        self.display_image: CvImage | None = None
        self.current_file_path: Path | None = None
        self.current_metadata: ImageMetadata = build_empty_metadata()
        self.undo_stack: list[CvImage] = []
        self.redo_stack: list[CvImage] = []
        self.undo_detection_reports: list[dict[str, object]] = []
        self.redo_detection_reports: list[dict[str, object]] = []
        self.is_modified = False
        self.last_action = DEFAULT_STATUS_MESSAGE
        self._saved_image_snapshot: CvImage | None = None
        self.detection_stats = self._empty_detection_stats()
        self.detection_report = self._empty_detection_report()
        self.webcam_engine = WebcamEngine()
        self.webcam_window: tk.Toplevel | None = None
        self.webcam_label: ttk.Label | None = None
        self.webcam_stats_label: ttk.Label | None = None
        self.webcam_photo: tk.PhotoImage | None = None
        self.webcam_after_id: str | None = None
        self.webcam_mode_var = tk.StringVar(value=self.webcam_engine.mode)
        self.webcam_stats_var = tk.StringVar(value="Mode: Normal | FPS: 0.0 | Avg FPS: 0.0 | Faces: 0 | Eyes: 0 | Smiles: 0")
        self.webcam_recording_mode_var = tk.StringVar(value=RECORDING_MODES[0])
        self.webcam_recording_status_var = tk.StringVar(value="REC: off | Duration: 00:00 | Frames: 0 | Avg Rec FPS: 0.0")
        self.webcam_detection_stats = self._empty_detection_stats()
        self.webcam_recording_button: ttk.Button | None = None
        self.webcam_stop_recording_button: ttk.Button | None = None
        self.batch_processor = BatchProcessor()
        self.batch_window: tk.Toplevel | None = None
        self.batch_thread: threading.Thread | None = None
        self.batch_cancel_event = threading.Event()
        self.batch_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.batch_after_id: str | None = None
        self.batch_input_var = tk.StringVar(value="")
        self.batch_output_var = tk.StringVar(value="")
        self.batch_operation_var = tk.StringVar(value=BATCH_OPERATIONS[0])
        self.batch_resize_width_var = tk.StringVar(value="800")
        self.batch_resize_height_var = tk.StringVar(value="600")
        self.batch_kernel_var = tk.StringVar(value="5")
        self.batch_sharpen_var = tk.StringVar(value="Medium")
        self.batch_edge_low_var = tk.StringVar(value="50")
        self.batch_edge_high_var = tk.StringVar(value="150")
        self.batch_progress_var = tk.DoubleVar(value=0.0)
        self.batch_current_file_var = tk.StringVar(value="Current File: -")
        self.batch_completed_var = tk.StringVar(value="Completed: 0")
        self.batch_remaining_var = tk.StringVar(value="Remaining: 0")
        self.batch_percent_var = tk.StringVar(value="Percent: 0.0%")
        self.batch_elapsed_var = tk.StringVar(value="Elapsed: 00:00")
        self.batch_eta_var = tk.StringVar(value="Estimated Remaining: 00:00")
        self.batch_start_button: ttk.Button | None = None
        self.batch_cancel_button: ttk.Button | None = None
        self.batch_param_frame: ttk.LabelFrame | None = None
        self.batch_log_text: tk.Text | None = None

        self._status_message = DEFAULT_STATUS_MESSAGE
        self._cursor_message = "Cursor: -"
        self._webcam_message = "Webcam: stopped"
        self._menus: dict[str, tk.Menu] = {}
        self._menu_indexes: dict[tuple[str, str], int] = {}
        self._recent_files_menu: tk.Menu | None = None

        self.status_var = tk.StringVar(value="")
        self.tool_var = tk.StringVar(value=self.active_tool)
        self.color_var = tk.StringVar(value=self.selected_color)
        self.thickness_var = tk.IntVar(value=self.stroke_thickness)
        self.font_size_var = tk.IntVar(value=self.font_size)

        self.metadata_vars = {
            "Filename": tk.StringVar(value="-"),
            "Width": tk.StringVar(value="-"),
            "Height": tk.StringVar(value="-"),
            "Channels": tk.StringVar(value="-"),
            "Format": tk.StringVar(value="-"),
            "File Size": tk.StringVar(value="-"),
        }
        self.detection_vars = {
            "Faces Detected": tk.StringVar(value="0"),
            "Eyes Detected": tk.StringVar(value="0"),
            "Smiles Detected": tk.StringVar(value="0"),
            "Last Detection": tk.StringVar(value="-"),
            "Detection Time": tk.StringVar(value="-"),
            "Runtime (ms)": tk.StringVar(value="-"),
            "Detection Count": tk.StringVar(value="0"),
            "Resolution": tk.StringVar(value="-"),
            "Faces / MP": tk.StringVar(value="0.00"),
        }

        self._configure_window()
        self._configure_style()
        self._create_menu_bar()
        self._create_layout()
        self._reset_metadata_panel()
        self.workspace.set_active_tool(self.active_tool)
        self._bind_shortcuts()
        self._sync_display_image()
        self._update_history_controls()
        self._update_window_title()
        self._refresh_status_bar()

        LOGGER.info("%s initialized", APP_NAME)

    def _configure_window(self) -> None:
        self.root.title(f"{APP_NAME} {APP_VERSION}")
        if APP_ICON_PATH.exists():
            try:
                self.root.iconbitmap(str(APP_ICON_PATH))
            except tk.TclError:
                LOGGER.warning("Unable to apply application icon: %s", APP_ICON_PATH)
        session_geometry = self.settings_manager.settings.session.window_geometry
        self.root.geometry(session_geometry or f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.root.minsize(WINDOW_MIN_WIDTH, WINDOW_MIN_HEIGHT)
        self.root.rowconfigure(1, weight=1)
        self.root.columnconfigure(0, weight=1)
        self.root.protocol("WM_DELETE_WINDOW", self._handle_app_close)

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        self._apply_theme_preference(self.settings_manager.settings.preferences.theme_preference)

    def _apply_theme_preference(self, theme_preference: str) -> None:
        style = ttk.Style(self.root)
        if theme_preference == "Dark":
            self.root.configure(bg="#202124")
            style.configure(".", background="#2b2f33", foreground="#f2f4f8", fieldbackground="#202124")
            style.configure("TLabel", background="#2b2f33", foreground="#f2f4f8")
            style.configure("TFrame", background="#2b2f33")
            style.configure("TLabelframe", background="#2b2f33", foreground="#f2f4f8")
            style.configure("TLabelframe.Label", background="#2b2f33", foreground="#f2f4f8")
            style.configure("TButton", background="#3b4046", foreground="#f2f4f8")
        else:
            self.root.configure(bg="#f4f6f8")
            style.configure(".", background="#f4f6f8", foreground="#1f2933", fieldbackground="#ffffff")
            style.configure("TLabel", background="#f4f6f8", foreground="#1f2933")
            style.configure("TFrame", background="#f4f6f8")
            style.configure("TLabelframe", background="#f4f6f8", foreground="#1f2933")
            style.configure("TLabelframe.Label", background="#f4f6f8", foreground="#1f2933")

    def _create_menu_bar(self) -> None:
        menu_bar = tk.Menu(self.root)

        self._add_menu(menu_bar, "File", FILE_MENU_ITEMS)
        self._add_menu(menu_bar, "Edit", EDIT_MENU_ITEMS)
        self._add_menu(menu_bar, "Image", IMAGE_MENU_ITEMS)
        self._add_menu(menu_bar, "Detection", DETECTION_MENU_ITEMS)
        self._add_menu(menu_bar, "Webcam", WEBCAM_MENU_ITEMS)

        batch_menu = tk.Menu(menu_bar, tearoff=False)
        batch_menu.add_command(
            label="Batch Processing",
            command=self._open_batch_processing_dialog,
        )
        menu_bar.add_cascade(label="Batch", menu=batch_menu)

        help_menu = tk.Menu(menu_bar, tearoff=False)
        for item in HELP_MENU_ITEMS:
            if item == "About":
                help_menu.add_command(label=item, command=lambda: show_about_dialog(self.root))
            elif item == "Keyboard Shortcuts":
                help_menu.add_command(label=item, command=lambda: show_shortcuts_dialog(self.root))
            else:
                help_menu.add_command(
                    label=item,
                    command=lambda menu_item=item: self._show_unsupported_action(menu_item),
                )
        menu_bar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menu_bar)

    def _add_menu(self, menu_bar: tk.Menu, label: str, items: list[str]) -> None:
        menu = tk.Menu(menu_bar, tearoff=False)
        self._menus[label] = menu
        for item in items:
            if label == "File" and item == "Exit":
                menu.add_command(label=item, command=self._handle_app_close)
                continue

            accelerator = ""
            if label == "File" and item == "Open":
                accelerator = "Ctrl+O"
            elif label == "File" and item == "Save":
                accelerator = "Ctrl+S"
            elif label == "File" and item == "Save As":
                accelerator = "Ctrl+Shift+S"
            elif label == "File" and item == "Close Image":
                accelerator = "Ctrl+W"
            elif label == "Edit" and item == "Undo":
                accelerator = "Ctrl+Z"
            elif label == "Edit" and item == "Redo":
                accelerator = "Ctrl+Y"

            menu.add_command(
                label=item,
                accelerator=accelerator,
                command=lambda menu_item=item: self._handle_menu_action(menu_item),
            )
            self._menu_indexes[(label, item)] = menu.index("end")
            if label == "File" and item == "Open":
                self._recent_files_menu = tk.Menu(menu, tearoff=False)
                menu.add_cascade(label="Open Recent", menu=self._recent_files_menu)
                self._refresh_recent_files_menu()
        menu_bar.add_cascade(label=label, menu=menu)

    def _bind_shortcuts(self) -> None:
        self.root.bind("<Control-o>", self._handle_open_shortcut)
        self.root.bind("<Control-s>", self._handle_save_shortcut)
        self.root.bind("<Control-Shift-S>", self._handle_save_as_shortcut)
        self.root.bind("<Control-Shift-s>", self._handle_save_as_shortcut)
        self.root.bind("<Control-W>", self._handle_close_image_shortcut)
        self.root.bind("<Control-w>", self._handle_close_image_shortcut)
        self.root.bind("<Control-e>", self._handle_default_export_shortcut)
        self.root.bind("<Control-z>", self._handle_undo_shortcut)
        self.root.bind("<Control-y>", self._handle_redo_shortcut)
        self.root.bind("<Escape>", self._handle_escape_shortcut)

    def _refresh_recent_files_menu(self) -> None:
        if self._recent_files_menu is None:
            return
        self._recent_files_menu.delete(0, "end")
        recent_files = self.settings_manager.settings.recent_files
        if not recent_files:
            self._recent_files_menu.add_command(label="No Recent Files", state="disabled")
            return
        for file_path in recent_files:
            self._recent_files_menu.add_command(
                label=Path(file_path).name,
                command=lambda selected_path=file_path: self._open_recent_file(selected_path),
            )
        self._recent_files_menu.add_separator()
        self._recent_files_menu.add_command(label="Clear Recent Files", command=self._clear_recent_files)

    def _handle_open_shortcut(self, _event: tk.Event) -> str:
        self._open_image()
        return "break"

    def _handle_save_shortcut(self, _event: tk.Event) -> str:
        self._save_current_image()
        return "break"

    def _handle_save_as_shortcut(self, _event: tk.Event) -> str:
        self._save_current_image_as()
        return "break"

    def _handle_close_image_shortcut(self, _event: tk.Event) -> str:
        self._close_current_image()
        return "break"

    def _handle_default_export_shortcut(self, _event: tk.Event) -> str:
        export_format = self.settings_manager.settings.preferences.default_export_format.lower()
        self._export_current_image(export_format)
        return "break"

    def _create_layout(self) -> None:
        self.top_toolbar = TopToolbar(
            self.root,
            actions=TOOLBAR_ACTIONS,
            color_var=self.color_var,
            thickness_var=self.thickness_var,
            font_size_var=self.font_size_var,
            on_action=self._handle_toolbar_action,
        )
        self.top_toolbar.frame.grid(row=0, column=0, sticky="ew")

        content = ttk.Frame(self.root, padding=(10, 8, 10, 8))
        content.grid(row=1, column=0, sticky="nsew")
        content.rowconfigure(0, weight=1)
        content.columnconfigure(1, weight=1)

        self.tool_panel = LeftToolPanel(
            content,
            items=TOOL_PANEL_ITEMS,
            active_tool_var=self.tool_var,
            on_tool_selected=self._handle_tool_selected,
        )
        self.tool_panel.frame.grid(row=0, column=0, sticky="nsw", padx=(0, 10))

        center_panel = ttk.Frame(content)
        center_panel.grid(row=0, column=1, sticky="nsew")
        center_panel.rowconfigure(0, weight=1)
        center_panel.columnconfigure(0, weight=1)

        self.workspace = ImageWorkspace(
            center_panel,
            get_preview_style=self._get_preview_style,
            on_shape_commit=self._handle_shape_commit,
            on_pen_commit=self._handle_pen_commit,
            on_text_request=self._handle_text_request,
            on_cursor_update=self._handle_cursor_update,
        )
        self.workspace.frame.grid(row=0, column=0, sticky="nsew")

        self.metadata_panel = self._build_metadata_panel(content)
        self.metadata_panel.grid(row=0, column=2, sticky="nse", padx=(10, 0))

        self.status_bar = ttk.Label(
            self.root,
            textvariable=self.status_var,
            anchor="w",
            padding=(10, 6),
            relief="sunken",
        )
        self.status_bar.grid(row=2, column=0, sticky="ew")

    def _build_metadata_panel(self, parent: ttk.Frame) -> ttk.LabelFrame:
        panel = ttk.LabelFrame(parent, text="Metadata", padding=10)
        for row_index, (label, value_var) in enumerate(self.metadata_vars.items()):
            ttk.Label(panel, text=f"{label}:").grid(
                row=row_index,
                column=0,
                sticky="w",
                padx=(0, 12),
                pady=4,
            )
            ttk.Label(panel, textvariable=value_var, width=24).grid(
                row=row_index,
                column=1,
                sticky="w",
                pady=4,
            )
        panel.columnconfigure(1, weight=1)

        separator_row = len(self.metadata_vars)
        ttk.Separator(panel, orient="horizontal").grid(
            row=separator_row,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=(10, 10),
        )
        ttk.Label(panel, text="Detection Summary").grid(
            row=separator_row + 1,
            column=0,
            columnspan=2,
            sticky="w",
            pady=(0, 6),
        )

        for offset, (label, value_var) in enumerate(self.detection_vars.items(), start=separator_row + 2):
            ttk.Label(panel, text=f"{label}:").grid(
                row=offset,
                column=0,
                sticky="w",
                padx=(0, 12),
                pady=3,
            )
            ttk.Label(panel, textvariable=value_var, width=24).grid(
                row=offset,
                column=1,
                sticky="w",
                pady=3,
            )
        return panel

    def _handle_toolbar_action(self, action_name: str) -> None:
        if action_name == "Open":
            self._open_image()
            return
        if action_name == "Save":
            self._save_current_image()
            return
        if action_name == "Undo":
            self._undo()
            return
        if action_name == "Redo":
            self._redo()
            return
        if action_name == "Color":
            self._choose_color()
            return

        self._show_unsupported_action(action_name)

    def _handle_menu_action(self, action_name: str) -> None:
        action_map = {
            "Open": self._open_image,
            "Save": self._save_current_image,
            "Save As": self._save_current_image_as,
            "Export PNG": lambda: self._export_current_image("png"),
            "Export JPG": lambda: self._export_current_image("jpg"),
            "Close Image": self._close_current_image,
            "Undo": self._undo,
            "Redo": self._redo,
            "Preferences": self._open_preferences_dialog,
            "Resize": self._open_resize_dialog,
            "Rotate Left": self._rotate_left,
            "Rotate Right": self._rotate_right,
            "Flip Horizontal": self._flip_horizontal,
            "Flip Vertical": self._flip_vertical,
            "Brightness": self._open_brightness_dialog,
            "Contrast": self._open_contrast_dialog,
            "Grayscale": self._apply_grayscale,
            "Gaussian Blur": self._open_gaussian_blur_dialog,
            "Median Blur": self._open_median_blur_dialog,
            "Sharpen": self._open_sharpen_dialog,
            "Edge Detection": self._open_edge_detection_dialog,
            "Binary Threshold": self._open_threshold_dialog,
            "Adaptive Threshold": self._open_adaptive_threshold_dialog,
            "Histogram Equalization": self._apply_histogram_equalization,
            "HSV Conversion": self._apply_hsv_conversion,
            "LAB Conversion": self._apply_lab_conversion,
            "Face Detection": self._run_face_detection,
            "Eye Detection": self._run_eye_detection,
            "Smile Detection": self._run_smile_detection,
            "Detect All": self._run_detect_all,
            "Export Detection Report": self._export_detection_report,
            "Start Webcam": self._start_webcam,
            "Stop Webcam": self._stop_webcam,
            "Capture Screenshot": self._capture_webcam_screenshot,
            "Start Recording": self._start_recording,
            "Stop Recording": self._stop_recording,
        }
        action_handler = action_map.get(action_name)
        if action_handler is not None:
            action_handler()
            return

        self._show_unsupported_action(action_name)

    def _handle_tool_selected(self, tool_name: str) -> None:
        self.active_tool = tool_name
        self.tool_var.set(tool_name)
        self.workspace.set_active_tool(tool_name)
        self.set_status(f"Active tool: {tool_name}")

    def _handle_undo_shortcut(self, _event: tk.Event) -> str:
        self._undo()
        return "break"

    def _handle_redo_shortcut(self, _event: tk.Event) -> str:
        self._redo()
        return "break"

    def _handle_escape_shortcut(self, _event: tk.Event) -> str:
        if self.workspace.cancel_active_interaction():
            self.set_status("Active selection canceled.")
        return "break"

    def _start_webcam(self) -> None:
        if self.webcam_engine.is_running:
            self.set_status("Webcam is already running.")
            return

        try:
            self.webcam_engine.set_mode(self.webcam_mode_var.get())
            self.webcam_engine.start_camera()
        except (CameraUnavailableError, WebcamProcessingError) as exc:
            self.show_error("Start Webcam Failed", str(exc))
            self.set_status("Webcam start failed.")
            return

        self._ensure_webcam_window()
        self.webcam_detection_stats = self._empty_detection_stats()
        self._update_webcam_stats_label(0.0, 0.0, self.webcam_engine.mode, self.webcam_detection_stats)
        self._webcam_message = "Webcam: starting..."
        self.set_status("Webcam started.")
        self._schedule_webcam_poll(initial=True)

    def _stop_webcam(self, update_status: bool = True) -> None:
        if self.webcam_after_id is not None:
            self.root.after_cancel(self.webcam_after_id)
            self.webcam_after_id = None

        if self.webcam_engine.is_recording():
            self._stop_recording(update_status=False)

        self.webcam_engine.stop_camera()
        self._webcam_message = "Webcam: stopped"

        if self.webcam_window is not None and self.webcam_window.winfo_exists():
            self.webcam_window.destroy()
        self.webcam_window = None
        self.webcam_label = None
        self.webcam_stats_label = None
        self.webcam_photo = None
        self.webcam_recording_button = None
        self.webcam_stop_recording_button = None
        self.webcam_detection_stats = self._empty_detection_stats()
        self._update_webcam_stats_label(0.0, 0.0, self.webcam_mode_var.get(), self.webcam_detection_stats)

        if update_status:
            self.set_status("Webcam stopped.")

    def _capture_webcam_screenshot(self) -> None:
        if not self.webcam_engine.is_running:
            self.show_error("Screenshot Unavailable", "Start the webcam before capturing a screenshot.")
            self.set_status("Webcam screenshot unavailable: webcam is not running.")
            return

        try:
            screenshot_path = self.webcam_engine.capture_screenshot(OUTPUT_SCREENSHOTS_DIR)
        except ScreenshotError as exc:
            self.show_error("Screenshot Failed", str(exc))
            self.set_status("Webcam screenshot failed.")
            return

        self.set_status(f"Webcam screenshot saved to {screenshot_path}.")

    def _start_recording(self) -> None:
        if not self.webcam_engine.is_running:
            self.show_error("Recording Unavailable", "Start the webcam before recording video.")
            self.set_status("Recording unavailable: webcam is not running.")
            return
        if self.webcam_engine.is_recording():
            self.set_status("Recording is already active.")
            return

        recording_mode = self.webcam_recording_mode_var.get()
        try:
            recording_path = self.webcam_engine.start_recording(OUTPUT_RECORDINGS_DIR, recording_mode)
        except RecordingError as exc:
            self.show_error("Recording Failed", str(exc))
            self.set_status("Recording failed to start.")
            return

        self._update_recording_controls()
        self._update_recording_status()
        self.set_status(f"Recording started: {recording_path}.")

    def _stop_recording(self, update_status: bool = True) -> None:
        if not self.webcam_engine.is_recording():
            if update_status:
                self.set_status("No active recording to stop.")
            return

        try:
            stats = self.webcam_engine.stop_recording()
        except RecordingError as exc:
            self.show_error("Stop Recording Failed", str(exc))
            self.set_status("Recording stop failed.")
            return

        self._update_recording_controls()
        self._update_recording_status(stats)
        if update_status:
            self.set_status(
                f"Recording saved to {stats.output_path}. "
                f"Duration: {self._format_duration(stats.duration_seconds)}, frames: {stats.frames_recorded}."
            )

    def _ensure_webcam_window(self) -> None:
        if self.webcam_window is not None and self.webcam_window.winfo_exists():
            return

        self.webcam_window = tk.Toplevel(self.root)
        self.webcam_window.title("Webcam Feed")
        self.webcam_window.geometry("880x700")
        self.webcam_window.minsize(480, 360)
        self.webcam_window.protocol("WM_DELETE_WINDOW", self._stop_webcam)

        container = ttk.Frame(self.webcam_window, padding=10)
        container.pack(fill="both", expand=True)

        top_row = ttk.Frame(container)
        top_row.pack(fill="x", pady=(0, 8))
        ttk.Label(top_row, text="Mode").pack(side="left")
        mode_combo = ttk.Combobox(
            top_row,
            textvariable=self.webcam_mode_var,
            values=list(WEBCAM_MODES),
            state="readonly",
            width=18,
        )
        mode_combo.pack(side="left", padx=(8, 12))
        mode_combo.bind("<<ComboboxSelected>>", self._handle_webcam_mode_selected)

        control_row = ttk.Frame(container)
        control_row.pack(fill="x", pady=(0, 8))
        ttk.Label(control_row, text="Recording").pack(side="left")
        recording_combo = ttk.Combobox(
            control_row,
            textvariable=self.webcam_recording_mode_var,
            values=list(RECORDING_MODES),
            state="readonly",
            width=18,
        )
        recording_combo.pack(side="left", padx=(8, 12))
        self.webcam_recording_button = ttk.Button(
            control_row,
            text="Start Recording",
            command=self._start_recording,
        )
        self.webcam_recording_button.pack(side="left", padx=(0, 6))
        self.webcam_stop_recording_button = ttk.Button(
            control_row,
            text="Stop Recording",
            command=self._stop_recording,
        )
        self.webcam_stop_recording_button.pack(side="left")
        ttk.Label(
            control_row,
            textvariable=self.webcam_recording_status_var,
            foreground="#b00020",
            padding=(12, 0, 0, 0),
        ).pack(side="left")

        self.webcam_label = ttk.Label(container, anchor="center")
        self.webcam_label.pack(fill="both", expand=True)

        self.webcam_stats_label = ttk.Label(
            container,
            textvariable=self.webcam_stats_var,
            anchor="w",
            padding=(0, 8, 0, 0),
        )
        self.webcam_stats_label.pack(fill="x")
        self._update_recording_controls()
        self._update_recording_status()

    def _schedule_webcam_poll(self, initial: bool = False) -> None:
        if self.webcam_after_id is not None:
            self.root.after_cancel(self.webcam_after_id)
        delay = 1 if initial else 15
        self.webcam_after_id = self.root.after(delay, self._poll_webcam_frame)

    def _poll_webcam_frame(self) -> None:
        self.webcam_after_id = None
        if not self.webcam_engine.is_running:
            return

        try:
            frame_result = self.webcam_engine.read_frame()
        except (CameraUnavailableError, CameraReadError) as exc:
            self.show_error("Webcam Error", str(exc))
            self._stop_webcam(update_status=False)
            self.set_status("Webcam stopped after an error.")
            return
        except WebcamProcessingError as exc:
            self.show_error("Live Detection Error", str(exc))
            self.webcam_mode_var.set("Normal")
            try:
                self.webcam_engine.set_mode("Normal")
            except WebcamProcessingError:
                pass
            self.webcam_detection_stats = self._empty_detection_stats()
            self._update_webcam_stats_label(0.0, 0.0, "Normal", self.webcam_detection_stats)
            self.set_status("Live detection was reset to Normal mode after an error.")
            self._schedule_webcam_poll()
            return

        try:
            recording_stats = self.webcam_engine.record_frame(
                detection_frame=frame_result.frame,
                detection_stats=frame_result.detection_stats,
            )
        except RecordingError as exc:
            self.show_error("Recording Error", str(exc))
            self._update_recording_controls()
            self._update_recording_status()
            self.set_status("Recording stopped after a write error.")
            recording_stats = self.webcam_engine.get_recording_stats()

        self._render_webcam_frame(frame_result.frame)
        self.webcam_detection_stats = frame_result.detection_stats.copy()
        self._update_webcam_stats_label(
            frame_result.metrics.current_fps,
            frame_result.metrics.average_fps,
            frame_result.mode,
            frame_result.detection_stats,
            recording_stats,
        )
        self._webcam_message = (
            f"Webcam {frame_result.mode} | FPS: {frame_result.metrics.current_fps:.1f} | "
            f"Avg FPS: {frame_result.metrics.average_fps:.1f} | "
            f"Faces: {frame_result.detection_stats['faces']} | "
            f"Eyes: {frame_result.detection_stats['eyes']} | "
            f"Smiles: {frame_result.detection_stats['smiles']}"
        )
        if recording_stats.is_recording:
            self._webcam_message += (
                f" | REC {self._format_duration(recording_stats.duration_seconds)} | "
                f"Frames: {recording_stats.frames_recorded}"
            )
        self._refresh_status_bar()
        self._schedule_webcam_poll()

    def _render_webcam_frame(self, frame: CvImage) -> None:
        if self.webcam_window is None or not self.webcam_window.winfo_exists():
            return
        if self.webcam_label is None:
            return

        label_width = max(self.webcam_label.winfo_width() - 20, 320)
        label_height = max(self.webcam_label.winfo_height() - 20, 240)
        display_frame, _scale = resize_for_display(frame, label_width, label_height)
        self.webcam_photo = cv_to_tk(display_frame)
        self.webcam_label.configure(image=self.webcam_photo)
        self.webcam_label.image = self.webcam_photo

    def _handle_webcam_mode_selected(self, _event: tk.Event | None = None) -> None:
        selected_mode = self.webcam_mode_var.get()
        try:
            self.webcam_engine.set_mode(selected_mode)
        except WebcamProcessingError as exc:
            self.show_error("Webcam Mode Error", str(exc))
            self.webcam_mode_var.set(self.webcam_engine.mode)
            return

        self.webcam_detection_stats = self._empty_detection_stats()
        self._update_webcam_stats_label(0.0, 0.0, selected_mode, self.webcam_detection_stats)
        if self.webcam_engine.is_running:
            self.set_status(f"Webcam mode changed to {selected_mode}.")

    def _update_webcam_stats_label(
        self,
        current_fps: float,
        average_fps: float,
        mode: str,
        detection_stats: dict[str, int],
        recording_stats: object | None = None,
    ) -> None:
        self.webcam_stats_var.set(
            f"Mode: {mode} | FPS: {current_fps:.1f} | Avg FPS: {average_fps:.1f} | "
            f"Faces: {detection_stats['faces']} | Eyes: {detection_stats['eyes']} | "
            f"Smiles: {detection_stats['smiles']}"
        )
        self._update_recording_status(recording_stats)

    def _update_recording_controls(self) -> None:
        is_recording = self.webcam_engine.is_recording()
        if self.webcam_recording_button is not None:
            self.webcam_recording_button.configure(state="disabled" if is_recording else "normal")
        if self.webcam_stop_recording_button is not None:
            self.webcam_stop_recording_button.configure(state="normal" if is_recording else "disabled")

    def _update_recording_status(self, recording_stats: object | None = None) -> None:
        stats = recording_stats if recording_stats is not None else self.webcam_engine.get_recording_stats()
        resolution = "-"
        if stats.resolution is not None:
            resolution = f"{stats.resolution[0]}x{stats.resolution[1]}"
        prefix = "REC: on" if stats.is_recording else "REC: off"
        self.webcam_recording_status_var.set(
            f"{prefix} | Duration: {self._format_duration(stats.duration_seconds)} | "
            f"Frames: {stats.frames_recorded} | Avg Rec FPS: {stats.average_fps:.1f} | "
            f"Resolution: {resolution} | Detections: {stats.detection_count}"
        )
        self._update_recording_controls()

    @staticmethod
    def _format_duration(duration_seconds: float) -> str:
        total_seconds = int(round(duration_seconds))
        minutes, seconds = divmod(total_seconds, 60)
        hours, minutes = divmod(minutes, 60)
        if hours:
            return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
        return f"{minutes:02d}:{seconds:02d}"

    def _handle_app_close(self) -> None:
        if not self._confirm_save_if_needed():
            self.set_status("Exit canceled.")
            return
        if self.batch_thread is not None and self.batch_thread.is_alive():
            self.batch_cancel_event.set()
        try:
            self.settings_manager.update_session(
                self.root.geometry(),
                self.current_file_path.parent if self.current_file_path is not None else None,
            )
        except SettingsError as exc:
            LOGGER.warning("Unable to persist session settings: %s", exc)
        self._stop_webcam(update_status=False)
        self.root.destroy()

    def _open_preferences_dialog(self) -> None:
        updated_preferences = PreferencesDialog.show(
            self.root,
            self.settings_manager.settings.preferences,
        )
        if updated_preferences is None:
            self.set_status("Preferences unchanged.")
            return

        try:
            self.settings_manager.update_preferences(
                default_export_format=updated_preferences.default_export_format,
                theme_preference=updated_preferences.theme_preference,
                recent_files_limit=updated_preferences.recent_files_limit,
            )
        except SettingsError as exc:
            self.show_error("Preferences Error", str(exc))
            self.set_status("Preferences were not saved.")
            return

        self._apply_theme_preference(self.settings_manager.settings.preferences.theme_preference)
        self._refresh_recent_files_menu()
        self.set_status("Preferences saved.")

    def _open_batch_processing_dialog(self) -> None:
        if self.batch_window is not None and self.batch_window.winfo_exists():
            self.batch_window.lift()
            return

        self.batch_window = tk.Toplevel(self.root)
        self.batch_window.title("Batch Processing")
        self.batch_window.geometry("820x680")
        self.batch_window.minsize(720, 560)
        self.batch_window.protocol("WM_DELETE_WINDOW", self._close_batch_window)

        container = ttk.Frame(self.batch_window, padding=12)
        container.pack(fill="both", expand=True)
        container.columnconfigure(1, weight=1)
        container.rowconfigure(4, weight=1)

        ttk.Label(container, text="Input Folder").grid(row=0, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(container, textvariable=self.batch_input_var).grid(row=0, column=1, sticky="ew", pady=(0, 8))
        ttk.Button(container, text="Browse", command=self._choose_batch_input_folder).grid(
            row=0,
            column=2,
            padx=(8, 0),
            pady=(0, 8),
        )

        ttk.Label(container, text="Output Folder").grid(row=1, column=0, sticky="w", pady=(0, 8))
        ttk.Entry(container, textvariable=self.batch_output_var).grid(row=1, column=1, sticky="ew", pady=(0, 8))
        ttk.Button(container, text="Browse", command=self._choose_batch_output_folder).grid(
            row=1,
            column=2,
            padx=(8, 0),
            pady=(0, 8),
        )

        ttk.Label(container, text="Operation").grid(row=2, column=0, sticky="w", pady=(0, 8))
        operation_combo = ttk.Combobox(
            container,
            textvariable=self.batch_operation_var,
            values=list(BATCH_OPERATIONS),
            state="readonly",
            width=24,
        )
        operation_combo.grid(row=2, column=1, sticky="w", pady=(0, 8))
        operation_combo.bind("<<ComboboxSelected>>", self._refresh_batch_parameter_controls)

        self.batch_param_frame = ttk.LabelFrame(container, text="Operation Parameters", padding=10)
        self.batch_param_frame.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(2, 10))
        self._refresh_batch_parameter_controls()

        progress_frame = ttk.LabelFrame(container, text="Progress", padding=10)
        progress_frame.grid(row=4, column=0, columnspan=3, sticky="nsew")
        progress_frame.columnconfigure(1, weight=1)
        progress_frame.rowconfigure(7, weight=1)

        ttk.Progressbar(
            progress_frame,
            variable=self.batch_progress_var,
            maximum=100,
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        ttk.Label(progress_frame, textvariable=self.batch_current_file_var).grid(row=1, column=0, columnspan=2, sticky="w")
        ttk.Label(progress_frame, textvariable=self.batch_completed_var).grid(row=2, column=0, sticky="w")
        ttk.Label(progress_frame, textvariable=self.batch_remaining_var).grid(row=2, column=1, sticky="w")
        ttk.Label(progress_frame, textvariable=self.batch_percent_var).grid(row=3, column=0, sticky="w")
        ttk.Label(progress_frame, textvariable=self.batch_elapsed_var).grid(row=3, column=1, sticky="w")
        ttk.Label(progress_frame, textvariable=self.batch_eta_var).grid(row=4, column=0, columnspan=2, sticky="w")

        ttk.Label(progress_frame, text="Processing Log").grid(row=5, column=0, columnspan=2, sticky="w", pady=(10, 4))
        self.batch_log_text = tk.Text(progress_frame, height=10, wrap="none")
        self.batch_log_text.grid(row=6, column=0, columnspan=2, sticky="nsew")
        log_scrollbar = ttk.Scrollbar(progress_frame, orient="vertical", command=self.batch_log_text.yview)
        log_scrollbar.grid(row=6, column=2, sticky="ns")
        self.batch_log_text.configure(yscrollcommand=log_scrollbar.set)

        button_row = ttk.Frame(container)
        button_row.grid(row=5, column=0, columnspan=3, sticky="e", pady=(10, 0))
        self.batch_start_button = ttk.Button(button_row, text="Start Batch", command=self._start_batch_job)
        self.batch_start_button.grid(row=0, column=0, padx=(0, 6))
        self.batch_cancel_button = ttk.Button(button_row, text="Cancel", command=self._cancel_batch_job)
        self.batch_cancel_button.grid(row=0, column=1, padx=(0, 6))
        ttk.Button(button_row, text="Close", command=self._close_batch_window).grid(row=0, column=2)

        self._set_batch_running(False)
        self._reset_batch_progress()

    def _close_batch_window(self) -> None:
        if self.batch_thread is not None and self.batch_thread.is_alive():
            self.batch_cancel_event.set()
            self.set_status("Batch cancellation requested before closing.")
            return
        if self.batch_after_id is not None:
            self.root.after_cancel(self.batch_after_id)
            self.batch_after_id = None
        if self.batch_window is not None and self.batch_window.winfo_exists():
            self.batch_window.destroy()
        self.batch_window = None
        self.batch_param_frame = None
        self.batch_log_text = None
        self.batch_start_button = None
        self.batch_cancel_button = None

    def _choose_batch_input_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Batch Input Folder")
        if folder:
            self.batch_input_var.set(folder)

    def _choose_batch_output_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Batch Output Folder")
        if folder:
            self.batch_output_var.set(folder)

    def _refresh_batch_parameter_controls(self, _event: tk.Event | None = None) -> None:
        if self.batch_param_frame is None:
            return
        for child in self.batch_param_frame.winfo_children():
            child.destroy()

        operation = self.batch_operation_var.get()
        if operation == "Resize":
            ttk.Label(self.batch_param_frame, text="Width").grid(row=0, column=0, sticky="w", padx=(0, 8))
            ttk.Entry(self.batch_param_frame, textvariable=self.batch_resize_width_var, width=10).grid(row=0, column=1, sticky="w")
            ttk.Label(self.batch_param_frame, text="Height").grid(row=0, column=2, sticky="w", padx=(16, 8))
            ttk.Entry(self.batch_param_frame, textvariable=self.batch_resize_height_var, width=10).grid(row=0, column=3, sticky="w")
        elif operation in {"Gaussian Blur", "Median Blur"}:
            ttk.Label(self.batch_param_frame, text="Kernel Size").grid(row=0, column=0, sticky="w", padx=(0, 8))
            ttk.Combobox(
                self.batch_param_frame,
                textvariable=self.batch_kernel_var,
                values=["3", "5", "7", "9", "11", "13", "15"],
                state="readonly",
                width=8,
            ).grid(row=0, column=1, sticky="w")
        elif operation == "Sharpen":
            ttk.Label(self.batch_param_frame, text="Strength").grid(row=0, column=0, sticky="w", padx=(0, 8))
            ttk.Combobox(
                self.batch_param_frame,
                textvariable=self.batch_sharpen_var,
                values=["Light", "Medium", "Strong"],
                state="readonly",
                width=12,
            ).grid(row=0, column=1, sticky="w")
        elif operation == "Edge Detection":
            ttk.Label(self.batch_param_frame, text="Low Threshold").grid(row=0, column=0, sticky="w", padx=(0, 8))
            ttk.Entry(self.batch_param_frame, textvariable=self.batch_edge_low_var, width=10).grid(row=0, column=1, sticky="w")
            ttk.Label(self.batch_param_frame, text="High Threshold").grid(row=0, column=2, sticky="w", padx=(16, 8))
            ttk.Entry(self.batch_param_frame, textvariable=self.batch_edge_high_var, width=10).grid(row=0, column=3, sticky="w")
        elif operation in DETECTION_BATCH_OPERATIONS:
            ttk.Label(
                self.batch_param_frame,
                text="No parameters required. Annotated images and detection reports will be generated.",
            ).grid(row=0, column=0, sticky="w")
        else:
            ttk.Label(self.batch_param_frame, text="No parameters required.").grid(row=0, column=0, sticky="w")

    def _start_batch_job(self) -> None:
        if self.batch_thread is not None and self.batch_thread.is_alive():
            self.set_status("Batch processing is already running.")
            return

        try:
            config = self._collect_batch_config()
        except (BatchProcessingError, ValueError) as exc:
            self.show_error("Batch Configuration Error", str(exc))
            self.set_status("Batch configuration failed.")
            return

        self.batch_cancel_event.clear()
        self.batch_queue = queue.Queue()
        self._clear_batch_log()
        self._reset_batch_progress()
        self._set_batch_running(True)
        self.set_status("Batch processing started.")

        self.batch_thread = threading.Thread(
            target=self._run_batch_job,
            args=(config,),
            daemon=True,
        )
        self.batch_thread.start()
        self._schedule_batch_queue_poll()

    def _collect_batch_config(self) -> BatchJobConfig:
        input_folder = self.batch_input_var.get().strip()
        output_folder = self.batch_output_var.get().strip()
        operation = self.batch_operation_var.get()
        if not input_folder:
            raise BatchProcessingError("Select an input folder.")
        if not output_folder:
            raise BatchProcessingError("Select an output folder.")

        parameters: dict[str, int | str] = {}
        if operation == "Resize":
            parameters["width"] = self._parse_positive_int(self.batch_resize_width_var.get(), "Resize width")
            parameters["height"] = self._parse_positive_int(self.batch_resize_height_var.get(), "Resize height")
        elif operation in {"Gaussian Blur", "Median Blur"}:
            parameters["kernel_size"] = self._parse_positive_int(self.batch_kernel_var.get(), "Kernel size")
        elif operation == "Sharpen":
            parameters["strength"] = self.batch_sharpen_var.get()
        elif operation == "Edge Detection":
            parameters["low_threshold"] = self._parse_threshold_int(self.batch_edge_low_var.get(), "Low threshold")
            parameters["high_threshold"] = self._parse_threshold_int(self.batch_edge_high_var.get(), "High threshold")

        return BatchJobConfig(
            input_dir=Path(input_folder),
            output_dir=Path(output_folder),
            operation=operation,
            parameters=parameters,
        )

    def _run_batch_job(self, config: BatchJobConfig) -> None:
        try:
            report = self.batch_processor.process(
                config=config,
                on_progress=lambda progress: self.batch_queue.put(("progress", progress)),
                on_log=lambda result: self.batch_queue.put(("log", result)),
                should_cancel=self.batch_cancel_event.is_set,
            )
        except (BatchProcessingError, ValueError, OSError) as exc:
            self.batch_queue.put(("error", str(exc)))
            return
        self.batch_queue.put(("done", report))

    def _cancel_batch_job(self) -> None:
        if self.batch_thread is None or not self.batch_thread.is_alive():
            self.set_status("No active batch job to cancel.")
            return
        self.batch_cancel_event.set()
        self.set_status("Batch cancellation requested. Current file will finish safely.")

    def _schedule_batch_queue_poll(self) -> None:
        if self.batch_after_id is not None:
            self.root.after_cancel(self.batch_after_id)
        self.batch_after_id = self.root.after(100, self._poll_batch_queue)

    def _poll_batch_queue(self) -> None:
        self.batch_after_id = None
        terminal_message_received = False

        while True:
            try:
                message_type, payload = self.batch_queue.get_nowait()
            except queue.Empty:
                break

            if message_type == "progress":
                self._update_batch_progress(payload)
            elif message_type == "log":
                self._append_batch_log(payload)
            elif message_type == "done":
                self._finish_batch_job(payload)
                terminal_message_received = True
            elif message_type == "error":
                self.show_error("Batch Processing Failed", str(payload))
                self._set_batch_running(False)
                self.set_status("Batch processing failed.")
                terminal_message_received = True

        if not terminal_message_received and self.batch_thread is not None and self.batch_thread.is_alive():
            self._schedule_batch_queue_poll()

    def _update_batch_progress(self, progress: object) -> None:
        if not isinstance(progress, BatchProgress):
            return
        self.batch_progress_var.set(progress.percent_complete)
        self.batch_current_file_var.set(f"Current File: {progress.current_file}")
        self.batch_completed_var.set(f"Completed: {progress.files_completed}")
        self.batch_remaining_var.set(f"Remaining: {progress.files_remaining}")
        self.batch_percent_var.set(f"Percent: {progress.percent_complete:.1f}%")
        self.batch_elapsed_var.set(f"Elapsed: {self._format_duration(progress.elapsed_seconds)}")
        self.batch_eta_var.set(f"Estimated Remaining: {self._format_duration(progress.estimated_remaining_seconds)}")

    def _append_batch_log(self, result: object) -> None:
        if not isinstance(result, BatchFileResult) or self.batch_log_text is None:
            return
        error_text = result.error if result.error else "-"
        line = (
            f"{result.filename} | {result.status} | {result.processing_time_seconds:.3f}s | "
            f"Faces: {result.faces} | Eyes: {result.eyes} | Smiles: {result.smiles} | {error_text}\n"
        )
        self.batch_log_text.insert("end", line)
        self.batch_log_text.see("end")

    def _finish_batch_job(self, report: object) -> None:
        if not isinstance(report, BatchReport):
            self._set_batch_running(False)
            self.set_status("Batch processing finished.")
            return
        self._set_batch_running(False)
        message = (
            f"Batch {'cancelled' if report.cancelled else 'completed'}: "
            f"{report.successful_files}/{report.total_files} succeeded, "
            f"{report.failed_files} failed. Report saved to {report.output_folder}."
        )
        if report.operation in DETECTION_BATCH_OPERATIONS:
            message = (
                f"Batch detection {'cancelled' if report.cancelled else 'completed'}: "
                f"{report.successful_files}/{report.total_files} succeeded, "
                f"Faces: {report.total_faces}, Eyes: {report.total_eyes}, Smiles: {report.total_smiles}. "
                f"Reports saved to {report.output_folder}."
            )
        self.set_status(message)

    def _set_batch_running(self, is_running: bool) -> None:
        if self.batch_start_button is not None:
            self.batch_start_button.configure(state="disabled" if is_running else "normal")
        if self.batch_cancel_button is not None:
            self.batch_cancel_button.configure(state="normal" if is_running else "disabled")

    def _reset_batch_progress(self) -> None:
        self.batch_progress_var.set(0.0)
        self.batch_current_file_var.set("Current File: -")
        self.batch_completed_var.set("Completed: 0")
        self.batch_remaining_var.set("Remaining: 0")
        self.batch_percent_var.set("Percent: 0.0%")
        self.batch_elapsed_var.set("Elapsed: 00:00")
        self.batch_eta_var.set("Estimated Remaining: 00:00")

    def _clear_batch_log(self) -> None:
        if self.batch_log_text is not None:
            self.batch_log_text.delete("1.0", "end")

    @staticmethod
    def _parse_positive_int(value: str, label: str) -> int:
        try:
            parsed = int(value)
        except ValueError as exc:
            raise ValueError(f"{label} must be a positive integer.") from exc
        if parsed <= 0:
            raise ValueError(f"{label} must be greater than zero.")
        return parsed

    @staticmethod
    def _parse_threshold_int(value: str, label: str) -> int:
        try:
            parsed = int(value)
        except ValueError as exc:
            raise ValueError(f"{label} must be an integer between 0 and 255.") from exc
        if parsed < 0 or parsed > 255:
            raise ValueError(f"{label} must be between 0 and 255.")
        return parsed

    def _open_image(self) -> None:
        if not self._confirm_save_if_needed():
            self.set_status("Open image canceled.")
            return

        initial_dir = self.settings_manager.settings.session.last_opened_directory or None
        file_path = filedialog.askopenfilename(
            title="Open Image",
            filetypes=OPEN_FILE_DIALOG_TYPES,
            initialdir=initial_dir,
        )
        if not file_path:
            self.set_status("Open image canceled.")
            return

        try:
            document = open_image(file_path)
        except (FileNotFoundError, FileOperationError) as exc:
            self.show_error("Open Image Failed", str(exc))
            self.set_status("Failed to open image.")
            return

        self._load_document(document, operation_message="Image opened successfully.")
        self._remember_opened_file(document.path)

    def _open_recent_file(self, file_path: str) -> None:
        if not self._confirm_save_if_needed():
            self.set_status("Open recent canceled.")
            return

        try:
            document = open_image(file_path)
        except (FileNotFoundError, FileOperationError) as exc:
            self.settings_manager.remove_recent_file(file_path)
            self._refresh_recent_files_menu()
            self.show_error("Open Recent Failed", str(exc))
            self.set_status("Recent file is unavailable and was removed from the list.")
            return

        self._load_document(document, operation_message="Recent image opened successfully.")
        self._remember_opened_file(document.path)

    def _clear_recent_files(self) -> None:
        self.settings_manager.settings.recent_files.clear()
        try:
            self.settings_manager.save()
        except SettingsError as exc:
            self.show_error("Settings Error", str(exc))
            return
        self._refresh_recent_files_menu()
        self.set_status("Recent files cleared.")

    def _save_current_image(self) -> bool:
        if self.current_image is None:
            self.show_error("Save Failed", "Load an image before saving.")
            self.set_status("Save failed: no image loaded.")
            return False

        if self.current_file_path is None:
            return self._save_current_image_as()

        try:
            saved_path = save_image(self.current_image, self.current_file_path)
        except (FileOperationError, FileNotFoundError) as exc:
            self.show_error("Save Failed", str(exc))
            self.set_status("Save failed.")
            return False

        self.current_file_path = saved_path
        self._refresh_metadata_from_current_state()
        self._mark_current_state_as_saved()
        self._remember_opened_file(saved_path)
        self.set_status("Image saved successfully.")
        return True

    def _save_current_image_as(self) -> bool:
        if self.current_image is None:
            self.show_error("Save As Failed", "Load an image before using Save As.")
            self.set_status("Save As failed: no image loaded.")
            return False

        initial_name = self.current_file_path.name if self.current_file_path else "image.png"
        initial_dir = self._current_dialog_directory()
        file_path = filedialog.asksaveasfilename(
            title="Save Image As",
            filetypes=SAVE_FILE_DIALOG_TYPES,
            defaultextension=".png",
            initialfile=initial_name,
            initialdir=initial_dir,
        )
        if not file_path:
            self.set_status("Save As canceled.")
            return False

        try:
            saved_path = save_image_as(self.current_image, file_path)
        except (FileOperationError, FileNotFoundError) as exc:
            self.show_error("Save As Failed", str(exc))
            self.set_status("Save As failed.")
            return False

        self.current_file_path = saved_path
        self._refresh_metadata_from_current_state()
        self._mark_current_state_as_saved()
        self._remember_opened_file(saved_path)
        self.set_status("Image saved with a new path.")
        return True

    def _export_current_image(self, export_format: str) -> None:
        if self.current_image is None:
            self.show_error("Export Failed", "Load an image before exporting.")
            self.set_status("Export failed: no image loaded.")
            return

        dialog_types = PNG_EXPORT_DIALOG_TYPES if export_format == "png" else JPG_EXPORT_DIALOG_TYPES
        default_extension = ".png" if export_format == "png" else ".jpg"
        initial_name = self._build_export_filename(export_format)

        file_path = filedialog.asksaveasfilename(
            title=f"Export {export_format.upper()}",
            filetypes=dialog_types,
            defaultextension=default_extension,
            initialfile=initial_name,
            initialdir=self._current_dialog_directory(),
        )
        if not file_path:
            self.set_status(f"Export {export_format.upper()} canceled.")
            return

        try:
            export_path = export_image(self.current_image, file_path, export_format)
        except (UnsupportedImageFormatError, ImageWriteError, FileOperationError) as exc:
            self.show_error("Export Failed", str(exc))
            self.set_status("Export failed.")
            return

        self.set_status(f"Image exported successfully to {export_path}.")

    def _close_current_image(self) -> None:
        if self.current_image is None:
            self.set_status("No image is currently open.")
            return
        if not self._confirm_save_if_needed():
            self.set_status("Close image canceled.")
            return
        self._clear_current_document()
        self.set_status("Image closed.")

    def _confirm_save_if_needed(self) -> bool:
        if not self.is_modified:
            return True
        result = UnsavedChangesDialog.show(self.root, self._current_document_label())
        if result == "cancel":
            return False
        if result == "dont_save":
            return True
        return self._save_current_image()

    def _clear_current_document(self) -> None:
        self.current_image = None
        self.preview_image = None
        self.display_image = None
        self.current_file_path = None
        self.current_metadata = build_empty_metadata()
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.undo_detection_reports.clear()
        self.redo_detection_reports.clear()
        self.is_modified = False
        self._saved_image_snapshot = None
        self.detection_stats = self._empty_detection_stats()
        self.detection_report = self._empty_detection_report()
        self.workspace.clear_image()
        self._reset_metadata_panel()
        self._update_history_controls()
        self._update_window_title()
        self._refresh_status_bar()

    def _current_document_label(self) -> str:
        return self.current_file_path.name if self.current_file_path is not None else "Untitled Image"

    def _remember_opened_file(self, file_path: Path) -> None:
        try:
            self.settings_manager.add_recent_file(file_path)
            self.settings_manager.update_session(
                self.root.geometry(),
                file_path.parent,
            )
        except SettingsError as exc:
            self.show_error("Settings Error", str(exc))
        self._refresh_recent_files_menu()

    def _current_dialog_directory(self) -> str | None:
        if self.current_file_path is not None:
            return str(self.current_file_path.parent)
        last_directory = self.settings_manager.settings.session.last_opened_directory
        return last_directory or None

    def _choose_color(self) -> None:
        selected = colorchooser.askcolor(color=self.selected_color, title="Select Drawing Color")
        hex_color = selected[1]
        if hex_color is None:
            self.set_status("Color selection canceled.")
            return

        self.selected_color = hex_color
        self.color_var.set(hex_color)
        self.set_status(f"Drawing color changed to {hex_color}.")

    def _build_export_filename(self, export_format: str) -> str:
        if self.current_file_path is None:
            return f"exported_image.{export_format}"
        return f"{self.current_file_path.stem}.{export_format}"

    def _load_document(self, document: ImageDocument, operation_message: str) -> None:
        self.current_image = document.image
        self.preview_image = None
        self.current_file_path = document.path
        self.current_metadata = document.metadata
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.undo_detection_reports.clear()
        self.redo_detection_reports.clear()
        self.is_modified = False
        self._saved_image_snapshot = document.image.copy()
        self.detection_stats = self._empty_detection_stats()
        self.detection_report = self._empty_detection_report()

        self.workspace.render_image(document.image)
        self._sync_display_image()
        self._update_metadata_panel(document.metadata)
        self._update_detection_panel(self.detection_report)
        self._update_history_controls()
        self._update_window_title()
        self.set_status(operation_message)

    def _handle_shape_commit(self, tool_name: str, start_point: Point, end_point: Point) -> None:
        if self.current_image is None:
            return

        if tool_name == "Crop":
            new_image = crop_image(self.current_image, start_point, end_point)
            self._apply_history_aware_change(new_image, "Crop applied.")
            return

        color = self._hex_to_bgr(self.color_var.get())
        thickness = max(1, int(self.thickness_var.get()))
        self._push_undo_state()

        if tool_name == "Line":
            new_image = draw_line(self.current_image, start_point, end_point, color, thickness)
        elif tool_name == "Rectangle":
            new_image = draw_rectangle(
                self.current_image,
                start_point,
                end_point,
                color,
                thickness,
            )
        elif tool_name == "Circle":
            new_image = draw_circle(
                self.current_image,
                start_point,
                end_point,
                color,
                thickness,
            )
        else:
            return

        self._commit_image_change(new_image, f"{tool_name} applied.")

    def _handle_pen_commit(self, points: list[Point]) -> None:
        if self.current_image is None or not points:
            return

        color = self._hex_to_bgr(self.color_var.get())
        thickness = max(1, int(self.thickness_var.get()))
        self._push_undo_state()
        new_image = draw_pen_stroke(self.current_image, points, color, thickness)
        self._commit_image_change(new_image, "Pen stroke applied.")

    def _handle_text_request(self, point: Point) -> None:
        if self.current_image is None:
            return

        text = prompt_for_text(self.root)
        if text is None:
            self.set_status("Text insertion canceled.")
            return

        cleaned_text = text.strip()
        if not cleaned_text:
            self.set_status("Text insertion skipped because no text was entered.")
            return

        color = self._hex_to_bgr(self.color_var.get())
        thickness = max(1, int(self.thickness_var.get()))
        font_scale = self._font_size_to_scale(int(self.font_size_var.get()))

        self._push_undo_state()
        new_image = draw_text(
            self.current_image,
            cleaned_text,
            point,
            color,
            font_scale,
            thickness,
        )
        self._commit_image_change(new_image, "Text applied.")

    def _open_resize_dialog(self) -> None:
        if self.current_image is None or self.current_metadata.width is None or self.current_metadata.height is None:
            self.show_error("Resize Unavailable", "Load an image before resizing.")
            self.set_status("Resize unavailable: no image loaded.")
            return

        result = ResizeDialog.show(
            self.root,
            initial_width=self.current_metadata.width,
            initial_height=self.current_metadata.height,
        )
        if result is None:
            self.set_status("Resize canceled.")
            return

        new_width, new_height = result
        new_image = resize_image(self.current_image, new_width, new_height)
        self._apply_history_aware_change(new_image, f"Image resized to {new_width}x{new_height}.")

    def _rotate_left(self) -> None:
        if self.current_image is None:
            self.show_error("Rotate Left Unavailable", "Load an image before rotating.")
            self.set_status("Rotate left unavailable: no image loaded.")
            return
        self._apply_history_aware_change(rotate_left(self.current_image), "Rotated left.")

    def _rotate_right(self) -> None:
        if self.current_image is None:
            self.show_error("Rotate Right Unavailable", "Load an image before rotating.")
            self.set_status("Rotate right unavailable: no image loaded.")
            return
        self._apply_history_aware_change(rotate_right(self.current_image), "Rotated right.")

    def _flip_horizontal(self) -> None:
        if self.current_image is None:
            self.show_error("Flip Unavailable", "Load an image before flipping.")
            self.set_status("Horizontal flip unavailable: no image loaded.")
            return
        self._apply_history_aware_change(flip_horizontal(self.current_image), "Flipped horizontally.")

    def _flip_vertical(self) -> None:
        if self.current_image is None:
            self.show_error("Flip Unavailable", "Load an image before flipping.")
            self.set_status("Vertical flip unavailable: no image loaded.")
            return
        self._apply_history_aware_change(flip_vertical(self.current_image), "Flipped vertically.")

    def _open_brightness_dialog(self) -> None:
        if self.current_image is None:
            self.show_error("Brightness Unavailable", "Load an image before adjusting brightness.")
            self.set_status("Brightness unavailable: no image loaded.")
            return

        PreviewSliderDialog.show(
            parent=self.root,
            title="Adjust Brightness",
            label="Brightness",
            from_value=-100,
            to_value=100,
            resolution=1,
            initial_value=0,
            formatter=lambda value: f"{int(round(value)):+d}",
            on_preview=self._preview_brightness,
            on_apply=self._apply_brightness,
            on_cancel=self._cancel_transform_preview,
        )

    def _open_contrast_dialog(self) -> None:
        if self.current_image is None:
            self.show_error("Contrast Unavailable", "Load an image before adjusting contrast.")
            self.set_status("Contrast unavailable: no image loaded.")
            return

        PreviewSliderDialog.show(
            parent=self.root,
            title="Adjust Contrast",
            label="Contrast",
            from_value=0.5,
            to_value=3.0,
            resolution=0.05,
            initial_value=1.0,
            formatter=lambda value: f"{value:.2f}x",
            on_preview=self._preview_contrast,
            on_apply=self._apply_contrast,
            on_cancel=self._cancel_transform_preview,
        )

    def _apply_grayscale(self) -> None:
        if self.current_image is None:
            self.show_error("Grayscale Unavailable", "Load an image before applying grayscale.")
            self.set_status("Grayscale unavailable: no image loaded.")
            return
        self._apply_history_aware_change(apply_grayscale(self.current_image), "Grayscale applied.")

    def _open_gaussian_blur_dialog(self) -> None:
        self._open_kernel_filter_dialog(
            title="Gaussian Blur",
            preview_callback=self._preview_gaussian_blur,
            apply_callback=self._apply_gaussian_blur,
        )

    def _open_median_blur_dialog(self) -> None:
        self._open_kernel_filter_dialog(
            title="Median Blur",
            preview_callback=self._preview_median_blur,
            apply_callback=self._apply_median_blur,
        )

    def _open_kernel_filter_dialog(
        self,
        title: str,
        preview_callback: Callable[[float], None],
        apply_callback: Callable[[float], None],
    ) -> None:
        if self.current_image is None:
            self.show_error(f"{title} Unavailable", f"Load an image before applying {title.lower()}.")
            self.set_status(f"{title} unavailable: no image loaded.")
            return

        PreviewSliderDialog.show(
            parent=self.root,
            title=title,
            label="Kernel Size",
            from_value=3,
            to_value=15,
            resolution=2,
            initial_value=3,
            formatter=lambda value: f"{int(round(value))}",
            on_preview=preview_callback,
            on_apply=apply_callback,
            on_cancel=self._cancel_transform_preview,
        )

    def _open_sharpen_dialog(self) -> None:
        if self.current_image is None:
            self.show_error("Sharpen Unavailable", "Load an image before sharpening.")
            self.set_status("Sharpen unavailable: no image loaded.")
            return

        selection = OptionSelectionDialog.show(
            parent=self.root,
            title="Sharpen Image",
            label="Strength",
            options=["Light", "Medium", "Strong"],
        )
        if selection is None:
            self.set_status("Sharpen canceled.")
            return

        self._apply_history_aware_change(apply_sharpen(self.current_image, selection), f"Sharpen applied: {selection}.")

    def _open_edge_detection_dialog(self) -> None:
        if self.current_image is None:
            self.show_error("Edge Detection Unavailable", "Load an image before edge detection.")
            self.set_status("Edge detection unavailable: no image loaded.")
            return

        DualPreviewSliderDialog.show(
            parent=self.root,
            title="Edge Detection",
            first_label="Low Threshold",
            second_label="High Threshold",
            from_value=0,
            to_value=255,
            initial_first=50,
            initial_second=150,
            formatter=lambda low, high: f"Low: {low} | High: {high}",
            on_preview=self._preview_edge_detection,
            on_apply=self._apply_edge_detection,
            on_cancel=self._cancel_transform_preview,
        )

    def _open_threshold_dialog(self) -> None:
        if self.current_image is None:
            self.show_error("Threshold Unavailable", "Load an image before thresholding.")
            self.set_status("Threshold unavailable: no image loaded.")
            return

        PreviewSliderDialog.show(
            parent=self.root,
            title="Binary Threshold",
            label="Threshold Value",
            from_value=0,
            to_value=255,
            resolution=1,
            initial_value=127,
            formatter=lambda value: f"{int(round(value))}",
            on_preview=self._preview_threshold,
            on_apply=self._apply_threshold_value,
            on_cancel=self._cancel_transform_preview,
        )

    def _open_adaptive_threshold_dialog(self) -> None:
        if self.current_image is None:
            self.show_error("Adaptive Threshold Unavailable", "Load an image before adaptive thresholding.")
            self.set_status("Adaptive threshold unavailable: no image loaded.")
            return

        MixedPreviewSliderDialog.show(
            parent=self.root,
            title="Adaptive Threshold",
            first_label="Block Size",
            second_label="C",
            first_from=3,
            first_to=15,
            first_resolution=2,
            second_from=-20,
            second_to=20,
            second_resolution=1,
            initial_first=11,
            initial_second=2,
            formatter=lambda block, c_value: (
                f"Block Size: {self._normalize_kernel_value(block)} | C: {int(round(c_value)):+d}"
            ),
            on_preview=self._preview_adaptive_threshold,
            on_apply=self._apply_adaptive_threshold_value,
            on_cancel=self._cancel_transform_preview,
        )

    def _preview_brightness(self, value: float) -> None:
        if self.current_image is None:
            return
        brightness = int(round(value))
        if brightness == 0:
            self._cancel_transform_preview()
            return
        self.preview_image = adjust_brightness(self.current_image, brightness)
        self.workspace.show_preview_image(self.preview_image)
        self._sync_display_image()
        self.set_status(f"Brightness preview: {brightness:+d}")

    def _apply_brightness(self, value: float) -> None:
        if self.current_image is None:
            return
        brightness = int(round(value))
        self._cancel_transform_preview()
        new_image = adjust_brightness(self.current_image, brightness)
        self._apply_history_aware_change(new_image, f"Brightness adjusted by {brightness:+d}.")

    def _preview_contrast(self, value: float) -> None:
        if self.current_image is None:
            return
        factor = round(float(value), 2)
        if abs(factor - 1.0) < 1e-6:
            self._cancel_transform_preview()
            return
        self.preview_image = adjust_contrast(self.current_image, factor)
        self.workspace.show_preview_image(self.preview_image)
        self._sync_display_image()
        self.set_status(f"Contrast preview: {factor:.2f}x")

    def _apply_contrast(self, value: float) -> None:
        if self.current_image is None:
            return
        factor = round(float(value), 2)
        self._cancel_transform_preview()
        new_image = adjust_contrast(self.current_image, factor)
        self._apply_history_aware_change(new_image, f"Contrast adjusted to {factor:.2f}x.")

    def _preview_gaussian_blur(self, value: float) -> None:
        if self.current_image is None:
            return
        kernel = self._normalize_kernel_value(value)
        self.preview_image = apply_gaussian_blur(self.current_image, kernel)
        self.workspace.show_preview_image(self.preview_image)
        self._sync_display_image()
        self.set_status(f"Gaussian blur preview: kernel {kernel}.")

    def _apply_gaussian_blur(self, value: float) -> None:
        if self.current_image is None:
            return
        kernel = self._normalize_kernel_value(value)
        self._cancel_transform_preview()
        new_image = apply_gaussian_blur(self.current_image, kernel)
        self._apply_history_aware_change(new_image, f"Gaussian blur applied with kernel {kernel}.")

    def _preview_median_blur(self, value: float) -> None:
        if self.current_image is None:
            return
        kernel = self._normalize_kernel_value(value)
        self.preview_image = apply_median_blur(self.current_image, kernel)
        self.workspace.show_preview_image(self.preview_image)
        self._sync_display_image()
        self.set_status(f"Median blur preview: kernel {kernel}.")

    def _apply_median_blur(self, value: float) -> None:
        if self.current_image is None:
            return
        kernel = self._normalize_kernel_value(value)
        self._cancel_transform_preview()
        new_image = apply_median_blur(self.current_image, kernel)
        self._apply_history_aware_change(new_image, f"Median blur applied with kernel {kernel}.")

    def _preview_edge_detection(self, low_threshold: int, high_threshold: int) -> None:
        if self.current_image is None:
            return
        self.preview_image = apply_edge_detection(self.current_image, low_threshold, high_threshold)
        self.workspace.show_preview_image(self.preview_image)
        self._sync_display_image()
        self.set_status(f"Edge preview: low {low_threshold}, high {high_threshold}.")

    def _apply_edge_detection(self, low_threshold: int, high_threshold: int) -> None:
        if self.current_image is None:
            return
        self._cancel_transform_preview()
        new_image = apply_edge_detection(self.current_image, low_threshold, high_threshold)
        self._apply_history_aware_change(
            new_image,
            f"Edge detection applied with thresholds {low_threshold}/{high_threshold}.",
        )

    def _preview_threshold(self, value: float) -> None:
        if self.current_image is None:
            return
        threshold_value = int(round(value))
        self.preview_image = apply_threshold(self.current_image, threshold_value)
        self.workspace.show_preview_image(self.preview_image)
        self._sync_display_image()
        self.set_status(f"Threshold preview: {threshold_value}.")

    def _apply_threshold_value(self, value: float) -> None:
        if self.current_image is None:
            return
        threshold_value = int(round(value))
        self._cancel_transform_preview()
        new_image = apply_threshold(self.current_image, threshold_value)
        self._apply_history_aware_change(new_image, f"Binary threshold applied at {threshold_value}.")

    def _preview_adaptive_threshold(self, block_size: float, c_value: float) -> None:
        if self.current_image is None:
            return
        normalized_block = self._normalize_kernel_value(block_size)
        normalized_c = int(round(c_value))
        self.preview_image = apply_adaptive_threshold(self.current_image, normalized_block, normalized_c)
        self.workspace.show_preview_image(self.preview_image)
        self._sync_display_image()
        self.set_status(f"Adaptive threshold preview: block {normalized_block}, C {normalized_c:+d}.")

    def _apply_adaptive_threshold_value(self, block_size: float, c_value: float) -> None:
        if self.current_image is None:
            return
        normalized_block = self._normalize_kernel_value(block_size)
        normalized_c = int(round(c_value))
        self._cancel_transform_preview()
        new_image = apply_adaptive_threshold(self.current_image, normalized_block, normalized_c)
        self._apply_history_aware_change(
            new_image,
            f"Adaptive threshold applied with block {normalized_block} and C {normalized_c:+d}.",
        )

    def _apply_histogram_equalization(self) -> None:
        if self.current_image is None:
            self.show_error("Histogram Equalization Unavailable", "Load an image before equalization.")
            self.set_status("Histogram equalization unavailable: no image loaded.")
            return
        self._apply_history_aware_change(
            apply_histogram_equalization(self.current_image),
            "Histogram equalization applied.",
        )

    def _apply_hsv_conversion(self) -> None:
        if self.current_image is None:
            self.show_error("HSV Conversion Unavailable", "Load an image before HSV conversion.")
            self.set_status("HSV conversion unavailable: no image loaded.")
            return
        self._apply_history_aware_change(convert_to_hsv(self.current_image), "HSV conversion applied.")

    def _apply_lab_conversion(self) -> None:
        if self.current_image is None:
            self.show_error("LAB Conversion Unavailable", "Load an image before LAB conversion.")
            self.set_status("LAB conversion unavailable: no image loaded.")
            return
        self._apply_history_aware_change(convert_to_lab(self.current_image), "LAB conversion applied.")

    def _run_face_detection(self) -> None:
        self._run_detection_action(
            detection_name="Face detection",
            detection_operation=detect_faces,
        )

    def _run_eye_detection(self) -> None:
        self._run_detection_action(
            detection_name="Eye detection",
            detection_operation=detect_eyes,
        )

    def _run_smile_detection(self) -> None:
        self._run_detection_action(
            detection_name="Smile detection",
            detection_operation=detect_smiles,
        )

    def _run_detect_all(self) -> None:
        self._run_detection_action(
            detection_name="Detect all",
            detection_operation=detect_all,
        )

    def _run_detection_action(
        self,
        detection_name: str,
        detection_operation: Callable[[CvImage], tuple[CvImage, dict[str, int]]],
    ) -> None:
        if self.current_image is None:
            self.show_error(f"{detection_name} Unavailable", "Load an image before running detection.")
            self.set_status(f"{detection_name} unavailable: no image loaded.")
            return

        try:
            start_time = perf_counter()
            processed_image, detection_stats = detection_operation(self.current_image)
            runtime_ms = int(round((perf_counter() - start_time) * 1000))
        except DetectionError as exc:
            self.show_error(f"{detection_name} Failed", str(exc))
            self.set_status(f"{detection_name} failed.")
            return

        detection_report = self._build_detection_report(
            detection_type=detection_name,
            detection_stats=detection_stats,
            runtime_ms=runtime_ms,
        )

        self._apply_history_aware_change(
            processed_image,
            f"{detection_name} applied.",
            detection_stats=detection_stats,
            detection_report=detection_report,
        )

    def _cancel_transform_preview(self) -> None:
        self.preview_image = None
        self.workspace.clear_preview_image()
        self._sync_display_image()

    def _apply_history_aware_change(
        self,
        new_image: CvImage,
        action_message: str,
        detection_stats: dict[str, int] | None = None,
        detection_report: dict[str, object] | None = None,
    ) -> None:
        if self.current_image is None:
            return
        if np.array_equal(self.current_image, new_image):
            self.set_status("No changes applied.")
            return
        self._push_undo_state()
        self._commit_image_change(
            new_image,
            action_message,
            detection_stats=detection_stats,
            detection_report=detection_report,
        )

    def _get_preview_style(self) -> dict[str, int | float | tuple[int, int, int]]:
        preview_scale = min(self.workspace.scale_x, self.workspace.scale_y, 1.0)
        preview_thickness = max(1, int(round(int(self.thickness_var.get()) * preview_scale)))
        return {
            "color": self._hex_to_bgr(self.color_var.get()),
            "display_thickness": preview_thickness,
            "font_scale": self._font_size_to_scale(int(self.font_size_var.get())),
        }

    def _handle_cursor_update(self, point: Point | None) -> None:
        self._cursor_message = f"Cursor: {point[0]}, {point[1]}" if point is not None else "Cursor: -"
        self._refresh_status_bar()

    def _update_metadata_panel(self, metadata: ImageMetadata) -> None:
        self.metadata_vars["Filename"].set(metadata.filename)
        self.metadata_vars["Width"].set(str(metadata.width) if metadata.width is not None else "-")
        self.metadata_vars["Height"].set(str(metadata.height) if metadata.height is not None else "-")
        self.metadata_vars["Channels"].set(
            str(metadata.channels) if metadata.channels is not None else "-"
        )
        self.metadata_vars["Format"].set(metadata.image_format or "-")
        self.metadata_vars["File Size"].set(format_file_size(metadata.file_size))

    def _refresh_metadata_from_current_state(self) -> None:
        if self.current_image is None or self.current_file_path is None:
            self.current_metadata = build_empty_metadata()
            self._reset_metadata_panel()
            return

        try:
            document = open_image(self.current_file_path)
        except (FileNotFoundError, FileOperationError) as exc:
            LOGGER.warning("Unable to refresh metadata from %s: %s", self.current_file_path, exc)
            return

        self.current_metadata = document.metadata
        self._update_metadata_panel(self.current_metadata)

    def _refresh_metadata_from_current_image(self) -> None:
        if self.current_image is None:
            self._reset_metadata_panel()
            return

        current_format = self.current_metadata.image_format if self.current_metadata.image_format else None
        self.current_metadata = build_session_metadata(
            image=self.current_image,
            path=self.current_file_path,
            image_format=current_format,
        )
        self._update_metadata_panel(self.current_metadata)

    def _reset_metadata_panel(self) -> None:
        self.current_metadata = build_empty_metadata()
        self._update_metadata_panel(self.current_metadata)
        self._update_detection_panel(self._empty_detection_report())

    def _push_undo_state(self) -> None:
        if self.current_image is None:
            return
        self.undo_stack.append(self.current_image.copy())
        self.undo_detection_reports.append(self.detection_report.copy())
        if len(self.undo_stack) > HISTORY_LIMIT:
            self.undo_stack.pop(0)
            self.undo_detection_reports.pop(0)
        self.redo_stack.clear()
        self.redo_detection_reports.clear()

    def _commit_image_change(
        self,
        new_image: CvImage,
        action_message: str,
        detection_stats: dict[str, int] | None = None,
        detection_report: dict[str, object] | None = None,
    ) -> None:
        self.current_image = new_image
        self.preview_image = None
        self.workspace.render_image(new_image)
        self._sync_display_image()
        self._refresh_metadata_from_current_image()
        self.detection_stats = detection_stats.copy() if detection_stats is not None else self._empty_detection_stats()
        self.detection_report = (
            detection_report.copy() if detection_report is not None else self._empty_detection_report()
        )
        self._update_detection_panel(self.detection_report)
        self._update_dirty_state()
        self._update_history_controls()
        self._update_window_title()
        self.set_status(action_message)

    def _undo(self) -> None:
        if self.current_image is None or not self.undo_stack:
            self.set_status("Nothing to undo.")
            return

        self.redo_stack.append(self.current_image.copy())
        self.redo_detection_reports.append(self.detection_report.copy())
        previous_image = self.undo_stack.pop()
        previous_report = self.undo_detection_reports.pop()
        self.current_image = previous_image
        self.preview_image = None
        self.workspace.render_image(previous_image)
        self._sync_display_image()
        self._refresh_metadata_from_current_image()
        self.detection_report = previous_report.copy()
        self.detection_stats = self._extract_detection_stats(previous_report)
        self._update_detection_panel(previous_report)
        self._update_dirty_state()
        self._update_history_controls()
        self._update_window_title()
        self.set_status("Undo completed.")

    def _redo(self) -> None:
        if self.current_image is None or not self.redo_stack:
            self.set_status("Nothing to redo.")
            return

        self.undo_stack.append(self.current_image.copy())
        if len(self.undo_stack) > HISTORY_LIMIT:
            self.undo_stack.pop(0)
            self.undo_detection_reports.pop(0)

        next_image = self.redo_stack.pop()
        next_report = self.redo_detection_reports.pop()
        self.current_image = next_image
        self.preview_image = None
        self.workspace.render_image(next_image)
        self._sync_display_image()
        self._refresh_metadata_from_current_image()
        self.undo_detection_reports.append(self.detection_report.copy())
        self.detection_report = next_report.copy()
        self.detection_stats = self._extract_detection_stats(next_report)
        self._update_detection_panel(next_report)
        self._update_dirty_state()
        self._update_history_controls()
        self._update_window_title()
        self.set_status("Redo completed.")

    def _mark_current_state_as_saved(self) -> None:
        if self.current_image is None:
            self._saved_image_snapshot = None
            self.is_modified = False
        else:
            self._saved_image_snapshot = self.current_image.copy()
            self.is_modified = False
        self._update_window_title()

    def _update_dirty_state(self) -> None:
        if self.current_image is None or self._saved_image_snapshot is None:
            self.is_modified = False
        else:
            self.is_modified = not np.array_equal(self.current_image, self._saved_image_snapshot)
        self._update_window_title()

    def _update_window_title(self) -> None:
        dirty_marker = " *" if self.is_modified else ""
        self.root.title(f"{APP_NAME} {APP_VERSION}{dirty_marker}")

    def _update_history_controls(self) -> None:
        can_undo = bool(self.current_image is not None and self.undo_stack)
        can_redo = bool(self.current_image is not None and self.redo_stack)
        self.top_toolbar.set_action_enabled("Undo", can_undo)
        self.top_toolbar.set_action_enabled("Redo", can_redo)

        edit_menu = self._menus.get("Edit")
        if edit_menu is not None:
            undo_index = self._menu_indexes.get(("Edit", "Undo"))
            redo_index = self._menu_indexes.get(("Edit", "Redo"))
            if undo_index is not None:
                edit_menu.entryconfigure(undo_index, state="normal" if can_undo else "disabled")
            if redo_index is not None:
                edit_menu.entryconfigure(redo_index, state="normal" if can_redo else "disabled")

    def _sync_display_image(self) -> None:
        self.display_image = self.workspace.display_image

    def _update_detection_panel(self, report: dict[str, object]) -> None:
        self.detection_vars["Faces Detected"].set(str(report["faces"]))
        self.detection_vars["Eyes Detected"].set(str(report["eyes"]))
        self.detection_vars["Smiles Detected"].set(str(report["smiles"]))
        self.detection_vars["Last Detection"].set(str(report["last_detection_type"]))
        self.detection_vars["Detection Time"].set(str(report["timestamp"]))
        self.detection_vars["Runtime (ms)"].set(str(report["runtime_ms"]))
        self.detection_vars["Detection Count"].set(str(report["detection_count"]))
        self.detection_vars["Resolution"].set(str(report["resolution"]))
        density = float(report["detection_density"])
        self.detection_vars["Faces / MP"].set(f"{density:.2f}")

    def _build_detection_report(
        self,
        detection_type: str,
        detection_stats: dict[str, int],
        runtime_ms: int,
    ) -> dict[str, object]:
        width = self.current_metadata.width or 0
        height = self.current_metadata.height or 0
        megapixels = (width * height) / 1_000_000 if width > 0 and height > 0 else 0.0
        faces = int(detection_stats.get("faces", 0))
        eyes = int(detection_stats.get("eyes", 0))
        smiles = int(detection_stats.get("smiles", 0))
        detection_count = faces + eyes + smiles
        detection_density = (faces / megapixels) if megapixels > 0 else 0.0

        return {
            "faces": faces,
            "eyes": eyes,
            "smiles": smiles,
            "last_detection_type": detection_type,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "runtime_ms": runtime_ms,
            "resolution": f"{width}x{height}" if width > 0 and height > 0 else "-",
            "detection_density": detection_density,
            "detection_count": detection_count,
        }

    def _export_detection_report(self) -> None:
        if self.detection_report["last_detection_type"] == "-":
            self.show_error("Export Detection Report", "Run a detection before exporting a report.")
            self.set_status("Detection report export unavailable: no detection has been run.")
            return

        file_path = filedialog.asksaveasfilename(
            title="Export Detection Report",
            filetypes=[("JSON", "*.json"), ("Text", "*.txt")],
            defaultextension=".json",
            initialfile="detection_report.json",
        )
        if not file_path:
            self.set_status("Detection report export canceled.")
            return

        report_path = Path(file_path)
        report_format = report_path.suffix.lstrip(".").lower() or "json"

        try:
            exported_path = export_detection_report(self.detection_report, report_path, report_format)
        except (FileOperationError, UnsupportedImageFormatError, ImageWriteError) as exc:
            self.show_error("Export Detection Report Failed", str(exc))
            self.set_status("Detection report export failed.")
            return

        self.set_status(f"Detection report exported to {exported_path}.")

    def _show_unsupported_action(self, feature_name: str) -> None:
        message = f"{feature_name} is not available."
        self.set_status(message)
        show_info_dialog(self.root, "Unavailable", message)

    def set_status(self, message: str) -> None:
        """Update the current status message and refresh the bar."""
        self._status_message = message
        self.last_action = message
        self._refresh_status_bar()

    def _refresh_status_bar(self) -> None:
        dimensions = "-"
        if self.current_metadata.width is not None and self.current_metadata.height is not None:
            dimensions = f"{self.current_metadata.width}x{self.current_metadata.height}"

        current_path = str(self.current_file_path) if self.current_file_path else "No file loaded"
        detection_text = (
            f"Faces: {self.detection_stats['faces']} | "
            f"Eyes: {self.detection_stats['eyes']} | "
            f"Smiles: {self.detection_stats['smiles']}"
        )
        status_text = (
            f"{dimensions} | {current_path} | {self._status_message} | "
            f"{detection_text} | {self._webcam_message} | {self._cursor_message}"
        )
        self.status_var.set(status_text)
        LOGGER.info("Status updated: %s", status_text)

    def show_error(self, title: str, message: str) -> None:
        """Display an error dialog and log it."""
        LOGGER.error("%s: %s", title, message)
        show_error_dialog(self.root, title, message)

    @staticmethod
    def _hex_to_bgr(hex_color: str) -> tuple[int, int, int]:
        cleaned = hex_color.lstrip("#")
        if len(cleaned) != 6:
            raise ValueError(f"Invalid color value: {hex_color}")
        red = int(cleaned[0:2], 16)
        green = int(cleaned[2:4], 16)
        blue = int(cleaned[4:6], 16)
        return blue, green, red

    @staticmethod
    def _font_size_to_scale(font_size: int) -> float:
        return max(0.4, font_size / 20.0)

    @staticmethod
    def _normalize_kernel_value(value: float) -> int:
        kernel = int(round(value))
        if kernel % 2 == 0:
            kernel += 1
        return min(max(kernel, 3), 15)

    @staticmethod
    def _empty_detection_stats() -> dict[str, int]:
        return {
            "faces": 0,
            "eyes": 0,
            "smiles": 0,
        }

    @staticmethod
    def _empty_detection_report() -> dict[str, object]:
        return {
            "faces": 0,
            "eyes": 0,
            "smiles": 0,
            "last_detection_type": "-",
            "timestamp": "-",
            "runtime_ms": "-",
            "resolution": "-",
            "detection_density": 0.0,
            "detection_count": 0,
        }

    @staticmethod
    def _extract_detection_stats(report: dict[str, object]) -> dict[str, int]:
        return {
            "faces": int(report.get("faces", 0)),
            "eyes": int(report.get("eyes", 0)),
            "smiles": int(report.get("smiles", 0)),
        }
