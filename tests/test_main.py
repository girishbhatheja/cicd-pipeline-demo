import pytest

from app.main import create_app


@pytest.fixture()
def client():
    return create_app().test_client()


def test_healthz(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


def test_list_servers(client):
    resp = client.get("/api/servers")
    assert resp.status_code == 200
    assert len(resp.get_json()) == 3


def test_filter_servers_by_status(client):
    resp = client.get("/api/servers?status=stopped")
    assert resp.get_json() == []


def test_get_unknown_server_returns_404(client):
    assert client.get("/api/servers/999").status_code == 404


def test_metrics_are_exposed(client):
    client.get("/healthz")
    body = client.get("/metrics").get_data(as_text=True)
    assert "app_http_requests_total" in body
