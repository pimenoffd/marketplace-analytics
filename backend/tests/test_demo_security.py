from django.http import HttpResponse
from django.test import RequestFactory, override_settings

from config.middleware import local_api


@override_settings(DEMO_HOST="demo.example.com")
def test_demo_api_write_requires_same_origin():
    middleware = local_api(lambda request: HttpResponse(status=204))
    factory = RequestFactory()
    for origin in (None, "https://evil.example.com", "http://demo.example.com"):
        headers = {"HTTP_ORIGIN": origin} if origin else {}
        request = factory.post("/api/datasets/1/reset", content_type="application/json", **headers)
        assert middleware(request).status_code == 403
    request = factory.post(
        "/api/datasets/1/reset", content_type="application/json", HTTP_ORIGIN="https://demo.example.com"
    )
    assert middleware(request).status_code == 204
