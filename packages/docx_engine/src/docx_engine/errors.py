"""Engine exception types.

Purpose: one safe, content-free exception carrying a stable machine code.
Security: messages must never contain document text; only part names/counts.
Used by: package, xmlutil, formatter, profile, API upload route (Day 2).
"""
from __future__ import annotations


class EngineError(Exception):
    """Base class. ``code`` is stable and safe to show to clients."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class PackageError(EngineError):
    """The uploaded file is not an acceptable DOCX package (rejected before parsing)."""


class ProfileError(EngineError):
    """A formatting profile is invalid or tries to enable an unconfirmed rule."""
