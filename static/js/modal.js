/**
 * Detail Modal manager
 */
window.EcoMonitorModal = (function() {
    let modalChartInstance = null;
    const overlayId = 'detailModal';
    const closeBtnId = 'modalCloseBtn';

    function getSensorConfig(sensorType) {
        const envSettings = window.ECOMONITOR_SETTINGS || {};
        const limitTemp = envSettings.tempAlertLimit !== undefined ? envSettings.tempAlertLimit : 30.0;
        const limitHum = envSettings.humidityMinLimit !== undefined ? envSettings.humidityMinLimit : 40.0;
        const limitGas = envSettings.gasLimit !== undefined ? envSettings.gasLimit : 400.0;

        const configs = {
            temperature: {
                title: 'Detalhes — Temperatura',
                subtitle: `Leituras nas últimas 24h (Alerta acima de ${limitTemp}°C)`,
                colorKey: 'orange',
                label: 'Temperatura (°C)',
                threshold: limitTemp,
                thresholdLabel: `Limite de Alerta (${limitTemp}°C)`,
                unit: '°C'
            },
            humidity: {
                title: 'Detalhes — Humidade Relativa',
                subtitle: `Porcentagem de humidade no ar (Mínimo recomendado ${limitHum}%)`,
                colorKey: 'blue',
                label: 'Humidade (%)',
                threshold: limitHum,
                thresholdLabel: `Mínimo Recomendado (${limitHum}%)`,
                unit: '%'
            },
            gas: {
                title: 'Detalhes — Gás / Fumaça',
                subtitle: `Concentração de gases (Limite seguro ${limitGas} ppm)`,
                colorKey: 'purple',
                label: 'Nível de Gás (ppm)',
                threshold: limitGas,
                thresholdLabel: `Limite de Alerta (${limitGas}ppm)`,
                unit: ' ppm'
            },
            flame: {
                title: 'Detalhes — Detecção de Fogo e Chamas',
                subtitle: 'Ocorrências e períodos com presença de chamas detectadas',
                colorKey: 'red',
                label: 'Presença de Chama (0/1)',
                unit: ''
            }
        };

        return configs[sensorType];
    }


    function close() {
        const overlay = document.getElementById(overlayId);
        if (overlay) {
            overlay.classList.remove('active');
            overlay.setAttribute('aria-hidden', 'true');
        }
        
        // Clean up the modal chart to avoid memory leaks
        if (modalChartInstance) {
            modalChartInstance.destroy();
            modalChartInstance = null;
        }
    }

    async function open(sensorType) {
        const config = getSensorConfig(sensorType);
        if (!config) return;

        // Set basic modal titles
        document.getElementById('modalTitle').textContent = config.title;
        document.getElementById('modalSubtitle').textContent = config.subtitle;

        // Display modal immediately with a loader status
        const overlay = document.getElementById(overlayId);
        if (overlay) {
            overlay.classList.add('active');
            overlay.setAttribute('aria-hidden', 'false');
        }

        const statsGrid = document.getElementById('modalStatsGrid');
        const tableBody = document.getElementById('modalTableBody');
        
        statsGrid.innerHTML = '<div style="grid-column: span 4; text-align: center; color: var(--text-muted);">Carregando estatísticas...</div>';
        tableBody.innerHTML = '<tr><td colspan="3" style="text-align: center; color: var(--text-muted);">Carregando dados...</td></tr>';

        try {
            // Fetch backend data
            const history = await window.EcoMonitorAPI.getReadings(24, '1h');
            const summary = await window.EcoMonitorAPI.getSummary(24);

            // 1. Render Stats Grid inside Modal
            statsGrid.innerHTML = '';
            
            const hasData = summary && (summary.temperature.max !== null || summary.humidity.min !== null || summary.gas.max !== null);

            if (sensorType === 'temperature') {
                statsGrid.innerHTML = `
                    <div class="stat-box">
                        <span class="stat-label">Mínima</span>
                        <span class="stat-value">${hasData && summary.temperature.min !== null ? summary.temperature.min.toFixed(1) + '°C' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Média</span>
                        <span class="stat-value">${hasData && summary.temperature.avg !== null ? summary.temperature.avg.toFixed(1) + '°C' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Máxima</span>
                        <span class="stat-value">${hasData && summary.temperature.max !== null ? summary.temperature.max.toFixed(1) + '°C' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Alertas</span>
                        <span class="stat-value" style="color: var(--orange);">${hasData ? summary.temperature.alert_hours + 'h' : 'Sem dados'}</span>
                    </div>
                `;
            } else if (sensorType === 'humidity') {
                statsGrid.innerHTML = `
                    <div class="stat-box">
                        <span class="stat-label">Mínima</span>
                        <span class="stat-value">${hasData && summary.humidity.min !== null ? summary.humidity.min.toFixed(1) + '%' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Média</span>
                        <span class="stat-value">${hasData && summary.humidity.avg !== null ? summary.humidity.avg.toFixed(1) + '%' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Máxima</span>
                        <span class="stat-value">${hasData && summary.humidity.max !== null ? summary.humidity.max.toFixed(1) + '%' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Abaixo ${config.threshold}%</span>
                        <span class="stat-value" style="color: var(--orange);">${hasData ? summary.humidity.below_min_hours + 'h' : 'Sem dados'}</span>
                    </div>
                `;
            } else if (sensorType === 'gas') {
                statsGrid.innerHTML = `
                    <div class="stat-box">
                        <span class="stat-label">Mínimo</span>
                        <span class="stat-value">${hasData && summary.gas.min !== null ? Math.round(summary.gas.min) + ' ppm' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Médio</span>
                        <span class="stat-value">${hasData && summary.gas.avg !== null ? Math.round(summary.gas.avg) + ' ppm' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Pico</span>
                        <span class="stat-value">${hasData && summary.gas.max !== null ? Math.round(summary.gas.max) + ' ppm' : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box">
                        <span class="stat-label">Alertas</span>
                        <span class="stat-value" style="color: var(--orange);">${hasData ? summary.gas.alert_hours + 'h' : 'Sem dados'}</span>
                    </div>
                `;
            } else if (sensorType === 'flame') {
                statsGrid.innerHTML = `
                    <div class="stat-box" style="grid-column: span 2;">
                        <span class="stat-label">Total de Detecções</span>
                        <span class="stat-value" style="${hasData && summary.flame.occurrences > 0 ? 'color: var(--red);' : ''}">${hasData ? summary.flame.occurrences : 'Sem dados'}</span>
                    </div>
                    <div class="stat-box" style="grid-column: span 2;">
                        <span class="stat-label">Horas Seguras</span>
                        <span class="stat-value" style="color: var(--green-main);">${hasData ? summary.flame.safe_hours + 'h' : 'Sem dados'}</span>
                    </div>
                `;
            }

            // 2. Setup large Chart.js instance in Modal
            const labels = [];
            const dataPoints = [];

            history.forEach(point => {
                labels.push(point.time);
                if (sensorType === 'temperature') {
                    dataPoints.push(point.temperature_c);
                } else if (sensorType === 'humidity') {
                    dataPoints.push(point.humidity_percent);
                } else if (sensorType === 'gas') {
                    dataPoints.push(point.gas_value);
                } else if (sensorType === 'flame') {
                    dataPoints.push(point.flame_count !== undefined ? point.flame_count : (point.flame_detected ? 1 : 0));
                }
            });

            if (modalChartInstance) {
                modalChartInstance.destroy();
            }

            if (sensorType === 'flame') {
                modalChartInstance = window.EcoMonitorCharts.createFlameBarChart('modalChartCanvas', labels, dataPoints);
            } else {
                modalChartInstance = window.EcoMonitorCharts.createSingleLineChart(
                    'modalChartCanvas',
                    labels,
                    dataPoints,
                    config.label,
                    config.colorKey,
                    config.threshold,
                    config.thresholdLabel,
                    config.unit
                );
            }

            // 3. Render Detailed Table Body
            tableBody.innerHTML = '';
            
            // Loop in reverse chronological order (latest readings first)
            for (let i = history.length - 1; i >= 0; i--) {
                const point = history[i];
                let valueText = '--';
                let isAlert = false;
                let statusText = 'Normal';
                let badgeClass = 'success';

                if (sensorType === 'temperature') {
                    if (point.temperature_c !== null) {
                        valueText = point.temperature_c.toFixed(1) + config.unit;
                        isAlert = point.temperature_c > config.threshold;
                        statusText = isAlert ? 'Alerta' : 'Normal';
                        badgeClass = isAlert ? 'danger' : 'success';
                    }
                } else if (sensorType === 'humidity') {
                    if (point.humidity_percent !== null) {
                        valueText = point.humidity_percent.toFixed(1) + config.unit;
                        isAlert = point.humidity_percent < config.threshold;
                        statusText = isAlert ? 'Alerta' : 'Normal';
                        badgeClass = isAlert ? 'warning' : 'success';
                    }
                } else if (sensorType === 'gas') {
                    if (point.gas_value !== null) {
                        valueText = Math.round(point.gas_value) + config.unit;
                        isAlert = point.gas_value > config.threshold;
                        statusText = isAlert ? 'Alerta' : 'Normal';
                        badgeClass = isAlert ? 'danger' : 'success';
                    }
                } else if (sensorType === 'flame') {
                    const count = point.flame_count !== undefined ? point.flame_count : (point.flame_detected ? 1 : 0);
                    valueText = count > 0 ? `${count} detecções` : '0 detecções';
                    isAlert = point.flame_detected || count > 0;
                    statusText = isAlert ? `${count} Detectada(s)` : 'Seguro';
                    badgeClass = isAlert ? 'danger' : 'success';
                }

                const row = document.createElement('tr');
                row.innerHTML = `
                    <td>${point.time}</td>
                    <td style="font-weight: 700;">${valueText}</td>
                    <td><span class="badge ${badgeClass}">${statusText}</span></td>
                `;
                tableBody.appendChild(row);
            }

            if (history.length === 0) {
                tableBody.innerHTML = '<tr><td colspan="3" style="text-align: center; color: var(--text-muted);">Sem dados</td></tr>';
            }

        } catch (error) {
            console.error("Modal data load failed:", error);
            statsGrid.innerHTML = '<div style="grid-column: span 4; text-align: center; color: var(--red);">Erro ao carregar estatísticas.</div>';
            tableBody.innerHTML = '<tr><td colspan="3" style="text-align: center; color: var(--red);">Erro ao carregar dados do histórico.</td></tr>';
        }
    }

    // Bind events
    document.addEventListener("DOMContentLoaded", () => {
        const overlay = document.getElementById(overlayId);
        const closeBtn = document.getElementById(closeBtnId);

        // Click Close Button
        if (closeBtn) {
            closeBtn.addEventListener('click', close);
        }

        // Click Backdrop overlay
        if (overlay) {
            overlay.addEventListener('click', (e) => {
                if (e.target === overlay) {
                    close();
                }
            });
        }

        // Close on escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && overlay && overlay.classList.contains('active')) {
                close();
            }
        });
    });

    return {
        open,
        close
    };
})();
