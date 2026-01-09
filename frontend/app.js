let simulationId = null;
let ws = null;
let network = null;
let chart = null;
let networkNodes = null;
let networkEdges = null;
let rawNodeData = [];
let currentSpeed = 1.0;

let pendingStateUpdate = null;
let pendingPositionUpdate = null;
let lastRenderTime = 0;
let animationFrameId = null;
let activeNotifications = [];
let fpsHistory = [];
let lastFpsUpdate = 0;

function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.textContent = message;
    
    const notificationIndex = activeNotifications.length;
    const topOffset = 80 + (notificationIndex * 60);
    
    notification.style.cssText = `
        position: fixed;
        top: ${topOffset}px;
        right: 20px;
        background: ${type === 'success' ? '#27ae60' : type === 'warning' ? '#f39c12' : '#3498db'};
        color: white;
        padding: 12px 20px;
        border-radius: 6px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        z-index: 10000;
        font-size: 14px;
        font-weight: 500;
        animation: slideIn 0.3s ease-out;
        transition: top 0.3s ease-out;
    `;
    
    document.body.appendChild(notification);
    activeNotifications.push(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease-out';
        setTimeout(() => {
            notification.remove();
            const idx = activeNotifications.indexOf(notification);
            if (idx > -1) {
                activeNotifications.splice(idx, 1);
                activeNotifications.forEach((notif, i) => {
                    notif.style.top = `${80 + (i * 60)}px`;
                });
            }
        }, 300);
    }, 3000);
}

const stateColors = {
    0: '#5DADE2',
    1: '#F4D03F',
    2: '#EC7063',
    3: '#58D68D',
};

const stateLabels = {
    0: 'Susceptible',
    1: 'Exposed',
    2: 'Infectious',
    3: 'Recovered',
};

const nodeTypes = {
    PERSON: 0,
    MARKET: 1,
    SCHOOL: 2,
    HOSPITAL: 3,
    OFFICE: 4,
    PARK: 5,
    RESTAURANT: 6,
    SHOP: 7,
    COMMUNITY_CENTER: 8,
    HOME: 9,
    ROAD_NODE: 10
};

const nodeTypeLabels = {
    0: 'Person',
    1: 'Market',
    2: 'School',
    3: 'Hospital',
    4: 'Office',
    5: 'Park',
    6: 'Restaurant',
    7: 'Shop',
    8: 'Community Center',
    9: 'Home',
    10: 'Road'
};

function getParams() {
    return {
        neighbors: parseInt(document.getElementById('neighbors').value),
        rewire: parseFloat(document.getElementById('rewire').value),
        infection_prob: parseFloat(document.getElementById('infectionProb').value),
        incubation: parseInt(document.getElementById('incubation').value),
        recovery: parseInt(document.getElementById('recovery').value),
        speed_multiplier: currentSpeed
    };
}

function updateParamDisplays() {
    const params = [
        { id: 'neighbors', suffix: '' },
        { id: 'rewire', suffix: '' },
        { id: 'infectionProb', suffix: '' },
        { id: 'incubation', suffix: '' },
        { id: 'recovery', suffix: '' },
        { id: 'marketVisit', suffix: '' },
        { id: 'schoolAttendance', suffix: '' },
        { id: 'hospitalVisit', suffix: '' },
        { id: 'speedSlider', suffix: 'x' }
    ];

    params.forEach(param => {
        const input = document.getElementById(param.id);
        const display = document.getElementById(param.id === 'speedSlider' ? 'speedValue' : param.id + 'Value');

        if (input && display) {
            input.addEventListener('input', (e) => {
                let value;
                if (param.id === 'speedSlider') {
                    value = parseFloat(e.target.value).toFixed(1);
                    currentSpeed = parseFloat(value);
                    if (ws && ws.readyState === WebSocket.OPEN) {
                        ws.send(JSON.stringify({
                            action: 'set_speed',
                            speed: currentSpeed
                        }));
                    }
                } else if (param.id === 'rewire' || param.id === 'infectionProb' ||
                    param.id === 'marketVisit' || param.id === 'schoolAttendance' ||
                    param.id === 'hospitalVisit') {
                    value = parseFloat(e.target.value).toFixed(2);
                } else {
                    value = e.target.value;
                }
                display.textContent = value + param.suffix;
            });
        }
    });
}

