from rest_framework import serializers


class SocialAccountSerializer(serializers.Serializer):
    provider = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
