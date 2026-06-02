"""Pure drawing operations for image annotation tools."""

from __future__ import annotations

from math import hypot

import cv2

from utils.image_utils import CvImage


Point = tuple[int, int]
Color = tuple[int, int, int]


def draw_line(
    image: CvImage,
    start_point: Point,
    end_point: Point,
    color: Color,
    thickness: int,
) -> CvImage:
    """Return a copy of the image with a line drawn on it."""
    output = image.copy()
    cv2.line(
        output,
        start_point,
        end_point,
        _normalize_color_for_image(output, color),
        max(1, thickness),
        lineType=cv2.LINE_AA,
    )
    return output


def draw_rectangle(
    image: CvImage,
    start_point: Point,
    end_point: Point,
    color: Color,
    thickness: int,
) -> CvImage:
    """Return a copy of the image with a rectangle drawn on it."""
    output = image.copy()
    cv2.rectangle(
        output,
        start_point,
        end_point,
        _normalize_color_for_image(output, color),
        max(1, thickness),
        lineType=cv2.LINE_AA,
    )
    return output


def draw_circle(
    image: CvImage,
    anchor_point: Point,
    edge_point: Point,
    color: Color,
    thickness: int,
) -> CvImage:
    """Return a copy of the image with a circle drawn on it."""
    radius = int(round(hypot(edge_point[0] - anchor_point[0], edge_point[1] - anchor_point[1])))
    output = image.copy()
    cv2.circle(
        output,
        anchor_point,
        max(1, radius),
        _normalize_color_for_image(output, color),
        max(1, thickness),
        lineType=cv2.LINE_AA,
    )
    return output


def draw_pen_stroke(
    image: CvImage,
    points: list[Point],
    color: Color,
    thickness: int,
) -> CvImage:
    """Return a copy of the image with a freehand pen stroke drawn on it."""
    if not points:
        return image.copy()

    output = image.copy()
    normalized_color = _normalize_color_for_image(output, color)
    normalized_thickness = max(1, thickness)

    if len(points) == 1:
        cv2.circle(
            output,
            points[0],
            max(1, normalized_thickness // 2),
            normalized_color,
            thickness=-1,
            lineType=cv2.LINE_AA,
        )
        return output

    for start_point, end_point in zip(points, points[1:]):
        cv2.line(
            output,
            start_point,
            end_point,
            normalized_color,
            normalized_thickness,
            lineType=cv2.LINE_AA,
        )
    return output


def draw_text(
    image: CvImage,
    text: str,
    origin: Point,
    color: Color,
    font_scale: float,
    thickness: int,
) -> CvImage:
    """Return a copy of the image with text rendered on it."""
    output = image.copy()
    cv2.putText(
        output,
        text,
        origin,
        cv2.FONT_HERSHEY_SIMPLEX,
        max(0.1, font_scale),
        _normalize_color_for_image(output, color),
        max(1, thickness),
        lineType=cv2.LINE_AA,
    )
    return output


def _normalize_color_for_image(image: CvImage, color: Color) -> int | tuple[int, int, int] | tuple[int, int, int, int]:
    """Adapt a BGR color tuple to the image channel layout."""
    blue, green, red = color
    if image.ndim == 2:
        grayscale_value = int(round((0.114 * blue) + (0.587 * green) + (0.299 * red)))
        return grayscale_value

    if image.ndim == 3 and image.shape[2] == 3:
        return blue, green, red

    if image.ndim == 3 and image.shape[2] == 4:
        return blue, green, red, 255

    raise ValueError("Unsupported image format for drawing operations.")
