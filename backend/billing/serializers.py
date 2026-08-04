from rest_framework import serializers

from billing.models import Plan, Subscription


class CheckoutSerializer(serializers.Serializer):
    plan_slug = serializers.SlugField()


class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = ["slug", "name"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer()

    class Meta:
        model = Subscription
        fields = ["plan", "status", "current_period_end", "cancel_at_period_end"]
