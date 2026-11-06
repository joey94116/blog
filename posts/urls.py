from django.urls import path

from posts import views

app_name = "posts"

urlpatterns = [
    path("p/<str:slug>/", views.post_detail, name="detail"),
]
