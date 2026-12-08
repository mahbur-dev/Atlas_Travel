from django.urls import path

from . import api_views

app_name = "notifications-api"

urlpatterns = [
    path("notifications/", api_views.NotificationListAPIView.as_view(), name="list"),
    path("notifications/unread-count/", api_views.NotificationUnreadCountAPIView.as_view(), name="unread-count"),
    path("notifications/<int:pk>/read/", api_views.NotificationMarkReadAPIView.as_view(), name="mark-read"),
    path("notifications/read-all/", api_views.NotificationMarkAllReadAPIView.as_view(), name="read-all"),
]