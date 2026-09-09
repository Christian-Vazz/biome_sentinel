import datetime
from unittest.mock import patch
from django.test import TestCase, override_settings
from django.utils import timezone
from django.urls import reverse
from rest_framework import status

from apps.sensors.models import SensorReading
from apps.sensors.serializers import SensorReadingSerializer
from apps.sensors.services import reading_service, summary_service
from apps.sensors.services.esp32_client import ESP32ConnectionError

class SensorReadingModelTest(TestCase):
    databases = {'default', 'fallback', 'sqlite'}

    def test_model_creation(self):
        reading = SensorReading.objects.create(
            temperature_c=25.5,
            humidity_percent=60.0,
            gas_value=120.0,
            gas_limit=400.0,
            gas_detected=False,
            flame_detected=False,
            alarm_active=False,
            esp_ip="192.168.1.100",
            esp_online=True,
            raw_payload={"mock": "data"}
        )
        self.assertEqual(reading.temperature_c, 25.5)
        self.assertTrue(reading.esp_online)
        self.assertIn("Leitura", str(reading))

class SensorServicesTest(TestCase):
    databases = {'default', 'fallback', 'sqlite'}

    def test_normalize_payload_alerts(self):
        # 1. Test normal case
        payload_normal = {
            "temperatura": 24.0,
            "umidade": 50.0,
            "gas": 100,
            "limite_gas": 400,
            "gas_detectado": False,
            "chama_detectada": False,
            "alarme": False,
            "ip": "192.168.0.105"
        }
        norm_normal = reading_service.normalize_payload(payload_normal)
        self.assertEqual(norm_normal["temperature_c"], 24.0)
        self.assertFalse(norm_normal["gas_detected"])
        self.assertFalse(norm_normal["flame_detected"])
        self.assertFalse(norm_normal["alarm_active"])

        # 2. Test gas alert case (gas > limit)
        payload_gas_alert = {
            "temperatura": 25.0,
            "umidade": 50.0,
            "gas": 450, # above 400 limit
            "limite_gas": 400,
            "gas_detectado": True,
            "chama_detectada": False,
            "alarme": True,
            "ip": "192.168.0.105"
        }
        norm_gas = reading_service.normalize_payload(payload_gas_alert)
        self.assertTrue(norm_gas["gas_detected"])
        self.assertTrue(norm_gas["alarm_active"])

        # 3. Test flame alert case
        payload_flame_alert = {
            "temperatura": 26.0,
            "umidade": 50.0,
            "gas": 120,
            "limite_gas": 400,
            "gas_detectado": False,
            "chama_detectada": True,
            "alarme": True,
            "ip": "192.168.0.105"
        }
        norm_flame = reading_service.normalize_payload(payload_flame_alert)
        self.assertTrue(norm_flame["flame_detected"])
        self.assertTrue(norm_flame["alarm_active"])

    @override_settings(
        TEMPERATURE_ALERT_LIMIT=28.0,
        HUMIDITY_MIN_LIMIT=40.0,
        DEFAULT_GAS_LIMIT=400.0
    )
    def test_statistics_summary(self):
        # Create mock readings for the last 3 hours to verify statistical aggregates
        now = timezone.now().replace(minute=30, second=0, microsecond=0)
        
        # Hour 1: Normal
        r1 = SensorReading.objects.create(
            temperature_c=25.0, humidity_percent=55.0, gas_value=100.0, gas_limit=400.0,
            gas_detected=False, flame_detected=False, alarm_active=False, esp_online=True
        )
        r1.created_at = now - datetime.timedelta(hours=2)
        r1.save()

        # Hour 2: High Temp Alert (>28)
        r2 = SensorReading.objects.create(
            temperature_c=30.0, humidity_percent=45.0, gas_value=120.0, gas_limit=400.0,
            gas_detected=False, flame_detected=False, alarm_active=False, esp_online=True
        )
        r2.created_at = now - datetime.timedelta(hours=1)
        r2.save()

        # Hour 3: Gas and Flame alert, low humidity (<40)
        r3 = SensorReading.objects.create(
            temperature_c=27.0, humidity_percent=35.0, gas_value=450.0, gas_limit=400.0,
            gas_detected=True, flame_detected=True, alarm_active=True, esp_online=True
        )
        r3.created_at = now - datetime.timedelta(minutes=10)
        r3.save()

        # Hour 3 second reading with another flame event and a 0.0 glitch reading
        r4 = SensorReading.objects.create(
            temperature_c=27.0, humidity_percent=35.0, gas_value=420.0, gas_limit=400.0,
            gas_detected=True, flame_detected=True, alarm_active=True, esp_online=True
        )
        r4.created_at = now
        r4.save()

        # Call get_summary
        summary = summary_service.get_summary(hours=24)
        
        # Assert aggregates
        self.assertEqual(summary["temperature"]["min"], 25.0)
        self.assertEqual(summary["temperature"]["max"], 30.0)
        self.assertEqual(summary["temperature"]["avg"], 27.2)
        self.assertEqual(summary["temperature"]["alert_hours"], 1) # Hour 2 had 30.0 > 28

        self.assertEqual(summary["humidity"]["min"], 35.0)
        self.assertEqual(summary["humidity"]["below_min_hours"], 1) # Hour 3 had 35 < 40

        self.assertEqual(summary["gas"]["max"], 450.0)
        self.assertEqual(summary["gas"]["alert_hours"], 1) # Hour 3 had 450 > 400
        
        self.assertEqual(summary["flame"]["occurrences"], 2) # 2 flame readings in period
        self.assertEqual(summary["flame"]["alert_hours"], 1) # 1 hour with flame
        self.assertEqual(summary["flame"]["safe_hours"], 1) # Only Hour 1 had no alerts at all

    def test_interval_readings_15m(self):
        now = timezone.now().replace(minute=30, second=0, microsecond=0)
        
        # 1. Create reading at minute 05
        r1 = SensorReading.objects.create(
            temperature_c=26.0, humidity_percent=50.0, gas_value=100.0, gas_limit=400.0, esp_online=True
        )
        r1.created_at = now - datetime.timedelta(minutes=25) # minute 05 -> bucket :00
        r1.save()

        # 2. Create reading at minute 20
        r2 = SensorReading.objects.create(
            temperature_c=28.0, humidity_percent=45.0, gas_value=150.0, gas_limit=400.0, esp_online=True
        )
        r2.created_at = now - datetime.timedelta(minutes=10) # minute 20 -> bucket :15
        r2.save()

        # 3. Create reading at minute 30
        r3 = SensorReading.objects.create(
            temperature_c=30.0, humidity_percent=40.0, gas_value=200.0, gas_limit=400.0, esp_online=True
        )
        r3.created_at = now # minute 30 -> bucket :30
        r3.save()

        points = summary_service.get_interval_readings(hours=1, interval='15m')
        self.assertEqual(len(points), 3)
        self.assertEqual(points[0]["temperature_c"], 26.0)
        self.assertEqual(points[1]["temperature_c"], 28.0)
        self.assertEqual(points[2]["temperature_c"], 30.0)

    def test_interval_readings_peak_capture(self):
        now = timezone.now().replace(minute=15, second=0, microsecond=0)
        
        # In the same 15m interval bucket (:00-:15):
        # 1. Base reading: 100 ppm gas, 25.0 °C
        r1 = SensorReading.objects.create(
            temperature_c=25.0, humidity_percent=55.0, gas_value=100.0, gas_limit=400.0, esp_online=True
        )
        r1.created_at = now - datetime.timedelta(minutes=10) # minute :05
        r1.save()

        # 2. Peak reading spike: 750 ppm gas, 32.0 °C, min humidity 30%
        r2 = SensorReading.objects.create(
            temperature_c=32.0, humidity_percent=30.0, gas_value=750.0, gas_limit=400.0, esp_online=True
        )
        r2.created_at = now - datetime.timedelta(minutes=5) # minute :10
        r2.save()

        points = summary_service.get_interval_readings(hours=1, interval='15m')
        self.assertEqual(len(points), 1)
        point = points[0]
        
        # Verify peak values are captured
        self.assertEqual(point["gas_value"], 750.0)
        self.assertEqual(point["gas_max"], 750.0)
        self.assertEqual(point["temperature_c"], 32.0)
        self.assertEqual(point["temp_max"], 32.0)
        self.assertEqual(point["hum_min"], 30.0)


    @override_settings(DB_STORAGE_MODE='mysql')
    def test_sync_fallback_to_mysql(self):
        # 1. Create a reading in the fallback database
        fallback_reading = SensorReading.objects.using('fallback').create(
            temperature_c=22.0,
            humidity_percent=55.0,
            gas_value=120.0,
            gas_limit=400.0,
            gas_detected=False,
            flame_detected=False,
            alarm_active=False,
            esp_ip="192.168.0.105",
            esp_online=True,
            raw_payload={"sync_test": "hello"}
        )
        
        # Verify it exists in fallback but NOT in default
        self.assertEqual(SensorReading.objects.using('fallback').count(), 1)
        self.assertEqual(SensorReading.objects.using('default').count(), 0)
        
        # 2. Call the synchronization logic directly
        reading_service.sync_fallback_to_mysql()
        
        # Verify it has been copied to default and deleted from fallback (in mysql mode)
        self.assertEqual(SensorReading.objects.using('fallback').count(), 0)
        self.assertEqual(SensorReading.objects.using('default').count(), 1)
        
        synced_reading = SensorReading.objects.using('default').first()
        self.assertEqual(synced_reading.temperature_c, 22.0)
        self.assertEqual(synced_reading.raw_payload, {"sync_test": "hello"})

    @override_settings(DB_STORAGE_MODE='both')
    def test_create_reading_dual_storage(self):
        # In 'both' mode, create_reading_from_payload should save to both default and sqlite/fallback
        payload = {
            "temperature_c": 28.5,
            "humidity_percent": 65.0,
            "gas_value": 150.0,
            "gas_limit": 400.0,
            "gas_detected": False,
            "flame_detected": False,
            "alarm_active": False,
            "esp_ip": "192.168.1.50",
            "raw_payload": {"test": "dual_write"}
        }
        sqlite_alias = reading_service.get_sqlite_alias()
        
        # Count before
        count_default_before = SensorReading.objects.using('default').count()
        count_sqlite_before = SensorReading.objects.using(sqlite_alias).count()
        
        reading = reading_service.create_reading_from_payload(payload, esp_online=True)
        
        # Both databases should have 1 additional record
        self.assertEqual(SensorReading.objects.using('default').count(), count_default_before + 1)
        self.assertEqual(SensorReading.objects.using(sqlite_alias).count(), count_sqlite_before + 1)
        
        # Verify data consistency
        reading_default = SensorReading.objects.using('default').latest('created_at')
        reading_sqlite = SensorReading.objects.using(sqlite_alias).latest('created_at')
        
        self.assertEqual(reading_default.temperature_c, 28.5)
        self.assertEqual(reading_sqlite.temperature_c, 28.5)
        self.assertEqual(reading_default.created_at, reading_sqlite.created_at)

    @override_settings(DB_STORAGE_MODE='sqlite')
    def test_create_reading_sqlite_mode(self):
        payload = {
            "temperature_c": 21.0,
            "humidity_percent": 50.0,
            "gas_value": 80.0,
            "gas_limit": 400.0,
            "gas_detected": False,
            "flame_detected": False,
            "alarm_active": False,
            "esp_ip": "192.168.1.51",
            "raw_payload": {"test": "sqlite_only"}
        }
        sqlite_alias = reading_service.get_sqlite_alias()
        count_sqlite_before = SensorReading.objects.using(sqlite_alias).count()
        
        reading = reading_service.create_reading_from_payload(payload, esp_online=True)
        self.assertEqual(reading.temperature_c, 21.0)
        self.assertEqual(SensorReading.objects.using('default').count(), 1)

    @override_settings(DB_STORAGE_MODE='both')
    def test_sync_dual_storage_preserves_sqlite(self):
        sqlite_alias = reading_service.get_sqlite_alias()
        now = timezone.now()
        
        # Pre-seed SQLite with an offline record that missed MySQL
        SensorReading.objects.using(sqlite_alias).create(
            created_at=now,
            temperature_c=19.5,
            humidity_percent=40.0,
            gas_value=90.0,
            gas_limit=400.0,
            gas_detected=False,
            flame_detected=False,
            alarm_active=False,
            esp_ip="192.168.1.52",
            esp_online=True,
            raw_payload={"sync": "preserve_sqlite"}
        )
        
        self.assertEqual(SensorReading.objects.using(sqlite_alias).count(), 1)
        self.assertEqual(SensorReading.objects.using('default').count(), 0)
        
        # Trigger synchronization
        reading_service.sync_fallback_to_mysql()
        
        # In 'both' mode, it must be synced to default AND preserved in SQLite
        self.assertEqual(SensorReading.objects.using('default').count(), 1)
        self.assertEqual(SensorReading.objects.using(sqlite_alias).count(), 1)
        
        synced = SensorReading.objects.using('default').first()
        self.assertEqual(synced.temperature_c, 19.5)

