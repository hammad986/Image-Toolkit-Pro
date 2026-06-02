"""Reusable webcam lifecycle and real-time frame utilities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np

from core.detection import DetectionError, detect_all, detect_eyes, detect_faces, detect_smiles
from utils.image_utils import CvImage


WEBCAM_MODES = ("Normal", "Face Detection", "Eye Detection", "Smile Detection", "Detect All")
RECORDING_MODES = ("Raw Feed", "Detection Feed")


@dataclass(slots=True)
class WebcamMetrics:
    """Current webcam performance metrics."""

    current_fps: float = 0.0
    average_fps: float = 0.0


@dataclass(slots=True)
class WebcamFrameResult:
    """Processed frame bundle returned to the GUI layer."""

    frame: CvImage
    metrics: WebcamMetrics
    detection_stats: dict[str, int]
    mode: str


@dataclass(slots=True)
class RecordingStats:
    """Runtime statistics for the current or last recording session."""

    is_recording: bool = False
    output_path: Path | None = None
    mode: str = "Raw Feed"
    duration_seconds: float = 0.0
    frames_recorded: int = 0
    average_fps: float = 0.0
    resolution: tuple[int, int] | None = None
    detection_count: int = 0


class WebcamError(Exception):
    """Base webcam exception."""


class CameraUnavailableError(WebcamError):
    """Raised when the camera cannot be opened."""


class CameraReadError(WebcamError):
    """Raised when a camera frame cannot be read."""


class ScreenshotError(WebcamError):
    """Raised when screenshot capture fails."""


class RecordingError(WebcamError):
    """Raised when video recording cannot start, write, or stop safely."""


class WebcamProcessingError(WebcamError):
    """Raised when a live frame cannot be processed."""


class WebcamEngine:
    """Manages camera lifecycle, frame access, screenshots, FPS tracking, and live modes."""

    def __init__(self) -> None:
        self._capture: cv2.VideoCapture | None = None
        self._device_index: int | None = None
        self._current_frame: CvImage | None = None
        self._current_output_frame: CvImage | None = None
        self._last_frame_time: float | None = None
        self._frame_count = 0
        self._fps_sum = 0.0
        self._current_fps = 0.0
        self._average_fps = 0.0
        self._mode = "Normal"
        self._writer: cv2.VideoWriter | None = None
        self._recording_mode = "Raw Feed"
        self._recording_path: Path | None = None
        self._recording_start_time: float | None = None
        self._recording_frames = 0
        self._recording_resolution: tuple[int, int] | None = None
        self._recording_detection_count = 0

    @property
    def is_running(self) -> bool:
        """Return whether the camera is currently active."""
        return self._capture is not None and self._capture.isOpened()

    @property
    def mode(self) -> str:
        """Return the current live processing mode."""
        return self._mode

    def is_recording(self) -> bool:
        """Return whether a video recording is currently active."""
        return self._writer is not None and self._writer.isOpened()

    def start_camera(self, device_index: int = 0) -> None:
        """Open the webcam device and reset runtime metrics."""
        self.stop_camera()

        capture = cv2.VideoCapture(device_index)
        if not capture.isOpened():
            capture.release()
            raise CameraUnavailableError(
                "Unable to open the webcam. Check whether the camera is connected, busy, or blocked by permissions."
            )

        self._capture = capture
        self._device_index = device_index
        self._current_frame = None
        self._current_output_frame = None
        self._last_frame_time = None
        self._frame_count = 0
        self._fps_sum = 0.0
        self._current_fps = 0.0
        self._average_fps = 0.0

    def stop_camera(self) -> None:
        """Release the webcam and clear transient state."""
        if self.is_recording():
            self.stop_recording()
        if self._capture is not None:
            self._capture.release()
        self._capture = None
        self._device_index = None
        self._current_frame = None
        self._current_output_frame = None
        self._last_frame_time = None
        self._frame_count = 0
        self._fps_sum = 0.0
        self._current_fps = 0.0
        self._average_fps = 0.0

    def set_mode(self, mode: str) -> None:
        """Switch the live processing mode without restarting the camera."""
        if mode not in WEBCAM_MODES:
            raise WebcamProcessingError(f"Unsupported webcam mode: {mode}")
        self._mode = mode

    def read_frame(self) -> WebcamFrameResult:
        """Read, process, and return the next webcam frame."""
        if not self.is_running or self._capture is None:
            raise CameraUnavailableError("The webcam is not currently running.")

        success, frame = self._capture.read()
        if not success or frame is None:
            self.stop_camera()
            raise CameraReadError(
                "The webcam feed stopped unexpectedly. The camera may have been disconnected or is no longer available."
            )
        if frame.ndim not in (2, 3):
            raise WebcamProcessingError("The webcam returned a corrupted frame format.")

        self._current_frame = frame
        processed_frame, detection_stats = self._process_frame(frame)
        self._current_output_frame = processed_frame
        metrics = self.calculate_fps()

        return WebcamFrameResult(
            frame=processed_frame,
            metrics=metrics,
            detection_stats=detection_stats,
            mode=self._mode,
        )

    def capture_screenshot(self, output_dir: Path) -> Path:
        """Save the current displayed frame into the screenshot output directory."""
        screenshot_frame = self._current_output_frame if self._current_output_frame is not None else self._current_frame
        if screenshot_frame is None:
            raise ScreenshotError("No webcam frame is available yet for screenshot capture.")

        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M_%S")
        file_path = output_dir / f"screenshot_{timestamp}.png"

        success = cv2.imwrite(str(file_path), screenshot_frame)
        if not success:
            raise ScreenshotError(f"Failed to save screenshot to {file_path}.")

        return file_path

    def start_recording(self, output_dir: Path, mode: str = "Raw Feed") -> Path:
        """Start recording webcam frames to an MP4 file."""
        if not self.is_running:
            raise RecordingError("Start the webcam before recording video.")
        if self.is_recording():
            raise RecordingError("A recording is already in progress.")
        if mode not in RECORDING_MODES:
            raise RecordingError(f"Unsupported recording mode: {mode}")

        frame = self._select_recording_frame(mode)
        if frame is None:
            raise RecordingError("No webcam frame is available yet. Wait for the live feed to appear before recording.")

        normalized_frame = self._normalize_recording_frame(frame)
        height, width = normalized_frame.shape[:2]
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y_%m_%d_%H_%M_%S")
        output_path = output_dir / f"recording_{timestamp}.mp4"

        fps = self._average_fps if self._average_fps >= 5.0 else 30.0
        writer = self._create_video_writer(output_path, fps, width, height)
        if not writer.isOpened():
            writer.release()
            raise RecordingError(
                "Unable to start video recording. The MP4 codec may be unavailable or the output folder may be blocked."
            )

        self._writer = writer
        self._recording_mode = mode
        self._recording_path = output_path
        self._recording_start_time = perf_counter()
        self._recording_frames = 0
        self._recording_resolution = (width, height)
        self._recording_detection_count = 0
        return output_path

    def stop_recording(self) -> RecordingStats:
        """Stop recording and return final session statistics."""
        stats = self.get_recording_stats()
        if self._writer is not None:
            self._writer.release()
        self._writer = None
        return stats

    def record_frame(
        self,
        raw_frame: CvImage | None = None,
        detection_frame: CvImage | None = None,
        detection_stats: dict[str, int] | None = None,
    ) -> RecordingStats:
        """Write one frame to the active recording, if recording is enabled."""
        if not self.is_recording() or self._writer is None:
            return self.get_recording_stats()

        selected_frame = raw_frame if self._recording_mode == "Raw Feed" else detection_frame
        if selected_frame is None:
            selected_frame = self._select_recording_frame(self._recording_mode)
        if selected_frame is None:
            raise RecordingError("No valid webcam frame is available for recording.")

        frame = self._normalize_recording_frame(selected_frame)
        if self._recording_mode == "Detection Feed":
            frame = self._add_detection_recording_overlay(frame, detection_stats or _empty_detection_stats())
        expected_resolution = self._recording_resolution
        if expected_resolution is not None:
            expected_width, expected_height = expected_resolution
            if frame.shape[1] != expected_width or frame.shape[0] != expected_height:
                frame = cv2.resize(frame, (expected_width, expected_height), interpolation=cv2.INTER_AREA)

        try:
            self._writer.write(frame)
        except cv2.error as exc:
            self.stop_recording()
            raise RecordingError(f"Failed to write video frame: {exc}") from exc

        self._recording_frames += 1
        if detection_stats is not None:
            self._recording_detection_count += sum(int(detection_stats.get(key, 0)) for key in ("faces", "eyes", "smiles"))
        return self.get_recording_stats()

    def get_recording_stats(self) -> RecordingStats:
        """Return current recording session statistics."""
        duration = 0.0
        if self._recording_start_time is not None:
            duration = max(0.0, perf_counter() - self._recording_start_time)
        average_fps = self._recording_frames / duration if duration > 0 else 0.0
        return RecordingStats(
            is_recording=self.is_recording(),
            output_path=self._recording_path,
            mode=self._recording_mode,
            duration_seconds=duration,
            frames_recorded=self._recording_frames,
            average_fps=average_fps,
            resolution=self._recording_resolution,
            detection_count=self._recording_detection_count,
        )

    def calculate_fps(self) -> WebcamMetrics:
        """Update and return current and average FPS based on frame timing."""
        now = perf_counter()
        if self._last_frame_time is not None:
            frame_delta = now - self._last_frame_time
            if frame_delta > 0:
                self._current_fps = 1.0 / frame_delta
                self._fps_sum += self._current_fps
                self._frame_count += 1
                self._average_fps = self._fps_sum / self._frame_count
        self._last_frame_time = now
        return WebcamMetrics(self._current_fps, self._average_fps)

    def _process_frame(self, frame: CvImage) -> tuple[CvImage, dict[str, int]]:
        try:
            if self._mode == "Normal":
                return frame, _empty_detection_stats()
            if self._mode == "Face Detection":
                return detect_faces(frame)
            if self._mode == "Eye Detection":
                return detect_eyes(frame)
            if self._mode == "Smile Detection":
                return detect_smiles(frame)
            if self._mode == "Detect All":
                return detect_all(frame)
        except DetectionError as exc:
            raise WebcamProcessingError(f"Live detection failed in {self._mode} mode: {exc}") from exc

        raise WebcamProcessingError(f"Unsupported webcam mode: {self._mode}")

    def _select_recording_frame(self, mode: str) -> CvImage | None:
        if mode == "Raw Feed":
            return self._current_frame
        if mode == "Detection Feed":
            return self._current_output_frame
        return None

    def _normalize_recording_frame(self, frame: CvImage) -> CvImage:
        if frame.ndim == 2:
            return cv2.cvtColor(frame, cv2.COLOR_GRAY2BGR)
        if frame.ndim == 3 and frame.shape[2] == 4:
            return cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        if frame.ndim == 3 and frame.shape[2] == 3:
            return np.ascontiguousarray(frame)
        raise RecordingError("The selected frame format cannot be recorded.")

    def _add_detection_recording_overlay(self, frame: CvImage, detection_stats: dict[str, int]) -> CvImage:
        overlay = frame.copy()
        text = (
            f"Mode: {self._mode} | Faces: {detection_stats['faces']} | "
            f"Eyes: {detection_stats['eyes']} | Smiles: {detection_stats['smiles']} | "
            f"FPS: {self._current_fps:.1f}"
        )
        cv2.rectangle(overlay, (10, 10), (min(frame.shape[1] - 10, 650), 48), (0, 0, 0), thickness=-1)
        cv2.putText(
            overlay,
            text,
            (18, 36),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        return overlay

    @staticmethod
    def _create_video_writer(output_path: Path, fps: float, width: int, height: int) -> cv2.VideoWriter:
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        return cv2.VideoWriter(str(output_path), fourcc, fps, (width, height))


def _empty_detection_stats() -> dict[str, int]:
    return {
        "faces": 0,
        "eyes": 0,
        "smiles": 0,
    }
