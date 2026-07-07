from django.urls import path
from . import views

app_name = "knowledge"

urlpatterns = [
    path("", views.knowledge_home, name="home"),
    path("upload/", views.upload_document, name="upload"),
    path("rebuild/", views.rebuild, name="rebuild"),
    path("<int:pk>/delete/", views.delete_document, name="delete"),
]
