import requests
import logging
from django.conf import settings

logger = logging.getLogger(__name__)

class ESP32ConnectionError(Exception):
    """Exception raised when ESP32 connection fails or returns invalid response."""
    pass

def fetch_esp32_data() -> dict:
    """
    Busca o JSON atual do ESP32 fazendo uma chamada HTTP real.
    """

    # Build endpoint URL from settings
    base_url = getattr(settings, 'ESP32_API_BASE_URL', 'http://192.168.0.105').strip().rstrip('/')
    if not (base_url.startswith('http://') or base_url.startswith('https://')):
        base_url = f"http://{base_url}"
    endpoint = getattr(settings, 'ESP32_DATA_ENDPOINT', '/dados').strip().lstrip('/')
    url = f"{base_url}/{endpoint}"
    timeout = getattr(settings, 'ESP32_TIMEOUT_SECONDS', 3)
    
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        
        # Ensure response content type is JSON
        data = response.json()
        
        # Verify required keys exist
        required_keys = ['temperatura', 'umidade', 'gas', 'limite_gas', 'gas_detectado', 'chama_detectada', 'alarme', 'ip']
        for key in required_keys:
            if key not in data:
                logger.warning(f"Key '{key}' missing from ESP32 payload.")
                
        return data
        
    except requests.RequestException as e:
        logger.error(f"Failed to fetch data from ESP32 at {url}: {str(e)}")
        raise ESP32ConnectionError(f"Erro ao conectar ao ESP32: {str(e)}")
    except ValueError as e:
        logger.error(f"Invalid JSON received from ESP32: {str(e)}")
        raise ESP32ConnectionError(f"Dados do ESP32 em formato inválido: {str(e)}")
