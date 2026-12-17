from django.urls import path

from routing.views import HealthView, RouteAnalyzeView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("routes/analyze/", RouteAnalyzeView.as_view(), name="routes-analyze"),
]
