import logging

from django.utils import timezone
from django.conf import settings
from django.db import connections
from django.db.utils import OperationalError

from apps.sensors.models import SensorReading
from apps.sensors.services import esp32_client
from apps.sensors.services.esp32_client import ESP32ConnectionError

logger = logging.getLogger(__name__)

# Control variable to prevent recursion loops during synchronization
_is_syncing = False

import sys

def get_db_storage_mode() -> str:
    """
    Retorna o modo de armazenamento configurado: 'both', 'mysql' ou 'sqlite'.
    """
    mode = getattr(settings, 'DB_STORAGE_MODE', None)
    if mode:
        return mode.lower()
    return 'sqlite' if getattr(settings, 'USE_SQLITE', False) else 'mysql'

def get_sqlite_alias() -> str:
    """
    Retorna o alias do banco SQLite configurado ('fallback' ou 'sqlite').
    """
    if 'fallback' in connections:
        return 'fallback'
    return 'sqlite'

def get_active_db_alias() -> str:
    """
    Verifica qual banco de dados deve ser consultado nas operações de leitura.
    - 'sqlite': sempre consulta 'default' (SQLite).
    - 'mysql' ou 'both': tenta MySQL ('default'); se indisponível, faz failover para SQLite.
    """
    if 'test' in sys.argv:
        return 'default'
        
    mode = get_db_storage_mode()
    if mode == 'sqlite':
        return 'default'

    try:
        # Test connection cursor
        connections['default'].cursor()
        
        # Trigger synchronization if MySQL is reconnected
        sync_fallback_to_mysql()
        
        return 'default'
    except Exception as e:
        sqlite_alias = get_sqlite_alias()
        logger.warning(f"Falha de conexão com o MySQL ({str(e)}). Roteando leituras para o SQLite ('{sqlite_alias}').")
        return sqlite_alias

def get_target_databases_for_write() -> list:
    """
    Retorna a lista de aliases de bancos onde a gravação deve ser feita.
    - 'both': grava em 'default' (MySQL) e em SQLite simultaneamente. Se MySQL estiver fora, grava no SQLite.
    - 'mysql': grava em 'default' (MySQL) com failover para SQLite se MySQL estiver fora.
    - 'sqlite': grava exclusivamente em 'default' (SQLite).
    """
    mode = get_db_storage_mode()
    sqlite_alias = get_sqlite_alias()

    if 'test' in sys.argv:
        if mode == 'both':
            return ['default', sqlite_alias]
        return ['default']

    if mode == 'sqlite':
        return ['default']

    if mode == 'mysql':
        return [get_active_db_alias()]

    # mode == 'both'
    targets = []
    try:
        connections['default'].cursor()
        targets.append('default')
        sync_fallback_to_mysql()
    except Exception as e:
        logger.warning(f"MySQL indisponível durante gravação no modo dual: {str(e)}")

    if sqlite_alias not in targets:
        targets.append(sqlite_alias)

    return targets

