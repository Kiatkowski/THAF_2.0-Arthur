"""Compatibility entry point for ``uvicorn main:app``."""

from thaf_api.application import app

__all__ = ["app"]
