from django.urls import path
from accounts import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('switch-role/', views.switch_role_view, name='switch_role'),

    path('roles/', views.role_list_view, name='role_list'),
    path('roles/create/', views.role_create_view, name='role_create'),
    path('roles/<int:pk>/edit/', views.role_edit_view, name='role_edit'),
    path('roles/<int:pk>/delete/', views.role_delete_view, name='role_delete'),

    path('users/', views.user_list_view, name='user_list'),
    path('users/create/', views.user_create_view, name='user_create'),
    path('users/<int:pk>/edit/', views.user_edit_view, name='user_edit'),
    path('users/<int:pk>/toggle-active/', views.user_toggle_active_view, name='user_toggle_active'),
    path('users/<int:pk>/delete/', views.user_delete_view, name='user_delete'),
]
