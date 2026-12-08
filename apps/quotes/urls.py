from django.urls import path

from . import views

app_name = "quotes"

urlpatterns = [
    path("request/", views.quote_request, name="request"),
    path("mine/", views.my_quotes, name="my_quotes"),
    path("<str:reference>/", views.quote_detail, name="detail"),
    path("<str:reference>/accept/", views.accept, name="accept"),
]
