#include <WiFi.h>
#include <WebServer.h>
#include <DHT.h>

/*
 * =========================================================================
 * SISTEMA SENTINELA DE BIOMAS - FIRMWARE REFINADO ESP32
 * =========================================================================
 * Recursos:
 * - Sobreamostragem (Oversampling) e média aparada para sensor de gás MQ-2
 * - Filtro de confirmação digital (anti-ruído/debounce) para sensor de chama
 * - Tratamento seguro de leituras DHT11 com retenção de último valor válido
 * - Reconexão automática e não-bloqueante de Wi-Fi
 * - Padrão sonoro pulsante no buzzer por tipo de evento
 * - API REST local em /dados com CORS habilitado e métricas adicionais
 * =========================================================================
 */

// --- CONFIGURAÇÃO DE REDE WI-FI ---
// const char* ssid = "arielynapoles";
// const char* password = "napoles06";

const char* ssid = "VALDIR_2G.";
const char* password = "11095622VA";

// Rede de emergência (Modo Access Point) caso não consiga conectar
const char* ap_ssid = "SENTINELA_ESP32";
const char* ap_password = "sentinela1234";

// --- MAPEAMENTO DE PINOS (GPIO) ---
const byte PIN_MQ2 = 33;            // Entrada Analógica do MQ-2
const byte PIN_BUZZER = 22;         // Saída Digital do Buzzer
const byte PIN_DHT = 18;            // Barramento Digital do DHT11
const byte PIN_CHAMA = 13;          // Entrada Digital do Sensor de Chama (LOW = fogo)

// --- DEFINIÇÃO DE SENSORES E SERVIDOR ---
#define DHTTYPE DHT11
DHT dht(PIN_DHT, DHTTYPE);
WebServer server(80);

// --- CONFIGURAÇÕES DE LIMITES E AMOSTRAGEM ---
const int LIMITE_GAS_PADRAO = 200; // Limite de gás (escala 0-1023)
const int INTERVALO_LEITURA_MS = 500; // Ciclo de atualização
const int INTERVALO_DHT_MS = 500;     // Ciclo mínimo do DHT11

// --- VARIÁVEIS DE ESTADO DO SENSOR ---
int valorGas = 0;
float umidade = 0.0;
float temperatura = 0.0;
bool dhtInicializado = false;

bool chamaDetectada = false;
bool gasDetectado = false;
bool alarmeAtivo = false;

// Variáveis de temporização
unsigned long ultimoCicloLeitura = 0;
unsigned long ultimoCicloDHT = 0;
unsigned long ultimoCicloWiFi = 0;
unsigned long ultimoCicloBuzzer = 0;
bool estadoBuzzer = false;

// =========================================================================
// FUNÇÕES DE LEITURA REFINADA E FILTRAGEM
// =========================================================================

/**
 * Realiza sobreamostragem (16 amostras) com média aparada (trimmed mean)
 * descartando os extremos para eliminar ruídos de chaveamento do ADC do ESP32.
 */
int lerGasFiltrado() {
  const int NUM_AMOSTRAS = 16;
  int amostras[NUM_AMOSTRAS];

  for (int i = 0; i < NUM_AMOSTRAS; i++) {
    amostras[i] = analogRead(PIN_MQ2);
    delayMicroseconds(400);
  }

  // Ordenação simples por inserção
  for (int i = 1; i < NUM_AMOSTRAS; i++) {
    int chave = amostras[i];
    int j = i - 1;
    while (j >= 0 && amostras[j] > chave) {
      amostras[j + 1] = amostras[j];
      j--;
    }
    amostras[j + 1] = chave;
  }

  // Média descartando os 4 menores e os 4 maiores valores
  long soma = 0;
  for (int i = 4; i < 12; i++) {
    soma += amostras[i];
  }
  int leituraMedia = soma / 8;

  // Converte escala ADC ESP32 (0-4095) para escala padrão do sistema (0-1023)
  int valorMapeado = map(leituraMedia, 0, 4095, 0, 1023);
  return constrain(valorMapeado, 0, 1023);
}

