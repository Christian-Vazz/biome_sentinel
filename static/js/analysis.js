/**
 * Analysis page controller
 */
(function() {
    let charts = {
        temperature: null,
        humidity: null,
        gas: null,
        flame: null
    };

    // Shared connection status check
    async function updateConnectionStatus() {
        const url = `${window.ESP32_API_URL || 'http://192.168.1.28'}${window.ESP32_API_ENDPOINT || '/dados'}`;
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 2000);
        
        let espOnline = false;
        try {
            const response = await fetch(url, { signal: controller.signal });
            clearTimeout(timeoutId);
            if (response.ok) {
                espOnline = true;
            }
        } catch (error) {
            clearTimeout(timeoutId);
            console.warn("Direct ESP32 connection check failed:", error);
        }

        const statusIndicator = document.getElementById('connectionStatus');
        const statusText = document.getElementById('connectionStatusText');
        
        if (statusIndicator && statusText) {
            if (espOnline) {
                statusIndicator.classList.remove('offline');
                statusText.textContent = "ESP Conectado";
            } else {
                statusIndicator.classList.add('offline');
                statusText.textContent = "ESP Offline";
            }
        }
    }

    let lastDataSnapshot = null;

    async function loadAnalysisPage() {
        try {
            // 1. Fetch 15-minute resolution points and statistical summaries
            const history = await window.EcoMonitorAPI.getReadings(24, '15m');
            const summary = await window.EcoMonitorAPI.getSummary(24);

            // Snapshot check to avoid unneeded DOM manipulation if nothing changed
            const snapshotKey = JSON.stringify({ history, summary });
            if (snapshotKey === lastDataSnapshot) {
                return;
            }
            lastDataSnapshot = snapshotKey;

            // Populate the statistical footer blocks
            const hasData = summary && (summary.temperature.max !== null || summary.humidity.min !== null || summary.gas.max !== null);

            // Temperature
            document.getElementById('statsTempMin').textContent = hasData && summary.temperature.min !== null ? summary.temperature.min.toFixed(1) + '°C' : 'Sem dados';
            document.getElementById('statsTempAvg').textContent = hasData && summary.temperature.avg !== null ? summary.temperature.avg.toFixed(1) + '°C' : 'Sem dados';
            document.getElementById('statsTempMax').textContent = hasData && summary.temperature.max !== null ? summary.temperature.max.toFixed(1) + '°C' : 'Sem dados';
            document.getElementById('statsTempAlert').textContent = hasData ? summary.temperature.alert_hours + 'h' : 'Sem dados';

            // Humidity
            document.getElementById('statsHumMin').textContent = hasData && summary.humidity.min !== null ? summary.humidity.min.toFixed(1) + '%' : 'Sem dados';
            document.getElementById('statsHumAvg').textContent = hasData && summary.humidity.avg !== null ? summary.humidity.avg.toFixed(1) + '%' : 'Sem dados';
            document.getElementById('statsHumMax').textContent = hasData && summary.humidity.max !== null ? summary.humidity.max.toFixed(1) + '%' : 'Sem dados';
            document.getElementById('statsHumAlert').textContent = hasData ? summary.humidity.below_min_hours + 'h' : 'Sem dados';

            // Gas
            document.getElementById('statsGasMin').textContent = hasData && summary.gas.min !== null ? Math.round(summary.gas.min) + ' ppm' : 'Sem dados';
            document.getElementById('statsGasAvg').textContent = hasData && summary.gas.avg !== null ? Math.round(summary.gas.avg) + ' ppm' : 'Sem dados';
            document.getElementById('statsGasMax').textContent = hasData && summary.gas.max !== null ? Math.round(summary.gas.max) + ' ppm' : 'Sem dados';
            document.getElementById('statsGasAlert').textContent = hasData ? summary.gas.alert_hours + 'h' : 'Sem dados';

            // Flame
            document.getElementById('statsFlameCount').textContent = hasData ? summary.flame.occurrences : 'Sem dados';
            document.getElementById('statsFlameSafe').textContent = hasData ? summary.flame.safe_hours + 'h' : 'Sem dados';

            // 2. Prepare datasets for drawing charts
            const labels = [];
            const tempData = [];
            const humData = [];
            const gasData = [];
            const flameData = [];

            history.forEach(point => {
                labels.push(point.time);
                tempData.push(point.temperature_c);
                humData.push(point.humidity_percent);
                gasData.push(point.gas_value);
                flameData.push(point.flame_count !== undefined ? point.flame_count : (point.flame_detected ? 1 : 0));
            });

            const envSettings = window.ECOMONITOR_SETTINGS || {};
            const limitTemp = envSettings.tempAlertLimit !== undefined ? envSettings.tempAlertLimit : 30.0;
            const limitHum = envSettings.humidityMinLimit !== undefined ? envSettings.humidityMinLimit : 40.0;
            const limitGas = envSettings.gasLimit !== undefined ? envSettings.gasLimit : 400.0;

            // 3. Update or create charts in-place without destroying instances
            // Temperature
            charts.temperature = window.EcoMonitorCharts.createSingleLineChart(
                'tempChart',
                labels,
                tempData,
                'Temperatura (°C)',
                'orange',
                limitTemp,
                `Limite de Alerta (${limitTemp}°C)`,
                '°C',
                charts.temperature
            );

            // Humidity
            charts.humidity = window.EcoMonitorCharts.createSingleLineChart(
                'humidityChart',
                labels,
                humData,
                'Humidade Relativa (%)',
                'blue',
                limitHum,
                `Mínimo Recomendado (${limitHum}%)`,
                '%',
                charts.humidity
            );

            // Gas
            charts.gas = window.EcoMonitorCharts.createSingleLineChart(
                'gasChart',
                labels,
                gasData,
                'Nível de Gás (ppm)',
                'purple',
                limitGas,
                `Limite de Alerta (${limitGas}ppm)`,
                ' ppm',
                charts.gas
            );

            // Flame
            charts.flame = window.EcoMonitorCharts.createFlameBarChart(
                'flameChart',
                labels,
                flameData,
                charts.flame
            );

        } catch (error) {
            console.error("Failed to load analytics page content:", error);
        }
    }

    // Initialize Analysis page
    document.addEventListener("DOMContentLoaded", async () => {
        await updateConnectionStatus();
        await loadAnalysisPage();

        // Periodically refresh connection status dot
        async function pollConnection() {
            await updateConnectionStatus();
            setTimeout(pollConnection, 2000);
        }
        pollConnection();

        // Auto-refresh analytics cards and charts in real-time every 5 seconds
        setInterval(async () => {
            await loadAnalysisPage();
        }, 5000);

        // Bind Detail buttons triggers to opening detail modals
        const detailButtons = document.querySelectorAll('.btn-detail');
        detailButtons.forEach(button => {
            button.addEventListener('click', () => {
                const sensorType = button.getAttribute('data-sensor');
                if (window.EcoMonitorModal && window.EcoMonitorModal.open) {
                    window.EcoMonitorModal.open(sensorType);
                }
            });
        });
    });
})();
