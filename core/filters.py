"""Pure image filter operations for laboratory workflows."""

from __future__ import annotations

import cv2
import numpy as np

from utils.image_utils import CvImage


def apply_grayscale(image: CvImage) -> CvImage:
    """Return a grayscale copy of the image."""
    if image.ndim == 2:
        return image.copy()
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    raise ValueError("Unsupported image format for grayscale conversion.")


def apply_gaussian_blur(image: CvImage, kernel_size: int) -> CvImage:
    """Return a Gaussian-blurred copy of the image."""
    kernel = _validate_odd_kernel_size(kernel_size)
    return cv2.GaussianBlur(image, (kernel, kernel), sigmaX=0)


def apply_median_blur(image: CvImage, kernel_size: int) -> CvImage:
    """Return a median-blurred copy of the image."""
    kernel = _validate_odd_kernel_size(kernel_size)
    return cv2.medianBlur(image, kernel)


def apply_sharpen(image: CvImage, strength: str) -> CvImage:
    """Return a sharpened copy of the image using a named preset kernel."""
    kernels = {
        "Light": np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]], dtype=np.float32),
        "Medium": np.array([[-1, -1, -1], [-1, 9, -1], [-1, -1, -1]], dtype=np.float32),
        "Strong": np.array([[-1, -1, -1], [-1, 11, -1], [-1, -1, -1]], dtype=np.float32),
    }
    kernel = kernels.get(strength)
    if kernel is None:
        raise ValueError("Sharpen strength must be Light, Medium, or Strong.")
    return cv2.filter2D(image, ddepth=-1, kernel=kernel)


def apply_edge_detection(image: CvImage, low_threshold: int, high_threshold: int) -> CvImage:
    """Return an edge map generated with the Canny detector."""
    low = max(0, int(low_threshold))
    high = max(0, int(high_threshold))
    if high < low:
        low, high = high, low

    if image.ndim == 2:
        gray_image = image
    elif image.ndim == 3 and image.shape[2] == 3:
        gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    elif image.ndim == 3 and image.shape[2] == 4:
        gray_image = cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    else:
        raise ValueError("Unsupported image format for edge detection.")

    return cv2.Canny(gray_image, threshold1=low, threshold2=high)


def apply_threshold(image: CvImage, threshold_value: int) -> CvImage:
    """Return a binary thresholded copy of the image."""
    gray_image = _to_grayscale(image)
    threshold = max(0, min(255, int(threshold_value)))
    _retval, binary_image = cv2.threshold(gray_image, threshold, 255, cv2.THRESH_BINARY)
    return binary_image


def apply_adaptive_threshold(image: CvImage, block_size: int, c_value: int) -> CvImage:
    """Return an adaptively thresholded copy of the image."""
    gray_image = _to_grayscale(image)
    block = _validate_odd_kernel_size(block_size)
    c_offset = int(c_value)
    return cv2.adaptiveThreshold(
        gray_image,
        maxValue=255,
        adaptiveMethod=cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        thresholdType=cv2.THRESH_BINARY,
        blockSize=block,
        C=c_offset,
    )


def apply_histogram_equalization(image: CvImage) -> CvImage:
    """Return a histogram-equalized copy of the image."""
    if image.ndim == 2:
        return cv2.equalizeHist(image)

    if image.ndim == 3 and image.shape[2] == 3:
        ycrcb_image = cv2.cvtColor(image, cv2.COLOR_BGR2YCrCb)
        ycrcb_image[:, :, 0] = cv2.equalizeHist(ycrcb_image[:, :, 0])
        return cv2.cvtColor(ycrcb_image, cv2.COLOR_YCrCb2BGR)

    if image.ndim == 3 and image.shape[2] == 4:
        bgr_image = image[:, :, :3]
        alpha_channel = image[:, :, 3:4]
        equalized_bgr = apply_histogram_equalization(bgr_image)
        return np.concatenate((equalized_bgr, alpha_channel), axis=2)

    raise ValueError("Unsupported image format for histogram equalization.")


def convert_to_hsv(image: CvImage) -> CvImage:
    """Return the image converted to HSV color space."""
    if image.ndim == 2:
        bgr_image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        return cv2.cvtColor(bgr_image, cv2.COLOR_BGR2HSV)
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    if image.ndim == 3 and image.shape[2] == 4:
        bgr_image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
        return cv2.cvtColor(bgr_image, cv2.COLOR_BGR2HSV)
    raise ValueError("Unsupported image format for HSV conversion.")


def convert_to_lab(image: CvImage) -> CvImage:
    """Return the image converted to LAB color space."""
    if image.ndim == 2:
        bgr_image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        return cv2.cvtColor(bgr_image, cv2.COLOR_BGR2LAB)
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
    if image.ndim == 3 and image.shape[2] == 4:
        bgr_image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
        return cv2.cvtColor(bgr_image, cv2.COLOR_BGR2LAB)
    raise ValueError("Unsupported image format for LAB conversion.")


def _validate_odd_kernel_size(kernel_size: int) -> int:
    kernel = int(kernel_size)
    if kernel < 3 or kernel > 15 or kernel % 2 == 0:
        raise ValueError("Kernel size must be an odd integer between 3 and 15.")
    return kernel


def _to_grayscale(image: CvImage) -> CvImage:
    """Convert a supported image into grayscale."""
    if image.ndim == 2:
        return image
    if image.ndim == 3 and image.shape[2] == 3:
        return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if image.ndim == 3 and image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2GRAY)
    raise ValueError("Unsupported image format for grayscale processing.")