function initializeGraph(topology) {
    const container = document.getElementById('network');
    rawNodeData = topology.nodes;

    const options = {
        nodes: {
            shape: 'dot',
            size: 10,
            font: { size: 11, color: '#ffffff', strokeWidth: 1.5, strokeColor: '#000000' },
            borderWidth: 1.5,
            shadow: false
        },
        edges: {
            width: 0.5,
            color: { color: 'rgba(80, 80, 80, 0.15)', highlight: '#ffffff' },
            smooth: { type: 'continuous', enabled: false },
            shadow: false,
            hoverWidth: 0
        },
        physics: {
            enabled: false
        },
        interaction: {
            hover: true,
            tooltipDelay: 100,
            hideEdgesOnDrag: true,
            hideEdgesOnZoom: true,
            zoomView: true,
            dragView: true,
            navigationButtons: true,
            keyboard: true
        },
        configure: {
            enabled: false
        },
        manipulation: {
            enabled: false
        }
    };

    const coordFactor = 1000;

    const marketSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="15" y="45" width="70" height="45" fill="#E59866" stroke="#DC7633" stroke-width="2.5"/><path d="M15 45 L50 20 L85 45 Z" fill="#DC7633"/></svg>');
    const schoolSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="20" y="35" width="60" height="55" fill="#AF7AC5" stroke="#9B59B6" stroke-width="2.5"/><polygon points="50,15 85,40 15,40" fill="#9B59B6"/><rect x="43" y="65" width="14" height="25" fill="#2C3E50"/></svg>');
    const hospitalSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="25" y="25" width="50" height="50" rx="5" fill="#EC7063" stroke="#E74C3C" stroke-width="2.5"/><rect x="45" y="38" width="10" height="24" fill="white"/><rect x="38" y="45" width="24" height="10" fill="white"/></svg>');
    const officeSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="25" y="15" width="50" height="75" fill="#5D6D7E" stroke="#34495E" stroke-width="2.5"/><rect x="32" y="25" width="12" height="10" fill="#D5DBDB"/><rect x="56" y="25" width="12" height="10" fill="#D5DBDB"/><rect x="32" y="45" width="12" height="10" fill="#D5DBDB"/><rect x="56" y="45" width="12" height="10" fill="#D5DBDB"/><rect x="32" y="65" width="12" height="10" fill="#D5DBDB"/><rect x="56" y="65" width="12" height="10" fill="#D5DBDB"/></svg>');
    const parkSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><circle cx="35" cy="35" r="20" fill="#52BE80"/><circle cx="65" cy="35" r="20" fill="#52BE80"/><circle cx="50" cy="50" r="20" fill="#52BE80"/><rect x="46" y="60" width="8" height="30" fill="#7E5109"/></svg>');
    const restaurantSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="20" y="40" width="60" height="50" fill="#CD6155" stroke="#C0392B" stroke-width="2.5"/><path d="M20 40 L50 15 L80 40 Z" fill="#C0392B"/></svg>');
    const shopSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="20" y="40" width="60" height="50" fill="#5DADE2" stroke="#3498DB" stroke-width="2.5"/><rect x="25" y="30" width="50" height="12" fill="#3498DB"/><rect x="40" y="65" width="20" height="25" fill="#2C3E50"/></svg>');
    const communitySvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="25" y="30" width="50" height="60" fill="#F5B041" stroke="#F39C12" stroke-width="2.5"/><circle cx="50" cy="55" r="12" fill="#2C3E50"/></svg>');
    const homeSvg = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect x="30" y="50" width="40" height="40" fill="#85929E" stroke="#566573" stroke-width="2"/><path d="M25 52 L50 28 L75 52 Z" fill="#566573"/><rect x="44" y="65" width="12" height="25" fill="#2C3E50"/><rect x="36" y="58" width="8" height="8" fill="#F4D03F"/><rect x="56" y="58" width="8" height="8" fill="#F4D03F"/></svg>');

    const visNodes = topology.nodes.map(n => {
        let color, size, shape, label, image;
        const nodeType = n.type;

        if (nodeType === nodeTypes.MARKET) {
            shape = 'image';
            image = marketSvg;
            size = 70;
            label = '';
            color = { background: '#e67e22' };
        } else if (nodeType === nodeTypes.SCHOOL) {
            shape = 'image';
            image = schoolSvg;
            size = 75;
            label = '';
            color = { background: '#9b59b6' };
        } else if (nodeType === nodeTypes.HOSPITAL) {
            shape = 'image';
            image = hospitalSvg;
            size = 80;
            label = '';
            color = { background: '#e74c3c' };
        } else if (nodeType === nodeTypes.OFFICE) {
            shape = 'image';
            image = officeSvg;
            size = 65;
            label = '';
            color = { background: '#5d6d7e' };
        } else if (nodeType === nodeTypes.PARK) {
            shape = 'image';
            image = parkSvg;
            size = 68;
            label = '';
            color = { background: '#27ae60' };
        } else if (nodeType === nodeTypes.RESTAURANT) {
            shape = 'image';
            image = restaurantSvg;
            size = 58;
            label = '';
            color = { background: '#c0392b' };
        } else if (nodeType === nodeTypes.SHOP) {
            shape = 'image';
            image = shopSvg;
            size = 55;
            label = '';
            color = { background: '#3498db' };
        } else if (nodeType === nodeTypes.COMMUNITY_CENTER) {
            shape = 'image';
            image = communitySvg;
            size = 68;
            label = '';
            color = { background: '#f39c12' };
        } else if (nodeType === nodeTypes.HOME) {
            shape = 'image';
            image = homeSvg;
            size = 42;
            label = '';
            color = { background: '#85929E' };
        } else {
            color = { background: stateColors[0], border: '#34495E' };
            size = n.infectivity > 2.0 ? 10 : 7;
            shape = 'dot';
            label = '';
        }

        return {
            id: n.id,
            x: n.x * coordFactor,
            y: n.y * coordFactor,
            color: color,
            size: size,
            shape: shape,
            image: image,
            label: label,
            title: `${nodeTypeLabels[nodeType]} (ID: ${n.id})`
        };
    });

    const visEdges = [];
    
    if (topology.roads && topology.roads.edges) {
        topology.roads.edges.forEach(edge => {
            const fromNode = topology.roads.nodes.find(n => n.id === edge.from);
            const toNode = topology.roads.nodes.find(n => n.id === edge.to);
            
            if (fromNode && toNode) {
                const isMainArtery = edge.main || false;
                visEdges.push({
                    from: `road_${edge.from}`,
                    to: `road_${edge.to}`,
                    color: { color: isMainArtery ? 'rgba(140, 140, 140, 0.55)' : 'rgba(90, 90, 90, 0.3)' },
                    width: isMainArtery ? 3.5 : 1.8,
                    dashes: false,
                    smooth: false
                });
            }
        });
        
        topology.roads.nodes.forEach(roadNode => {
            visNodes.push({
                id: `road_${roadNode.id}`,
                x: roadNode.x * coordFactor,
                y: roadNode.y * coordFactor,
                size: 0.5,
                shape: 'dot',
                color: { background: 'rgba(80, 80, 80, 0.4)', border: 'rgba(80, 80, 80, 0.4)' },
                label: '',
                title: 'Road',
                physics: false,
                fixed: true
            });
        });
    }

    networkNodes = new vis.DataSet(visNodes);
    networkEdges = new vis.DataSet(visEdges);

    const data = {
        nodes: networkNodes,
        edges: networkEdges
    };

    if (network) {
        network.destroy();
    }

    network = new vis.Network(container, data, options);

    network.once("afterDrawing", function () {
        network.fit({
            animation: {
                duration: 1000,
                easingFunction: "easeInOutQuad"
            }
        });
    });
}

