from django.urls import path

from . import views
from . import admin_views
from .password_reset_views import StudentPasswordResetView


urlpatterns = [
    path("", views.home, name="home"),
    path('register/', views.RegisterPage.as_view(), name='register'),
    path('login/', views.LoginPage.as_view(), name='login'),
    path('logout/', views.LogoutPage.as_view(), name='logout'),
    path(
        "password-reset/",
        StudentPasswordResetView.as_view(),
        name="student-password-reset",
    ),
    path("admin-portal/login/", admin_views.admin_login, name="admin-login"),
    path(
        "admin-portal/logout/",
        admin_views.AdminLogoutView.as_view(),
        name="admin-logout",
    ),
    path("admin-portal/", admin_views.student_list, name="admin-home"),
    path(
        "admin-portal/students/",
        admin_views.student_list,
        name="admin-students",
    ),
    path(
        "admin-portal/attendance/",
        admin_views.attendance_list,
        name="admin-attendance",
    ),
    path(
        "admin-portal/attendance/export/",
        admin_views.export_attendance,
        name="admin-attendance-export",
    ),
    # path("search/", views.StudentSearchPage.as_view(), name="student-search"),
]