def sync_fallback_to_mysql():
    """
    Transfere registros do SQLite para o MySQL quando a conexão com o MySQL é restabelecida.
    - No modo 'mysql': SQLite atua como cache temporário de failover, portanto os registros
      são excluídos do SQLite após envio ao MySQL.
    - No modo 'both': SQLite é permanente. Sincroniza apenas leituras que faltam no MySQL
      (caso MySQL tenha ficado temporariamente offline), mantendo o histórico no SQLite.
    - No modo 'sqlite': Nenhuma ação necessária.
    """
    global _is_syncing
    if _is_syncing:
        return

    mode = get_db_storage_mode()
    if mode == 'sqlite':
        return

    sqlite_alias = get_sqlite_alias()
    if 'test' not in sys.argv:
        default_conf = connections['default'].settings_dict
        sqlite_conf = connections[sqlite_alias].settings_dict
        if default_conf.get('ENGINE') == sqlite_conf.get('ENGINE') and str(default_conf.get('NAME')) == str(sqlite_conf.get('NAME')):
            return

    try:
        sqlite_readings = SensorReading.objects.using(sqlite_alias).all()
        count = sqlite_readings.count()
        if count == 0:
            return

        _is_syncing = True

        if mode == 'both':
            # No modo 'both', preserva o SQLite e sincroniza apenas o que falta no MySQL
            existing_timestamps = set(SensorReading.objects.using('default').values_list('created_at', flat=True))
            missing_readings = [r for r in sqlite_readings if r.created_at not in existing_timestamps]

            missing_count = len(missing_readings)
            if missing_count > 0:
                logger.info(f"Modo dual: sincronizando {missing_count} leituras ausentes do SQLite para o MySQL...")
                readings_to_sync = [
                    SensorReading(
                        created_at=r.created_at,
                        temperature_c=r.temperature_c,
                        humidity_percent=r.humidity_percent,
                        gas_value=r.gas_value,
                        gas_limit=r.gas_limit,
                        gas_detected=r.gas_detected,
                        flame_detected=r.flame_detected,
                        alarm_active=r.alarm_active,
                        esp_ip=r.esp_ip,
                        esp_online=r.esp_online,
                        raw_payload=r.raw_payload
                    )
                    for r in missing_readings
                ]
                SensorReading.objects.using('default').bulk_create(readings_to_sync)
                logger.info("Sincronização para o MySQL concluída com sucesso (histórico SQLite preservado).")
        else:
            # Modo 'mysql': failover temporário -> sincroniza e limpa o SQLite
            logger.info(f"Conexão restaurada com o MySQL. Sincronizando {count} leituras do SQLite para o MySQL...")
            readings_to_sync = [
                SensorReading(
                    created_at=r.created_at,
                    temperature_c=r.temperature_c,
                    humidity_percent=r.humidity_percent,
                    gas_value=r.gas_value,
                    gas_limit=r.gas_limit,
                    gas_detected=r.gas_detected,
                    flame_detected=r.flame_detected,
                    alarm_active=r.alarm_active,
                    esp_ip=r.esp_ip,
                    esp_online=r.esp_online,
                    raw_payload=r.raw_payload
                )
                for r in sqlite_readings
            ]
            SensorReading.objects.using('default').bulk_create(readings_to_sync)
            sqlite_readings.delete()
            logger.info("Sincronização concluída com sucesso. Histórico temporário SQLite limpo.")

    except Exception as e:
        logger.error(f"Erro ao sincronizar dados do SQLite para o MySQL: {str(e)}")
    finally:
        _is_syncing = False

def normalize_payload(payload: dict) -> dict:
    """
    Normaliza os dados recebidos do ESP32 para garantir tipos e valores consistentes.
    Aplica fallbacks dos limites padrão configurados no settings.
    """
    def clean_float(val, default=0.0):
        try:
            return float(val) if val is not None else default
        except (ValueError, TypeError):
            return default

    def clean_bool(val, default=False):
        if isinstance(val, bool):
            return val
        if isinstance(val, str):
            return val.lower() in ('true', '1', 'yes')
        if isinstance(val, (int, float)):
            return bool(val)
        return default

    temperature = clean_float(payload.get("temperatura"), None)
    humidity = clean_float(payload.get("umidade"), None)
    gas = clean_float(payload.get("gas"), None)
    
    default_gas_limit = getattr(settings, 'DEFAULT_GAS_LIMIT', 400.0)
    gas_limit = clean_float(payload.get("limite_gas"), default_gas_limit)
    
    gas_detected = clean_bool(payload.get("gas_detectado"), gas > gas_limit if gas is not None else False)
    flame_detected = clean_bool(payload.get("chama_detectada"), False)
    alarm_active = clean_bool(payload.get("alarme"), flame_detected or gas_detected)
    
    return {
        "temperature_c": temperature,
        "humidity_percent": humidity,
        "gas_value": gas,
        "gas_limit": gas_limit,
        "gas_detected": gas_detected,
        "flame_detected": flame_detected,
        "alarm_active": alarm_active,
        "esp_ip": payload.get("ip", ""),
        "esp_online": True,
        "raw_payload": payload
    }

def has_reading_changed(normalized: dict, last_record: SensorReading) -> bool:
    """
    Verifica se houve mudança real nos dados do sensor ou status de alarme.
    """
    if not last_record:
        return True
    
    # Check alert transitions
    if normalized.get("flame_detected") != last_record.flame_detected:
        return True
    if normalized.get("gas_detected") != last_record.gas_detected:
        return True
    if normalized.get("alarm_active") != last_record.alarm_active:
        return True
    if normalized.get("esp_online", True) != last_record.esp_online:
        return True

    # Check numeric variations (temperature, humidity, gas)
    new_t = normalized.get("temperature_c")
    last_t = float(last_record.temperature_c) if last_record.temperature_c is not None else None
    if (new_t is None) != (last_t is None):
        return True
    if new_t is not None and last_t is not None and abs(new_t - last_t) >= 0.1:
        return True

    new_h = normalized.get("humidity_percent")
    last_h = float(last_record.humidity_percent) if last_record.humidity_percent is not None else None
    if (new_h is None) != (last_h is None):
        return True
    if new_h is not None and last_h is not None and abs(new_h - last_h) >= 0.1:
        return True

    new_g = normalized.get("gas_value")
    last_g = float(last_record.gas_value) if last_record.gas_value is not None else None
    if (new_g is None) != (last_g is None):
        return True
    if new_g is not None and last_g is not None and abs(new_g - last_g) >= 1.0:
        return True

    return False

