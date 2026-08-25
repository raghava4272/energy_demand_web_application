"""Domain-specific backend errors."""


class ModelArtifactError(RuntimeError):
    """Raised when a required model artifact is unavailable or incompatible."""


class ModelInferenceError(RuntimeError):
    """Raised when an active model cannot produce a valid prediction."""


class MeterHistoryError(ValueError):
    """Raised when meter history violates the BTX runtime input contract."""


class MeterHistoryNotFoundError(LookupError):
    """Raised when no meter history has been registered for a building."""


class PatchTSTInputError(ValueError):
    """Raised when live history cannot satisfy the PatchTST input contract."""


class PatchTSTRuntimeError(RuntimeError):
    """Raised when PatchTST inference is unavailable or returns invalid output."""


class WeatherHistoryError(RuntimeError):
    """Raised when aligned hourly weather cannot be retrieved or validated."""
