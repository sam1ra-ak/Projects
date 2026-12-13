from django.urls import path

from . import views

app_name = "exams"

urlpatterns = [
    path("", views.home, name="home"),
    path("exam/<int:exam_id>/", views.take_exam, name="take"),
    path("attempt/<int:attempt_id>/focus-lost/", views.focus_lost, name="focus_lost"),
]
