from django.conf import settings
from django.http import JsonResponse


class ApiKeyMiddleware:
    """Simple API-key check for /api/* except OAuth routes.

    If settings.API_KEY is empty, the check is skipped (dev/testing).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path or ""

        if path.startswith("/api/") and not path.startswith("/api/oauth/"):
            api_key = getattr(settings, "API_KEY", "")
            if api_key:
                hdr = request.headers.get("X-Api-Key")
                if hdr != api_key:
                    return JsonResponse({"detail": "Invalid API key"}, status=401)
        return self.get_response(request)
