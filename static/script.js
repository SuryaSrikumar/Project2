let activeTicker = '/ES';
let activeSide = 'buy';
let chart;
let tutorialStep = 0;

// Initialize Chart
const ctx = document.getElementById('mainChart').getContext('2d');
chart = new Chart(ctx, {
    type: 'line',
    data: {
        labels: [],
        datasets: [{
            data: [],
            borderColor: '#00c805',
            borderWidth: 1.5,
            pointRadius: 0,
            fill: false,
            tension: 0
        }]
    },
    options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
            x: { display: false },
            y: { grid: { color: 'rgba(255,255,255,0.05)' }, position: 'right' }
        }
    }
});

async function refreshUI() {
    const res = await fetch('/api/state');
    const state = await res.json();

    // 1. Ticker Tape & Market Stats
    for (const ticker in state.market) {
        const data = state.market[ticker];
        const tapeEl = document.getElementById(`tape-${ticker.replace('/', '')}`);
        const last = data.history[data.history.length - 2] || data.price;
        const diff = data.price - last;
        const pct = (diff / last) * 100;
        
        tapeEl.innerText = `${ticker}: ${data.price.toFixed(2)} (${pct >= 0 ? '+' : ''}${pct.toFixed(2)}%)`;
        tapeEl.className = `tape-item ${diff >= 0 ? 'up' : 'down'}`;
    }

    // 2. Portfolio Stats
    document.getElementById('net-worth').innerText = `$${state.portfolio.net_worth.toLocaleString(undefined, {minimumFractionDigits: 2})}`;
    const pnl = state.portfolio.net_worth - 100000.0;
    document.getElementById('day-pnl').innerText = `${pnl >= 0 ? '+' : ''}$${pnl.toLocaleString()}`;
    document.getElementById('day-pnl').className = pnl >= 0 ? 'up' : 'down';

    // 3. Main Chart
    const activeData = state.market[activeTicker];
    chart.data.labels = activeData.history.map((_, i) => i);
    chart.data.datasets[0].data = activeData.history;
    chart.data.datasets[0].borderColor = activeData.price >= activeData.history[0] ? '#00c805' : '#ff3b30';
    chart.update('none');

    // 4. Positions Table
    const posBody = document.getElementById('positions-body');
    posBody.innerHTML = '';
    state.portfolio.positions.forEach(p => {
        const currPrice = state.market[p.ticker].price;
        const li = document.createElement('tr');
        li.innerHTML = `
            <td>${p.ticker}</td>
            <td>${p.type.toUpperCase()}</td>
            <td class="${p.qty >= 0 ? 'up' : 'down'}">${p.qty}</td>
            <td>${p.entry_price.toFixed(2)}</td>
            <td>${currPrice.toFixed(2)}</td>
            <td class="${(currPrice - p.entry_price) * p.qty >= 0 ? 'up' : 'down'}">
                ${((currPrice - p.entry_price) * p.qty).toFixed(2)}
            </td>
        `;
        posBody.appendChild(li);
    });

    // 5. Option Chain
    updateOptionChain();
}

async function updateOptionChain() {
    const res = await fetch(`/api/chain?ticker=${encodeURIComponent(activeTicker)}`);
    const chain = await res.json();
    const body = document.getElementById('chain-body');
    body.innerHTML = '';

    chain.forEach(row => {
        const tr = document.createElement('tr');
        tr.onclick = () => {
            document.getElementById('order-strike').value = row.strike;
            toast(`Selected Strike: ${row.strike}`);
        };
        tr.innerHTML = `
            <td class="up">${row.call.price.toFixed(2)}</td>
            <td>${row.call.delta.toFixed(2)}</td>
            <td>${row.call.gamma.toFixed(4)}</td>
            <td class="strike-td">${row.strike}</td>
            <td>${row.call.vega.toFixed(2)}</td>
            <td class="down">${row.call.theta.toFixed(2)}</td>
            <td class="down">${row.put.price.toFixed(2)}</td>
        `;
        body.appendChild(tr);
    });
}

function selectTicker(ticker) {
    activeTicker = ticker;
    document.getElementById('watchlist').querySelectorAll('li').forEach(li => {
        li.className = li.innerText.includes(ticker) ? 'active' : '';
    });
    document.getElementById('active-ticker').innerText = ticker;
    refreshUI();
}

function setSide(side) {
    activeSide = side;
    document.getElementById('buy-side').className = `buy ${side === 'buy' ? 'active' : ''}`;
    document.getElementById('sell-side').className = `sell ${side === 'sell' ? 'active' : ''}`;
    document.querySelector('.btn-execute').style.backgroundColor = side === 'buy' ? '#00c805' : '#ff3b30';
    document.querySelector('.btn-execute').innerText = side === 'buy' ? 'Place Buy Order' : 'Place Sell Order';
}

async function placeOrder() {
    const qty = parseInt(document.getElementById('order-qty').value);
    const strike = parseFloat(document.getElementById('order-strike').value);
    const type = document.getElementById('asset-type-select').value;

    const res = await fetch('/api/trade', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            ticker: activeTicker,
            action: activeSide,
            asset_type: type,
            qty: qty,
            strike: strike
        })
    });

    if (res.ok) {
        toast("Order filled at Market");
        refreshUI();
    } else {
        const err = await res.json();
        alert(err.detail);
    }
}

async function stepSim() {
    await fetch('/api/step', { method: 'POST' });
    refreshUI();
}

async function triggerCrisis() {
    await fetch(`/api/step?crisis_ticker=${encodeURIComponent(activeTicker)}`, { method: 'POST' });
    refreshUI();
    toast("MARKET VOID TRIGGERED: Liquidity Vanishing");
}

async function nextTutorial() {
    const res = await fetch(`/api/edu/tutorial?step=${tutorialStep}`);
    const data = await res.json();
    document.getElementById('tutorial-msg').innerText = data.content;
    tutorialStep++;
}

function toast(msg) {
    const el = document.getElementById('toast');
    el.innerText = msg;
    el.style.display = 'block';
    setTimeout(() => el.style.display = 'none', 3000);
}

// Init
refreshUI();
nextTutorial();
setInterval(stepSim, 10000); // Pulse the market every 10s
