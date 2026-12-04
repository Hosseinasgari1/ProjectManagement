from django.urls import path
from finance import views

app_name = 'finance'

urlpatterns = [
    path('employer-statement/', views.employer_statement_view, name='employer_statement'),
    path('engineer-statement/', views.engineer_statement_view, name='engineer_statement'),
    path('revenue-balance/', views.revenue_balance_view, name='revenue_balance'),
    path('cost-balance/', views.cost_balance_view, name='cost_balance'),
]
