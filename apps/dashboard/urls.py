from django.urls import path
from apps.dashboard import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('analise/', views.analysis_view, name='analysis'),
]
