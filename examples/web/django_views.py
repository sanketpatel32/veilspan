"""Include these URLs in a Django project with its normal access controls."""

from django.http import JsonResponse
from django.urls import path
from django.views.decorators.http import require_POST

from .common import HEADERS, check_headers, mask


@require_POST
def redactions(request):
    status = check_headers(
        request.headers.get("content-type", ""),
        request.headers.get("content-length", ""),
    )
    if status:
        return JsonResponse(
            {"error": "invalid_request"}, status=status, headers=HEADERS
        )
    data, status = mask(request.body)
    return JsonResponse(data, status=status, headers=HEADERS)


urlpatterns = [path("v1/redactions", redactions)]
