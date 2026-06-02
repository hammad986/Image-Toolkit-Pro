"""Professional batch image processing workflow engine."""

from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from time import perf_counter
from typing import Callable

from core.detection import DetectionError, detect_all, detect_eyes, detect_faces, detect_smiles
from core.filters import (
    apply_edge_detection,
    apply_gaussian_blur,
    apply_grayscale,
    apply_median_blur,
    apply_sharpen,
)
from core.transforms import resize_image
from utils.constants import SUPPORTED_IMAGE_SUFFIXES
from utils.file_manager import FileOperationError, ImageWriteError, open_image, save_image
from utils.image_utils import CvImage


BATCH_OPERATIONS = (
    "Resize",
    "Grayscale",
    "Gaussian Blur",
    "Median Blur",
    "Sharpen",
    "Edge Detection",
    "Face Detection",
    "Eye Detection",
    "Smile Detection",
    "Detect All",
)

DETECTION_BATCH_OPERATIONS = ("Face Detection", "Eye Detection", "Smile Detection", "Detect All")


class BatchProcessingError(Exception):
    """Raised when a batch job configuration or report operation is invalid."""


@dataclass(slots=True)
class BatchJobConfig:
    """User-selected batch job configuration."""

    input_dir: Path
    output_dir: Path
    operation: str
    parameters: dict[str, int | str]


@dataclass(slots=True)
class BatchProgress:
    """Progress snapshot emitted while a batch job is running."""

    current_file: str
    files_completed: int
    files_remaining: int
    percent_complete: float
    elapsed_seconds: float
    estimated_remaining_seconds: float


@dataclass(slots=True)
class BatchFileResult:
    """Per-file batch processing result."""

    filename: str
    status: str
    error: str
    processing_time_seconds: float
    faces: int = 0
    eyes: int = 0
    smiles: int = 0


@dataclass(slots=True)
class BatchReport:
    """Final summary report for a batch processing job."""

    total_files: int
    successful_files: int
    failed_files: int
    cancelled: bool
    processing_time_seconds: float
    operation: str
    input_folder: str
    output_folder: str
    total_faces: int = 0
    total_eyes: int = 0
    total_smiles: int = 0
    average_detection_time_ms: float = 0.0


ProgressCallback = Callable[[BatchProgress], None]
LogCallback = Callable[[BatchFileResult], None]
CancelCallback = Callable[[], bool]


