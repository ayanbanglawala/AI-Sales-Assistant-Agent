from django.urls import path
from . import views

app_name = "quotations"

urlpatterns = [
    path("", views.quotation_list, name="list"),
    path("<int:pk>/", views.quotation_review, name="review"),
]
