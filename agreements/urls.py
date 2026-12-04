from django.urls import path
from agreements import views

app_name = 'agreements'

urlpatterns = [
    path('', views.agreement_list, name='list'),
    path('create/', views.agreement_create, name='create'),
    path('<int:pk>/', views.agreement_detail, name='detail'),
]
