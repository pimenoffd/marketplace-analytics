import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client, override_settings


@pytest.mark.django_db
@override_settings(
    DEMO_HOST="demo.example.com",
    ALLOWED_HOSTS=["demo.example.com"],
    SECURE_PROXY_SSL_HEADER=("HTTP_X_FORWARDED_PROTO", "https"),
    CSRF_TRUSTED_ORIGINS=["https://demo.example.com"],
)
def test_demo_session_and_csrf():
    cache.clear()
    get_user_model().objects.create_user(username="owner", password="secure-password")
    client = Client(enforce_csrf_checks=True, HTTP_HOST="demo.example.com", HTTP_X_FORWARDED_PROTO="https")
    assert client.get("/_demo/session").status_code == 401
    assert client.get("/api/reports/summary").status_code == 401
    assert client.get("/api/docs").status_code == 401

    login = client.get("/login/")
    assert login.status_code == 200
    token = login.cookies["csrftoken"].value
    assert client.post("/login/", {"username": "owner", "password": "secure-password"}).status_code == 403
    response = client.post(
        "/login/",
        {"username": "owner", "password": "secure-password", "csrfmiddlewaretoken": token},
        HTTP_ORIGIN="https://demo.example.com",
    )
    assert response.status_code == 302
    assert client.get("/_demo/session").status_code == 204
    assert client.get("/api/session").json() == {"enabled": True, "username": "owner"}
    headers = {"HTTP_ORIGIN": "https://demo.example.com"}
    assert client.post("/api/sales/preview", "{}", content_type="application/json", **headers).status_code == 403
    token = client.cookies["csrftoken"].value
    assert client.post(
        "/api/sales/preview", "{}", content_type="application/json", HTTP_X_CSRFTOKEN=token, **headers
    ).status_code == 422
    assert client.post("/logout/", **headers).status_code == 403
    assert client.post("/logout/", {"csrfmiddlewaretoken": token}, **headers).status_code == 302
    assert client.get("/_demo/session").status_code == 401


@pytest.mark.django_db
@override_settings(DEMO_HOST=None)
def test_local_session_info_and_api_remain_available():
    client = Client()
    assert client.get("/api/session").json() == {"enabled": False}
    assert client.get("/api/docs").status_code == 200
