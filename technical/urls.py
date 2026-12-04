from django.urls import path
from technical import views

app_name = 'technical'

urlpatterns = [
    path('reports/<int:pk>/review/', views.technical_report_review, name='report_review'),
]
