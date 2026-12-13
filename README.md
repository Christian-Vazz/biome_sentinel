<div align="center">

# 🌿 EcoMonitor — Sistema Sentinela de Biomas

**Monitoramento ambiental em tempo real com ESP32 + Django para detecção precoce de queimadas e condições de risco.**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.x-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![DRF](https://img.shields.io/badge/Django%20REST-3.15+-A30000?logo=django&logoColor=white)](https://www.django-rest-framework.org/)
[![ESP32](https://img.shields.io/badge/ESP32-Arduino-E7352C?logo=espressif&logoColor=white)](https://www.espressif.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.x-4479A1?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![SQLite](https://img.shields.io/badge/SQLite-fallback-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Chart.js](https://img.shields.io/badge/Chart.js-4.x-FF6384?logo=chartdotjs&logoColor=white)](https://www.chartjs.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

[Sobre](#-sobre-o-projeto) •
[Funcionalidades](#-funcionalidades) •
[Arquitetura](#-arquitetura) •
[Hardware](#-hardware) •
[Instalação](#-instalação) •
[Configuração](#%EF%B8%8F-configuração) •
[API](#-api-rest) •
[Testes](#-testes)

</div>

---

## 📖 Sobre o projeto

O **EcoMonitor** (Sistema Sentinela de Biomas) é uma solução IoT de baixo custo para monitorar continuamente variáveis ambientais e identificar sinais de risco de incêndio em áreas naturais.

Um **ESP32** equipado com sensores de **temperatura, umidade, gás/fumaça e chama** expõe as leituras por uma API HTTP local. Uma aplicação **Django** consulta o dispositivo, armazena o histórico em **MySQL e/ou SQLite** e apresenta tudo em um **dashboard web** com gráficos, alertas e análises estatísticas das últimas 24 horas.

> 💡 O sistema foi pensado para continuar funcionando mesmo com falhas: se o MySQL cair, os dados vão para o SQLite e são sincronizados automaticamente quando a conexão volta; se o ESP32 sair do ar, o status offline é registrado e exibido no painel.

---

## ✨ Funcionalidades

### 📟 Dispositivo (ESP32)
- Leitura de **temperatura e umidade** (DHT11) com descarte de valores inválidos e retenção do último valor válido.
- Leitura do **sensor de gás MQ-2** com sobreamostragem (16 amostras) e média aparada para reduzir ruído do ADC.
- **Sensor de chama** com filtro de confirmação digital (debounce) contra falsos positivos.
- **Buzzer** com padrão sonoro diferente por evento (pulso rápido para chama, moderado para gás).
- **Wi-Fi resiliente**: reconexão automática não bloqueante e **Access Point de emergência** caso a rede principal falhe.
- API REST local em `/dados` com **CORS** habilitado.

### 🖥️ Aplicação web (Django)
- **Dashboard em tempo real** com cartões por sensor, indicadores de tendência e badges de alerta.
- **Gráficos** (Chart.js) agrupados em intervalos configuráveis (padrão de 15 minutos).
- **Modal de detalhes** por sensor com histórico e estatísticas.
- **Página de análise** com resumo das últimas 24h: mínimas, médias, máximas, horas em alerta, horas seguras e ocorrências de chama.
- **Status de conexão** do ESP32 (online/offline) com registro de quedas sem duplicação.
- **Gravação inteligente**: só persiste quando há variação real nos dados ou a cada 60s (heartbeat), evitando inchar o banco.
- **Armazenamento dual** MySQL + SQLite com failover e sincronização automática.
- **API REST** com rotas em inglês e português.
- **Launcher e executável Windows** (`EcoMonitor.exe`) que configura o ambiente, aplica migrações, sobe o servidor e abre o navegador.

---

## 🏗️ Arquitetura

```mermaid
flowchart LR
    subgraph Campo["🌳 Campo"]
        S1[DHT11<br/>Temp/Umidade] --> ESP
        S2[MQ-2<br/>Gás/Fumaça] --> ESP
        S3[Sensor de Chama] --> ESP
        ESP[ESP32<br/>WebServer :80] --> BZ[Buzzer]
    end

    subgraph Servidor["🖥️ Servidor Django"]
        CLI[esp32_client] --> RS[reading_service]
        RS --> DB1[(MySQL)]
        RS --> DB2[(SQLite)]
        DB1 --> SS[summary_service]
        DB2 --> SS
        SS --> API[API REST /api]
        RS --> API
    end

    ESP -- "GET /dados (JSON)" --> CLI
    API --> UI[Dashboard Web<br/>HTML + JS + Chart.js]
```

### Fluxo de dados

1. O ESP32 lê os sensores a cada **500 ms** e mantém o estado atualizado em memória.
2. O frontend consulta a API Django a cada **3 s** (`REFRESH_INTERVAL_MS`).
3. O Django busca o JSON do ESP32 (`GET /dados`), normaliza os campos e decide se deve gravar.
4. A leitura é persistida conforme o modo de armazenamento (`both`, `mysql` ou `sqlite`).
5. O `summary_service` agrega o histórico em intervalos e gera as estatísticas exibidas no painel.

### Estratégia de armazenamento

| Modo (`DB_STORAGE_MODE`) | Gravação | Se o MySQL cair | Quando o MySQL volta |
|---|---|---|---|
| `both` | MySQL **e** SQLite | Grava só no SQLite | Envia ao MySQL as leituras que faltam (SQLite mantém o histórico) |
| `mysql` | Somente MySQL | Grava no SQLite (cache temporário) | Transfere para o MySQL e limpa o SQLite |
| `sqlite` | Somente SQLite | — | — |

---

## 📁 Estrutura do projeto

```text
ecomonitor/
├── apps/
│   ├── core/                  # Context processor que expõe configs do ESP32 aos templates
│   ├── dashboard/             # Views das páginas (Dashboard e Análise)
│   └── sensors/               # Núcleo do domínio
│       ├── management/commands/
│       │   └── collect_sensor_data.py   # Comando de coleta (ideal para agendamento)
│       ├── migrations/
│       ├── services/
│       │   ├── esp32_client.py          # Comunicação HTTP com o ESP32
│       │   ├── reading_service.py       # Normalização, persistência, failover e sincronização
│       │   └── summary_service.py       # Agregações e estatísticas
│       ├── models.py          # Modelo SensorReading
│       ├── serializers.py
│       ├── views.py           # Endpoints da API REST
│       ├── urls.py
│       └── tests.py
├── config/                    # Configurações do projeto Django (settings, urls, wsgi, asgi)
├── sensores_esp/
│   └── sensores_esp.ino       # Firmware do ESP32
├── static/
│   ├── css/                   # Estilos (variáveis, base, componentes, páginas)
│   └── js/                    # api.js, charts.js, dashboard.js, analysis.js, modal.js, config.js
├── templates/                 # base.html, dashboard.html, analysis.html
├── build.bat                  # Setup automático + geração do executável (Windows)
├── launcher.py                # Inicializador: migra, sobe o servidor e abre o navegador
├── manage.py
├── requirements.txt
└── LICENSE
```

---

## 🔌 Hardware

### Componentes

| Componente | Função |
|---|---|
| ESP32 DevKit | Microcontrolador com Wi-Fi e servidor HTTP |
| DHT11 | Temperatura (°C) e umidade relativa (%) |
| MQ-2 | Concentração de gás inflamável/fumaça (analógico) |
| Sensor de chama (IR) | Detecção de fogo (saída digital) |
| Buzzer ativo | Alarme sonoro local |

### Ligações (GPIO)

| Sensor | Pino ESP32 | Observação |
|---|---|---|
| MQ-2 (AO) | `GPIO 33` | Entrada analógica (ADC 0–4095 convertido para 0–1023) |
| DHT11 (DATA) | `GPIO 18` | Barramento digital |
| Sensor de chama (DO) | `GPIO 13` | `LOW` = chama detectada |
| Buzzer | `GPIO 22` | Saída digital |

### Payload do ESP32 (`GET /dados`)

```json
{
  "temperatura": 27.4,
  "umidade": 63.0,
  "gas": 148,
  "limite_gas": 200,
  "gas_detectado": false,
  "chama_detectada": false,
  "alarme": false,
  "ip": "192.168.1.28",
  "rssi_dbm": -58,
  "uptime_s": 3621
}
```

### Gravando o firmware

1. Instale a [Arduino IDE](https://www.arduino.cc/en/software) e o suporte a placas **ESP32** (Espressif).
2. Instale a biblioteca **DHT sensor library** (Adafruit).
3. Abra `sensores_esp/sensores_esp.ino` e ajuste `ssid` e `password` da sua rede Wi-Fi.
4. Selecione a placa ESP32 e a porta correta e faça o upload.
5. Abra o Monitor Serial (`115200 baud`) para ver o IP atribuído ao dispositivo.

> Se o ESP32 não conseguir se conectar em 12 s, ele cria a rede de emergência `SENTINELA_ESP32`.

---

## 🚀 Instalação

### Pré-requisitos

- [Python 3.11+](https://www.python.org/downloads/)
- [MySQL 8+](https://dev.mysql.com/downloads/) *(opcional — o sistema funciona só com SQLite)*
- Git

### Opção 1 — Inicialização automática (Windows)

```bat
git clone https://github.com/Christian-Vazz/biome_sentinel.git
cd biome_sentinel
build.bat
```

O `build.bat`:
1. Localiza o Python e cria o ambiente virtual `venv`.
2. Instala as dependências do `requirements.txt`.
3. Aplica as migrações nos bancos principal e `fallback`.
4. Gera o `EcoMonitor.exe` com PyInstaller (se ainda não existir).
5. Inicia o servidor e abre o navegador.

Para forçar uma nova compilação do executável: `build.bat --build`.

> Depois do primeiro setup, basta executar o **`EcoMonitor.exe`** (ou `python launcher.py`). O launcher procura uma porta livre a partir da `8000`.

### Opção 2 — Instalação manual

```bash
# 1. Clone o repositório
git clone https://github.com/Christian-Vazz/biome_sentinel.git
cd biome_sentinel

# 2. Crie e ative o ambiente virtual
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/macOS

# 3. Instale as dependências
pip install -r requirements.txt

# 4. Crie o arquivo .env (veja a seção Configuração)

# 5. Aplique as migrações
python manage.py migrate
python manage.py migrate --database=fallback

# 6. Inicie o servidor
python manage.py runserver 0.0.0.0:8000
```

Acesse **http://127.0.0.1:8000/**.

| Página | URL |
|---|---|
| Dashboard | `/` |
| Análise de dados | `/analise/` |
| Admin do Django | `/admin/` |
| API REST | `/api/` |

---

## ⚙️ Configuração

Crie um arquivo `.env` na raiz do projeto:

```env
# Django
SECRET_KEY=troque-esta-chave
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1

# MySQL
DB_NAME=sentinela
DB_USER=root
DB_PASSWORD=sua-senha
DB_HOST=127.0.0.1
DB_PORT=3306

# Modo de armazenamento: both | mysql | sqlite
DB_STORAGE_MODE=both

# ESP32
ESP32_API_BASE_URL=http://192.168.1.28
ESP32_DATA_ENDPOINT=/dados
ESP32_TIMEOUT_SECONDS=0.5

# Limites de alerta
DEFAULT_GAS_LIMIT=400
TEMPERATURE_ALERT_LIMIT=30
HUMIDITY_MIN_LIMIT=40

# Fuso horário
TIME_ZONE=America/Manaus
```

| Variável | Padrão | Descrição |
|---|---|---|
| `SECRET_KEY` | chave insegura de dev | Chave secreta do Django |
| `DEBUG` | `True` | Modo de depuração |
| `ALLOWED_HOSTS` | `localhost,127.0.0.1` | Hosts permitidos (separados por vírgula) |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | `sentinela` / `root` / — / `127.0.0.1` / `3306` | Conexão com o MySQL |
| `DB_STORAGE_MODE` | `mysql` | `both`, `mysql` ou `sqlite` |
| `USE_SQLITE` | `False` | *Legado* — ignorado se `DB_STORAGE_MODE` estiver definido |
| `ESP32_API_BASE_URL` | — | Endereço IP/URL do ESP32 na rede |
| `ESP32_DATA_ENDPOINT` | `/dados` | Rota de dados do firmware |
| `ESP32_TIMEOUT_SECONDS` | `0.5` | Timeout das requisições ao ESP32 |
| `DEFAULT_GAS_LIMIT` | `400` | Limite de gás usado nas análises |
| `TEMPERATURE_ALERT_LIMIT` | `30` | Temperatura (°C) acima da qual há alerta |
| `HUMIDITY_MIN_LIMIT` | `40` | Umidade (%) abaixo da qual há alerta |
| `TIME_ZONE` | `America/Manaus` | Fuso horário da aplicação |

> [!NOTE]
> Para criar o banco no MySQL: `CREATE DATABASE sentinela CHARACTER SET utf8mb4;`

No frontend, o intervalo de atualização e a janela dos gráficos ficam em [`static/js/config.js`](static/js/config.js):

```js
window.ECOMONITOR_CONFIG = {
  API_BASE_URL: "/api",
  REFRESH_INTERVAL_MS: 3000,
  CHART_HOURS: 24
};
```

---

## 📡 API REST

Todas as rotas ficam sob o prefixo `/api/` e possuem equivalente em português.

| Método | Rota (EN) | Rota (PT) | Descrição |
|---|---|---|---|
| `GET` | `/api/health/` | — | Status do servidor Django |
| `GET` | `/api/sensors/status/` | `/api/sensores/status/` | Status online/offline do ESP32 e última leitura válida |
| `GET` | `/api/sensors/current/` | `/api/sensores/atual/` | Consulta o ESP32 em tempo real (grava se houver mudança) |
| `GET` | `/api/sensors/readings/` | `/api/sensores/historico/24h/` | Histórico agrupado por intervalo |
| `GET` | `/api/sensors/summary/` | `/api/sensores/analise/24h/` | Estatísticas e horas em alerta |
| `POST` | `/api/sensors/collect/` | `/api/sensores/coletar/` | Força uma coleta e gravação manual |

**Parâmetros de consulta**

- `readings`: `hours` (padrão `24`) e `interval` (`15m`, `30m`, `1h`… padrão `15m`).
- `summary`: `hours` (padrão `24`).

**Exemplos**

```bash
curl http://127.0.0.1:8000/api/sensors/current/
curl "http://127.0.0.1:8000/api/sensors/readings/?hours=6&interval=30m"
curl -X POST http://127.0.0.1:8000/api/sensors/collect/
```

Exemplo de resposta de `/api/sensors/current/`:

```json
{
  "esp_online": true,
  "reading": {
    "temperature_c": 27.4,
    "humidity_percent": 63.0,
    "gas_value": 148.0,
    "gas_limit": 200.0,
    "gas_detected": false,
    "flame_detected": false,
    "alarm_active": false,
    "esp_ip": "192.168.1.28",
    "created_at": "2026-12-12T23:40:00-04:00"
  }
}
```

### Modelo de dados — `SensorReading`

| Campo | Tipo | Descrição |
|---|---|---|
| `created_at` | DateTime (indexado) | Momento da leitura |
| `temperature_c` | Decimal | Temperatura em °C |
| `humidity_percent` | Decimal | Umidade relativa em % |
| `gas_value` | Decimal | Leitura do MQ-2 (0–1023) |
| `gas_limit` | Decimal | Limite de gás vigente no dispositivo |
| `gas_detected` | Boolean (indexado) | Gás acima do limite |
| `flame_detected` | Boolean (indexado) | Chama detectada |
| `alarm_active` | Boolean | Alarme do dispositivo acionado |
| `esp_ip` | IP | Endereço do ESP32 |
| `esp_online` | Boolean | Se o dispositivo respondeu |
| `raw_payload` | JSON | Payload bruto recebido (ou erro) |

---

## ⏱️ Coleta agendada

Além da coleta acionada pelo dashboard, é possível coletar via linha de comando — útil para rodar com o **Agendador de Tarefas do Windows** ou **cron**:

```bash
python manage.py collect_sensor_data
```

Exemplo de cron (a cada minuto):

```cron
* * * * * cd /caminho/para/ecomonitor && venv/bin/python manage.py collect_sensor_data
```

Em caso de falha de comunicação, o comando registra o status offline apenas uma vez (sem duplicar registros).

---

## 🧪 Testes

Os testes usam bancos SQLite em memória automaticamente, sem precisar do MySQL:

```bash
python manage.py test apps.sensors
```

A suíte (14 testes) cobre o modelo, a normalização do payload e dos alertas, as estatísticas e agregações por intervalo, a gravação em modo dual/SQLite, a sincronização SQLite → MySQL, os endpoints da API (online/offline) e o comando de coleta sem registros duplicados.

---

## 🛠️ Tecnologias

| Camada | Tecnologias |
|---|---|
| Firmware | C++ (Arduino), ESP32, `WiFi.h`, `WebServer.h`, `DHT.h` |
| Backend | Python 3.11, Django 5, Django REST Framework, Requests, python-dotenv |
| Banco de dados | MySQL (`mysqlclient` / `PyMySQL`) e SQLite |
| Frontend | HTML5, CSS3, JavaScript (vanilla), Chart.js |
| Distribuição | PyInstaller, scripts `.bat` |

---

## 🗺️ Roadmap

- [ ] Notificações de alerta (e-mail, Telegram ou WhatsApp)
- [ ] Suporte a múltiplos dispositivos ESP32 por região
- [ ] Mapa com a localização dos sensores
- [ ] Autenticação para o dashboard
- [ ] Deploy com Docker

---

## 🤝 Contribuindo

1. Faça um fork do projeto.
2. Crie uma branch: `git checkout -b feat/minha-feature`.
3. Faça commit das alterações: `git commit -m "feat: minha feature"`.
4. Envie para o seu fork: `git push origin feat/minha-feature`.
5. Abra um Pull Request.

---

## 📄 Licença

Distribuído sob a licença **MIT**. Veja [`LICENSE`](LICENSE) para mais detalhes.

---