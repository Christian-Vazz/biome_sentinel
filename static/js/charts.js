/**
 * Charting utilities using Chart.js
 */
window.EcoMonitorCharts = (function() {
    // Custom global settings for charts
    const colors = {
        orange: {
            border: 'rgb(255, 138, 61)',
            bg: 'rgba(255, 138, 61, 0.1)'
        },
        blue: {
            border: 'rgb(59, 140, 255)',
            bg: 'rgba(59, 140, 255, 0.1)'
        },
        purple: {
            border: 'rgb(145, 86, 255)',
            bg: 'rgba(145, 86, 255, 0.1)'
        },
        red: {
            border: 'rgb(255, 59, 72)',
            bg: 'rgba(255, 59, 72, 0.15)',
            solid: 'rgb(255, 59, 72)'
        },
        grid: 'rgba(100, 118, 106, 0.08)',
        text: '#64766a'
    };

    const commonOptions = {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
            legend: {
                display: true,
                position: 'bottom',
                labels: {
                    font: {
                        family: "'Outfit', sans-serif",
                        size: 12,
                        weight: '600'
                    },
                    color: colors.text,
                    boxWidth: 12,
                    usePointStyle: true,
                    pointStyle: 'circle'
                }
            },
            tooltip: {
                backgroundColor: 'rgba(31, 58, 43, 0.95)',
                titleFont: {
                    family: "'Outfit', sans-serif",
                    size: 13,
                    weight: 'bold'
                },
                bodyFont: {
                    family: "'Inter', sans-serif",
                    size: 12
                },
                padding: 12,
                cornerRadius: 8,
                displayColors: true
            }
        },
        scales: {
            x: {
                grid: {
                    display: false
                },
                ticks: {
                    color: colors.text,
                    font: {
                        family: "'Inter', sans-serif",
                        size: 11
                    }
                }
            },
            y: {
                grid: {
                    color: colors.grid,
                    borderDash: [4, 4]
                },
                ticks: {
                    color: colors.text,
                    font: {
                        family: "'Inter', sans-serif",
                        size: 11
                    }
                }
            }
        }
    };

    /**
     * Creates the overview chart displaying temperature, humidity, and gas.
     */
    function createOverviewChart(canvasId, labels, tempData, humData, gasData) {
        const ctx = document.getElementById(canvasId).getContext('2d');
        
        return new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'Temperatura (°C)',
                        data: tempData,
                        borderColor: colors.orange.border,
                        backgroundColor: colors.orange.bg,
                        tension: 0.38,
                        borderWidth: 3,
                        pointRadius: 3,
                        pointHoverRadius: 6,
                        yAxisID: 'y'
                    },
                    {
                        label: 'Humidade (%)',
                        data: humData,
                        borderColor: colors.blue.border,
                        backgroundColor: colors.blue.bg,
                        tension: 0.38,
                        borderWidth: 3,
                        pointRadius: 3,
                        pointHoverRadius: 6,
                        yAxisID: 'y'
                    },
                    {
                        label: 'Gás (ppm)',
                        data: gasData,
                        borderColor: colors.purple.border,
                        backgroundColor: colors.purple.bg,
                        tension: 0.38,
                        borderWidth: 3,
                        pointRadius: 3,
                        pointHoverRadius: 6,
                        yAxisID: 'yGas'
                    }
                ]
            },
            options: {
                ...commonOptions,
                scales: {
                    x: commonOptions.scales.x,
                    y: {
                        ...commonOptions.scales.y,
                        position: 'left',
                        title: {
                            display: true,
                            text: 'Temp (°C) / Hum (%)',
                            color: colors.text,
                            font: { family: "'Outfit', sans-serif", size: 11, weight: 'bold' }
                        }
                    },
                    yGas: {
                        ...commonOptions.scales.y,
                        position: 'right',
                        grid: {
                            drawOnChartArea: false // prevent duplicate grid lines
                        },
                        title: {
                            display: true,
                            text: 'Gás (ppm)',
                            color: colors.text,
                            font: { family: "'Outfit', sans-serif", size: 11, weight: 'bold' }
                        }
                    }
                }
            }
        });
    }

    /**
     * Creates a line chart for a single sensor metric (temperature, humidity, or gas)
     * with a dashed warning threshold line.
     */
    function createSingleLineChart(canvasId, labels, data, label, colorKey, thresholdValue, thresholdLabel) {
        const ctx = document.getElementById(canvasId).getContext('2d');
        const theme = colors[colorKey];
        
        const datasets = [
            {
                label: label,
                data: data,
                borderColor: theme.border,
                backgroundColor: theme.bg,
                tension: 0.35,
                borderWidth: 3,
                fill: true,
                pointRadius: 3,
                pointHoverRadius: 6
            }
        ];

        // Add reference limit line
        if (thresholdValue !== undefined && thresholdValue !== null) {
            const thresholdData = Array(labels.length).fill(thresholdValue);
            datasets.push({
                label: thresholdLabel || 'Limite de Alerta',
                data: thresholdData,
                borderColor: colors.red.border,
                borderWidth: 2,
                borderDash: [6, 6],
                pointRadius: 0,
                fill: false,
                order: 1
            });
        }

        return new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: datasets
            },
            options: commonOptions
        });
    }

    /**
     * Creates a bar chart for flame detection intervals.
     */
    function createFlameBarChart(canvasId, labels, data) {
        const ctx = document.getElementById(canvasId).getContext('2d');
        
        return new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Chama Detectada (0 = Não / 1 = Sim)',
                    data: data,
                    backgroundColor: colors.red.bg,
                    borderColor: colors.red.border,
                    borderWidth: 2,
                    borderRadius: 4,
                    barThickness: 16
                }]
            },
            options: {
                ...commonOptions,
                scales: {
                    x: commonOptions.scales.x,
                    y: {
                        ...commonOptions.scales.y,
                        min: 0,
                        max: 1.2,
                        ticks: {
                            stepSize: 1,
                            callback: function(value) {
                                if (value === 0) return 'Não';
                                if (value === 1) return 'Sim';
                                return '';
                            }
                        }
                    }
                }
            }
        });
    }

    return {
        createOverviewChart,
        createSingleLineChart,
        createFlameBarChart,
        colors
    };
})();
