from datetime import timedelta
from django.utils import timezone
from rest_framework import serializers


class CoordinateSerializer(serializers.Serializer):
    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lon = serializers.FloatField(min_value=-180.0, max_value=180.0)
    label = serializers.CharField(required=False, allow_blank=True, default="")


class RoutePlanRequestSerializer(serializers.Serializer):
    origin = CoordinateSerializer()
    destination = CoordinateSerializer()
    departure_time = serializers.DateTimeField(required=False)
    load_weight = serializers.FloatField(min_value=0.0, max_value=160000.0)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)

    def validate_departure_time(self, value):
        now = timezone.now()
        if value.tzinfo is None:
            value = timezone.make_aware(value, timezone.utc)
        if value < now - timedelta(hours=1):
            raise serializers.ValidationError(
                "Departure time cannot be more than 1 hour in the past."
            )
        if value > now + timedelta(hours=48):
            raise serializers.ValidationError(
                "Departure time must be within the next 48 hours."
            )
        return value

    def validate(self, attrs):
        orig = attrs["origin"]
        dest = attrs["destination"]
        if (
            abs(orig["lat"] - dest["lat"]) < 1e-4
            and abs(orig["lon"] - dest["lon"]) < 1e-4
        ):
            raise serializers.ValidationError(
                "Origin and destination must be different locations."
            )
        if "departure_time" not in attrs:
            attrs["departure_time"] = timezone.now()
        return attrs
