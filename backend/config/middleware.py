from django.conf import settings
from django.http import JsonResponse


def local_api(get_response):
    def middleware(request):
        if request.path.startswith("/api/"):
            if settings.DEMO_HOST and request.method not in {"GET", "HEAD", "OPTIONS"}:
                if request.headers.get("Origin") != f"https://{settings.DEMO_HOST}":
                    return JsonResponse({"detail": "Запрос с другого сайта"}, status=403)
            if request.headers.get("Sec-Fetch-Site") in {"cross-site", "same-site"}:
                return JsonResponse({"detail": "Запрос с другого сайта"}, status=403)
            if request.method == "POST" and request.content_type != "application/json":
                return JsonResponse({"detail": "Ожидается JSON"}, status=415)
        return get_response(request)

    return middleware
