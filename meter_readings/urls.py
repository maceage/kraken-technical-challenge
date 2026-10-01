from django.urls import path
from . import views

urlpatterns = [
    path('meter-readings/', views.index, name='meter-readings'),
]