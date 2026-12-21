from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("dev/sms-outbox/", views.SmsOutboxView.as_view(), name="br-sms-outbox"),
]
