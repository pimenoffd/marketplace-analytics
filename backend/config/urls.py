from django.contrib import admin
from django.core.exceptions import ObjectDoesNotExist
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.urls import path
from ninja import NinjaAPI

from analytics.api import router as reports
from assistant.api import router as assistant
from ledger.api import router as ledger

from .demo_auth import DemoLoginView, DemoLogoutView, session_check, session_info

api = NinjaAPI(title="Marketplace Analytics")
api.add_router("", ledger)
api.add_router("/reports", reports)
api.add_router("/assistant", assistant)


@api.exception_handler(ObjectDoesNotExist)
def missing(request, exc):
    return JsonResponse({"detail": "Данные не найдены"}, status=404)


@api.exception_handler(ValueError)
def invalid(request, exc):
    return JsonResponse({"detail": "Проверьте параметры запроса"}, status=422)


def ready(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"ready": False}, status=503)
    return JsonResponse({"ready": True})


urlpatterns = [
    path("login/", DemoLoginView.as_view(), name="login"),
    path("logout/", DemoLogoutView.as_view(), name="logout"),
    path("_demo/session", session_check),
    path("api/session", session_info),
    path("health/live", lambda request: JsonResponse({"live": True})),
    path("health/ready", ready),
    path("api/", api.urls),
    path("admin/", admin.site.urls),
]
