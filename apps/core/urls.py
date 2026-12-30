from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("contact/", views.contact, name="contact"),
    path("search/", views.unified_search, name="search"),
    path("discover/", views.discovery, name="discovery"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/staff/", views.staff_dashboard, name="staff_dashboard"),
    path("content-audit/", views.content_audit, name="content_audit"),
]