let currentQuarantined = new Set();
let lastPositions = {};
let targetPositions = {};
let currentPositions = {};
let velocities = {};
let lastStates = {};
let updateCounter = 0;

function easeOutCubic(t) {
    return 1 - Math.pow(1 - t, 3);
}

function easeInOutQuad(t) {
    return t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
}

function smoothRenderLoop(timestamp) {
    if (!networkNodes || !pendingStateUpdate) {
        animationFrameId = requestAnimationFrame(smoothRenderLoop);
        return;
    }

    const deltaTime = timestamp - lastRenderTime;
    
    if (deltaTime < 8) {
        animationFrameId = requestAnimationFrame(smoothRenderLoop);
        return;
    }

    const fps = 1000 / deltaTime;
    fpsHistory.push(fps);
    if (fpsHistory.length > 30) fpsHistory.shift();

    lastRenderTime = timestamp;

    const updates = [];
    const { states, positions, quarantined } = pendingStateUpdate;
    const nodeTypesMap = new Map(rawNodeData.map(n => [n.id, n.type]));
    const coordFactor = 1000;

    if (quarantined) {
        currentQuarantined = new Set(quarantined);
    }

    const deltaSeconds = deltaTime / 1000;
    const smoothingFactor = Math.min(1, deltaSeconds * 12);

    for (const [nodeId, state] of Object.entries(states)) {
        const id = parseInt(nodeId);
        const type = nodeTypesMap.get(id);

        if (type !== undefined && type !== nodeTypes.PERSON) {
            continue;
        }

        const isQuarantined = currentQuarantined.has(id);
        let borderColor = stateColors[state];
        let borderWidth = 1;

        if (isQuarantined) {
            borderColor = '#ffffff';
            borderWidth = 3;
        }

        const stateChanged = lastStates[id] !== state || lastStates[id + '_q'] !== isQuarantined;
        let positionChanged = false;

        const updateObj = {
            id: id
        };

        if (stateChanged) {
            updateObj.color = {
                background: stateColors[state],
                border: borderColor
            };
            updateObj.borderWidth = borderWidth;
            lastStates[id] = state;
            lastStates[id + '_q'] = isQuarantined;
        }

        if (positions && positions[id]) {
            const targetX = positions[id].x * coordFactor;
            const targetY = positions[id].y * coordFactor;
            
            if (!currentPositions[id]) {
                currentPositions[id] = { x: targetX, y: targetY };
                velocities[id] = { x: 0, y: 0 };
            }
            
            if (!targetPositions[id] || 
                Math.abs(targetPositions[id].x - targetX) > 0.1 || 
                Math.abs(targetPositions[id].y - targetY) > 0.1) {
                targetPositions[id] = { x: targetX, y: targetY };
            }
            
            const dx = targetX - currentPositions[id].x;
            const dy = targetY - currentPositions[id].y;
            const distance = Math.sqrt(dx * dx + dy * dy);
            
            if (distance > 0.5) {
                const easedFactor = easeOutCubic(smoothingFactor);
                
                velocities[id].x = dx * easedFactor;
                velocities[id].y = dy * easedFactor;
                
                currentPositions[id].x += velocities[id].x;
                currentPositions[id].y += velocities[id].y;
                
                updateObj.x = currentPositions[id].x;
                updateObj.y = currentPositions[id].y;
                positionChanged = true;
            } else if (distance > 0.1) {
                currentPositions[id].x = targetX;
                currentPositions[id].y = targetY;
                velocities[id].x = 0;
                velocities[id].y = 0;
                
                updateObj.x = targetX;
                updateObj.y = targetY;
                positionChanged = true;
            }
        }

        if (stateChanged || positionChanged) {
            updates.push(updateObj);
        }
    }

    if (updates.length > 0) {
        networkNodes.update(updates);
    }

    animationFrameId = requestAnimationFrame(smoothRenderLoop);
}

