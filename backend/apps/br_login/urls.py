from django.urls import path

from . import views

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("code/", views.CodeRequestView.as_view(), name="login-code"),
    path("code/resend/", views.CodeResendView.as_view(), name="login-code-resend"),
    path("code/confirm/", views.CodeConfirmView.as_view(), name="login-code-confirm"),
    path("password/", views.NewPasswordView.as_view(), name="login-new-password"),
    path("password/change/", views.ChangePasswordView.as_view(), name="login-change-password"),
    path("refresh/", views.RefreshView.as_view(), name="login-refresh"),
    path("logout/", views.LogoutView.as_view(), name="login-logout"),
    path("devices/", views.DevicesView.as_view(), name="login-devices"),
    path("devices/<uuid:pk>/", views.DeviceView.as_view(), name="login-device"),
]
