from django.conf import settings
import json

def esp32_settings(request):
    """
    Exposes ESP32 connection configurations and sensor alert thresholds to template context.
    """
    esp_url = getattr(settings, 'ESP32_API_BASE_URL', 'http://192.168.1.28')
    esp_endpoint = getattr(settings, 'ESP32_DATA_ENDPOINT', '/dados')
    gas_limit = getattr(settings, 'DEFAULT_GAS_LIMIT', 400.0)
    temp_alert = getattr(settings, 'TEMPERATURE_ALERT_LIMIT', 30.0)
    hum_min = getattr(settings, 'HUMIDITY_MIN_LIMIT', 40.0)
    timeout_sec = getattr(settings, 'ESP32_TIMEOUT_SECONDS', 2)

    config_dict = {
        'espApiUrl': esp_url,
        'espApiEndpoint': esp_endpoint,
        'gasLimit': gas_limit,
        'tempAlertLimit': temp_alert,
        'humidityMinLimit': hum_min,
        'timeoutSeconds': timeout_sec,
    }

    return {
        'ESP32_API_URL': esp_url,
        'ESP32_DATA_ENDPOINT': esp_endpoint,
        'DEFAULT_GAS_LIMIT': gas_limit,
        'TEMPERATURE_ALERT_LIMIT': temp_alert,
        'HUMIDITY_MIN_LIMIT': hum_min,
        'ECOMONITOR_CONFIG_JSON': json.dumps(config_dict),
    }
