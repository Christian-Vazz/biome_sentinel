/**
 * Charting utilities using Chart.js with top-value label rendering
 */
window.EcoMonitorCharts = (function() {
    // Custom global settings for charts
    const colors = {
        orange: {
            border: 'rgb(255, 138, 61)',
            bg: 'rgba(255, 138, 61, 0.12)',
            solid: 'rgb(255, 138, 61)'
        },
        blue: {
            border: 'rgb(59, 140, 255)',
            bg: 'rgba(59, 140, 255, 0.12)',
            solid: 'rgb(59, 140, 255)'
        },
        purple: {
            border: 'rgb(145, 86, 255)',
            bg: 'rgba(145, 86, 255, 0.12)',
            solid: 'rgb(145, 86, 255)'
        },
        red: {
            border: 'rgb(239, 68, 68)',
            bg: 'rgba(239, 68, 68, 0.85)',
            solid: 'rgb(239, 68, 68)'
        },
        green: {
            border: 'rgba(34, 197, 94, 0.8)',
            bg: 'rgba(34, 197, 94, 0.25)',
            solid: 'rgb(34, 197, 94)'
        },
        grid: 'rgba(100, 118, 106, 0.08)',
        text: '#64766a'
    };

    /**
     * Custom Chart.js plugin to draw values right on top of bars
     */
    const barTopLabelsPlugin = {
        id: 'barTopLabels',
        afterDatasetsDraw(chart) {
            const { ctx, data } = chart;
            ctx.save();

            chart.data.datasets.forEach((dataset, datasetIndex) => {
                if (dataset.type === 'line' && chart.config.type !== 'bar') return;
                const meta = chart.getDatasetMeta(datasetIndex);
                if (meta.hidden) return;

                meta.data.forEach((element, index) => {
                    const val = dataset.data[index];
                    if (val === null || val === undefined) return;

                    const isFlame = dataset.label && dataset.label.includes('Chama');
                    let text = val;
                    if (typeof val === 'number') {
                        text = Number.isInteger(val) ? val.toString() : val.toFixed(1);
                    }

                    ctx.font = 'bold 11px Outfit, Inter, sans-serif';
                    ctx.textAlign = 'center';
                    ctx.textBaseline = 'bottom';

                    if (isFlame) {
                        ctx.fillStyle = val > 0 ? '#ef4444' : '#64766a';
                    } else {
                        ctx.fillStyle = dataset.borderColor || '#1f3a2b';
                    }

                    // Position above the bar or point
                    const x = element.x;
                    const y = element.y - 4;
                    ctx.fillText(text, x, y);
                });
            });

            ctx.restore();
        }
    };

    // Register plugin globally
    Chart.register(barTopLabelsPlugin);

    const commonOptions = {
        animation: {
            duration: 350
        },
        responsive: true,
        maintainAspectRatio: false,
        layout: {
            padding: {
                top: 20 // Space for top labels
            }
        },
        interaction: {
            mode: 'index',
            intersect: false
        },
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
                backgroundColor: 'rgba(23, 43, 32, 0.95)',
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
     * Creates or seamlessly updates the overview chart.
     */
    function createOverviewChart(canvasId, labels, tempData, humData, gasData, existingChart = null) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        const chart = existingChart || Chart.getChart(canvasId);
        if (chart && chart.data && chart.data.datasets.length >= 3) {
            chart.data.labels = labels;
            chart.data.datasets[0].data = tempData;
            chart.data.datasets[1].data = humData;
            chart.data.datasets[2].data = gasData;
            chart.update('none'); // Update smoothly without flickering
            return chart;
        }

        if (chart) {
            chart.destroy();
        }

        const ctx = canvas.getContext('2d');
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
                        spanGaps: true,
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
                        spanGaps: true,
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
                        spanGaps: true,
                        yAxisID: 'yGas'
                    }
                ]
            },
            options: {
                ...commonOptions,
                plugins: {
                    ...commonOptions.plugins,
                    tooltip: {
                        ...commonOptions.plugins.tooltip,
                        callbacks: {
                            label: function(context) {
                                const val = context.raw;
                                if (val === null || val === undefined) return `${context.dataset.label}: Sem dados`;
                                if (context.dataset.yAxisID === 'yGas') {
                                    return `💨 ${context.dataset.label}: ${Math.round(val)} ppm`;
                                }
                                if (context.datasetIndex === 0) {
                                    return `🌡️ ${context.dataset.label}: ${Number(val).toFixed(1)} °C`;
                                }
                                return `💧 ${context.dataset.label}: ${Number(val).toFixed(1)} %`;
                            }
                        }
                    }
                },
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
                            drawOnChartArea: false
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
     * Creates or seamlessly updates a single metric line chart.
     */
    function createSingleLineChart(canvasId, labels, data, label, colorKey, thresholdValue, thresholdLabel, unit = '', existingChart = null) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        const chart = existingChart || Chart.getChart(canvasId);
        if (chart && chart.data && chart.data.datasets.length >= 1) {
            chart.data.labels = labels;
            chart.data.datasets[0].data = data;
            if (chart.data.datasets[1] && thresholdValue !== undefined && thresholdValue !== null) {
                chart.data.datasets[1].data = Array(labels.length).fill(thresholdValue);
            }
            chart.update('none'); // Update smoothly without flickering
            return chart;
        }

        if (chart) {
            chart.destroy();
        }

        const ctx = canvas.getContext('2d');
        const theme = colors[colorKey] || colors.orange;
        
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
                pointHoverRadius: 6,
                spanGaps: true
            }
        ];

        // Add reference limit line
        if (thresholdValue !== undefined && thresholdValue !== null) {
            const thresholdData = Array(labels.length).fill(thresholdValue);
            datasets.push({
                label: thresholdLabel || `Limite (${thresholdValue}${unit})`,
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
            options: {
                ...commonOptions,
                plugins: {
                    ...commonOptions.plugins,
                    tooltip: {
                        ...commonOptions.plugins.tooltip,
                        callbacks: {
                            label: function(context) {
                                const val = context.raw;
                                if (val === null || val === undefined) return `${context.dataset.label}: Sem dados`;
                                if (context.datasetIndex === 1) {
                                    return `⚠️ ${context.dataset.label}`;
                                }
                                const formatted = typeof val === 'number' ? (Number.isInteger(val) ? val : val.toFixed(1)) : val;
                                return `${context.dataset.label}: ${formatted}${unit}`;
                            }
                        }
                    }
                }
            }
        });
    }

    /**
     * Creates or seamlessly updates a flame occurrence bar chart.
     */
    function createFlameBarChart(canvasId, labels, data, existingChart = null) {
        const canvas = document.getElementById(canvasId);
        if (!canvas) return null;

        const maxVal = Math.max(0, ...data.map(v => v || 0));
        const yMax = Math.max(maxVal + 2, 4);
        const backgroundColors = data.map(v => (v > 0 ? colors.red.bg : colors.green.bg));
        const borderColors = data.map(v => (v > 0 ? colors.red.border : colors.green.border));

        const chart = existingChart || Chart.getChart(canvasId);
        if (chart && chart.data && chart.data.datasets.length >= 1) {
            chart.data.labels = labels;
            chart.data.datasets[0].data = data;
            chart.data.datasets[0].backgroundColor = backgroundColors;
            chart.data.datasets[0].borderColor = borderColors;
            if (chart.options.scales && chart.options.scales.y) {
                chart.options.scales.y.max = yMax;
            }
            chart.update('none'); // Update smoothly without flickering
            return chart;
        }

        if (chart) {
            chart.destroy();
        }

        const ctx = canvas.getContext('2d');
        return new Chart(ctx, {
            type: 'bar',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Detecções de Chama (Ocorrências no Período)',
                    data: data,
                    backgroundColor: backgroundColors,
                    borderColor: borderColors,
                    borderWidth: 2,
                    borderRadius: 6,
                    barThickness: Math.min(28, Math.max(12, Math.floor(400 / (labels.length || 1))))
                }]
            },
            options: {
                ...commonOptions,
                plugins: {
                    ...commonOptions.plugins,
                    tooltip: {
                        ...commonOptions.plugins.tooltip,
                        callbacks: {
                            label: function(context) {
                                const val = context.raw || 0;
                                if (val > 0) {
                                    return `🚨 ALERTA: ${val} detecção(ões) de chama no período`;
                                }
                                return '✔️ Seguro: 0 detecções';
                            }
                        }
                    }
                },
                scales: {
                    x: commonOptions.scales.x,
                    y: {
                        ...commonOptions.scales.y,
                        min: 0,
                        max: yMax,
                        ticks: {
                            stepSize: 1,
                            precision: 0,
                            callback: function(value) {
                                return value + ' det.';
                            }
                        },
                        title: {
                            display: true,
                            text: 'Qtd. Detecções',
                            color: colors.text,
                            font: { family: "'Outfit', sans-serif", size: 11, weight: 'bold' }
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
