import os
import tempfile
import secrets
import pytest
from fastapi.testclient import TestClient

work = tempfile.TemporaryDirectory()
password = secrets.token_urlsafe()
os.environ.update(
    DATABASE_URL=os.getenv("TEST_DATABASE_URL", f"sqlite:///{work.name}/test.db"),
    SEED_DEMO="true",
    DEMO_ACCESS="true",
    SECURE_COOKIE="false",
    GEMINI_API_KEY="",
    ADMIN_PASSWORD=password,
    DATA_DIR=work.name,
    CURRENCY="INR",
)
from api.main import app
from api.init import initialize
from api.db import Session


@pytest.fixture(scope="session", autouse=True)
def prepared():
    initialize()


@pytest.fixture
def db():
    with Session() as db:
        yield db


@pytest.fixture
def client():
    with TestClient(app, headers={"X-RetailMind": "1"}) as c:
        yield c


@pytest.fixture
def demo(client):
    assert client.post("/api/demo").status_code == 200
    return client


@pytest.fixture
def admin(client):
    assert (
        client.post(
            "/api/login", json=dict(name="admin", password=password)
        ).status_code
        == 200
    )
    return client
