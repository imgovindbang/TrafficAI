const phaseColor = {
    "RED": "#e54848",
    "YELLOW": "#f1c232",
    "GREEN": "#4caf50"
};

async function fetchState() {
    try {
        const res = await fetch('/api/state');
        if (!res.ok) throw new Error('not ok');
        const j = await res.json();
        document.getElementById('phaseText').textContent = j.phase;
        document.getElementById('countdownText').textContent = `${j.countdown}s`;
        document.getElementById('pedText').textContent = j.pedestrian ? "YES" : "NO";
        document.getElementById('detttl').textContent = j.detection_ttl;
        document.getElementById('actdets').textContent = j.active_persistent_detections;
        document.getElementById('latency').textContent = (j.last_latency !== undefined) ? j.last_latency + 's' : '-';
        const dot = document.getElementById('signalDot');
        dot.style.background = phaseColor[j.phase] || '#999';
    } catch (e) {
        // ignore transient network errors
    }
}

setInterval(fetchState, 500);
fetchState();