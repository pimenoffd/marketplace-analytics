import pytest
from django.db import OperationalError


@pytest.mark.django_db
def test_health(client, monkeypatch):
    assert client.get("/health/ready").status_code == 200

    def unavailable():
        raise OperationalError

    monkeypatch.setattr("config.urls.connection.cursor", unavailable)
    assert client.get("/health/ready").status_code == 503
    assert client.get("/health/live").status_code == 200


def test_reject_cross_site_reset(client):
    response = client.post("/api/datasets/1/reset", HTTP_SEC_FETCH_SITE="cross-site")
    assert response.status_code == 403
