from django.urls import path

from billing.views import CheckoutView, PortalView, SubscriptionView, SyncView, WebhookView


urlpatterns = [
    path("checkout/", CheckoutView.as_view(), name="checkout"),
    path("portal/", PortalView.as_view(), name="portal"),
    path("subscription/", SubscriptionView.as_view(), name="subscription"),
    path("sync/", SyncView.as_view(), name="sync"),
    path("webhook/", WebhookView.as_view(), name="webhook"),
]
