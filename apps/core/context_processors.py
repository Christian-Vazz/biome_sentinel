from django.conf import settings

def esp32_settings(request):
    """
    Exposes ESP32 connection configurations to template context.
    """
    return {
        'ESP32_API_URL': getattr(settings, 'ESP32_API_BASE_URL', 'http://192.168.0.105'),
        'ESP32_API_ENDPOINT': getattr(settings, 'ESP32_DATA_ENDPOINT', '/dados'),
    }
