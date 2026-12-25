from django.urls import URLPattern, URLResolver, path

from . import views
from .notify import views as notify

urlpatterns: list[URLPattern | URLResolver] = [
    path("otp/send/", views.OtpSendView.as_view(), name="br-otp-send"),
    path("otp/verify/", views.OtpVerifyView.as_view(), name="br-otp-verify"),
    path("otp/end-session/", views.OtpEndSessionView.as_view(), name="br-otp-end-session"),
    path("otp/preference/", views.OtpPreferenceView.as_view(), name="br-otp-preference"),
    path("auth/set-password/request/", views.SetPasswordRequestView.as_view(), name="br-set-password-request"),
    path("auth/set-password/confirm/", views.SetPasswordConfirmView.as_view(), name="br-set-password-confirm"),
    path("users/<uuid:pk>/unlock-otp/", views.OtpUnlockView.as_view(), name="br-otp-unlock"),
    path("notify/matrix/", notify.MatrixView.as_view(), name="br-notify-matrix"),
    path("notify/templates/", notify.TemplatesView.as_view(), name="br-notify-templates"),
    path("notify/templates/preview/", notify.TemplatePreviewView.as_view(), name="br-notify-preview"),
    path("notify/deliveries/", notify.DeliveriesView.as_view(), name="br-notify-deliveries"),
    path("notify/deliveries/<uuid:pk>/resend/", notify.DeliveryResendView.as_view(), name="br-notify-resend"),
    path("notify/posts/", notify.PostsView.as_view(), name="br-notify-posts"),
    path("notify/mine/", notify.MineView.as_view(), name="br-notify-mine"),
    path("notify/inbox/", notify.InboxView.as_view(), name="br-notify-inbox"),
    path("notify/inbox/unread-count/", notify.InboxCountView.as_view(), name="br-notify-unread"),
    path("notify/inbox/read-all/", notify.InboxReadAllView.as_view(), name="br-notify-read-all"),
    path("notify/inbox/<uuid:pk>/read/", notify.InboxReadView.as_view(), name="br-notify-read"),
    path("m/devices/", views.PushDeviceView.as_view(), name="br-m-devices"),
    path("dev/sms-outbox/", views.SmsOutboxView.as_view(), name="br-sms-outbox"),
]
