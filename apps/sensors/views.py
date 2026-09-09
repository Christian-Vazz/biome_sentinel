import logging
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from django.conf import settings

from apps.sensors.models import SensorReading
from apps.sensors.serializers import SensorReadingSerializer
from apps.sensors.services import reading_service, summary_service

logger = logging.getLogger(__name__)

@api_view(['GET'])
def health_check(request):
    """
    Retorna o status do servidor Django.
    """
    return Response({"status": "ok"}, status=status.HTTP_200_OK)

@api_view(['GET'])
def sensor_status(request):
    """
    Retorna o status atual de conexão com o ESP32 e a última leitura cadastrada.
    """
    current = reading_service.get_current_reading()
    db_alias = reading_service.get_active_db_alias()
    last_reading = SensorReading.objects.using(db_alias).filter(esp_online=True).order_by('-created_at').first()
    
    last_reading_serialized = None
    if last_reading:
        last_reading_serialized = SensorReadingSerializer(last_reading).data
        
    return Response({
        "esp_online": current.get("esp_online", False),
        "last_reading": last_reading_serialized
    }, status=status.HTTP_200_OK)

@api_view(['GET'])
def current_reading(request):
    """
    Consulta o ESP32, salva a leitura e retorna o dado atualizado.
    """
    data = reading_service.get_current_reading()
    
    if data.get("esp_online"):
        reading_data = data.get("reading")
        reading_data["created_at"] = timezone.localtime(timezone.now()).isoformat()
        return Response({
            "esp_online": True,
            "reading": reading_data
        }, status=status.HTTP_200_OK)
    else:
        return Response({
            "esp_online": False,
            "error": data.get("error", "Não foi possível acessar o ESP32"),
            "last_reading": data.get("last_reading", {})
        }, status=status.HTTP_200_OK)

@api_view(['GET'])
def readings_history(request):
    """
    Retorna leituras históricas agrupadas por intervalo (ex: '15m', '1h', '30m').
    """
    try:
        hours = int(request.query_params.get('hours', 24))
    except ValueError:
        hours = 24
        
    interval = request.query_params.get('interval', '15m')
    data = summary_service.get_interval_readings(hours=hours, interval=interval)
    return Response(data, status=status.HTTP_200_OK)

@api_view(['GET'])
def analysis_summary(request):
    """
    Retorna estatísticas detalhadas de análise do sensor das últimas X horas.
    """
    try:
        hours = int(request.query_params.get('hours', 24))
    except ValueError:
        hours = 24
        
    data = summary_service.get_summary(hours=hours)
    return Response(data, status=status.HTTP_200_OK)

@api_view(['POST'])
def collect_reading(request):
    """
    Salva uma leitura no banco de dados. Se o frontend enviar os dados do ESP32 no corpo 
    da requisição (JSON), salva-os diretamente. Caso contrário, faz uma consulta direta ao ESP32.
    """
    db_alias = reading_service.get_active_db_alias()
    payload = request.data if request.data else None
    
    if payload:
        try:
            esp_online = payload.get('esp_online', True)
            if not esp_online:
                # Save offline state log
                last_reading = SensorReading.objects.using(db_alias).order_by('-created_at').first()
                failed_reading = reading_service.create_reading_from_payload({
                    "temperature_c": None,
                    "humidity_percent": None,
                    "gas_value": None,
                    "gas_limit": last_reading.gas_limit if last_reading else getattr(settings, 'DEFAULT_GAS_LIMIT', 400.0),
                    "gas_detected": False,
                    "flame_detected": False,
                    "alarm_active": False,
                    "esp_ip": last_reading.esp_ip if last_reading else "",
                    "raw_payload": payload
                }, esp_online=False)
                
                serializer = SensorReadingSerializer(failed_reading)
                return Response({
                    "success": True,
                    "esp_online": False,
                    "data": serializer.data
                }, status=status.HTTP_201_CREATED)
            else:
                # Save normalized online state
                normalized = reading_service.normalize_payload(payload)
                reading = reading_service.create_reading_from_payload(normalized, esp_online=True)
                
                serializer = SensorReadingSerializer(reading)
                return Response({
                    "success": True,
                    "esp_online": True,
                    "data": serializer.data
                }, status=status.HTTP_201_CREATED)
        except Exception as e:
            logger.error(f"Erro ao salvar payload enviado pelo cliente: {str(e)}")
            # Continue to standard fetch fallback if saving payload failed
            
    try:
        # Fetch and force save from ESP32 directly via server side
        live_payload = reading_service.esp32_client.fetch_esp32_data()
        normalized = reading_service.normalize_payload(live_payload)
        reading = reading_service.create_reading_from_payload(normalized, esp_online=True)
        
        serializer = SensorReadingSerializer(reading)
        return Response({
            "success": True,
            "esp_online": True,
            "data": serializer.data
        }, status=status.HTTP_201_CREATED)
        
    except Exception as e:
        logger.error(f"Manual collection failed: {str(e)}")
        
        # Save a failed record
        try:
            last_reading = SensorReading.objects.using(db_alias).order_by('-created_at').first()
            failed_reading = reading_service.create_reading_from_payload({
                "temperature_c": last_reading.temperature_c if last_reading else None,
                "humidity_percent": last_reading.humidity_percent if last_reading else None,
                "gas_value": last_reading.gas_value if last_reading else None,
                "gas_limit": last_reading.gas_limit if last_reading else getattr(settings, 'DEFAULT_GAS_LIMIT', 400.0),
                "gas_detected": False,
                "flame_detected": False,
                "alarm_active": False,
                "esp_ip": last_reading.esp_ip if last_reading else "",
                "raw_payload": {"error": str(e)}
            }, esp_online=False)
            
            serializer = SensorReadingSerializer(failed_reading)
            return Response({
                "success": False,
                "esp_online": False,
                "error": f"Erro de coleta: {str(e)}",
                "data": serializer.data
            }, status=status.HTTP_200_OK)
        except Exception as db_err:
            return Response({
                "success": False,
                "esp_online": False,
                "error": f"Erro crítico de banco: {str(db_err)}"
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
