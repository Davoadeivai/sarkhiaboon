from rest_framework import generics, permissions, serializers

from .models import StoreSettings


class StoreInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = StoreSettings
        fields = ("support_phone", "support_hours", "support_link", "address", "enamad_link", "about", "terms", "return_policy")


class StoreInfoView(generics.RetrieveAPIView):
    """Support contacts and store policies, edited in the admin panel. Blank fields are not configured."""

    serializer_class = StoreInfoSerializer
    permission_classes = (permissions.AllowAny,)
    authentication_classes = ()

    def get_object(self):
        return StoreSettings.current()
