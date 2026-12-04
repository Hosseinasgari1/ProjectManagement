from django.urls import path
from engineers import views

app_name = 'engineers'

urlpatterns = [
    path('', views.engineer_list, name='list'),
    path('create/', views.engineer_create, name='create'),
    path('<int:pk>/', views.engineer_detail, name='detail'),
]
