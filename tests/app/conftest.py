"""Test configuration: block all network, provide FakeQuelle and fixed clock."""
import socket
import time
import pytest

from app.backend.datasource.fake import FakeQuelle
from app.backend.datasource.cache import Cache


# ---------- block network ---------------------------------------------------

def _no_network(self, address):
    raise OSError(f"Network disabled in tests: attempted connection to {address}")


@pytest.fixture(autouse=True)
def kein_netz(monkeypatch):
    monkeypatch.setattr(socket.socket, "connect", _no_network)


# ---------- fake data source ------------------------------------------------

@pytest.fixture
def fake_quelle():
    return FakeQuelle()


# ---------- in-memory cache -------------------------------------------------

@pytest.fixture
def cache(tmp_path):
    return Cache(tmp_path / "test.db")


# ---------- fixed clock -----------------------------------------------------

FIXED_TS = 1796306400  # 2026-12-03 10:00 UTC (a Wednesday, L&S open)


@pytest.fixture
def feste_zeit(monkeypatch):
    monkeypatch.setattr(time, "time", lambda: float(FIXED_TS))
    return FIXED_TS


# ---------- FastAPI test client ----------------------------------------------

@pytest.fixture
def client(fake_quelle, cache):
    from fastapi.testclient import TestClient
    from app.backend.main import app
    from app.backend import deps

    app.dependency_overrides[deps.get_quelle] = lambda: fake_quelle
    app.dependency_overrides[deps.get_cache] = lambda: cache
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
