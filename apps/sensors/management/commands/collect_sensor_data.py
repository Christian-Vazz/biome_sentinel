from django.core.management.base import BaseCommand
from django.utils import timezone
from django.conf import settings
from apps.sensors.models import SensorReading
from apps.sensors.services import esp32_client, reading_service
from apps.sensors.services.esp32_client import ESP32ConnectionError

class Command(BaseCommand):
    help = 'Busca dados atuais do ESP32 e salva no banco de dados ativo (MySQL ou SQLite fallback).'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE(f'Iniciando coleta automática de dados: {timezone.now().strftime("%Y-%m-%d %H:%M:%S")}'))
        db_alias = reading_service.get_active_db_alias()
        
        try:
            # Poll live data from ESP32
            payload = esp32_client.fetch_esp32_data()
            normalized = reading_service.normalize_payload(payload)
            reading = reading_service.create_reading_from_payload(normalized, esp_online=True)
            
            self.stdout.write(self.style.SUCCESS(
                f'Sucesso! Leitura gravada no banco "{db_alias}" (ID: {reading.id}).\n'
                f'Temp: {reading.temperature_c}°C | Umid: {reading.humidity_percent}% | '
                f'Gás: {reading.gas_value} (limite: {reading.gas_limit}) | '
                f'Chama: {"SIM" if reading.flame_detected else "Não"}'
            ))
            
        except ESP32ConnectionError as e:
            self.stdout.write(self.style.ERROR(f'Erro na comunicação com ESP32: {str(e)}'))
            
            # Fetch absolute latest reading to check if we are already offline (de-duplication)
            absolute_latest = SensorReading.objects.using(db_alias).order_by('-created_at').first()
            
            # Fetch last known successful reading to get valid fallback config
            last_successful = SensorReading.objects.using(db_alias).filter(esp_online=True).order_by('-created_at').first()
            
            if not absolute_latest or absolute_latest.esp_online:
                try:
                    failed_reading = reading_service.create_reading_from_payload({
                        "temperature_c": None,
                        "humidity_percent": None,
                        "gas_value": None,
                        "gas_limit": last_successful.gas_limit if last_successful else getattr(settings, 'DEFAULT_GAS_LIMIT', 400.0),
                        "gas_detected": False,
                        "flame_detected": False,
                        "alarm_active": False,
                        "esp_ip": last_successful.esp_ip if last_successful else "",
                        "raw_payload": {"error": str(e)}
                    }, esp_online=False)
                    self.stdout.write(self.style.WARNING(f'Status offline registrado no banco "{db_alias}" (ID: {failed_reading.id}).'))
                except Exception as db_err:
                    self.stdout.write(self.style.ERROR(f'Falha ao registrar status offline no banco: {str(db_err)}'))
            else:
                self.stdout.write(self.style.NOTICE(f'Dispositivo já estava offline no banco "{db_alias}". Registro duplicado evitado.'))
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'Erro crítico na execução do comando: {str(e)}'))
