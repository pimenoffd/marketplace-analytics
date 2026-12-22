from django.conf import settings
from django.http import JsonResponse
from django.middleware.csrf import CsrfViewMiddleware
from django.utils.cache import patch_cache_control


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


def demo_session(get_response):
    csrf = CsrfViewMiddleware(get_response)

    def middleware(request):
        if settings.DEMO_HOST and (request.path == "/api" or request.path.startswith("/api/")):
            if not request.user.is_authenticated:
                response = JsonResponse({"detail": "Требуется вход"}, status=401)
                patch_cache_control(response, no_store=True)
                return response
            if request.method not in {"GET", "HEAD", "OPTIONS", "TRACE"}:
                # Ninja views are CSRF-exempt; check session-authenticated requests here.
                rejected = csrf.process_view(request, lambda request: None, (), {})
                if rejected:
                    return rejected
        return get_response(request)

    return middleware
