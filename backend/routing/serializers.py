from __future__ import annotations

from datetime import timezone
from rest_framework import serializers

ALLOWED_CHECKPOINT_INTERVALS = (10, 25, 50)


class RouteAnalyzeSerializer(serializers.Serializer):
    origin = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=250,
    )
    destination = serializers.CharField(
        required=True,
        allow_blank=False,
        trim_whitespace=True,
        max_length=250,
    )
    departure_datetime = serializers.DateTimeField(
        required=True,
        default_timezone=timezone.utc,
    )
    load_weight_lbs = serializers.FloatField(
        required=True,
        min_value=0.0,
        max_value=250000.0,
    )
    checkpoint_interval_miles = serializers.IntegerField(
        required=False,
        default=25,
    )

    def validate_checkpoint_interval_miles(self, value: int) -> int:
        if value not in ALLOWED_CHECKPOINT_INTERVALS:
            raise serializers.ValidationError(
                "Checkpoint interval must be one of 10, 25, or 50 miles."
            )
        return value

    def validate(self, attrs: dict) -> dict:
        if attrs["origin"].lower() == attrs["destination"].lower():
            raise serializers.ValidationError(
                "Origin and destination must be different locations."
            )
        return attrs
