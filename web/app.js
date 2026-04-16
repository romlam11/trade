const chartEl = document.getElementById("chart");
const bidEl = document.getElementById("bid");
const askEl = document.getElementById("ask");
const spreadEl = document.getElementById("spread");
const tickAgeEl = document.getElementById("tick-age");
const analyzeBtn = document.getElementById("analyze-btn");
const statusEl = document.getElementById("analysis-status");
const resultEl = document.getElementById("analysis-result");

let chart = null;
let candleSeries = null;
let priceLines = [];
let lastTickTime = null;

function initChart() {
    chart = LightweightCharts.createChart(chartEl, {
        layout: { background: { color: "#161b22" }, textColor: "#d0d7de" },
        grid: {
            vertLines: { color: "#21262d" },
            horzLines: { color: "#21262d" },
        },
        timeScale: { timeVisible: true, secondsVisible: false, borderColor: "#30363d" },
        rightPriceScale: { borderColor: "#30363d" },
    });
    candleSeries = chart.addCandlestickSeries({
        upColor: "#3fb950",
        downColor: "#f85149",
        borderVisible: false,
        wickUpColor: "#3fb950",
        wickDownColor: "#f85149",
    });
    new ResizeObserver(() => {
        chart.applyOptions({ width: chartEl.clientWidth, height: chartEl.clientHeight });
    }).observe(chartEl);
}

async function loadCandles() {
    const res = await fetch("/api/candles?bars=576");
    if (!res.ok) throw new Error(`candles: ${res.status}`);
    const data = await res.json();
    candleSeries.setData(data.map(c => ({
        time: c.time,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
    })));
    chart.timeScale().fitContent();
}

async function refreshTick() {
    try {
        const res = await fetch("/api/tick");
        if (!res.ok) throw new Error(`tick: ${res.status}`);
        const t = await res.json();
        bidEl.textContent = t.bid.toFixed(2);
        askEl.textContent = t.ask.toFixed(2);
        spreadEl.textContent = t.spread.toFixed(2);
        lastTickTime = t.time;
    } catch (e) {
        // Silent — updateTickAge will flag stale.
    }
    updateTickAge();
}

function updateTickAge() {
    if (lastTickTime === null) {
        tickAgeEl.textContent = "-";
        return;
    }
    const ageSec = Math.floor(Date.now() / 1000) - lastTickTime;
    tickAgeEl.textContent = `${ageSec}s ago`;
    tickAgeEl.classList.toggle("stale", ageSec > 300);
}

function clearPriceLines() {
    priceLines.forEach(line => candleSeries.removePriceLine(line));
    priceLines = [];
}

async function runAnalysis() {
    analyzeBtn.disabled = true;
    statusEl.textContent = "Analyzing...";
    resultEl.classList.add("hidden");
    const started = Date.now();
    try {
        const res = await fetch("/api/analyze", { method: "POST" });
        if (!res.ok) {
            const err = await res.text();
            throw new Error(`${res.status}: ${err}`);
        }
        const r = await res.json();
        renderAnalysis(r);
        const elapsed = ((Date.now() - started) / 1000).toFixed(1);
        statusEl.textContent = `Done in ${elapsed}s`;
    } catch (e) {
        statusEl.textContent = `Error: ${e.message}`;
    } finally {
        analyzeBtn.disabled = false;
    }
}

function renderAnalysis(r) {
    document.getElementById("bar-up").style.width = `${(r.up_prob * 100).toFixed(1)}%`;
    document.getElementById("bar-down").style.width = `${(r.down_prob * 100).toFixed(1)}%`;
    document.getElementById("up-pct").textContent = `${(r.up_prob * 100).toFixed(0)}%`;
    document.getElementById("down-pct").textContent = `${(r.down_prob * 100).toFixed(0)}%`;
    document.getElementById("reasoning").textContent = r.reasoning;

    const levelsEl = document.getElementById("key-levels");
    levelsEl.innerHTML = "";
    clearPriceLines();
    r.key_levels.forEach(lvl => {
        const li = document.createElement("li");
        li.className = lvl.type;
        li.innerHTML = `
            <span class="price">${lvl.price.toFixed(2)}</span>
            <span class="type">${lvl.type}</span>
            <span class="note">${lvl.note}</span>
        `;
        levelsEl.appendChild(li);

        const line = candleSeries.createPriceLine({
            price: lvl.price,
            color: lvl.type === "support" ? "#3fb950" : "#f85149",
            lineWidth: 1,
            lineStyle: LightweightCharts.LineStyle.Dashed,
            axisLabelVisible: true,
            title: lvl.type === "support" ? "S" : "R",
        });
        priceLines.push(line);
    });

    document.getElementById("usage").textContent =
        `cache read: ${r.cache_read_tokens} tok | cache write: ${r.cache_creation_tokens} tok`;
    resultEl.classList.remove("hidden");
}

(async function main() {
    initChart();
    try {
        await loadCandles();
    } catch (e) {
        statusEl.textContent = `Failed to load candles: ${e.message}`;
    }
    refreshTick();
    setInterval(refreshTick, 3000);
    setInterval(updateTickAge, 1000);
    analyzeBtn.addEventListener("click", runAnalysis);
})();
