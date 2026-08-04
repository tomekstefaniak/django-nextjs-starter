from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.response import Response
from rest_framework.views import APIView


@method_decorator(ensure_csrf_cookie, name="get")
class CsrfView(APIView):
    def get(self, request):
        # The response body is irrelevant - the point is the Set-Cookie:
        # csrftoken header that ensure_csrf_cookie attaches, so the SPA has a
        # token to mirror into X-CSRFToken on later writes
        return Response(status=204)
