from __future__ import annotations

import pytest
from app.enforcement import CapabilityGateway
from app.main import create_app
from app.services.runtime_service import RuntimeService
from app.storage import Database
from fastapi.testclient import TestClient


@pytest.fixture()
def runtime(tmp_path):
    service = RuntimeService(Database(tmp_path / "test.db"))
    yield service
    service.db.close()


@pytest.fixture()
def gateway(runtime):
    return CapabilityGateway(runtime)


@pytest.fixture()
def api_client_factory():
    clients = []

    def factory(path):
        app = create_app(str(path))
        client = TestClient(app)
        clients.append((client, app.state.database))
        return client

    yield factory
    for client, database in reversed(clients):
        client.close()
        database.close()
