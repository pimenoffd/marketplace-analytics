from django.conf import settings
from django.contrib.auth.views import LoginView, LogoutView
from django.core.cache import cache
from django.http import HttpResponse, JsonResponse
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@method_decorator(never_cache, name="dispatch")
class DemoLoginView(LoginView):
    template_name = "config/login.html"
    next_page = "/"
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        # The demo uses one Gunicorn worker; this limit covers its login attempts.
        key = "demo-login-attempts"
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.add(key, 1, timeout=60)
            attempts = 1
        if attempts > 30:
            context = self.get_context_data(form=self.get_form(), login_limited=True)
            return self.render_to_response(context, status=429)
        return super().post(request, *args, **kwargs)


@method_decorator(never_cache, name="dispatch")
class DemoLogoutView(LogoutView):
    next_page = "/login/"


@never_cache
@require_GET
def session_check(request):
    if not settings.DEMO_HOST or request.user.is_authenticated:
        return HttpResponse(status=204)
    return HttpResponse(status=401)


@never_cache
@require_GET
def session_info(request):
    if not settings.DEMO_HOST:
        return JsonResponse({"enabled": False})
    return JsonResponse({"enabled": True, "username": request.user.get_username()})
