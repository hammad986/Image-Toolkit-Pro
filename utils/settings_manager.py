"""Persistent application settings and session state management."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
from typing import Any

from utils.constants import SETTINGS_FILE, WINDOW_HEIGHT, WINDOW_WIDTH


DEFAULT_RECENT_FILES_LIMIT = 10
EXPORT_FORMATS = ("PNG", "JPG")
THEME_OPTIONS = ("System", "Light", "Dark")


class SettingsError(Exception):
    """Raised when settings cannot be persisted."""


@dataclass(slots=True)
class UserPreferences:
    """User-configurable application preferences."""

    default_export_format: str = "PNG"
    theme_preference: str = "System"
    recent_files_limit: int = DEFAULT_RECENT_FILES_LIMIT


@dataclass(slots=True)
class SessionState:
    """Window and file-dialog state restored across launches."""

    window_geometry: str = f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}"
    last_opened_directory: str = ""


@dataclass(slots=True)
class AppSettings:
    """Top-level settings document."""

    preferences: UserPreferences = field(default_factory=UserPreferences)
    session: SessionState = field(default_factory=SessionState)
    recent_files: list[str] = field(default_factory=list)


class SettingsManager:
    """Loads, validates, mutates, and saves application settings."""

    def __init__(self, settings_path: Path = SETTINGS_FILE) -> None:
        self.settings_path = settings_path
        self.settings = self.load()

    def load(self) -> AppSettings:
        """Load settings from disk, falling back to defaults if absent or invalid."""
        if not self.settings_path.exists():
            return AppSettings()

        try:
            raw_data = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return AppSettings()

        return self._from_dict(raw_data)

    def save(self) -> None:
        """Persist current settings to disk."""
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.settings_path.write_text(json.dumps(asdict(self.settings), indent=2), encoding="utf-8")
        except OSError as exc:
            raise SettingsError(f"Unable to save settings to {self.settings_path}") from exc

    def add_recent_file(self, file_path: str | Path) -> None:
        """Add a file to the recent-files list and enforce the configured limit."""
        normalized_path = str(Path(file_path).expanduser().resolve())
        recent_files = [path for path in self.settings.recent_files if path != normalized_path]
        recent_files.insert(0, normalized_path)
        self.settings.recent_files = recent_files[: self.settings.preferences.recent_files_limit]
        self.save()

    def remove_recent_file(self, file_path: str | Path) -> None:
        """Remove a file from the recent-files list."""
        normalized_path = str(Path(file_path).expanduser())
        self.settings.recent_files = [
            path for path in self.settings.recent_files if path != normalized_path and Path(path) != Path(normalized_path)
        ]
        self.save()

    def update_preferences(
        self,
        default_export_format: str,
        theme_preference: str,
        recent_files_limit: int,
    ) -> None:
        """Validate and persist user preferences."""
        export_format = default_export_format.upper()
        if export_format not in EXPORT_FORMATS:
            raise SettingsError("Default export format must be PNG or JPG.")
        if theme_preference not in THEME_OPTIONS:
            raise SettingsError("Theme preference must be System, Light, or Dark.")
        if recent_files_limit < 1 or recent_files_limit > 20:
            raise SettingsError("Recent files limit must be between 1 and 20.")

        self.settings.preferences = UserPreferences(
            default_export_format=export_format,
            theme_preference=theme_preference,
            recent_files_limit=recent_files_limit,
        )
        self.settings.recent_files = self.settings.recent_files[:recent_files_limit]
        self.save()

    def update_session(self, window_geometry: str, last_opened_directory: str | Path | None = None) -> None:
        """Persist window geometry and the last directory used for file dialogs."""
        self.settings.session.window_geometry = window_geometry
        if last_opened_directory is not None:
            self.settings.session.last_opened_directory = str(Path(last_opened_directory).expanduser())
        self.save()

    def _from_dict(self, raw_data: dict[str, Any]) -> AppSettings:
        preferences_data = raw_data.get("preferences", {})
        session_data = raw_data.get("session", {})
        preferences = UserPreferences(
            default_export_format=str(preferences_data.get("default_export_format", "PNG")).upper(),
            theme_preference=str(preferences_data.get("theme_preference", "System")),
            recent_files_limit=self._coerce_recent_limit(preferences_data.get("recent_files_limit")),
        )
        if preferences.default_export_format not in EXPORT_FORMATS:
            preferences.default_export_format = "PNG"
        if preferences.theme_preference not in THEME_OPTIONS:
            preferences.theme_preference = "System"

        recent_files = [
            str(path)
            for path in raw_data.get("recent_files", [])
            if isinstance(path, str) and path.strip()
        ][: preferences.recent_files_limit]
        session = SessionState(
            window_geometry=str(session_data.get("window_geometry", f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")),
            last_opened_directory=str(session_data.get("last_opened_directory", "")),
        )
        return AppSettings(preferences=preferences, session=session, recent_files=recent_files)

    @staticmethod
    def _coerce_recent_limit(value: object) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return DEFAULT_RECENT_FILES_LIMIT
        return min(max(parsed, 1), 20)
