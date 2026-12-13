"use strict";
const byId = id => document.getElementById(id);
const green = "#50e1c4", orange = "#ff956e";
Chart.defaults.color = "#a2b4cc";
Chart.defaults.borderColor = "#243248";
Chart.defaults.animation = false;
Chart.defaults.maintainAspectRatio = false;
const trend = new Chart(byId("trend"), {
    type: "line",
    data: {
        labels: Array.from({length: 300}, (_, i) => i === 299 ? "Now" : (299-i)+"s ago"),
        datasets: ["Benign", "Suspicious"].map((label, i) => ({
            label, data: [], borderColor: i ? orange : green, borderWidth: 2,
            pointRadius: 0, fill: true, backgroundColor: (i ? orange : green)+"17"
        }))
    },
    options: {
        interaction: {intersect: false, mode: "index"},
        scales: {x: {ticks: {maxTicksLimit: 5}}, y: {beginAtZero: true, ticks: {precision: 0}}}
    }
});
const categories = new Chart(byId("categories"), {
    type: "bar", data: {labels: [], datasets: [{data: [], borderRadius: 4}]},
    options: {indexAxis: "y", plugins: {legend: {display: false}},
        scales: {x: {beginAtZero: true, ticks: {precision: 0}}, y: {ticks: {autoSkip: false}}}}
});

function drawRows(rows) {
    byId("empty").hidden = rows.length > 0;
    byId("rows").replaceChildren(...rows.map(row => {
        const tr = document.createElement("tr");
        for (const value of [new Date(row.timestamp*1000).toLocaleTimeString(),
            row.source.join(":"), row.destination.join(":"), row.protocol, row.category]) {
            tr.insertCell().textContent = value;
        }
        tr.lastChild.className = row.category === "BENIGN" ? "good" : "warn";
        return tr;
    }));
}

function render(data) {
    const benign = data.counts.BENIGN;
    byId("session").textContent = data.interface + " · " + data.uptime + "s uptime";
    byId("skipped").textContent = data.skipped + " skipped";
    for (const [key, value] of Object.entries({total: data.total, benign,
        alerts: data.total - benign, rate: data.rate})) {
        byId(key).textContent = value.toLocaleString();
    }
    trend.data.datasets.forEach((line, i) => line.data = data.trend.map(pair => pair[i]));
    trend.update();
    categories.data.labels = Object.keys(data.counts);
    categories.data.datasets[0].data = Object.values(data.counts);
    categories.data.datasets[0].backgroundColor = categories.data.labels.map(
        name => name === "BENIGN" ? green : orange);
    categories.update();
    if (byId("category").options.length === 1) {
        for (const name of categories.data.labels) byId("category").add(new Option(name, name));
    }
    if (visible?.rows[0]?.timestamp !== data.rows[0]?.timestamp || !visible) {
        visible = data;
        filter();
    }
}

let latest, visible, paused = false;
function filter() {
    if (!visible) return;
    const protocol = byId("protocol").value;
    const category = byId("category").value;
    const ip = byId("ip").value.trim();
    byId("empty").textContent = visible.rows.length ? "No matching flows" : "Waiting for completed flows…";
    drawRows(visible.rows.filter(row =>
        (!protocol || protocol === row.protocol) && (!category || category === row.category)
        && (row.source[0].includes(ip) || row.destination[0].includes(ip))));
}
byId("controls").oninput = filter;
byId("pause").onclick = () => {
    paused = !paused;
    byId("pause").textContent = paused ? "Resume display" : "Pause display";
    if (!paused && latest) render(latest);
    updateStatus();
};

let connected = false, timer;
function updateStatus() {
    const status = byId("status");
    status.textContent = !connected ? "Reconnecting…" : !latest.active ? "Inactive" :
        paused ? "Display paused" : "● Live";
    status.className = connected && latest.active && !paused ? "good" : "warn";
}

const stream = new EventSource("/api/events");
stream.onerror = () => {
    connected = false;
    updateStatus();
};
stream.onmessage = event => {
    latest = JSON.parse(event.data);
    connected = true;
    clearTimeout(timer);
    timer = setTimeout(stream.onerror, 5000);
    updateStatus();
    if (!paused) render(latest);
};
