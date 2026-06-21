from django.urls import path
from apps.sensors import views

urlpatterns = [
    # Django status
    path('health/', views.health_check, name='health_check'),
    
    # ESP32 online/offline status
    path('sensors/status/', views.sensor_status, name='sensor_status'),
    path('sensores/status/', views.sensor_status, name='sensores_status_pt'),

    # Current reading (triggers live poll)
    path('sensors/current/', views.current_reading, name='current_reading'),
    path('sensores/atual/', views.current_reading, name='sensores_atual_pt'),

    # History (defaults to 24h)
    path('sensors/readings/', views.readings_history, name='readings_history'),
    path('sensores/historico/24h/', views.readings_history, name='sensores_historico_24h_pt'),

    # Analysis summary
    path('sensors/summary/', views.analysis_summary, name='analysis_summary'),
    path('sensores/analise/24h/', views.analysis_summary, name='sensores_analise_24h_pt'),

    # Force manual collection
    path('sensors/collect/', views.collect_reading, name='collect_reading'),
    path('sensores/coletar/', views.collect_reading, name='sensores_coletar_pt'),
]