function updateNodeStates(states, positions, quarantined = []) {
    if (!networkNodes) return;

    pendingStateUpdate = { states, positions, quarantined };

    if (!animationFrameId) {
        animationFrameId = requestAnimationFrame(smoothRenderLoop);
    }
}

function initializeChart() {
    const ctx = document.getElementById('seirChart').getContext('2d');

    chart = new Chart(ctx, {
        type: 'line',
        data: {
            labels: [],
            datasets: [
                {
                    label: 'Susceptible',
                    data: [],
                    borderColor: stateColors[0],
                    backgroundColor: stateColors[0] + '20',
                    borderWidth: 2,
                    tension: 0.4,
                    fill: true
                },
                {
                    label: 'Exposed',
                    data: [],
                    borderColor: stateColors[1],
                    backgroundColor: stateColors[1] + '20',
                    borderWidth: 2,
                    tension: 0.4,
                    fill: true,
                    borderDash: [5, 5]
                },
                {
                    label: 'Infectious',
                    data: [],
                    borderColor: stateColors[2],
                    backgroundColor: stateColors[2] + '20',
                    borderWidth: 3,
                    tension: 0.4,
                    fill: true
                },
                {
                    label: 'Recovered',
                    data: [],
                    borderColor: stateColors[3],
                    backgroundColor: stateColors[3] + '20',
                    borderWidth: 2,
                    tension: 0.4,
                    fill: true
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            animation: { duration: 0 },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { color: '#b0b3b8' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' },
                    title: { display: true, text: 'Population %', color: '#fafafa' }
                },
                x: {
                    ticks: { color: '#b0b3b8' },
                    grid: { color: 'rgba(255, 255, 255, 0.1)' },
                    title: { display: true, text: 'Days', color: '#fafafa' }
                }
            },
            plugins: {
                legend: { labels: { color: '#fafafa' } },
                tooltip: { mode: 'index', intersect: false }
            }
        }
    });
}

let lastChartUpdate = 0;
let chartUpdateThrottle = 200;

function updateChart(history, totalPopulation) {
    if (!chart) return;

    const now = Date.now();
    if (now - lastChartUpdate < chartUpdateThrottle) {
        return;
    }
    lastChartUpdate = now;

    const labels = history.day;
    const items = ['susceptible', 'exposed', 'infectious', 'recovered'];

    chart.data.labels = labels;

    items.forEach((key, index) => {
        chart.data.datasets[index].data = history[key].map(v => (v / totalPopulation * 100).toFixed(2));
    });

    chart.update('none');
}

let lastStatsUpdate = 0;
const statsUpdateThrottle = 100;

function updateStatistics(stats) {
    const now = Date.now();
    if (now - lastStatsUpdate < statsUpdateThrottle) {
        return;
    }
    lastStatsUpdate = now;

    const total = stats.susceptible + stats.exposed + stats.infectious + stats.recovered;
    
    requestAnimationFrame(() => {
        document.getElementById('statS').textContent = stats.susceptible.toLocaleString();
        document.getElementById('statE').textContent = stats.exposed.toLocaleString();
        document.getElementById('statI').textContent = stats.infectious.toLocaleString();
        document.getElementById('statR').textContent = stats.recovered.toLocaleString();
        
        document.getElementById('statSPercent').textContent = ((stats.susceptible / total) * 100).toFixed(1) + '%';
        document.getElementById('statEPercent').textContent = ((stats.exposed / total) * 100).toFixed(1) + '%';
        document.getElementById('statIPercent').textContent = ((stats.infectious / total) * 100).toFixed(1) + '%';
        document.getElementById('statRPercent').textContent = ((stats.recovered / total) * 100).toFixed(1) + '%';
        
        document.getElementById('dayCounter').textContent = stats.day;
        document.getElementById('timeValue').textContent = stats.day;

        const r0Value = document.getElementById('r0Value');
        r0Value.textContent = `R₀ = ${stats.r0}`;
        r0Value.className = 'r0-value ' + (stats.r0 > 1 ? 'danger' : 'safe');
        document.getElementById('r0Card').style.display = 'block';

        const statusCard = document.getElementById('statusCard');
        const statusValue = document.getElementById('statusValue');
        statusCard.style.display = 'block';

        if (stats.distancing) {
            statusValue.textContent = "LOCKDOWN ACTIVE";
            statusValue.style.color = "#e74c3c";
        } else {
            statusValue.textContent = "Normal Activity";
            statusValue.style.color = "#2ecc71";
        }
    });
}

function showLoading(show) {
    document.getElementById('loading').style.display = show ? 'flex' : 'none';
}

function enableControls(enabled) {
    document.getElementById('playBtn').disabled = !enabled;
    document.getElementById('stepBtn').disabled = !enabled;
    document.getElementById('resetBtn').disabled = !enabled;
    document.getElementById('vaccinateBtn').disabled = !enabled;
    document.getElementById('quarantineBtn').disabled = !enabled;
}

async function initializeSimulation() {
    showLoading(true);
    enableControls(false);

    try {
        const params = getParams();
        const response = await fetch('/init', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(params)
        });

        const data = await response.json();
        simulationId = data.simulation_id;

        initializeGraph(data.topology);

        if (ws) ws.close();
        connectWebSocket();
        enableControls(true);

    } catch (error) {
        console.error('Error initializing:', error);
        alert('Error: ' + error.message);
    } finally {
        showLoading(false);
    }
}

