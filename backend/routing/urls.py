from django.urls import path

from routing.views import analyze_routes, geocode_suggestions, health_check

urlpatterns = [
    path("health/", health_check, name="health-check"),
    path("geocode/", geocode_suggestions, name="geocode-suggestions"),
    path("routes/analyze/", analyze_routes, name="analyze-routes"),
]
