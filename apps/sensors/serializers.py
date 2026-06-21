from rest_framework import serializers
from apps.sensors.models import SensorReading

class SensorReadingSerializer(serializers.ModelSerializer):
    # Format decimal numbers to float for easier consumption in frontend charts
    temperature_c = serializers.SerializerMethodField()
    humidity_percent = serializers.SerializerMethodField()
    gas_value = serializers.SerializerMethodField()
    gas_limit = serializers.SerializerMethodField()
    created_at = serializers.DateTimeField(format="%Y-%m-%dT%H:%M:%S%z")

    class Meta:
        model = SensorReading
        fields = [
            'id',
            'created_at',
            'temperature_c',
            'humidity_percent',
            'gas_value',
            'gas_limit',
            'gas_detected',
            'flame_detected',
            'alarm_active',
            'esp_ip',
            'esp_online',
        ]

    def get_temperature_c(self, obj):
        return float(obj.temperature_c) if obj.temperature_c is not None else None

    def get_humidity_percent(self, obj):
        return float(obj.humidity_percent) if obj.humidity_percent is not None else None

    def get_gas_value(self, obj):
        return float(obj.gas_value) if obj.gas_value is not None else None

    def get_gas_limit(self, obj):
        return float(obj.gas_limit) if obj.gas_limit is not None else None
