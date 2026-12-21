from django.urls import URLPattern, URLResolver, path

from . import views

urlpatterns: list[URLPattern | URLResolver] = [
    path("otp/send/", views.OtpSendView.as_view(), name="br-otp-send"),
    path("otp/verify/", views.OtpVerifyView.as_view(), name="br-otp-verify"),
    path("otp/preference/", views.OtpPreferenceView.as_view(), name="br-otp-preference"),
    path("auth/set-password/request/", views.SetPasswordRequestView.as_view(), name="br-set-password-request"),
    path("auth/set-password/confirm/", views.SetPasswordConfirmView.as_view(), name="br-set-password-confirm"),
    path("users/<uuid:pk>/unlock-otp/", views.OtpUnlockView.as_view(), name="br-otp-unlock"),
    path("dev/sms-outbox/", views.SmsOutboxView.as_view(), name="br-sms-outbox"),
]
