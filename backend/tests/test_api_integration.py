from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_health_endpoints():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"

    status_resp = client.get("/api/health/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert "yolo_model_loaded" in status_data
    assert "device" in status_data
    assert "keys" in status_data
    assert status_data["keys"]["algorithm_roi"] == "AES-256-GCM"

def test_simulation_scenarios_list():
    response = client.get("/api/simulation/scenarios")
    assert response.status_code == 200
    scenarios = response.json()
    assert len(scenarios) == 8
    assert scenarios[0]["id"] == "SCN-01"

def test_simulation_run_scn01():
    response = client.post("/api/simulation/run/SCN-01")
    assert response.status_code == 200
    data = response.json()
    assert data["is_simulated"] is True
    assert "package_id" in data["results"]
    assert len(data["results"]["step_outputs"]) > 0

def test_overview_metrics():
    response = client.get("/api/history/metrics")
    assert response.status_code == 200
    metrics = response.json()
    assert "total_images" in metrics
    assert "sensitive_rois" in metrics
