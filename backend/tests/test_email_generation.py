from app.core.config import settings
from app.services.email_generation import _local_ollama_enabled


def test_local_ollama_is_disabled_without_an_endpoint(monkeypatch):
    monkeypatch.setattr(settings, "ollama_base_url", "", raising=False)
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5:3b", raising=False)
    assert _local_ollama_enabled() is False


def test_local_ollama_accepts_only_loopback_http_endpoints(monkeypatch):
    monkeypatch.setattr(settings, "ollama_model", "qwen2.5:3b", raising=False)
    for endpoint in ("http://localhost:11434", "http://127.0.0.1:11434", "http://[::1]:11434"):
        monkeypatch.setattr(settings, "ollama_base_url", endpoint, raising=False)
        assert _local_ollama_enabled() is True

    for endpoint in ("https://localhost:11434", "http://ollama.example.com:11434", "http://192.168.1.10:11434"):
        monkeypatch.setattr(settings, "ollama_base_url", endpoint, raising=False)
        assert _local_ollama_enabled() is False
