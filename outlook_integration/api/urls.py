from django.urls import path
from . import views


urlpatterns = [
    path("oauth/login", views.oauth_login, name="oauth_login"),
    path("oauth/callback", views.oauth_callback, name="oauth_callback"),
    path("sync", views.trigger_sync, name="trigger_sync"),
    path("status", views.status, name="status"),
]
