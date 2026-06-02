"""Filesystem helpers for image loading, saving, and exporting."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import cv2
from PIL import Image, UnidentifiedImageError

from utils.constants import (
    ICONS_DIR,
    OUTPUTS_DIR,
    OUTPUT_RECORDINGS_DIR,
    OUTPUT_SCREENSHOTS_DIR,
    SCREENSHOTS_DIR,
    SUPPORTED_IMAGE_SUFFIXES,
)
from utils.image_utils import CvImage, ImageMetadata, extract_metadata


class FileOperationError(Exception):
    """Base exception for file-related operations."""


class UnsupportedImageFormatError(FileOperationError):
    """Raised when a file format is not supported."""


class ImageReadError(FileOperationError):
    """Raised when an image cannot be read from disk."""


class ImageWriteError(FileOperationError):
    """Raised when an image cannot be written to disk."""


@dataclass(slots=True)
class ImageDocument:
    """Container for a loaded image and its metadata."""

    image: CvImage
    path: Path
    metadata: ImageMetadata


def ensure_runtime_directories() -> dict[str, Path]:
    """Ensure runtime directories exist and return their paths."""
    paths = {
        "icons": ICONS_DIR,
        "outputs": OUTPUTS_DIR,
        "output_recordings": OUTPUT_RECORDINGS_DIR,
        "screenshots": SCREENSHOTS_DIR,
        "output_screenshots": OUTPUT_SCREENSHOTS_DIR,
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def open_image(file_path: str | Path) -> ImageDocument:
    """Open and validate an image file from disk."""
    path = _normalize_existing_file_path(file_path)
    _validate_supported_suffix(path)

    image_format = _inspect_image_format(path)
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise ImageReadError(f"OpenCV could not read the image: {path}")

    metadata = extract_metadata(image, path, image_format)
    return ImageDocument(image=image, path=path, metadata=metadata)


def save_image(image: CvImage, file_path: str | Path) -> Path:
    """Save an image to its existing or chosen path."""
    path = _normalize_output_file_path(file_path)
    _validate_supported_suffix(path)
    _write_image(image, path)
    return path


def save_image_as(image: CvImage, file_path: str | Path) -> Path:
    """Save an image to a user-selected path."""
    return save_image(image, file_path)


def export_image(image: CvImage, file_path: str | Path, export_format: str) -> Path:
    """Export an image using a specific PNG or JPG target format."""
    normalized_format = export_format.strip().lower()
    if normalized_format not in {"png", "jpg", "jpeg"}:
        raise UnsupportedImageFormatError(
            f"Unsupported export format '{export_format}'. Use PNG or JPG."
        )

    suffix = ".png" if normalized_format == "png" else ".jpg"
    path = Path(file_path).expanduser()
    final_path = path if path.suffix.lower() == suffix else path.with_suffix(suffix)
    return save_image(image, final_path)


def export_detection_report(
    report: dict[str, object],
    file_path: str | Path,
    report_format: str,
) -> Path:
    """Export a detection report as JSON or TXT."""
    normalized_format = report_format.strip().lower()
    if normalized_format not in {"json", "txt"}:
        raise UnsupportedImageFormatError(
            f"Unsupported report format '{report_format}'. Use JSON or TXT."
        )

    suffix = ".json" if normalized_format == "json" else ".txt"
    path = Path(file_path).expanduser()
    final_path = path if path.suffix.lower() == suffix else path.with_suffix(suffix)
    final_path = _normalize_output_file_path(final_path)

    try:
        if normalized_format == "json":
            final_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        else:
            lines = [f"{key}: {value}" for key, value in report.items()]
            final_path.write_text("\n".join(lines), encoding="utf-8")
    except OSError as exc:
        raise ImageWriteError(f"Failed to export detection report to: {final_path}") from exc

    return final_path


def _normalize_existing_file_path(file_path: str | Path) -> Path:
    path = Path(file_path).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    if not path.is_file():
        raise FileOperationError(f"Expected a file path but received: {path}")
    return path.resolve()


def _normalize_output_file_path(file_path: str | Path) -> Path:
    path = Path(file_path).expanduser()
    parent = path.parent if path.parent != Path("") else Path.cwd()
    if not parent.exists():
        raise FileOperationError(f"Output directory does not exist: {parent}")
    if not parent.is_dir():
        raise FileOperationError(f"Output path is not a directory: {parent}")
    return path.resolve()


def _validate_supported_suffix(path: Path) -> None:
    if path.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
        raise UnsupportedImageFormatError(
            f"Unsupported file format '{path.suffix}'. "
            f"Supported formats: {', '.join(SUPPORTED_IMAGE_SUFFIXES)}."
        )


def _inspect_image_format(path: Path) -> str:
    try:
        with Image.open(path) as pil_image:
            return (pil_image.format or path.suffix.lstrip(".")).upper()
    except UnidentifiedImageError as exc:
        raise ImageReadError(f"The file is not a valid image: {path}") from exc
    except OSError as exc:
        raise ImageReadError(f"Unable to inspect image file: {path}") from exc


def _write_image(image: CvImage, path: Path) -> None:
    if image is None:
        raise ImageWriteError("Cannot write an empty image.")

    try:
        write_success = cv2.imwrite(str(path), image)
    except cv2.error as exc:
        raise ImageWriteError(f"OpenCV failed to write the image: {path}") from exc

    if not write_success:
        raise ImageWriteError(f"Image write failed for: {path}")
