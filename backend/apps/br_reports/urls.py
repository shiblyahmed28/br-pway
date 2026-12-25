from django.urls import URLPattern, URLResolver, path

from . import views, views_return, views_schedule

urlpatterns: list[URLPattern | URLResolver] = [
    path("docs/issue/<uuid:pk>/challan.pdf", views.IssueChallanView.as_view(), name="br-issue-challan"),
    path("docs/transfer/<uuid:pk>/<str:kind>.pdf", views.TransferPaperView.as_view(), name="br-transfer-paper"),
    path("report-schedules/", views_schedule.ScheduleListView.as_view(), name="br-schedules"),
    path("report-schedules/people/", views_schedule.SchedulePeopleView.as_view(), name="br-schedule-people"),
    path("report-schedules/<uuid:pk>/", views_schedule.ScheduleDetailView.as_view(), name="br-schedule"),
    path("report-schedules/<uuid:pk>/send/", views_schedule.ScheduleSendView.as_view(), name="br-schedule-send"),
    path("reports/bre1730/", views.Bre1730View.as_view(), name="br-bre1730"),
    path("reports/catalogue/", views.ReportCatalogueView.as_view(), name="br-report-catalogue"),
    path("reports/<str:code>/", views.ReportRunView.as_view(), name="br-report-run"),
    path("monthly-returns/", views_return.ReturnListView.as_view(), name="br-returns"),
    path("monthly-returns/<uuid:pk>/", views_return.ReturnDetailView.as_view(), name="br-return"),
    path("monthly-returns/<uuid:pk>/file/", views_return.ReturnFileView.as_view(), name="br-return-file"),
    path("monthly-returns/<uuid:pk>/check/", views_return.ReturnCheckView.as_view(), name="br-return-check"),
    path("monthly-returns/<uuid:pk>/submit/", views_return.ReturnSubmitView.as_view(), name="br-return-submit"),
    path("monthly-returns/<uuid:pk>/remind/", views_return.ReturnRemindView.as_view(), name="br-return-remind"),
    path("monthly-returns/<uuid:pk>/answer/", views_return.ReturnAnswerView.as_view(), name="br-return-answer"),
    path("monthly-returns/<uuid:pk>/reopen/", views_return.ReturnReopenView.as_view(), name="br-return-reopen"),
    path("verify/challan/<path:code>/", views.VerifyChallanView.as_view(), name="br-verify-challan"),
]
