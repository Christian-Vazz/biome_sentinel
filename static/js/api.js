/**
 * API client to consume the Django backend endpoints
 */
(function() {
    const config = window.ECOMONITOR_CONFIG || { API_BASE_URL: "/api" };
    const BASE_URL = config.API_BASE_URL.rstrip ? config.API_BASE_URL.rstrip('/') : config.API_BASE_URL;

    function getCookie(name) {
        let cookieValue = null;
        if (document.cookie && document.cookie !== '') {
            const cookies = document.cookie.split(';');
            for (let i = 0; i < cookies.length; i++) {
                const cookie = cookies[i].trim();
                if (cookie.substring(0, name.length + 1) === (name + '=')) {
                    cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                    break;
                }
            }
        }
        return cookieValue;
    }

    async function makeRequest(endpoint, params = {}, method = 'GET') {
        const url = new URL(`${window.location.origin}${BASE_URL}${endpoint}`);
        
        const options = {
            method: method,
            headers: {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            }
        };

        if (method === 'GET') {
            Object.keys(params).forEach(key => {
                if (params[key] !== undefined && params[key] !== null) {
                    url.searchParams.append(key, params[key]);
                }
            });
            // Cache-busting parameter to prevent browser caching on GET requests
            url.searchParams.append('_', new Date().getTime());
        } else {
            options.body = JSON.stringify(params);
            const csrftoken = getCookie('csrftoken');
            if (csrftoken) {
                options.headers['X-CSRFToken'] = csrftoken;
            }
        }

        try {
            const response = await fetch(url.toString(), options);
            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            return await response.json();
        } catch (error) {
            console.error(`API Call failed on ${endpoint}:`, error);
            throw error;
        }
    }

    // Export API functions to the window object
    window.EcoMonitorAPI = {
        getCurrentReading: () => makeRequest('/sensors/current/'),
        getReadings: (hours = 24, interval = '15m') => makeRequest('/sensors/readings/', { hours, interval }),
        getSummary: (hours = 24) => makeRequest('/sensors/summary/', { hours }),
        getStatus: () => makeRequest('/sensors/status/'),
        forceCollect: (payload = {}) => makeRequest('/sensors/collect/', payload, 'POST')
    };
})();