function connectWebSocket() {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${protocol}//${window.location.host}/ws/${simulationId}`;

    ws = new WebSocket(wsUrl);

    ws.onopen = () => console.log('WebSocket connected');

    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);

        if (data.error) {
            console.error('Server error:', data.error);
            return;
        }

        if (data.type === 'init') {
            updateNodeStates(data.states, data.positions, data.quarantined);
            updateStatistics(data.statistics);
            updateChart(data.history, data.statistics.total);
        } else if (data.type === 'update') {
            updateNodeStates(data.states, data.positions, data.quarantined);
            updateStatistics(data.statistics);
            updateChart(data.history, data.statistics.total);

            if (data.finished) {
                document.getElementById('playBtn').disabled = true;
                document.getElementById('stepBtn').disabled = true;
            }
        } else if (data.type === 'notification') {
            console.log('Notification:', data.message);
            showNotification(data.message, 'success');
        }
    };

    ws.onerror = (error) => {
        console.error('WebSocket error:', error);
    };

    ws.onclose = () => {
        console.log('WebSocket closed');
    };
}

document.getElementById('initBtn').addEventListener('click', initializeSimulation);

document.getElementById('playBtn').addEventListener('click', () => {
    const playBtn = document.getElementById('playBtn');
    const playBtnText = document.getElementById('playBtnText');
    
    if (playBtnText.textContent === 'Play') {
        ws.send(JSON.stringify({ action: 'play' }));
        playBtnText.textContent = 'Pause';
    } else {
        ws.send(JSON.stringify({ action: 'pause' }));
        playBtnText.textContent = 'Play';
    }
});

