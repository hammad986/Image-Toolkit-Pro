"""Pure Haar-cascade detection operations for computer vision workflows."""

from __future__ import annotations

from pathlib import Path

import cv2

from utils.image_utils import CvImage


DetectionStats = dict[str, int]

FACE_COLOR = (0, 255, 0)
EYE_COLOR = (255, 0, 0)
SMILE_COLOR = (0, 255, 255)

FACE_LABEL = "Face"
EYE_LABEL = "Eye"
SMILE_LABEL = "Smile"

CASCADE_FILES = {
    "face": "haarcascade_frontalface_default.xml",
    "eye": "haarcascade_eye.xml",
    "smile": "haarcascade_smile.xml",
}

_CASCADE_CACHE: dict[str, cv2.CascadeClassifier] = {}


class DetectionError(Exception):
    """Base exception raised for detection failures."""


class CascadeLoadError(DetectionError):
    """Raised when a Haar cascade cannot be located or loaded."""


def detect_faces(image: CvImage) -> tuple[CvImage, DetectionStats]:
    """Detect faces and return an annotated image with detection statistics."""
    gray_image = _to_grayscale(image)
    faces = _get_face_cascade().detectMultiScale(gray_image, scaleFactor=1.1, minNeighbors=5)

    output = _prepare_output_image(image)
    for (x, y, width, height) in faces:
        _draw_box(output, (x, y, width, height), FACE_COLOR, FACE_LABEL)

    return output, _build_stats(faces=len(faces))


def detect_eyes(image: CvImage) -> tuple[CvImage, DetectionStats]:
    """Detect faces and eyes, returning an annotated image and statistics."""
    gray_image = _to_grayscale(image)
    faces = _get_face_cascade().detectMultiScale(gray_image, scaleFactor=1.1, minNeighbors=5)

    output = _prepare_output_image(image)
    eye_count = 0

    for (x, y, width, height) in faces:
        _draw_box(output, (x, y, width, height), FACE_COLOR, FACE_LABEL)
        gray_region = gray_image[y : y + height, x : x + width]
        color_region = output[y : y + height, x : x + width]
        eyes = _get_eye_cascade().detectMultiScale(gray_region, scaleFactor=1.1, minNeighbors=7)
        for (eye_x, eye_y, eye_width, eye_height) in eyes:
            _draw_box(color_region, (eye_x, eye_y, eye_width, eye_height), EYE_COLOR, EYE_LABEL)
        eye_count += len(eyes)

    return output, _build_stats(faces=len(faces), eyes=eye_count)


def detect_smiles(image: CvImage) -> tuple[CvImage, DetectionStats]:
    """Detect faces and smiles, returning an annotated image and statistics."""
    gray_image = _to_grayscale(image)
    faces = _get_face_cascade().detectMultiScale(gray_image, scaleFactor=1.1, minNeighbors=5)

    output = _prepare_output_image(image)
    smile_count = 0

    for (x, y, width, height) in faces:
        _draw_box(output, (x, y, width, height), FACE_COLOR, FACE_LABEL)
        gray_region = gray_image[y : y + height, x : x + width]
        color_region = output[y : y + height, x : x + width]
        smiles = _get_smile_cascade().detectMultiScale(gray_region, scaleFactor=1.8, minNeighbors=20)
        for (smile_x, smile_y, smile_width, smile_height) in smiles:
            _draw_box(
                color_region,
                (smile_x, smile_y, smile_width, smile_height),
                SMILE_COLOR,
                SMILE_LABEL,
            )
        smile_count += len(smiles)

    return output, _build_stats(faces=len(faces), smiles=smile_count)


def detect_all(image: CvImage) -> tuple[CvImage, DetectionStats]:
    """Detect faces, eyes, and smiles in one pass and return overlay plus statistics."""
    gray_image = _to_grayscale(image)
    face_cascade = _get_face_cascade()
    eye_cascade = _get_eye_cascade()
    smile_cascade = _get_smile_cascade()

    faces = face_cascade.detectMultiScale(gray_image, scaleFactor=1.1, minNeighbors=5)
    output = _prepare_output_image(image)
    eye_count = 0
    smile_count = 0

    for (x, y, width, height) in faces:
        _draw_box(output, (x, y, width, height), FACE_COLOR, FACE_LABEL)

        gray_region = gray_image[y : y + height, x : x + width]
        color_region = output[y : y + height, x : x + width]

        eyes = eye_cascade.detectMultiScale(gray_region, scaleFactor=1.1, minNeighbors=7)
        smiles = smile_cascade.detectMultiScale(gray_region, scaleFactor=1.8, minNeighbors=20)

        for (eye_x, eye_y, eye_width, eye_height) in eyes:
            _draw_box(color_region, (eye_x, eye_y, eye_width, eye_height), EYE_COLOR, EYE_LABEL)
        for (smile_x, smile_y, smile_width, smile_height) in smiles:
            _draw_box(
                color_region,
                (smile_x, smile_y, smile_width, smile_height),
                SMILE_COLOR,
                SMILE_LABEL,
            )

        eye_count += len(eyes)
        smile_count += len(smiles)

    return output, _build_stats(faces=len(faces), eyes=eye_count, smiles=smile_count)


def _get_face_cascade() -> cv2.CascadeClassifier:
    return _load_cascade("face")


def _get_eye_cascade() -> cv2.CascadeClassifier:
    return _load_cascade("eye")


def _get_smile_cascade() -> cv2.CascadeClassifier:
    return _load_cascade("smile")


def _load_cascade(cascade_key: str) -> cv2.CascadeClassifier:
    cached = _CASCADE_CACHE.get(cascade_key)
    if cached is not None:
        return cached

    cascade_filename = CASCADE_FILES[cascade_key]
    cascade_path = Path(cv2.data.haarcascades) / cascade_filename
    if not cascade_path.exists():
        raise CascadeLoadError(f"Required cascade file is missing: {cascade_path}")

    cascade = cv2.CascadeClassifier(str(cascade_path))
    if cascade.empty():
        raise CascadeLoadError(f"OpenCV failed to load cascade: {cascade_path}")

    _CASCADE_CACHE[cascade_key] = cascade
    return cascade


def _to_grayscale(image: CvImage) -> CvImage:
    if image.ndim == 2:
        return image
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    raise DetectionError("Unsupported image format for Haar cascade detection.")


def _prepare_output_image(image: CvImage) -> CvImage:
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.ndim == 3 and image.shape[2] == 3:
        return image.copy()
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    raise DetectionError("Unsupported image format for detection overlay rendering.")


def _draw_box(
    image: CvImage,
    region: tuple[int, int, int, int],
    color: tuple[int, int, int],
    label: str,
) -> None:
    x, y, width, height = region
    cv2.rectangle(image, (x, y), (x + width, y + height), color, 2)
    label_y = max(20, y - 8)
    cv2.putText(
        image,
        label,
        (x, label_y),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        color,
        2,
        lineType=cv2.LINE_AA,
    )


def _build_stats(faces: int = 0, eyes: int = 0, smiles: int = 0) -> DetectionStats:
    return {
        "faces": faces,
        "eyes": eyes,
        "smiles": smiles,
    }