/**
 * Filtro de confirmação digital para o sensor óptico de chama.
 * Exige confirmação em múltiplas amostras rápidas para evitar falsos alarmes
 * causados por iluminação artificial ou variações elétricas.
 */
bool lerChamaFiltrada() {
  int contagemFogo = 0;
  const int TESTES = 5;

  for (int i = 0; i < TESTES; i++) {
    // Sensor de chama típico: LOW = chama detectada, HIGH = sem chama
    if (digitalRead(PIN_CHAMA) == LOW) {
      contagemFogo++;
    }
    delayMicroseconds(200);
  }

  // Exige ao menos 3 amostras confirmando detecção
  return contagemFogo >= 3;
}

/**
 * Atualiza leituras do DHT11 respeitando o tempo de resposta do sensor
 * e protegendo os dados de envio contra valores espúrios (0.0 ou NaN).
 */
void atualizarDHT() {
  float h = dht.readHumidity();
  float t = dht.readTemperature();

  if (!isnan(h) && h > 0.0 && h <= 100.0) {
    umidade = h;
    dhtInicializado = true;
  }

  if (!isnan(t) && t > -20.0 && t < 85.0) {
    temperatura = t;
    dhtInicializado = true;
  }
}

/**
 * Gerencia o buzzer de alarme em modo pulsante não-bloqueante.
 */
void gerenciarAlarmeSonoro() {
  if (!alarmeAtivo) {
    digitalWrite(PIN_BUZZER, LOW);
    estadoBuzzer = false;
    return;
  }

  unsigned long agora = millis();
  // Se for chama: pulso rápido e urgente (120ms). Se for apenas gás: pulso moderado (400ms)
  unsigned long intervaloPulso = chamaDetectada ? 120 : 400;

  if (agora - ultimoCicloBuzzer >= intervaloPulso) {
    ultimoCicloBuzzer = agora;
    estadoBuzzer = !estadoBuzzer;
    digitalWrite(PIN_BUZZER, estadoBuzzer ? HIGH : LOW);
  }
}

// =========================================================================
// ROTAS HTTP E API REST
// =========================================================================

void adicionarCORS() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  server.sendHeader("Access-Control-Allow-Headers", "Content-Type, X-Requested-With");
}

void handleRoot() {
  adicionarCORS();
  String json = "{";
  json += "\"sistema\":\"Sentinela de Biomas\",";
  json += "\"status\":\"operacional\",";
  json += "\"rota_dados\":\"/dados\",";
  json += "\"uptime_s\":" + String(millis() / 1000);
  json += "}";
  server.send(200, "application/json; charset=utf-8", json);
}

void handleDados() {
  adicionarCORS();

  int rssi = WiFi.status() == WL_CONNECTED ? WiFi.RSSI() : 0;
  String ipStr = WiFi.status() == WL_CONNECTED ? WiFi.localIP().toString() : WiFi.softAPIP().toString();

  String json = "{";
  json += "\"temperatura\":" + String(temperatura, 1) + ",";
  json += "\"umidade\":" + String(umidade, 1) + ",";
  json += "\"gas\":" + String(valorGas) + ",";
  json += "\"limite_gas\":" + String(LIMITE_GAS_PADRAO) + ",";
  json += "\"gas_detectado\":" + String(gasDetectado ? "true" : "false") + ",";
  json += "\"chama_detectada\":" + String(chamaDetectada ? "true" : "false") + ",";
  json += "\"alarme\":" + String(alarmeAtivo ? "true" : "false") + ",";
  json += "\"ip\":\"" + ipStr + "\",";
  json += "\"rssi_dbm\":" + String(rssi) + ",";
  json += "\"uptime_s\":" + String(millis() / 1000);
  json += "}";

  server.send(200, "application/json; charset=utf-8", json);
}

void handleOptions() {
  adicionarCORS();
  server.send(204);
}