document.getElementById('stepBtn').addEventListener('click', () => {
    ws.send(JSON.stringify({ action: 'step' }));
    const playBtnText = document.getElementById('playBtnText');
    playBtnText.textContent = 'Play';
});

document.getElementById('resetBtn').addEventListener('click', () => {
    const playBtnText = document.getElementById('playBtnText');
    playBtnText.textContent = 'Play';
    
    ws.send(JSON.stringify({
        action: 'reset',
        params: getParams()
    }));
});

document.getElementById('vaccinateBtn').addEventListener('click', () => {
    const btn = document.getElementById('vaccinateBtn');
    btn.style.transform = 'scale(0.95)';
    setTimeout(() => btn.style.transform = 'scale(1)', 100);
    
    ws.send(JSON.stringify({
        action: 'vaccinate',
        count: 100
    }));
    showNotification('Vaccination campaign initiated...', 'info');
});

document.getElementById('quarantineBtn').addEventListener('click', () => {
    const btn = document.getElementById('quarantineBtn');
    btn.style.transform = 'scale(0.95)';
    setTimeout(() => btn.style.transform = 'scale(1)', 100);
    
    ws.send(JSON.stringify({
        action: 'quarantine'
    }));
    showNotification('Quarantine protocol activated...', 'warning');
});

document.querySelectorAll('.collapsible-section').forEach(section => {
    const header = section.querySelector('.section-header');
    header.addEventListener('click', () => {
        section.classList.toggle('open');
    });
});

updateParamDisplays();
initializeChart();
