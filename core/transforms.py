"""Pure image transform operations for editor workflows."""

from __future__ import annotations

import cv2
import numpy as np

from utils.image_utils import CvImage, describe_array_shape


Point = tuple[int, int]


def crop_image(image: CvImage, start_point: Point, end_point: Point) -> CvImage:
    """Return a cropped copy of the image using two corner points."""
    width, height, _channels = describe_array_shape(image)
    if width is None or height is None:
        raise ValueError("Unable to determine image dimensions for cropping.")

    start_x, start_y = start_point
    end_x, end_y = end_point

    x1 = min(max(min(start_x, end_x), 0), width - 1)
    x2 = min(max(max(start_x, end_x), 0), width - 1)
    y1 = min(max(min(start_y, end_y), 0), height - 1)
    y2 = min(max(max(start_y, end_y), 0), height - 1)

    return image[y1 : y2 + 1, x1 : x2 + 1].copy()


def resize_image(image: CvImage, width: int, height: int) -> CvImage:
    """Return a resized copy of the image with aspect-aware interpolation."""
    if width <= 0 or height <= 0:
        raise ValueError("Resize dimensions must be positive integers.")

    current_width, current_height, _channels = describe_array_shape(image)
    if current_width is None or current_height is None:
        raise ValueError("Unable to determine image dimensions for resizing.")

    if current_width == width and current_height == height:
        return image.copy()

    scale = min(width / current_width, height / current_height)
    interpolation = cv2.INTER_AREA if scale < 1.0 else cv2.INTER_LINEAR
    return cv2.resize(image, (width, height), interpolation=interpolation)


def rotate_left(image: CvImage) -> CvImage:
    """Return the image rotated 90 degrees counterclockwise."""
    return cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)


def rotate_right(image: CvImage) -> CvImage:
    """Return the image rotated 90 degrees clockwise."""
    return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)


def flip_horizontal(image: CvImage) -> CvImage:
    """Return the image flipped horizontally."""
    return cv2.flip(image, 1)


def flip_vertical(image: CvImage) -> CvImage:
    """Return the image flipped vertically."""
    return cv2.flip(image, 0)


def adjust_brightness(image: CvImage, brightness_delta: int) -> CvImage:
    """Return a copy of the image with brightness adjusted by a signed offset."""
    clipped_delta = max(-100, min(100, int(brightness_delta)))
    if clipped_delta == 0:
        return image.copy()

    working = image.astype(np.int16) + clipped_delta
    return np.clip(working, 0, 255).astype(np.uint8)


def adjust_contrast(image: CvImage, contrast_factor: float) -> CvImage:
    """Return a copy of the image with contrast scaled around the midpoint."""
    factor = max(0.5, min(3.0, float(contrast_factor)))
    if abs(factor - 1.0) < 1e-6:
        return image.copy()

    working = (image.astype(np.float32) - 127.5) * factor + 127.5
    return np.clip(working, 0, 255).astype(np.uint8)
