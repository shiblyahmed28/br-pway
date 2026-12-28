from django.urls import URLPattern, URLResolver, path

from . import views, views_acting, views_hrm, views_settings

# Office keys can hold a `/` (`SSAE/WAY-CML`), so they are matched with the path converter. Longer patterns first.
urlpatterns: list[URLPattern | URLResolver] = [
    path("settings/", views_settings.MasterSettingsView.as_view(), name="br-master-settings"),
    path("settings/<str:key>/", views_settings.MasterSettingView.as_view(), name="br-master-setting"),
    path("config/", views.BrConfigView.as_view(), name="br-config"),
    path("me/scope/", views.MyScopeView.as_view(), name="br-me-scope"),
    path("role-templates/", views.RoleTemplatePostsView.as_view(), name="br-role-templates"),
    path("roles/", views.AllRolesView.as_view(), name="br-roles-all"),
    path("offices/tree/", views.OfficeTreeView.as_view(), name="br-office-tree"),
    path("offices/", views.OfficeListView.as_view(), name="br-office-list"),
    path("offices/<path:key>/roles/<str:role_code>/", views.OfficeRoleDetailView.as_view(), name="br-office-role"),
    path("offices/<path:key>/roles/", views.OfficeRolesView.as_view(), name="br-office-roles"),
    path("offices/<path:key>/live/", views_acting.OfficeLiveView.as_view(), name="br-office-live"),
    path("acting/", views_acting.ActingListView.as_view(), name="br-acting"),
    path("acting/options/", views_acting.ActingOptionsView.as_view(), name="br-acting-options"),
    path("acting/<uuid:pk>/end/", views_acting.ActingEndView.as_view(), name="br-acting-end"),
    path("offices/<path:key>/", views.OfficeDetailView.as_view(), name="br-office-detail"),
    path("designations/", views_hrm.DesignationListView.as_view(), name="br-designations"),
    path("designations/<uuid:pk>/", views_hrm.DesignationDetailView.as_view(), name="br-designation"),
    path("employees/", views_hrm.EmployeeListView.as_view(), name="br-employees"),
    path("employees/<uuid:pk>/", views_hrm.EmployeeDetailView.as_view(), name="br-employee"),
    path("employees/<uuid:pk>/<slug:kind>/", views_hrm.EmployeePictureView.as_view(), name="br-employee-picture"),
    path("sections/", views_hrm.SectionListView.as_view(), name="br-sections"),
    path("sections/<uuid:pk>/", views_hrm.SectionDetailView.as_view(), name="br-section"),
    path("gangs/", views_hrm.GangListView.as_view(), name="br-gangs"),
    path("gangs/<uuid:pk>/", views_hrm.GangDetailView.as_view(), name="br-gang"),
    path("users/", views_hrm.UserCreateView.as_view(), name="br-users"),
    path("users/<uuid:pk>/reset/", views_hrm.UserResetView.as_view(), name="br-user-reset"),
    path("users/<uuid:pk>/deactivate/", views_hrm.UserDeactivateView.as_view(), name="br-user-deactivate"),
    path("users/<uuid:pk>/activate/", views_hrm.UserActivateView.as_view(), name="br-user-activate"),
    path("users/<uuid:pk>/roles/", views_hrm.UserRolesView.as_view(), name="br-user-roles"),
]
