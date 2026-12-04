from django.urls import path

from proof import views

urlpatterns = [
    path("api/results/", views.results),
    path("api/scenarios/", views.scenarios),
    path("api/investigations/", views.investigations),
    path("api/investigations/<str:inv_id>/", views.get_investigation),
    path("api/investigations/<str:inv_id>/sources/", views.sources),
    path("api/investigations/<str:inv_id>/history/", views.history),
    path("api/findings/<str:finding_id>/review/", views.review_finding),
    path("api/vera/ask/", views.vera_ask),
    path("api/vera/checks/", views.vera_checks),
]