class SensorEndpointsTest(TestCase):
    databases = {'default', 'fallback', 'sqlite'}

    def test_health_check_endpoint(self):
        url = reverse('health_check')
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"status": "ok"})

    @patch('apps.sensors.services.esp32_client.fetch_esp32_data')
    def test_current_reading_endpoint_success(self, mock_fetch):
        # Configure mock return
        mock_fetch.return_value = {
            "temperatura": 26.5,
            "umidade": 65.0,
            "gas": 150,
            "limite_gas": 400,
            "gas_detectado": False,
            "chama_detectada": False,
            "alarme": False,
            "ip": "192.168.0.105"
        }
        
        url = reverse('current_reading')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["esp_online"])
        self.assertEqual(response.data["reading"]["temperature_c"], 26.5)
        
        # Verify db insert
        self.assertEqual(SensorReading.objects.filter(esp_online=True).count(), 1)

    @patch('apps.sensors.services.esp32_client.fetch_esp32_data')
    def test_current_reading_endpoint_offline(self, mock_fetch):
        # Configure mock to raise connection error
        mock_fetch.side_effect = ESP32ConnectionError("ESP32 timeout")
        
        # Pre-seed database with a previous reading
        SensorReading.objects.create(
            temperature_c=25.0, humidity_percent=60.0, gas_value=100.0, gas_limit=400.0,
            gas_detected=False, flame_detected=False, alarm_active=False, esp_ip="192.168.0.105", esp_online=True
        )
        
        url = reverse('current_reading')
        response = self.client.get(url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["esp_online"])
        self.assertEqual(response.data["last_reading"]["temperature_c"], 25.0)

    @patch('apps.sensors.services.esp32_client.fetch_esp32_data')
    def test_manual_collect_endpoint(self, mock_fetch):
        mock_fetch.return_value = {
            "temperatura": 27.2,
            "umidade": 58.4,
            "gas": 95,
            "limite_gas": 400,
            "gas_detectado": False,
            "chama_detectada": False,
            "alarme": False,
            "ip": "192.168.0.105"
        }
        
        url = reverse('collect_reading')
        response = self.client.post(url)
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["success"])
        self.assertEqual(response.data["data"]["temperature_c"], 27.2)

    @patch('apps.sensors.services.esp32_client.fetch_esp32_data')
    def test_collect_sensor_data_command_offline_deduplication(self, mock_fetch):
        from django.core.management import call_command
        mock_fetch.side_effect = ESP32ConnectionError("ESP32 timeout")

        # Initial database state: 0 readings
        self.assertEqual(SensorReading.objects.count(), 0)

        # First command run when offline: should create an offline record
        call_command('collect_sensor_data')
        self.assertEqual(SensorReading.objects.filter(esp_online=False).count(), 1)

        # Second command run: should NOT create another offline record since it's already offline
        call_command('collect_sensor_data')
        self.assertEqual(SensorReading.objects.filter(esp_online=False).count(), 1)
