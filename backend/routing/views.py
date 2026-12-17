from __future__ import annotations

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from routing.serializers import RouteAnalyzeSerializer
from routing.services.analyze import analyze_truck_routes


class HealthView(APIView):
    """Health check endpoint for Render and local smoke verification."""

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"}, status=status.HTTP_200_OK)


class RouteAnalyzeView(APIView):
    """Analyze up to 3 truck routes with ETA-aligned weather and load risk."""

    def post(self, request: Request) -> Response:
        serializer = RouteAnalyzeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        result = analyze_truck_routes(
            origin=data["origin"],
            destination=data["destination"],
            departure_datetime=data["departure_datetime"],
            load_weight_lbs=data["load_weight_lbs"],
            checkpoint_interval_miles=data["checkpoint_interval_miles"],
        )
        return Response(result, status=status.HTTP_200_OK)
