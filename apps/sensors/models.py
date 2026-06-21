from django.db import models
from django.utils import timezone

class SensorReading(models.Model):
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    temperature_c = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    humidity_percent = models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True)
    gas_value = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    gas_limit = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    gas_detected = models.BooleanField(default=False, db_index=True)
    flame_detected = models.BooleanField(default=False, db_index=True)
    alarm_active = models.BooleanField(default=False)
    esp_ip = models.GenericIPAddressField(null=True, blank=True)
    esp_online = models.BooleanField(default=True)
    raw_payload = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["flame_detected", "created_at"]),
            models.Index(fields=["gas_detected", "created_at"]),
        ]

    def __str__(self):
        # Format properly handling timezone if enabled
        if self.created_at:
            return f"Leitura {self.created_at.strftime('%Y-%m-%d %H:%M:%S')}"
        return "Leitura (sem data)"
