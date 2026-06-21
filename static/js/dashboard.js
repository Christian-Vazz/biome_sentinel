/**
 * Dashboard page controller
 */
(function() {
    let overviewChartInstance = null;
    let prevReading = null;
    let pollIntervalId = null;

    // Badge styling helpers
    function updateBadge(badgeEl, isAlert, alertText, normalText) {
        if (!badgeEl) return;
        
        // Reset classes
        badgeEl.classList.remove('success', 'warning', 'danger');
        
        if (isAlert) {
            badgeEl.classList.add('danger');
            badgeEl.textContent = alertText;
        } else {
            badgeEl.classList.add('success');
            badgeEl.textContent = normalText;
        }
    }

    // Trend styling helper showing dynamic deltas
    function updateTrend(trendEl, currentVal, prevVal, unit) {
        if (!trendEl) return;
        
        if (prevVal === undefined || prevVal === null || currentVal === undefined || currentVal === null) {
            trendEl.innerHTML = '<span>Sem histórico</span>';
            return;
        }

        const delta = currentVal - prevVal;
        if (Math.abs(delta) < 0.01) {
            trendEl.innerHTML = '<span>Estável (0.0' + unit + ')</span>';
            return;
        }

        const sign = delta > 0 ? '+' : '';
        const arrow = delta > 0 ? '▲' : '▼';
        const color = delta > 0 ? 'var(--orange)' : 'var(--blue)';
        
        trendEl.innerHTML = `<span style="color: ${color}; font-weight: 700;">${arrow} ${sign}${delta.toFixed(1)}${unit}</span> <span style="font-size: 0.75rem;">vs anterior</span>`;
    }

    let lastSavedTime = 0;
    let lastSavedFlame = false;
    let lastSavedGas = false;
    let lastSavedOnline = null;

    async function fetchESP32Directly() {
        const url = `${window.ESP32_API_URL || 'http://192.168.0.17'}${window.ESP32_API_ENDPOINT || '/dados'}`;
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 2000);
        
        try {
            const response = await fetch(url, { signal: controller.signal });
            clearTimeout(timeoutId);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            return {
                esp_online: true,
                reading: {
                    temperature_c: data.temperatura,
                    humidity_percent: data.umidade,
                    gas_value: data.gas,
                    gas_limit: data.limite_gas,
                    gas_detected: data.gas_detectado,
                    flame_detected: data.chama_detectada,
                    alarm_active: data.alarme,
                    esp_ip: data.ip,
                    raw_payload: data
                }
            };
        } catch (error) {
            clearTimeout(timeoutId);
            console.warn("Direct ESP32 fetch failed:", error);
            return {
                esp_online: false,
                reading: null
            };
        }
    }

    async function updateDashboardData() {
        try {
            // 1. Fetch current reading directly from the ESP32
            const data = await fetchESP32Directly();
            const statusIndicator = document.getElementById('connectionStatus');
            const statusText = document.getElementById('connectionStatusText');

            if (data.esp_online) {
                if (statusIndicator) statusIndicator.classList.remove('offline');
                if (statusText) statusText.textContent = "ESP Conectado";
            } else {
                if (statusIndicator) statusIndicator.classList.add('offline');
                if (statusText) statusText.textContent = "ESP Offline";
            }

            const reading = data.reading;

            if (reading) {
                // Determine alerts based on values or parameters
                const limitTemp = 28.0;
                const limitHum = 40.0;
                const limitGas = reading.gas_limit || 400.0;

                const isTempAlert = reading.temperature_c > limitTemp;
                const isHumAlert = reading.humidity_percent < limitHum;
                const isGasAlert = reading.gas_value > limitGas || reading.gas_detected;
                const isFlameAlert = reading.flame_detected;

                // Update cards text values
                document.getElementById('tempValue').textContent = reading.temperature_c !== null ? reading.temperature_c.toFixed(1) : '--.-';
                document.getElementById('humidityValue').textContent = reading.humidity_percent !== null ? reading.humidity_percent.toFixed(1) : '--.-';
                document.getElementById('gasValue').textContent = reading.gas_value !== null ? Math.round(reading.gas_value) : '---';
                document.getElementById('flameValue').textContent = reading.flame_detected ? 'SIM' : 'NÃO';

                // Update badge states
                updateBadge(document.getElementById('tempBadge'), isTempAlert, 'Alerta', 'Normal');
                updateBadge(document.getElementById('humidityBadge'), isHumAlert, 'Alerta', 'Normal');
                updateBadge(document.getElementById('gasBadge'), isGasAlert, 'Alerta', 'Normal');
                updateBadge(document.getElementById('flameBadge'), isFlameAlert, 'Detectada', 'Seguro');

                // Update dynamic trend deltas
                if (prevReading) {
                    updateTrend(document.getElementById('tempTrend'), reading.temperature_c, prevReading.temperature_c, '°C');
                    updateTrend(document.getElementById('humidityTrend'), reading.humidity_percent, prevReading.humidity_percent, '%');
                    updateTrend(document.getElementById('gasTrend'), reading.gas_value, prevReading.gas_value, ' ppm');
                } else {
                    updateTrend(document.getElementById('tempTrend'), null, null, '');
                    updateTrend(document.getElementById('humidityTrend'), null, null, '');
                    updateTrend(document.getElementById('gasTrend'), null, null, '');
                }

                // Update flame status text
                const flameTrend = document.getElementById('flameTrend');
                if (flameTrend) {
                    if (isFlameAlert) {
                        flameTrend.innerHTML = '<span style="color: var(--red); font-weight: 700;">⚠️ Fogo detectado!</span>';
                    } else {
                        flameTrend.innerHTML = '<span style="color: var(--green-main);">✔️ Sem ocorrências</span>';
                    }
                }

                // Critical alert banner check
                const alertBanner = document.getElementById('flameAlertBanner');
                if (alertBanner) {
                    if (isFlameAlert) {
                        alertBanner.style.display = 'flex';
                    } else {
                        alertBanner.style.display = 'none';
                    }
                }

                // Store current as previous reading for delta calculations
                prevReading = reading;
            } else {
                // Clear displays if no readings exist
                document.getElementById('tempValue').textContent = 'Sem dados';
                document.getElementById('humidityValue').textContent = 'Sem dados';
                document.getElementById('gasValue').textContent = 'Sem dados';
                document.getElementById('flameValue').textContent = 'Sem dados';

                // Reset badges to warning/no data state
                const tempBadge = document.getElementById('tempBadge');
                if (tempBadge) {
                    tempBadge.className = 'badge warning';
                    tempBadge.textContent = 'Sem dados';
                }
                const humidityBadge = document.getElementById('humidityBadge');
                if (humidityBadge) {
                    humidityBadge.className = 'badge warning';
                    humidityBadge.textContent = 'Sem dados';
                }
                const gasBadge = document.getElementById('gasBadge');
                if (gasBadge) {
                    gasBadge.className = 'badge warning';
                    gasBadge.textContent = 'Sem dados';
                }
                const flameBadge = document.getElementById('flameBadge');
                if (flameBadge) {
                    flameBadge.className = 'badge warning';
                    flameBadge.textContent = 'Sem dados';
                }

                // Reset trends to no data state
                document.getElementById('tempTrend').innerHTML = '<span>Sem dados</span>';
                document.getElementById('humidityTrend').innerHTML = '<span>Sem dados</span>';
                document.getElementById('gasTrend').innerHTML = '<span>Sem dados</span>';
                const flameTrend = document.getElementById('flameTrend');
                if (flameTrend) {
                    flameTrend.innerHTML = '<span>Sem dados</span>';
                }
            }

            // 2. Synchronize reading to backend database
            const now = Date.now();
            const timeDiff = now - lastSavedTime;
            let shouldSave = false;

            if (data.esp_online) {
                const isFlameAlert = reading.flame_detected;
                const isGasAlert = reading.gas_value > (reading.gas_limit || 400.0) || reading.gas_detected;

                // Sync to DB if first run, or 3s passed, or alert state changed
                if (lastSavedOnline !== true || timeDiff >= 3000 || isFlameAlert !== lastSavedFlame || isGasAlert !== lastSavedGas) {
                    shouldSave = true;
                    lastSavedOnline = true;
                    lastSavedFlame = isFlameAlert;
                    lastSavedGas = isGasAlert;
                }
            } else {
                // If offline, save an offline state if we were online before, or if it has been offline for 30s
                if (lastSavedOnline !== false || (lastSavedOnline === false && timeDiff >= 30000)) {
                    shouldSave = true;
                    lastSavedOnline = false;
                }
            }

            if (shouldSave) {
                lastSavedTime = now;
                const payload = data.esp_online ? reading.raw_payload : { esp_online: false };
                window.EcoMonitorAPI.forceCollect(payload).catch(err => {
                    console.error("Erro ao sincronizar com banco de dados:", err);
                });
            }

        } catch (error) {
            console.error("Dashboard current reading refresh failed:", error);
            const statusIndicator = document.getElementById('connectionStatus');
            const statusText = document.getElementById('connectionStatusText');
            if (statusIndicator) statusIndicator.classList.add('offline');
            if (statusText) statusText.textContent = "ESP Offline";
        }
    }

    async function updateDashboardSummary() {
        try {
            const summary = await window.EcoMonitorAPI.getSummary(24);
            const hasData = summary && (summary.temperature.max !== null || summary.humidity.min !== null || summary.gas.max !== null);
            
            document.getElementById('summaryMaxTemp').textContent = hasData && summary.temperature.max !== null ? summary.temperature.max.toFixed(1) + ' °C' : 'Sem dados';
            document.getElementById('summaryMinHum').textContent = hasData && summary.humidity.min !== null ? summary.humidity.min.toFixed(1) + ' %' : 'Sem dados';
            document.getElementById('summaryMaxGas').textContent = hasData && summary.gas.max !== null ? Math.round(summary.gas.max) + ' ppm' : 'Sem dados';
            
            const flameSummaryEl = document.getElementById('summaryFlameCount');
            if (flameSummaryEl) {
                if (hasData) {
                    if (summary.flame.occurrences > 0) {
                        flameSummaryEl.innerHTML = `<span style="color: var(--red); font-weight: 700;">${summary.flame.occurrences} detecção(ões)</span>`;
                    } else {
                        flameSummaryEl.textContent = 'Nenhuma';
                    }
                } else {
                    flameSummaryEl.textContent = 'Sem dados';
                }
            }
        } catch (error) {
            console.error("Dashboard summary statistics update failed:", error);
        }
    }

    async function initializeOverviewChart() {
        try {
            const history = await window.EcoMonitorAPI.getReadings(24, '1h');
            
            const labels = [];
            const tempData = [];
            const humData = [];
            const gasData = [];

            history.forEach(point => {
                labels.push(point.time);
                tempData.push(point.temperature_c);
                humData.push(point.humidity_percent);
                gasData.push(point.gas_value);
            });

            // Destroy previous instance to re-initialize cleanly
            if (overviewChartInstance) {
                overviewChartInstance.destroy();
            }

            overviewChartInstance = window.EcoMonitorCharts.createOverviewChart(
                'overviewChart',
                labels,
                tempData,
                humData,
                gasData
            );
        } catch (error) {
            console.error("Overview chart creation failed:", error);
        }
    }

    // Initialize Dashboard logic on page load
    document.addEventListener("DOMContentLoaded", async () => {
        // Initial load
        await updateDashboardData();
        await updateDashboardSummary();
        await initializeOverviewChart();

        // Start polling via recursive setTimeout to update cards directly and dynamically
        async function poll() {
            await updateDashboardData();
            setTimeout(poll, 1500); // 1.5s live polling
        }
        poll();
        
        // Re-render chart and summary every 30 seconds
        setInterval(async () => {
            await updateDashboardSummary();
            await initializeOverviewChart();
        }, 30000);
    });
})();
