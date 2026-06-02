"""Application entry point for Image Toolkit Pro."""

from __future__ import annotations

import logging
from pathlib import Path
import tkinter as tk

from gui.app import ImageToolkitProApp
from gui.splash import SplashScreen
from utils.constants import APP_NAME, LOG_FILE_NAME
from utils.file_manager import ensure_runtime_directories


def configure_logging() -> Path:
    """Configure application logging and return the log file path."""
    runtime_paths = ensure_runtime_directories()
    log_path = runtime_paths["outputs"] / LOG_FILE_NAME

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )
    logging.getLogger(__name__).info("Logging initialized at %s", log_path)
    return log_path


def main() -> None:
    """Start the desktop application."""
    configure_logging()
    root = tk.Tk()
    root.withdraw()
    splash = SplashScreen(root)
    splash.set_status("Loading settings and runtime folders...")

    def start_application() -> None:
        splash.set_status("Starting Image Toolkit Pro workspace...")
        ImageToolkitProApp(root)
        root.deiconify()
        root.lift()
        splash.close()

    root.after(1200, start_application)
    root.mainloop()


if __name__ == "__main__":
    main()