def create_reading_from_payload(normalized_data: dict, esp_online: bool = True) -> SensorReading:
    """
    Instancia e salva uma leitura no(s) banco(s) de dados configurado(s):
    - Se 'both': salva no MySQL e no SQLite simultaneamente com o mesmo timestamp.
    - Se 'mysql': salva no MySQL (ou failover SQLite se indisponível).
    - Se 'sqlite': salva exclusivamente no SQLite.
    """
    targets = get_target_databases_for_write()
    reading_time = normalized_data.get("created_at") or timezone.now()
    saved_instances = []

    for db_alias in targets:
        try:
            reading = SensorReading(
                created_at=reading_time,
                temperature_c=normalized_data.get("temperature_c"),
                humidity_percent=normalized_data.get("humidity_percent"),
                gas_value=normalized_data.get("gas_value"),
                gas_limit=normalized_data.get("gas_limit"),
                gas_detected=normalized_data.get("gas_detected", False),
                flame_detected=normalized_data.get("flame_detected", False),
                alarm_active=normalized_data.get("alarm_active", False),
                esp_ip=normalized_data.get("esp_ip"),
                esp_online=esp_online,
                raw_payload=normalized_data.get("raw_payload", {})
            )
            reading.save(using=db_alias)
            saved_instances.append(reading)
            logger.debug(f"Leitura gravada com sucesso no banco '{db_alias}' (ID: {reading.id})")
        except Exception as e:
            logger.error(f"Erro ao gravar leitura no banco '{db_alias}': {str(e)}")

    if not saved_instances:
        raise OperationalError(f"Falha ao persistir leitura em todos os bancos alvo: {targets}")

    # Retorna a leitura salva (priorizando default/MySQL)
    return saved_instances[0]

def get_current_reading() -> dict:
    """
    Consulta o ESP32, normaliza o resultado, gerencia a persistência no(s) banco(s) ativo(s)
    apenas quando há alteração nos dados e lida com o estado offline.
    """
    db_alias = get_active_db_alias()
    
    try:
        # Fetch current payload from ESP32
        payload = esp32_client.fetch_esp32_data()
        normalized = normalize_payload(payload)
        
        last_record = SensorReading.objects.using(db_alias).filter(esp_online=True).order_by("-created_at").first()
        changed = has_reading_changed(normalized, last_record)
        time_diff = (timezone.now() - last_record.created_at).total_seconds() if last_record and last_record.created_at else 9999
        
        # Save to DB only if data changed OR every 60s as a keepalive heartbeat
        if changed or time_diff >= 60.0:
            reading = create_reading_from_payload(normalized, esp_online=True)
            logger.info(f"Gravou nova leitura {reading.id} por alteração de dados no(s) banco(s) (modo: {get_db_storage_mode()})")
            
        return {
            "esp_online": True,
            "reading": normalized
        }
        
    except ESP32ConnectionError as e:
        logger.warning(f"ESP32 offline: {str(e)}")
        
        # Fetch absolute latest reading to check if we are already offline (de-duplication)
        absolute_latest = SensorReading.objects.using(db_alias).order_by("-created_at").first()
        
        # Fetch last known successful reading to get valid fallback config
        last_successful = SensorReading.objects.using(db_alias).filter(esp_online=True).order_by("-created_at").first()
        
        if not absolute_latest or absolute_latest.esp_online:
            try:
                # Save offline log to active DB
                create_reading_from_payload({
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
            except Exception as db_err:
                logger.error(f"Erro ao salvar log offline no banco '{db_alias}': {str(db_err)}")
                
        last_reading_data = {}
        if last_successful:
            last_reading_data = {
                "temperature_c": float(last_successful.temperature_c) if last_successful.temperature_c is not None else None,
                "humidity_percent": float(last_successful.humidity_percent) if last_successful.humidity_percent is not None else None,
                "gas_value": float(last_successful.gas_value) if last_successful.gas_value is not None else None,
                "gas_limit": float(last_successful.gas_limit) if last_successful.gas_limit is not None else None,
                "gas_detected": last_successful.gas_detected,
                "flame_detected": last_successful.flame_detected,
                "alarm_active": last_successful.alarm_active,
                "esp_ip": last_successful.esp_ip,
                "created_at": last_successful.created_at.isoformat() if last_successful.created_at else None
            }
            
        return {
            "esp_online": False,
            "error": "Não foi possível acessar o ESP32",
            "last_reading": last_reading_data
        }
