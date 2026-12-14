from django.urls import path

from . import views

urlpatterns = [
    path("health/", views.health, name="health"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/refresh/", views.RefreshView.as_view(), name="refresh"),
    path("auth/logout/", views.logout, name="logout"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("auth/cambiar-clave/", views.CambiarClaveView.as_view(), name="cambiar-clave"),
    path("edificio/", views.EdificioActualView.as_view(), name="edificio-actual"),
]
