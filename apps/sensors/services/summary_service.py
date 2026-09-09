import datetime
from django.utils import timezone
from django.db.models import Avg, Max, Min, Q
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

def get_interval_readings(hours: int = 24, interval: str = '15m'):
    """
    Agrupa as leituras pelo intervalo especificado (ex: '15m', '1h', '30m')
    e calcula médias e indicadores de alerta para plotagem de gráficos com alta resolução.
    """
    readings = get_readings_for_period(hours)
    interval_groups = {}
    
    for r in readings:
        if r.created_at is None:
            continue
        local_time = timezone.localtime(r.created_at)
        
        if interval == '15m':
            minute_bucket = (local_time.minute // 15) * 15
            bucket_time = local_time.replace(minute=minute_bucket, second=0, microsecond=0)
            group_key = bucket_time.strftime("%Y-%m-%d %H:%M")
            display = bucket_time.strftime("%H:%M")
        elif interval == '30m':
            minute_bucket = (local_time.minute // 30) * 30
            bucket_time = local_time.replace(minute=minute_bucket, second=0, microsecond=0)
            group_key = bucket_time.strftime("%Y-%m-%d %H:%M")
            display = bucket_time.strftime("%H:%M")
        elif interval == '5m':
            minute_bucket = (local_time.minute // 5) * 5
            bucket_time = local_time.replace(minute=minute_bucket, second=0, microsecond=0)
            group_key = bucket_time.strftime("%Y-%m-%d %H:%M")
            display = bucket_time.strftime("%H:%M")
        else: # '1h' or default hourly
            bucket_time = local_time.replace(minute=0, second=0, microsecond=0)
            group_key = bucket_time.strftime("%Y-%m-%d %H:00")
            display = bucket_time.strftime("%H:%M")
            
        if group_key not in interval_groups:
            interval_groups[group_key] = {
                "display": display,
                "timestamp": bucket_time,
                "temps": [],
                "hums": [],
                "gases": [],
                "flame": False,
                "flame_count": 0,
                "alarm": False,
                "online_count": 0,
                "total_count": 0
            }
            
        group = interval_groups[group_key]
        group["total_count"] += 1
        if r.esp_online:
            group["online_count"] += 1
            # Filter out corrupt 0.0 readings from temp/humidity averages
            if r.temperature_c is not None and float(r.temperature_c) > 0:
                group["temps"].append(float(r.temperature_c))
            if r.humidity_percent is not None and float(r.humidity_percent) > 0:
                group["hums"].append(float(r.humidity_percent))
            if r.gas_value is not None:
                group["gases"].append(float(r.gas_value))
        
        # Flame and alarm flags
        if r.flame_detected:
            group["flame"] = True
            group["flame_count"] += 1
        if r.alarm_active:
            group["alarm"] = True

    # Compile the groups into sorted list
    result = []
    sorted_keys = sorted(interval_groups.keys())
    
    for key in sorted_keys:
        g = interval_groups[key]
        
        avg_temp = round(sum(g["temps"]) / len(g["temps"]), 1) if g["temps"] else None
        max_temp = round(max(g["temps"]), 1) if g["temps"] else None
        min_temp = round(min(g["temps"]), 1) if g["temps"] else None
        
        avg_hum = round(sum(g["hums"]) / len(g["hums"]), 1) if g["hums"] else None
        max_hum = round(max(g["hums"]), 1) if g["hums"] else None
        min_hum = round(min(g["hums"]), 1) if g["hums"] else None
        
        avg_gas = round(sum(g["gases"]) / len(g["gases"]), 1) if g["gases"] else None
        max_gas = round(max(g["gases"]), 1) if g["gases"] else None
        min_gas = round(min(g["gases"]), 1) if g["gases"] else None
        
        result.append({
            "time": g["display"],
            "datetime": g["timestamp"].isoformat(),
            # Primary metrics for graph rendering (capturing peaks for gas and temp spikes)
            "temperature_c": max_temp if max_temp is not None else avg_temp,
            "temp_max": max_temp,
            "temp_min": min_temp,
            "temp_avg": avg_temp,
            "humidity_percent": avg_hum,
            "hum_min": min_hum,
            "hum_max": max_hum,
            "hum_avg": avg_hum,
            "gas_value": max_gas if max_gas is not None else avg_gas,
            "gas_max": max_gas,
            "gas_min": min_gas,
            "gas_avg": avg_gas,
            "flame_detected": g["flame"],
            "flame_count": g["flame_count"],
            "alarm_active": g["alarm"],
            "esp_online": g["online_count"] > 0
        })
        
    return result

def get_hourly_readings(hours: int = 24):
    """
    Retorna leituras agrupadas por hora para resumos estatísticos de 24h.
    """
    return get_interval_readings(hours=hours, interval='1h')


def get_summary(hours: int = 24):
    """
    Retorna o resumo estatístico detalhado do banco de dados ativo.
    """
    db_alias = get_active_db_alias()
    start_time = timezone.now() - datetime.timedelta(hours=hours)
    
    # Get warning limit configs
    temp_alert_limit = getattr(settings, 'TEMPERATURE_ALERT_LIMIT', 30.0)
    humidity_min_limit = getattr(settings, 'HUMIDITY_MIN_LIMIT', 40.0)
    default_gas_limit = getattr(settings, 'DEFAULT_GAS_LIMIT', 400.0)
    
    # Filter DB records from active database connection
    qs = SensorReading.objects.using(db_alias).filter(created_at__gte=start_time, esp_online=True)
    
    # Calculate aggregations filtering out 0.0 reading glitches for temp & hum
    aggregates_temp = qs.filter(temperature_c__gt=0).aggregate(
        min_temp=Min('temperature_c'),
        avg_temp=Avg('temperature_c'),
        max_temp=Max('temperature_c'),
    )
    
    aggregates_hum = qs.filter(humidity_percent__gt=0).aggregate(
        min_hum=Min('humidity_percent'),
        avg_hum=Avg('humidity_percent'),
        max_hum=Max('humidity_percent'),
    )
    
    aggregates_gas = qs.filter(gas_value__isnull=False).aggregate(
        min_gas=Min('gas_value'),
        avg_gas=Avg('gas_value'),
        max_gas=Max('gas_value'),
    )
    
    # True total flame detection occurrences in period
    total_flame_detections = qs.filter(flame_detected=True).count()
    
    # Hourly data calculation
    hourly_data = get_hourly_readings(hours)
    
    temp_alert_hours = 0
    hum_alert_hours = 0
    gas_alert_hours = 0
    flame_alert_hours = 0
    safe_hours = 0
    flame_detected_hours = []
    
    for h in hourly_data:
        has_temp_alert = False
        has_hum_alert = False
        has_gas_alert = False
        has_flame_alert = h["flame_detected"]
        
        temp_val = h.get("temp_max") if h.get("temp_max") is not None else h.get("temperature_c")
        if temp_val is not None and temp_val > temp_alert_limit:
            has_temp_alert = True
            
        hum_val = h.get("hum_min") if h.get("hum_min") is not None else h.get("humidity_percent")
        if hum_val is not None and hum_val < humidity_min_limit:
            has_hum_alert = True
            
        gas_val = h.get("gas_max") if h.get("gas_max") is not None else h.get("gas_value")
        if gas_val is not None and gas_val > default_gas_limit:
            has_gas_alert = True
            
        if has_temp_alert:
            temp_alert_hours += 1
        if has_hum_alert:
            hum_alert_hours += 1
        if has_gas_alert:
            gas_alert_hours += 1
            
        if has_flame_alert:
            flame_alert_hours += 1
            flame_detected_hours.append(h["time"])
            
        if not (has_temp_alert or has_hum_alert or has_gas_alert or has_flame_alert):
            safe_hours += 1

    def safe_float(val, ndigits=1):
        return round(float(val), ndigits) if val is not None else None

    # Fallback to general aggregates if no positive readings found
    min_t = aggregates_temp.get('min_temp')
    avg_t = aggregates_temp.get('avg_temp')
    max_t = aggregates_temp.get('max_temp')
    
    min_h = aggregates_hum.get('min_hum')
    avg_h = aggregates_hum.get('avg_hum')
    max_h = aggregates_hum.get('max_hum')

    return {
        "temperature": {
            "min": safe_float(min_t),
            "avg": safe_float(avg_t),
            "max": safe_float(max_t),
            "alert_hours": temp_alert_hours
        },
        "humidity": {
            "min": safe_float(min_h),
            "avg": safe_float(avg_h),
            "max": safe_float(max_h),
            "below_min_hours": hum_alert_hours
        },
        "gas": {
            "min": safe_float(aggregates_gas.get('min_gas')),
            "avg": safe_float(aggregates_gas.get('avg_gas')),
            "max": safe_float(aggregates_gas.get('max_gas')),
            "alert_hours": gas_alert_hours
        },
        "flame": {
            "occurrences": total_flame_detections,
            "alert_hours": flame_alert_hours,
            "safe_hours": safe_hours,
            "detected_at": flame_detected_hours
        }
    }

