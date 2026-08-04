import stripe
from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from billing.serializers import CheckoutSerializer, SubscriptionSerializer
from billing.services import (
    AlreadySubscribedError,
    NoSubscriptionError,
    PlanNotFoundError,
    create_checkout_session,
    create_portal_session,
    handle_webhook_event,
    sync_subscription_for_user,
)


class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            url = create_checkout_session(request.user, serializer.validated_data["plan_slug"])
        except PlanNotFoundError:
            return Response(status=status.HTTP_404_NOT_FOUND)
        except AlreadySubscribedError:
            return Response(status=status.HTTP_409_CONFLICT)

        return Response({"url": url})


class SubscriptionView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # No row means the user has never checked out - not an error, just nothing to show
        if not hasattr(request.user, "subscription"):
            return Response(status=status.HTTP_404_NOT_FOUND)

        return Response(SubscriptionSerializer(request.user.subscription).data)


class PortalView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            url = create_portal_session(request.user)
        except NoSubscriptionError:
            return Response(status=status.HTTP_404_NOT_FOUND)

        return Response({"url": url})


class SyncView(APIView):
    permission_classes = [IsAuthenticated]

    # Backup for a slow/missed webhook - called by the SPA right after a
    # checkout/portal redirect. Runs inline, not deferred like the webhook
    # below, since it's a single user-triggered request, not a Stripe burst.
    def post(self, request):
        sync_subscription_for_user(request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@method_decorator(csrf_exempt, name="dispatch")
class WebhookView(APIView):
    # Stripe has no Django session and sends no CSRF token - signature
    # verification below is what authenticates this request instead
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        try:
            event = stripe.Webhook.construct_event(
                request.body,
                request.META.get("HTTP_STRIPE_SIGNATURE", ""),
                settings.STRIPE_WEBHOOK_SECRET,
            )
        except (ValueError, stripe.error.SignatureVerificationError):
            return Response(status=status.HTTP_400_BAD_REQUEST)

        response = Response(status=status.HTTP_200_OK)

        # Deferred past the response so Stripe gets a fast ack - appended to
        # _resource_closers rather than replacing response.close, which Django
        # also uses to release the DB connection. Tradeoff: fast redeliveries
        # can now double-run the dedup check, but the sync it triggers is
        # idempotent, so that's just wasted work, not a correctness issue
        response._resource_closers.append(lambda: handle_webhook_event(event))

        return response