class BatchProcessor:
    """Processes image folders safely, one file at a time."""

    def process(
        self,
        config: BatchJobConfig,
        on_progress: ProgressCallback | None = None,
        on_log: LogCallback | None = None,
        should_cancel: CancelCallback | None = None,
    ) -> BatchReport:
        """Run a batch job and write log/report files into the output folder."""
        normalized_config = self._validate_config(config)
        image_paths = self._discover_images(normalized_config.input_dir)
        total_files = len(image_paths)
        start_time = perf_counter()
        successful_files = 0
        failed_files = 0
        cancelled = False
        results: list[BatchFileResult] = []

        self._emit_progress(
            on_progress,
            current_file="-",
            files_completed=0,
            total_files=total_files,
            started_at=start_time,
        )

        for index, image_path in enumerate(image_paths):
            if should_cancel is not None and should_cancel():
                cancelled = True
                break

            self._emit_progress(
                on_progress,
                current_file=image_path.name,
                files_completed=index,
                total_files=total_files,
                started_at=start_time,
            )

            result = self._process_single_file(normalized_config, image_path)
            results.append(result)
            if result.status == "success":
                successful_files += 1
            else:
                failed_files += 1
            if on_log is not None:
                on_log(result)

            self._emit_progress(
                on_progress,
                current_file=image_path.name,
                files_completed=index + 1,
                total_files=total_files,
                started_at=start_time,
            )

        processing_time = perf_counter() - start_time
        total_faces = sum(result.faces for result in results)
        total_eyes = sum(result.eyes for result in results)
        total_smiles = sum(result.smiles for result in results)
        detection_times = [
            result.processing_time_seconds * 1000.0
            for result in results
            if result.status == "success" and normalized_config.operation in DETECTION_BATCH_OPERATIONS
        ]
        report = BatchReport(
            total_files=total_files,
            successful_files=successful_files,
            failed_files=failed_files,
            cancelled=cancelled,
            processing_time_seconds=processing_time,
            operation=normalized_config.operation,
            input_folder=str(normalized_config.input_dir),
            output_folder=str(normalized_config.output_dir),
            total_faces=total_faces,
            total_eyes=total_eyes,
            total_smiles=total_smiles,
            average_detection_time_ms=sum(detection_times) / len(detection_times) if detection_times else 0.0,
        )
        self._write_log(normalized_config.output_dir, results)
        self._write_report(normalized_config.output_dir, report)
        if normalized_config.operation in DETECTION_BATCH_OPERATIONS:
            self._write_detection_reports(normalized_config.output_dir, results, report)
        return report

    def _process_single_file(self, config: BatchJobConfig, image_path: Path) -> BatchFileResult:
        started_at = perf_counter()
        try:
            document = open_image(image_path)
            processed_image, detection_stats = self._apply_operation(
                document.image,
                config.operation,
                config.parameters,
            )
            output_path = self._build_output_path(config.output_dir, image_path.name)
            save_image(processed_image, output_path)
            return BatchFileResult(
                filename=image_path.name,
                status="success",
                error="",
                processing_time_seconds=perf_counter() - started_at,
                faces=detection_stats["faces"],
                eyes=detection_stats["eyes"],
                smiles=detection_stats["smiles"],
            )
        except (FileNotFoundError, FileOperationError, ImageWriteError, DetectionError, ValueError, OSError) as exc:
            return BatchFileResult(
                filename=image_path.name,
                status="failed",
                error=str(exc),
                processing_time_seconds=perf_counter() - started_at,
            )

    def _apply_operation(
        self,
        image: CvImage,
        operation: str,
        parameters: dict[str, int | str],
    ) -> tuple[CvImage, dict[str, int]]:
        if operation == "Resize":
            width = int(parameters["width"])
            height = int(parameters["height"])
            return resize_image(image, width, height), _empty_detection_stats()
        if operation == "Grayscale":
            return apply_grayscale(image), _empty_detection_stats()
        if operation == "Gaussian Blur":
            return apply_gaussian_blur(image, int(parameters["kernel_size"])), _empty_detection_stats()
        if operation == "Median Blur":
            return apply_median_blur(image, int(parameters["kernel_size"])), _empty_detection_stats()
        if operation == "Sharpen":
            return apply_sharpen(image, str(parameters["strength"])), _empty_detection_stats()
        if operation == "Edge Detection":
            return (
                apply_edge_detection(
                    image,
                    int(parameters["low_threshold"]),
                    int(parameters["high_threshold"]),
                ),
                _empty_detection_stats(),
            )
        if operation == "Face Detection":
            return detect_faces(image)
        if operation == "Eye Detection":
            return detect_eyes(image)
        if operation == "Smile Detection":
            return detect_smiles(image)
        if operation == "Detect All":
            return detect_all(image)
        raise BatchProcessingError(f"Unsupported batch operation: {operation}")

    def _validate_config(self, config: BatchJobConfig) -> BatchJobConfig:
        input_dir = Path(config.input_dir).expanduser().resolve()
        output_dir = Path(config.output_dir).expanduser().resolve()

        if not input_dir.exists() or not input_dir.is_dir():
            raise BatchProcessingError(f"Input folder does not exist: {input_dir}")
        if input_dir == output_dir:
            raise BatchProcessingError("Input and output folders must be different to protect original files.")
        output_dir.mkdir(parents=True, exist_ok=True)
        if not output_dir.is_dir():
            raise BatchProcessingError(f"Output path is not a folder: {output_dir}")
        if config.operation not in BATCH_OPERATIONS:
            raise BatchProcessingError(f"Unsupported batch operation: {config.operation}")
        self._validate_parameters(config.operation, config.parameters)
        return BatchJobConfig(
            input_dir=input_dir,
            output_dir=output_dir,
            operation=config.operation,
            parameters=config.parameters.copy(),
        )

    def _validate_parameters(self, operation: str, parameters: dict[str, int | str]) -> None:
        if operation == "Resize":
            width = int(parameters.get("width", 0))
            height = int(parameters.get("height", 0))
            if width <= 0 or height <= 0:
                raise BatchProcessingError("Resize width and height must be positive integers.")
        elif operation in {"Gaussian Blur", "Median Blur"}:
            kernel_size = int(parameters.get("kernel_size", 0))
            if kernel_size < 3 or kernel_size > 15 or kernel_size % 2 == 0:
                raise BatchProcessingError("Blur kernel size must be an odd integer between 3 and 15.")
        elif operation == "Sharpen":
            if str(parameters.get("strength", "")) not in {"Light", "Medium", "Strong"}:
                raise BatchProcessingError("Sharpen strength must be Light, Medium, or Strong.")
        elif operation == "Edge Detection":
            low = int(parameters.get("low_threshold", -1))
            high = int(parameters.get("high_threshold", -1))
            if low < 0 or high < 0 or low > 255 or high > 255:
                raise BatchProcessingError("Edge thresholds must be between 0 and 255.")

    def _discover_images(self, input_dir: Path) -> list[Path]:
        image_paths = sorted(
            path
            for path in input_dir.iterdir()
            if path.is_file() and path.suffix.lower() in SUPPORTED_IMAGE_SUFFIXES
        )
        if not image_paths:
            raise BatchProcessingError(f"No supported images found in: {input_dir}")
        return image_paths

    def _build_output_path(self, output_dir: Path, filename: str) -> Path:
        candidate = output_dir / filename
        if not candidate.exists():
            return candidate

        stem = candidate.stem
        suffix = candidate.suffix
        counter = 1
        while True:
            unique_candidate = output_dir / f"{stem}_processed_{counter}{suffix}"
            if not unique_candidate.exists():
                return unique_candidate
            counter += 1

    def _emit_progress(
        self,
        callback: ProgressCallback | None,
        current_file: str,
        files_completed: int,
        total_files: int,
        started_at: float,
    ) -> None:
        if callback is None:
            return
        elapsed = perf_counter() - started_at
        files_remaining = max(total_files - files_completed, 0)
        percent_complete = (files_completed / total_files * 100.0) if total_files else 0.0
        estimated_remaining = 0.0
        if files_completed > 0:
            average_time = elapsed / files_completed
            estimated_remaining = average_time * files_remaining
        callback(
            BatchProgress(
                current_file=current_file,
                files_completed=files_completed,
                files_remaining=files_remaining,
                percent_complete=percent_complete,
                elapsed_seconds=elapsed,
                estimated_remaining_seconds=estimated_remaining,
            )
        )

    def _write_log(self, output_dir: Path, results: list[BatchFileResult]) -> None:
        lines = ["filename\tstatus\terror\tprocessing_time_seconds\tfaces\teyes\tsmiles"]
        for result in results:
            lines.append(
                f"{result.filename}\t{result.status}\t{result.error}\t"
                f"{result.processing_time_seconds:.4f}\t{result.faces}\t{result.eyes}\t{result.smiles}"
            )
        log_path = output_dir / "batch_log.txt"
        try:
            log_path.write_text("\n".join(lines), encoding="utf-8")
        except OSError as exc:
            raise BatchProcessingError(f"Failed to write batch log: {log_path}") from exc

    def _write_report(self, output_dir: Path, report: BatchReport) -> None:
        report_path = output_dir / "batch_report.json"
        try:
            report_path.write_text(json.dumps(asdict(report), indent=2), encoding="utf-8")
        except OSError as exc:
            raise BatchProcessingError(f"Failed to write batch report: {report_path}") from exc

    def _write_detection_reports(
        self,
        output_dir: Path,
        results: list[BatchFileResult],
        report: BatchReport,
    ) -> None:
        records = [
            {
                "filename": result.filename,
                "faces": result.faces,
                "eyes": result.eyes,
                "smiles": result.smiles,
                "processing_time_ms": round(result.processing_time_seconds * 1000.0, 2),
                "status": result.status,
                "error": result.error,
            }
            for result in results
        ]
        summary = {
            "total_images": report.total_files,
            "successful_images": report.successful_files,
            "failed_images": report.failed_files,
            "cancelled": report.cancelled,
            "total_faces": report.total_faces,
            "total_eyes": report.total_eyes,
            "total_smiles": report.total_smiles,
            "average_detection_time": round(report.average_detection_time_ms, 2),
            "operation": report.operation,
            "input_folder": report.input_folder,
            "output_folder": report.output_folder,
        }

        json_path = output_dir / "detection_report.json"
        csv_path = output_dir / "detection_report.csv"
        try:
            json_path.write_text(
                json.dumps({"summary": summary, "images": records}, indent=2),
                encoding="utf-8",
            )
            with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
                writer = csv.DictWriter(
                    csv_file,
                    fieldnames=[
                        "filename",
                        "faces",
                        "eyes",
                        "smiles",
                        "processing_time_ms",
                        "status",
                        "error",
                    ],
                )
                writer.writeheader()
                writer.writerows(records)
        except OSError as exc:
            raise BatchProcessingError("Failed to write detection reports.") from exc


def _empty_detection_stats() -> dict[str, int]:
    return {
        "faces": 0,
        "eyes": 0,
        "smiles": 0,
    }
