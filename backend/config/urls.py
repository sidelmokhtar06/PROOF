from django.urls import path

from proof import views

urlpatterns = [
    path("api/results/", views.results),
    path("api/investigations/", views.create_investigation),
    path("api/investigations/<str:inv_id>/", views.get_investigation),
    path("api/investigations/<str:inv_id>/history/", views.history),
    path("api/findings/<str:finding_id>/review/", views.review_finding),
]
