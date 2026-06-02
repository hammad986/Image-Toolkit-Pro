"""Application-wide constants."""

from __future__ import annotations

from pathlib import Path

APP_NAME = "Image Toolkit Pro"
VERSION = "v1.0.0"
APP_VERSION = VERSION
APP_AUTHOR = "Muhammad Hammad S"
TECH_STACK = "Python 3.11+, OpenCV, NumPy, Pillow, Tkinter"
GITHUB_URL = "https://github.com/MuhammadHammadS/Image-Toolkit-Pro"
LICENSE_NAME = "MIT License"
WINDOW_WIDTH = 1400
WINDOW_HEIGHT = 860
WINDOW_MIN_WIDTH = 1100
WINDOW_MIN_HEIGHT = 720

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
ICONS_DIR = ASSETS_DIR / "icons"
APP_ICON_PATH = ICONS_DIR / "image_toolkit_pro.ico"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"
OUTPUT_SCREENSHOTS_DIR = OUTPUTS_DIR / "screenshots"
OUTPUT_RECORDINGS_DIR = OUTPUTS_DIR / "recordings"
SETTINGS_FILE = OUTPUTS_DIR / "settings.json"

LOG_FILE_NAME = "image_toolkit_pro.log"

DEFAULT_STATUS_MESSAGE = "Ready. No image loaded."
DEFAULT_STROKE_COLOR = "#00A86B"
DEFAULT_STROKE_THICKNESS = 2
DEFAULT_FONT_SIZE = 18
HISTORY_LIMIT = 25

SUPPORTED_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff")
OPEN_FILE_DIALOG_TYPES = [
    ("Supported Images", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff"),
    ("JPEG", "*.jpg *.jpeg"),
    ("PNG", "*.png"),
    ("Bitmap", "*.bmp"),
    ("TIFF", "*.tif *.tiff"),
]
SAVE_FILE_DIALOG_TYPES = OPEN_FILE_DIALOG_TYPES + [("All Files", "*.*")]
PNG_EXPORT_DIALOG_TYPES = [("PNG", "*.png")]
JPG_EXPORT_DIALOG_TYPES = [("JPEG", "*.jpg *.jpeg")]

STROKE_THICKNESS_OPTIONS = [1, 2, 3, 4, 5, 8, 10]
FONT_SIZE_OPTIONS = [12, 14, 18, 24, 32, 40]

TOOLBAR_ACTIONS = ["Open", "Save", "Undo", "Redo"]
TOOL_PANEL_ITEMS = ["View", "Line", "Rectangle", "Circle", "Pen", "Text", "Crop"]

FILE_MENU_ITEMS = ["Open", "Save", "Save As", "Export PNG", "Export JPG", "Close Image", "Exit"]
EDIT_MENU_ITEMS = ["Undo", "Redo", "Preferences"]
IMAGE_MENU_ITEMS = [
    "Resize",
    "Rotate Left",
    "Rotate Right",
    "Flip Horizontal",
    "Flip Vertical",
    "Brightness",
    "Contrast",
    "Grayscale",
    "Gaussian Blur",
    "Median Blur",
    "Sharpen",
    "Edge Detection",
    "Binary Threshold",
    "Adaptive Threshold",
    "Histogram Equalization",
    "HSV Conversion",
    "LAB Conversion",
]
DETECTION_MENU_ITEMS = ["Face Detection", "Eye Detection", "Smile Detection", "Detect All", "Export Detection Report"]
WEBCAM_MENU_ITEMS = ["Start Webcam", "Stop Webcam", "Capture Screenshot", "Start Recording", "Stop Recording"]
HELP_MENU_ITEMS = ["Keyboard Shortcuts", "About"]

CANVAS_BACKGROUND = "#eef2f7"
CANVAS_PLACEHOLDER_TEXT = (
    "Open an image to begin.\n"
    "Use File > Open or the Open button to load a local image."
)

ABOUT_MESSAGE = (
    f"{APP_NAME}\n"
    f"Version: {APP_VERSION}\n"
    f"Author: {APP_AUTHOR}\n"
    f"Technology Stack: {TECH_STACK}\n\n"
    f"GitHub: {GITHUB_URL}\n"
    f"License: {LICENSE_NAME}\n\n"
    "A standalone desktop computer vision application built with Python, "
    "OpenCV, Pillow, NumPy, and Tkinter.\n\n"
    f"Release: {APP_VERSION}."
)
