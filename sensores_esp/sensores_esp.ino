#include <WiFi.h>
#include <WebServer.h>
#include <DHT.h>

#define DHTTYPE DHT11

// Wi-Fi da sua casa/empresa
const char* ssid = "VALDIR_2G.";
const char* password = "11095622VA";

// Rede criada pelo ESP32 caso não consiga conectar no Wi-Fi
const char* ap_ssid = "ESP32_API";
const char* ap_password = "12345678";

// Pinos
const byte pin_mq2 = 33;
const byte pin_buzzer = 22;
const byte DHTPIN = 18;
const byte pin_sensor_chamas = 13;

DHT dht(DHTPIN, DHTTYPE);
WebServer server(80);

unsigned long tempoAnterior = 0;

int valorGas = 0;
float umidade = 0;
float temperatura = 0;

bool chamaDetectada = false;
bool gasDetectado = false;
bool alarmeAtivo = false;

const int limiteGas = 400;

void adicionarCORS() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Access-Control-Allow-Methods", "GET, OPTIONS");
  server.sendHeader("Access-Control-Allow-Headers", "Content-Type");
}

void handleRoot() {
  adicionarCORS();

  String json = "{";
  json += "\"mensagem\":\"API ESP32 funcionando\",";
  json += "\"rota\":\"/dados\"";
  json += "}";

  server.send(200, "application/json", json);
}

void handleDados() {
  adicionarCORS();

  String json = "{";
  json += "\"temperatura\":" + String(temperatura, 1) + ",";
  json += "\"umidade\":" + String(umidade, 1) + ",";
  json += "\"gas\":" + String(valorGas) + ",";
  json += "\"limite_gas\":" + String(limiteGas) + ",";
  json += "\"gas_detectado\":" + String(gasDetectado ? "true" : "false") + ",";
  json += "\"chama_detectada\":" + String(chamaDetectada ? "true" : "false") + ",";
  json += "\"alarme\":" + String(alarmeAtivo ? "true" : "false") + ",";
  json += "\"ip\":\"" + WiFi.localIP().toString() + "\"";
  json += "}";

  server.send(200, "application/json", json);
}

void handleOptions() {
  adicionarCORS();
  server.send(204);
}

void handleNotFound() {
  adicionarCORS();

  String json = "{";
  json += "\"erro\":\"Rota nao encontrada\",";
  json += "\"rotas_disponiveis\":[\"/\", \"/dados\"]";
  json += "}";

  server.send(404, "application/json", json);
}

void conectarWiFi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, password);

  Serial.println();
  Serial.println("Conectando ao Wi-Fi...");

  unsigned long inicioTentativa = millis();

  while (WiFi.status() != WL_CONNECTED && millis() - inicioTentativa < 15000) {
    delay(500);
    Serial.print(".");
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println();
    Serial.println("Wi-Fi conectado!");
    Serial.print("IP do ESP32: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println();
    Serial.println("Falha ao conectar no Wi-Fi.");
    Serial.println("Iniciando modo Access Point...");

    WiFi.mode(WIFI_AP);
    WiFi.softAP(ap_ssid, ap_password);

    Serial.print("Rede criada: ");
    Serial.println(ap_ssid);
    Serial.print("Senha: ");
    Serial.println(ap_password);
    Serial.print("IP do ESP32 no modo AP: ");
    Serial.println(WiFi.softAPIP());
  }
}

void setup() {
  Serial.begin(115200);
  delay(1000);

  dht.begin();

  pinMode(pin_buzzer, OUTPUT);
  pinMode(pin_sensor_chamas, INPUT);

  digitalWrite(pin_buzzer, LOW);

  conectarWiFi();

  server.on("/", HTTP_GET, handleRoot);
  server.on("/dados", HTTP_GET, handleDados);

  server.on("/", HTTP_OPTIONS, handleOptions);
  server.on("/dados", HTTP_OPTIONS, handleOptions);

  server.onNotFound(handleNotFound);

  server.begin();

  Serial.println("Servidor HTTP iniciado.");
  Serial.println("Teste no navegador:");
  Serial.println("http://IP_DO_ESP32/dados");
}

void loop() {
  server.handleClient();

  if (millis() - tempoAnterior >= 2000) {
    tempoAnterior = millis();

    int leituraGas = analogRead(pin_mq2);
    valorGas = map(leituraGas, 0, 4095, 0, 1023);

    umidade = dht.readHumidity();
    temperatura = dht.readTemperature();

    if (isnan(umidade)) {
      umidade = 0;
    }

    if (isnan(temperatura)) {
      temperatura = 0;
    }

    byte valorSensorChamas = digitalRead(pin_sensor_chamas);

    // Conforme seu código original:
    // 1 = sem chamas
    // 0 = chama detectada
    chamaDetectada = valorSensorChamas == LOW;

    gasDetectado = valorGas >= limiteGas;

    alarmeAtivo = gasDetectado || chamaDetectada;

    digitalWrite(pin_buzzer, alarmeAtivo ? HIGH : LOW);

    Serial.print("Temp: ");
    Serial.print(temperatura);
    Serial.print(" °C | Umidade: ");
    Serial.print(umidade);
    Serial.print(" % | Gas: ");
    Serial.print(valorGas);
    Serial.print(" | Chama: ");
    Serial.print(chamaDetectada ? "SIM" : "NAO");
    Serial.print(" | Alarme: ");
    Serial.println(alarmeAtivo ? "ATIVO" : "OFF");
  }
}