void handleNotFound() {
  adicionarCORS();
  String json = "{\"erro\":\"Rota nao encontrada\",\"rotas_disponiveis\":[\"/\", \"/dados\"]}";
  server.send(404, "application/json; charset=utf-8", json);
}

// =========================================================================
// CONECTIVIDADE WI-FI RESILIENTE
// =========================================================================

void verificarWiFi() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }

  unsigned long agora = millis();
  if (agora - ultimoCicloWiFi < 15000) {
    return; // Aguarda 15s antes de nova tentativa não-bloqueante
  }
  ultimoCicloWiFi = agora;

  Serial.println("[Wi-Fi] Tentando reconectar ao Wi-Fi...");
  WiFi.reconnect();
}

void conectarWiFiInicial() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  Serial.println();
  Serial.print("[Wi-Fi] Conectando a ");
  Serial.print(ssid);

  unsigned long inicio = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - inicio < 12000) {
    delay(400);
    Serial.print(".");
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println();
    Serial.println("[Wi-Fi] Conexão estabelecida com sucesso!");
    Serial.print("[Wi-Fi] IP local: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println();
    Serial.println("[Wi-Fi] Falha na conexão principal. Ativando Access Point de emergência...");
    WiFi.mode(WIFI_AP_STA);
    WiFi.softAP(ap_ssid, ap_password);
    Serial.print("[Wi-Fi AP] SSID: ");
    Serial.println(ap_ssid);
    Serial.print("[Wi-Fi AP] IP: ");
    Serial.println(WiFi.softAPIP());
  }
}

// =========================================================================
// SETUP E LOOP PRINCIPAL
// =========================================================================

void setup() {
  Serial.begin(115200);
  delay(500);

  Serial.println("\n--- Iniciando Sentinela ESP32 ---");

  // Configura atenuação do ADC para suportar leitura de tensão até 3.3V
  analogSetAttenuation(ADC_11db);

  // Inicialização de pinos
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_CHAMA, INPUT);
  digitalWrite(PIN_BUZZER, LOW);

  // Inicialização de sensores
  dht.begin();
  delay(1000);
  atualizarDHT();

  // Conexão de rede
  conectarWiFiInicial();

  // Endpoints do WebServer
  server.on("/", HTTP_GET, handleRoot);
  server.on("/dados", HTTP_GET, handleDados);
  server.on("/", HTTP_OPTIONS, handleOptions);
  server.on("/dados", HTTP_OPTIONS, handleOptions);
  server.onNotFound(handleNotFound);

  server.begin();
  Serial.println("[HTTP] Servidor iniciado. Endpoint ativo em: /dados");
}

void loop() {
  // Atendimento a requisições Web
  server.handleClient();

  // Verificação e recuperação não-bloqueante de Wi-Fi
  verificarWiFi();

  unsigned long agora = millis();

  // Ciclo do sensor DHT11 (a cada 2 segundos)
  if (agora - ultimoCicloDHT >= INTERVALO_DHT_MS) {
    ultimoCicloDHT = agora;
    atualizarDHT();
  }

  // Ciclo principal de sensoriamento (a cada 1 segundo)
  if (agora - ultimoCicloLeitura >= INTERVALO_LEITURA_MS) {
    ultimoCicloLeitura = agora;

    // Leituras filtradas com alta precisão
    valorGas = lerGasFiltrado();
    chamaDetectada = lerChamaFiltrada();

    gasDetectado = valorGas >= LIMITE_GAS_PADRAO;
    alarmeAtivo = gasDetectado || chamaDetectada;

    // Log serial limpo para depuração
    Serial.printf("Temp: %.1f °C | Hum: %.1f %% | Gas: %d | Chama: %s | Alarme: %s\n",
                  temperatura,
                  umidade,
                  valorGas,
                  chamaDetectada ? "SIM [FOGO]" : "NAO",
                  alarmeAtivo ? "ATIVO" : "OFF");
  }

  // Gerenciamento de pulso sonoro
  gerenciarAlarmeSonoro();
}
