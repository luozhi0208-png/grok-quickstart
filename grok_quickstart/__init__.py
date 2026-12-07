"""A tiny, OpenAI-compatible client and CLI for the xAI Grok API."""

from .client import DEFAULT_BASE_URL, DEFAULT_MODEL, GrokClient, GrokError

__all__ = ["DEFAULT_BASE_URL", "DEFAULT_MODEL", "GrokClient", "GrokError"]
__version__ = "0.1.0"
