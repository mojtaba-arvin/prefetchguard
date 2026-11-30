"""Optional PrefetchGuard OpenTelemetry export."""

from .exporter import ExportResult, OtelExporter, TelemetryConfigurationError

__all__ = ["ExportResult", "OtelExporter", "TelemetryConfigurationError"]
__version__ = "1.0.0-rc.1"
