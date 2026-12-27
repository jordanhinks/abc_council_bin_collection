"""Minimal Home Assistant utilities for the integration tests."""

from datetime import datetime
from types import SimpleNamespace

dt = SimpleNamespace(now=datetime.now)


def slugify(value):
    return value.lower().replace(" ", "_")
