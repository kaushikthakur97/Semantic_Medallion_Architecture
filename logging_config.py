"""
=============================================================================
LOGGING — Production-Grade Structured Logging
=============================================================================

Provides structured, JSON-formatted logging across all layers of the
Semantic Medallion Architecture.

Features:
  - JSON-structured log records for log aggregation (Datadog, Splunk, ELK)
  - Layer-level log routing (bronze.log, silver.log, etc.)
  - Correlation IDs for tracing a record across layers
  - W3C PROV-compatible provenance in log entries
  - Console + file dual output with configurable levels

Usage:
    from logging_config import get_logger
    log = get_logger("gold.risk_scoring")
    log.info("Property scored", property_id="PROP-001", risk_score=85)
=============================================================================
"""

import logging
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))

from config.settings import config


# ---------------------------------------------------------------------------
# JSON Structured Formatter
# ---------------------------------------------------------------------------

class JsonStructuredFormatter(logging.Formatter):
    """
    Formats log records as JSON with structured metadata.

    Output format:
    {
      "timestamp": "2026-06-10T14:30:00.000Z",
      "level": "INFO",
      "logger": "bronze.fema_client",
      "message": "Ingested batch",
      "records_fetched": 1000,
      "layer": "bronze",
      "correlation_id": "...",
      "module": "fema_api_client.py",
      "line": 142
    }
    """

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }

        # Add extra fields passed via `extra` dict
        for key in ("layer", "correlation_id", "pipeline_run_id",
                    "dataset", "batch_id", "records_processed",
                    "duration_ms", "error_type"):
            if hasattr(record, key):
                log_entry[key] = getattr(record, key)

        # Include all extra fields
        if hasattr(record, "extra_fields"):
            log_entry.update(record.extra_fields)

        return json.dumps(log_entry, default=str)


# ---------------------------------------------------------------------------
# Layer Log File Setup
# ---------------------------------------------------------------------------

def _setup_layer_log_files(log_dir: Path):
    """Create log files for each architecture layer."""
    log_dir.mkdir(parents=True, exist_ok=True)

    layers = ["bronze", "silver", "gold", "semantic", "ai", "orchestration", "spark"]
    handlers = {}

    for layer in layers:
        file_path = log_dir / f"{layer}.log"
        handler = logging.FileHandler(str(file_path), encoding="utf-8")
        handler.setLevel(logging.DEBUG)
        handler.setFormatter(JsonStructuredFormatter())
        handler.addFilter(LayerFilter(layer))
        handlers[layer] = handler

    return handlers


class LayerFilter(logging.Filter):
    """Filters log records to the appropriate layer-specific handler."""
    def __init__(self, layer: str):
        super().__init__()
        self.layer = layer

    def filter(self, record: logging.LogRecord) -> bool:
        record_layer = getattr(record, "layer", None)
        if record_layer:
            return record_layer == self.layer
        # If no layer set, check logger name
        return record.name.startswith(self.layer)


# ---------------------------------------------------------------------------
# Logger Factory
# ---------------------------------------------------------------------------

_log_initialized = False
_log_handlers = {}
_log_dir: Optional[Path] = None


def init_logging(log_dir: Optional[Path] = None,
                 console_level: int = logging.INFO,
                 file_level: int = logging.DEBUG) -> None:
    """
    Initialize the logging system.

    Args:
        log_dir: Directory for log files (default: data/logs/)
        console_level: Minimum log level for console output
        file_level: Minimum log level for file output
    """
    global _log_initialized, _log_handlers, _log_dir

    if _log_initialized:
        return

    _log_dir = log_dir or config.DATA_DIR / "logs"
    _log_dir.mkdir(parents=True, exist_ok=True)

    # Root logger
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # Console handler (human-readable)
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(console_level)
    console.setFormatter(logging.Formatter(
        fmt="%(asctime)s [%(levelname)-7s] %(name)-30s | %(message)s",
        datefmt="%H:%M:%S",
    ))
    root.addHandler(console)

    # Layer-based file handlers
    _log_handlers = _setup_layer_log_files(_log_dir)
    for handler in _log_handlers.values():
        handler.setLevel(file_level)
        root.addHandler(handler)

    # Master JSON log (all layers combined)
    master_handler = logging.FileHandler(
        str(_log_dir / "semantic_medallion.jsonl"), encoding="utf-8"
    )
    master_handler.setLevel(logging.DEBUG)
    master_handler.setFormatter(JsonStructuredFormatter())
    root.addHandler(master_handler)

    _log_initialized = True


def get_logger(name: str, layer: Optional[str] = None) -> logging.Logger:
    """
    Get a structured logger for a specific module.

    Args:
        name: Logger name (e.g., 'bronze.fema_client')
        layer: Architecture layer (auto-detected from name if not provided)
    """
    if not _log_initialized:
        init_logging()

    # Auto-detect layer from name
    if layer is None:
        for candidate in ["bronze", "silver", "gold", "semantic", "ai",
                          "orchestration", "spark"]:
            if name.startswith(candidate):
                layer = candidate
                break

    logger = logging.getLogger(name)

    # Add layer context adapter
    return LayerLoggerAdapter(logger, layer or "unknown")


class LayerLoggerAdapter(logging.LoggerAdapter):
    """
    Adapter that automatically adds layer context to log records.
    """

    def __init__(self, logger: logging.Logger, layer: str):
        super().__init__(logger, {"layer": layer})
        self.layer = layer

    def process(self, msg, kwargs):
        extra = kwargs.get("extra", {})
        extra["layer"] = self.layer
        kwargs["extra"] = extra
        return msg, kwargs

    def log_with_context(self, level: int, msg: str, **kwargs):
        """Log with additional structured context fields."""
        extra = kwargs.pop("extra", {})
        extra["extra_fields"] = kwargs
        self.log(level, msg, extra=extra)


# ---------------------------------------------------------------------------
# Convenience: Auto-initialize on import
# ---------------------------------------------------------------------------

init_logging()
