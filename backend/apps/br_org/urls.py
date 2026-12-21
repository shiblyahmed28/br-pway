from django.urls import URLPattern, URLResolver, path

from .views import BrConfigView

urlpatterns: list[URLPattern | URLResolver] = [
    path("config/", BrConfigView.as_view(), name="br-config"),
]
