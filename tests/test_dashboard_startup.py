"""Exercise the dashboard without loading models or making outbound requests."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_and_health_load_from_another_directory(tmp_path):
    source = """
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)
assert 'GuiGazer' in client.get('/').text
assert client.get('/').status_code == 200
assert 'GuiGazer' in client.get('/static/index.html').text
assert client.get('/static/index.html').status_code == 200
response = client.get('/health')
assert response.status_code == 200
assert response.json() == {
    'status': 'healthy',
    'detector_loaded': False,
    'reasoner_loaded': False,
    'controller_loaded': False,
}
"""
    completed = subprocess.run(
        [sys.executable, "-c", source],
        cwd=tmp_path,
        env={
            **{key: value for key, value in os.environ.items()
               if key.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TMP", "TEMP"}},
            "PYTHONPATH": str(ROOT),
            "NVIDIA_API_KEY": "",
            "OPENAI_API_KEY": "",
        },
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert completed.returncode == 0, completed.stderr


def test_defaults_are_loopback_and_checkout_relative(monkeypatch):
    monkeypatch.delenv("HOST", raising=False)
    monkeypatch.delenv("DETECTOR_MODEL_PATH", raising=False)
    from config import SCREENSHOTS_DIR, Settings

    settings = Settings(_env_file=None)
    assert settings.host == "127.0.0.1"
    assert Path(settings.detector_model_path).parent.parent == ROOT / "detector"
    assert SCREENSHOTS_DIR == ROOT / "screenshots"
