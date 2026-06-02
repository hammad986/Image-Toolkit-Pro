"""Image utility helpers for OpenCV, Pillow, and Tkinter workflows."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageTk


CvImage = NDArray[np.uint8]


@dataclass(slots=True)
class ImageMetadata:
    """Structured image metadata for display and file operations."""

    filename: str = "-"
    width: int | None = None
    height: int | None = None
    channels: int | None = None
    file_size: int | None = None
    image_format: str | None = None
    path: Path | None = None


def build_empty_metadata() -> ImageMetadata:
    """Return an empty metadata object for shell initialization."""
    return ImageMetadata()


def cv_to_pil(image: CvImage) -> Image.Image:
    """Convert an OpenCV image into a Pillow image."""
    if image.ndim == 2:
        return Image.fromarray(image)
    if image.ndim != 3:
        raise ValueError("Unsupported image shape for Pillow conversion.")

    channels = image.shape[2]
    if channels == 3:
        rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return Image.fromarray(rgb_image)
    if channels == 4:
        rgba_image = cv2.cvtColor(image, cv2.COLOR_BGRA2RGBA)
        return Image.fromarray(rgba_image)

    raise ValueError("Unsupported channel count for Pillow conversion.")


def pil_to_cv(image: Image.Image) -> CvImage:
    """Convert a Pillow image into an OpenCV image."""
    if image.mode == "RGBA":
        rgba_array = np.array(image)
        return cv2.cvtColor(rgba_array, cv2.COLOR_RGBA2BGRA)
    if image.mode == "RGB":
        rgb_array = np.array(image)
        return cv2.cvtColor(rgb_array, cv2.COLOR_RGB2BGR)
    if image.mode == "L":
        return np.array(image)

    normalized_image = image.convert("RGB")
    normalized_array = np.array(normalized_image)
    return cv2.cvtColor(normalized_array, cv2.COLOR_RGB2BGR)


def cv_to_tk(image: CvImage) -> ImageTk.PhotoImage:
    """Convert an OpenCV image into a Tkinter-compatible photo image."""
    return ImageTk.PhotoImage(cv_to_pil(image))


def resize_for_display(
    image: CvImage,
    max_width: int,
    max_height: int,
) -> tuple[CvImage, float]:
    """Resize an image to fit within a display area while preserving aspect ratio."""
    if max_width <= 0 or max_height <= 0:
        raise ValueError("Display dimensions must be positive integers.")

    width, height, _channels = describe_array_shape(image)
    if width is None or height is None:
        raise ValueError("Unable to determine image dimensions for display resize.")

    scale = min(max_width / width, max_height / height, 1.0)
    if scale == 1.0:
        return image.copy(), scale

    new_width = max(1, int(width * scale))
    new_height = max(1, int(height * scale))
    interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
    resized_image = cv2.resize(image, (new_width, new_height), interpolation=interpolation)
    return resized_image, scale


def extract_metadata(
    image: CvImage,
    path: Path,
    image_format: str | None,
) -> ImageMetadata:
    """Build metadata for a loaded image."""
    width, height, channels = describe_array_shape(image)
    file_size = infer_file_size(path)
    return ImageMetadata(
        filename=path.name,
        width=width,
        height=height,
        channels=channels,
        file_size=file_size,
        image_format=(image_format or path.suffix.lstrip(".")).upper(),
        path=path,
    )


def build_session_metadata(
    image: CvImage,
    path: Path | None,
    image_format: str | None,
) -> ImageMetadata:
    """Build metadata for the current in-memory editor state."""
    width, height, channels = describe_array_shape(image)
    return ImageMetadata(
        filename=path.name if path is not None else "-",
        width=width,
        height=height,
        channels=channels,
        file_size=int(image.nbytes),
        image_format=(image_format or (path.suffix.lstrip(".") if path is not None else "-")).upper(),
        path=path,
    )


def infer_file_size(path: Path) -> int | None:
    """Return file size in bytes if the path exists."""
    if path.exists() and path.is_file():
        return path.stat().st_size
    return None


def describe_array_shape(image: CvImage) -> tuple[int | None, int | None, int | None]:
    """Infer width, height, and channels from an OpenCV image."""
    shape = getattr(image, "shape", None)
    if shape is None:
        return None, None, None
    if len(shape) == 2:
        height, width = shape
        return width, height, 1
    if len(shape) >= 3:
        height, width, channels = shape[:3]
        return width, height, channels
    return None, None, None


def format_file_size(file_size: int | None) -> str:
    """Return a human-readable file size string."""
    if file_size is None:
        return "-"

    value = float(file_size)
    units = ["B", "KB", "MB", "GB"]
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024.0
    return "-"
