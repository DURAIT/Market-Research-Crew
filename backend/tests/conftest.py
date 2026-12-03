"""Keep test runs out of backend/data."""

from __future__ import annotations

import pytest

from app.config import settings


@pytest.fixture()
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "force_dry_run", False)
    return tmp_path
