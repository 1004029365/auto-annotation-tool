import sys

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.config.settings import Settings
from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app(Settings(environment="development"))) as test_client:
        yield test_client


def test_health(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"success": True, "data": {"status": "ok"}, "error": None}


def test_system_info_creates_sift(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    create_sift = cv2.SIFT_create
    created = []

    def track_sift_creation():
        sift = create_sift()
        created.append(sift)
        return sift

    monkeypatch.setattr(cv2, "SIFT_create", track_sift_creation)
    response = client.get("/api/v1/system/info")
    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "data": {
            "project_name": "auto-annotation-tool",
            "project_version": "0.1.0",
            "environment": "development",
            "python_version": ".".join(map(str, sys.version_info[:3])),
            "opencv_version": cv2.__version__,
            "numpy_version": np.__version__,
            "sift_available": True,
        },
        "error": None,
    }
    assert len(created) == 1


def test_sift_creation_failure_is_reported(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    def unavailable():
        raise cv2.error("Test OpenCV unavailable")

    monkeypatch.setattr(cv2, "SIFT_create", unavailable)
    assert client.get("/api/v1/system/info").json()["data"]["sift_available"] is False


def test_unknown_api_route_has_error_envelope(client: TestClient):
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
    assert response.json() == {
        "success": False,
        "data": None,
        "error": {"code": "NOT_FOUND", "message": "Not Found"},
    }


def test_development_cors_allows_local_frontend(client: TestClient):
    origin = "http://127.0.0.1:5173"
    response = client.get("/api/v1/health", headers={"Origin": origin})
    assert response.headers["Access-Control-Allow-Origin"] == origin
    response = client.get("/api/v1/health", headers={"Origin": "http://example.test"})
    assert "Access-Control-Allow-Origin" not in response.headers


def test_openapi_advertises_system_endpoints(client: TestClient):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert set(response.json()["paths"]) == {"/api/v1/health", "/api/v1/system/info"}
