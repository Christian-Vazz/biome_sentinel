import datetime
from django.utils import timezone
from django.db.models import Avg, Max, Min
from django.conf import settings
from apps.sensors.models import SensorReading
from apps.sensors.services.reading_service import get_active_db_alias

def get_readings_for_period(hours: int = 24):
    """
    Busca todas as leituras do banco ativo nas últimas X horas.
    """
    db_alias = get_active_db_alias()
    start_time = timezone.now() - datetime.timedelta(hours=hours)
    return SensorReading.objects.using(db_alias).filter(created_at__gte=start_time).order_by('created_at')

def get_hourly_readings(hours: int = 24):
    """
    Agrupa as leituras por hora e calcula médias para plotagem de gráficos.
    Retorna uma lista de dicionários formatados.
    """
    readings = get_readings_for_period(hours)
    
    # Group by key: "YYYY-MM-DD HH:00"
    hourly_groups = {}
    
    for r in readings:
        if r.created_at is None:
            continue
        # Truncate to hour
        local_time = timezone.localtime(r.created_at)
        hour_key = local_time.strftime("%Y-%m-%d %H:00")
        hour_display = local_time.strftime("%H:%M") # e.g. "14:00"
        
        if hour_key not in hourly_groups:
            hourly_groups[hour_key] = {
                "display": hour_display,
                "timestamp": local_time,
                "temps": [],
                "hums": [],
                "gases": [],
                "flame": False,
                "alarm": False,
                "online_count": 0,
                "total_count": 0
            }
            
        group = hourly_groups[hour_key]
        group["total_count"] += 1
        if r.esp_online:
            group["online_count"] += 1
            if r.temperature_c is not None:
                group["temps"].append(float(r.temperature_c))
            if r.humidity_percent is not None:
                group["hums"].append(float(r.humidity_percent))
            if r.gas_value is not None:
                group["gases"].append(float(r.gas_value))
        
        # Max flags
        if r.flame_detected:
            group["flame"] = True
        if r.alarm_active:
            group["alarm"] = True

    # Compile the groups into sorted list
    result = []
    sorted_keys = sorted(hourly_groups.keys())
    
    for key in sorted_keys:
        g = hourly_groups[key]
        
        avg_temp = round(sum(g["temps"]) / len(g["temps"]), 1) if g["temps"] else None
        avg_hum = round(sum(g["hums"]) / len(g["hums"]), 1) if g["hums"] else None
        avg_gas = round(sum(g["gases"]) / len(g["gases"]), 1) if g["gases"] else None
        
        result.append({
            "time": g["display"],
            "datetime": g["timestamp"].isoformat(),
            "temperature_c": avg_temp,
            "humidity_percent": avg_hum,
            "gas_value": avg_gas,
            "flame_detected": g["flame"],
            "alarm_active": g["alarm"],
            "esp_online": g["online_count"] > 0
        })
        
    return result

def get_summary(hours: int = 24):
    """
    Retorna o resumo estatístico detalhado do banco de dados ativo.
    """
    db_alias = get_active_db_alias()
    start_time = timezone.now() - datetime.timedelta(hours=hours)
    
    # Get warning limit configs
    temp_alert_limit = getattr(settings, 'TEMPERATURE_ALERT_LIMIT', 28.0)
    humidity_min_limit = getattr(settings, 'HUMIDITY_MIN_LIMIT', 40.0)
    default_gas_limit = getattr(settings, 'DEFAULT_GAS_LIMIT', 400.0)
    
    # Filter DB records from active database connection
    qs = SensorReading.objects.using(db_alias).filter(created_at__gte=start_time, esp_online=True)
    
    # Calculate aggregations
    aggregates = qs.aggregate(
        min_temp=Min('temperature_c'),
        avg_temp=Avg('temperature_c'),
        max_temp=Max('temperature_c'),
        min_hum=Min('humidity_percent'),
        avg_hum=Avg('humidity_percent'),
        max_hum=Max('humidity_percent'),
        min_gas=Min('gas_value'),
        avg_gas=Avg('gas_value'),
        max_gas=Max('gas_value'),
    )
    
    # Now group by hour to count hours in alert/safe states
    hourly_data = get_hourly_readings(hours)
    
    temp_alert_hours = 0
    hum_alert_hours = 0
    gas_alert_hours = 0
    flame_alert_hours = 0
    safe_hours = 0
    
    flame_detected_hours = []
    flame_occurrences = 0
    
    for h in hourly_data:
        # Debug print
        print(f"DEBUG hourly point: {h}")
        # Check alerts inside this hour
        has_temp_alert = False
        has_hum_alert = False
        has_gas_alert = False
        has_flame_alert = h["flame_detected"]
        
        if h["temperature_c"] is not None and h["temperature_c"] > temp_alert_limit:
            has_temp_alert = True
            
        if h["humidity_percent"] is not None and h["humidity_percent"] < humidity_min_limit:
            has_hum_alert = True
            
        if h["gas_value"] is not None and h["gas_value"] > default_gas_limit:
            has_gas_alert = True
            
        if has_temp_alert:
            temp_alert_hours += 1
        if has_hum_alert:
            hum_alert_hours += 1
        if has_gas_alert:
            gas_alert_hours += 1
            
        if has_flame_alert:
            flame_alert_hours += 1
            flame_occurrences += 1
            flame_detected_hours.append(h["time"])
            
        if not (has_temp_alert or has_hum_alert or has_gas_alert or has_flame_alert):
            safe_hours += 1

    def safe_float(val, ndigits=1):
        return round(float(val), ndigits) if val is not None else None

    return {
        "temperature": {
            "min": safe_float(aggregates['min_temp']),
            "avg": safe_float(aggregates['avg_temp']),
            "max": safe_float(aggregates['max_temp']),
            "alert_hours": temp_alert_hours
        },
        "humidity": {
            "min": safe_float(aggregates['min_hum']),
            "avg": safe_float(aggregates['avg_hum']),
            "max": safe_float(aggregates['max_hum']),
            "below_min_hours": hum_alert_hours
        },
        "gas": {
            "min": safe_float(aggregates['min_gas']),
            "avg": safe_float(aggregates['avg_gas']),
            "max": safe_float(aggregates['max_gas']),
            "alert_hours": gas_alert_hours
        },
        "flame": {
            "occurrences": flame_occurrences,
            "safe_hours": safe_hours,
            "detected_at": flame_detected_hours
        }
    }
