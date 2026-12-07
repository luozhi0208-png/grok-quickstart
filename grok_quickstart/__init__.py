"""Minimal builder toolkit for the xAI Grok API."""

from .client import (
    DEFAULT_BASE_URL,
    DEFAULT_MODEL,
    DEFAULT_TIMEOUT,
    GrokAPIError,
    GrokAuthError,
    GrokClient,
    GrokError,
    GrokNetworkError,
    GrokRateLimitError,
    StreamMetrics,
)

__version__ = "0.2.0"

__all__ = [
    "DEFAULT_BASE_URL",
    "DEFAULT_MODEL",
    "DEFAULT_TIMEOUT",
    "GrokAPIError",
    "GrokAuthError",
    "GrokClient",
    "GrokError",
    "GrokNetworkError",
    "GrokRateLimitError",
    "StreamMetrics",
    "__version__",
]
