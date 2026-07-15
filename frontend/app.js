document.addEventListener('DOMContentLoaded', () => {
    // UI Elements
    const currentPriceEl = document.getElementById('current-price');
    const priceChangeEl = document.getElementById('price-change');
    const signalListEl = document.getElementById('signal-list');
    const connectionStatusEl = document.getElementById('connection-status');
    
    let openPrice = null;

    // Initialize TradingView Chart
    let chart, candleSeries;
    let ema7Series, ema25Series, ema99Series, ema200Series;
    try {
        const chartProperties = {
            layout: {
                background: { type: 'solid', color: 'transparent' },
                textColor: '#94a3b8',
            },
            grid: {
                vertLines: { color: 'rgba(255, 255, 255, 0.05)' },
                horzLines: { color: 'rgba(255, 255, 255, 0.05)' },
            },
            crosshair: {
                mode: LightweightCharts.CrosshairMode.Normal,
            },
            rightPriceScale: {
                borderColor: 'rgba(255, 255, 255, 0.1)',
            },
            timeScale: {
                borderColor: 'rgba(255, 255, 255, 0.1)',
                timeVisible: true,
                secondsVisible: false,
            },
            localization: {
                priceFormatter: (price) => '₹' + price.toFixed(2),
            },
        };

        const chartContainer = document.getElementById('tv-chart');
        chart = LightweightCharts.createChart(chartContainer, chartProperties);
        
        candleSeries = chart.addCandlestickSeries({
            upColor: '#10b981',
            downColor: '#ef4444',
            borderVisible: false,
            wickUpColor: '#10b981',
            wickDownColor: '#ef4444'
        });

        ema7Series = chart.addLineSeries({
            color: '#3b82f6', // blue
            lineWidth: 1,
            crosshairMarkerVisible: false,
            priceLineVisible: false,
        });
        
        ema25Series = chart.addLineSeries({
            color: '#f59e0b', // yellow/orange
            lineWidth: 2,
            crosshairMarkerVisible: false,
            priceLineVisible: false,
        });

        ema99Series = chart.addLineSeries({
            color: '#8b5cf6', // purple
            lineWidth: 3,
            crosshairMarkerVisible: false,
            priceLineVisible: false,
        });

        ema200Series = chart.addLineSeries({
            color: '#ec4899', // pink
            lineWidth: 4,
            crosshairMarkerVisible: false,
            priceLineVisible: false,
        });

        // Handle Resize
        new ResizeObserver(entries => {
            if (entries.length === 0 || entries[0].target !== chartContainer) { return; }
            const newRect = entries[0].contentRect;
            chart.applyOptions({ height: newRect.height - 40, width: newRect.width - 40 });
        }).observe(chartContainer);

        console.log('Chart initialized successfully');
    } catch (e) {
        console.error('Failed to init chart:', e);
        currentPriceEl.textContent = 'Chart Error';
    }

    let markers = [];
    let ws = null;
    let stateMap = {};
    let missingData = {};
    let activeTicker = "RELIANCE.NS";
    let ema7Data = [];
    let ema25Data = [];
    let ema99Data = [];
    let ema200Data = [];
    let showEma7 = true;
    let showEma25 = true;
    let showEma99 = true;
    let showEma200 = true;
    
    const tickerListEl = document.getElementById('ticker-list');
    const missingDataListEl = document.getElementById('missing-data-list');
    const strategyLabelEl = document.getElementById('strategy-label');
    const searchInput = document.getElementById('ticker-search');
    const activeTickerNameEl = document.getElementById('active-ticker-name');
    const toggleEma7El = document.getElementById('toggle-ema7');
    const toggleEma25El = document.getElementById('toggle-ema25');
    const toggleEma99El = document.getElementById('toggle-ema99');
    const toggleEma200El = document.getElementById('toggle-ema200');

    // Filter Tickers
    if (searchInput) {
        searchInput.addEventListener('input', (e) => {
            renderTickerList(e.target.value.toLowerCase());
        });
    }

    // Global Symbol Search
    const globalSearchInput = document.getElementById('global-search-input');
    const globalSearchBtn = document.getElementById('global-search-btn');
    const globalSearchResults = document.getElementById('global-search-results');

    // Simple beep audio using WebAudio API
    function playBeep() {
        try {
            const AudioCtx = window.AudioContext || window.webkitAudioContext;
            const ctx = new AudioCtx();
            const o = ctx.createOscillator();
            const g = ctx.createGain();
            o.type = 'sine';
            o.frequency.value = 880;
            o.connect(g);
            g.connect(ctx.destination);
            g.gain.value = 0.001;
            o.start();
            g.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + 0.01);
            g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.6);
            setTimeout(() => { try { o.stop(); ctx.close(); } catch (e) {} }, 700);
        } catch (e) {
            console.warn('Beep failed:', e);
        }
    }

    function requestNotificationPermission() {
        if (!('Notification' in window)) return;
        if (Notification.permission === 'default') {
            Notification.requestPermission().then(permission => {
                console.log('Notification permission:', permission);
            });
        }
    }

    function showBrowserNotification(title, body) {
        if (!('Notification' in window)) return;
        if (Notification.permission === 'granted') {
            new Notification(title, {
                body,
                icon: '/favicon.ico'
            });
        } else if (Notification.permission !== 'denied') {
            Notification.requestPermission().then(permission => {
                if (permission === 'granted') {
                    new Notification(title, {
                        body,
                        icon: '/favicon.ico'
                    });
                }
            });
        }
    }

    function syncIndicatorVisibility() {
        if (ema7Series) ema7Series.setData(showEma7 ? ema7Data : []);
        if (ema25Series) ema25Series.setData(showEma25 ? ema25Data : []);
        if (ema99Series) ema99Series.setData(showEma99 ? ema99Data : []);
        if (ema200Series) ema200Series.setData(showEma200 ? ema200Data : []);
    }

    function bindIndicatorToggles() {
        if (toggleEma7El) {
            toggleEma7El.addEventListener('change', () => {
                showEma7 = toggleEma7El.checked;
                syncIndicatorVisibility();
            });
        }
        if (toggleEma25El) {
            toggleEma25El.addEventListener('change', () => {
                showEma25 = toggleEma25El.checked;
                syncIndicatorVisibility();
            });
        }
        if (toggleEma99El) {
            toggleEma99El.addEventListener('change', () => {
                showEma99 = toggleEma99El.checked;
                syncIndicatorVisibility();
            });
        }
        if (toggleEma200El) {
            toggleEma200El.addEventListener('change', () => {
                showEma200 = toggleEma200El.checked;
                syncIndicatorVisibility();
            });
        }
    }

    async function performGlobalSearch() {
        const q = globalSearchInput.value.trim();
        if (!q) return;
        
        globalSearchResults.innerHTML = '<li class="empty-state">Searching...</li>';
        try {
            const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
            const data = await res.json();
            
            globalSearchResults.innerHTML = '';
            if (data.results && data.results.length > 0) {
                data.results.forEach(item => {
                    const li = document.createElement('li');
                    li.className = 'ticker-item';
                    li.style.display = 'flex';
                    li.style.justifyContent = 'space-between';
                    li.style.alignItems = 'center';
                    li.innerHTML = `
                        <div style="display: flex; flex-direction: column;">
                            <span style="font-weight: bold;">${item.symbol}</span>
                            <span style="font-size: 0.8em; color: #94a3b8;">${item.shortname || item.longname || ''} (${item.exchDisp || ''})</span>
                        </div>
                        <button class="add-btn" style="padding: 0.25rem 0.5rem; background: #10b981; color: white; border: none; border-radius: 4px; cursor: pointer; font-size: 0.8em;">Add</button>
                    `;
                    li.querySelector('.add-btn').addEventListener('click', () => {
                        if (ws && ws.readyState === WebSocket.OPEN) {
                            ws.send(JSON.stringify({ type: 'add_ticker', ticker: item.symbol }));
                            globalSearchResults.innerHTML = `<li class="empty-state">Added ${item.symbol}!</li>`;
                            globalSearchInput.value = '';
                        }
                    });
                    globalSearchResults.appendChild(li);
                });
            } else {
                globalSearchResults.innerHTML = '<li class="empty-state">No results found</li>';
            }
        } catch (err) {
            globalSearchResults.innerHTML = '<li class="empty-state">Error searching</li>';
            console.error(err);
        }
    }

    if (globalSearchBtn && globalSearchInput) {
        globalSearchBtn.addEventListener('click', performGlobalSearch);
        globalSearchInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') performGlobalSearch();
        });
    }

    function renderTickerList(filter = '') {
        if (!tickerListEl) return;
        tickerListEl.innerHTML = '';
        
        const tickers = Object.keys(stateMap).sort();
        
        tickers.forEach(symbol => {
            if (filter && !symbol.toLowerCase().includes(filter)) return;
            
            const state = stateMap[symbol] || {};
            const li = document.createElement('li');
            li.className = `ticker-item ${symbol === activeTicker ? 'active' : ''}`;
            li.onclick = () => selectTicker(symbol);
            
            const priceText = state.price != null ? `₹${state.price.toFixed(2)}` : '--';
            const changePct = typeof state.change_pct === 'number' ? state.change_pct : null;
            const sign = changePct != null && changePct >= 0 ? '+' : '';
            const colorClass = changePct == null ? '' : (changePct >= 0 ? 'positive' : 'negative');
            const missingBadge = state.missing_data ? '<span class="missing-badge">Missing</span>' : '';
            const buttonLabel = state.missing_data ? 'Refresh' : 'Update';
            
            li.innerHTML = `
                <div class="ticker-symbol">${symbol.replace('.NS', '')}</div>
                <div class="ticker-stats">
                    <div class="ticker-price">${priceText}</div>
                    <div class="ticker-change ${colorClass}">${changePct != null ? `${sign}${changePct.toFixed(2)}%` : '--'}</div>
                </div>
                <button class="refresh-btn">${buttonLabel}</button>
                ${missingBadge}
            `;

            const refreshBtn = li.querySelector('.refresh-btn');
            if (refreshBtn) {
                refreshBtn.addEventListener('click', async (e) => {
                    e.stopPropagation();
                    await refreshTickerData(symbol, refreshBtn);
                });
            }

            tickerListEl.appendChild(li);
        });
    }

    function renderMissingData() {
        if (!missingDataListEl) return;
        missingDataListEl.innerHTML = '';

        const timeframes = Object.keys(missingData).filter(tf => missingData[tf]?.length);
        if (timeframes.length === 0) {
            missingDataListEl.innerHTML = '<li class="empty-state">No missing data detected yet.</li>';
            return;
        }

        const order = ['5m', '15m', '1h', '4h', '1d', '1w'];
        timeframes.sort((a, b) => order.indexOf(a) - order.indexOf(b));

        timeframes.forEach(tf => {
            const header = document.createElement('li');
            header.className = 'missing-group-header';
            header.textContent = `${tf.toUpperCase()} missing (${missingData[tf].length})`;
            missingDataListEl.appendChild(header);

            missingData[tf].forEach(symbol => {
                const item = document.createElement('li');
                item.className = 'missing-data-item';
                item.innerHTML = `
                    <span>${symbol.replace('.NS', '')}</span>
                    <button class="refresh-btn">Refresh</button>
                `;

                const btn = item.querySelector('.refresh-btn');
                btn.addEventListener('click', async (e) => {
                    e.stopPropagation();
                    await refreshTickerData(symbol, btn, tf);
                });
                missingDataListEl.appendChild(item);
            });
        });
    }

    async function fetchTickerMetadata() {
        if (!missingDataListEl) return;

        try {
            const res = await fetch('/api/tickers');
            if (!res.ok) return;
            const payload = await res.json();
            missingData = payload.missing_data || {};
            if (strategyLabelEl && payload.strategy?.label) {
                strategyLabelEl.textContent = payload.strategy.label;
            }
            renderMissingData();
        } catch (err) {
            console.error('Failed to load ticker metadata:', err);
        }
    }

    function selectTicker(symbol) {
        if (activeTicker === symbol) return;
        activeTicker = symbol;
        
        // Update UI headers
        if (activeTickerNameEl) activeTickerNameEl.textContent = symbol;
        if (currentPriceEl) currentPriceEl.textContent = 'Loading...';
        if (priceChangeEl) priceChangeEl.textContent = '--';
        
        // Reset Chart
        if (candleSeries) candleSeries.setData([]);
        if (ema7Series) ema7Series.setData([]);
        if (ema25Series) ema25Series.setData([]);
        if (ema99Series) ema99Series.setData([]);
        if (ema200Series) ema200Series.setData([]);
        markers = [];
        if (signalListEl) signalListEl.innerHTML = '<li class="empty-state">Waiting for signals...</li>';
        
        // Highlight active list item
        renderTickerList(searchInput ? searchInput.value.toLowerCase() : '');
        
        // Tell backend we switched
        if (ws && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({
                type: 'change_ticker',
                ticker: symbol
            }));
        }
    }

    // WebSocket Connection
    const connectWebSocket = () => {
        const host = window.location.hostname || 'localhost';
        const port = window.location.port || '8000';
        const wsUrl = `ws://${host}:${port}/ws`;
        console.log('Connecting WebSocket to:', wsUrl);
        
        try {
            ws = new WebSocket(wsUrl);
        } catch (e) {
            console.error('WebSocket creation failed:', e);
            if (connectionStatusEl) connectionStatusEl.textContent = 'WS Error';
            setTimeout(connectWebSocket, 5000);
            return;
        }

        ws.onopen = () => {
            console.log('WebSocket connected!');
            if (connectionStatusEl) connectionStatusEl.textContent = 'Live Feed';
            fetchTickerMetadata();
        };

        ws.onmessage = async (event) => {
            const message = JSON.parse(event.data);
            console.log('Received message type:', message.type, 'records:', message.data?.length || '');
            
            if (message.type === 'state_map') {
                stateMap = message.data;
                renderTickerList(searchInput ? searchInput.value.toLowerCase() : '');
                await fetchTickerMetadata();
                
                // Set initial active ticker if not set
                if (stateMap[activeTicker] && currentPriceEl.textContent === 'Loading...') {
                     const st = stateMap[activeTicker];
                     if(activeTickerNameEl) activeTickerNameEl.textContent = activeTicker;
                     // We don't have open price in state map immediately, updatePrice usually handles it from history
                }
            }
            else if (message.type === 'history') {
                const formattedData = message.data.map(d => ({
                    time: Math.floor(d.time / 1000),
                    open: d.open,
                    high: d.high,
                    low: d.low,
                    close: d.close,
                    pattern: d.pattern || ''
                }));
                
                ema7Data = message.data.filter(d => d.ema7 != null).map(d => ({ time: Math.floor(d.time / 1000), value: d.ema7 }));
                ema25Data = message.data.filter(d => d.ema25 != null).map(d => ({ time: Math.floor(d.time / 1000), value: d.ema25 }));
                ema99Data = message.data.filter(d => d.ema99 != null).map(d => ({ time: Math.floor(d.time / 1000), value: d.ema99 }));
                ema200Data = message.data.filter(d => d.ema200 != null).map(d => ({ time: Math.floor(d.time / 1000), value: d.ema200 }));

                if (candleSeries) {
                    candleSeries.setData(formattedData);
                    syncIndicatorVisibility();
                    addPatternMarkersFromHistory(message.data);
                    console.log('Chart data set with', formattedData.length, 'candles');
                }
                
                if (formattedData.length > 0) {
                    const last = formattedData[formattedData.length - 1];
                    updatePrice(last.close, last.open);
                }
            } 
            else if (message.type === 'update') {
                const candle = message.data;
                const tvTime = Math.floor(candle.time / 1000);
                const tvCandle = {
                    time: tvTime,
                    open: candle.open,
                    high: candle.high,
                    low: candle.low,
                    close: candle.close
                };
                if (candleSeries) candleSeries.update(tvCandle);
                
                if (candle.ema7 != null) {
                    const point = { time: tvTime, value: candle.ema7 };
                    if (!ema7Data.length || ema7Data[ema7Data.length - 1].time !== tvTime) ema7Data.push(point);
                    else ema7Data[ema7Data.length - 1] = point;
                    if (showEma7 && ema7Series) ema7Series.update(point);
                }
                if (candle.ema25 != null) {
                    const point = { time: tvTime, value: candle.ema25 };
                    if (!ema25Data.length || ema25Data[ema25Data.length - 1].time !== tvTime) ema25Data.push(point);
                    else ema25Data[ema25Data.length - 1] = point;
                    if (showEma25 && ema25Series) ema25Series.update(point);
                }
                if (candle.ema99 != null) {
                    const point = { time: tvTime, value: candle.ema99 };
                    if (!ema99Data.length || ema99Data[ema99Data.length - 1].time !== tvTime) ema99Data.push(point);
                    else ema99Data[ema99Data.length - 1] = point;
                    if (showEma99 && ema99Series) ema99Series.update(point);
                }
                if (candle.ema200 != null) {
                    const point = { time: tvTime, value: candle.ema200 };
                    if (!ema200Data.length || ema200Data[ema200Data.length - 1].time !== tvTime) ema200Data.push(point);
                    else ema200Data[ema200Data.length - 1] = point;
                    if (showEma200 && ema200Series) ema200Series.update(point);
                }

                if (candle.pattern) {
                    addSignalMarker({ time: candle.time, action: '', price: candle.close, pattern: candle.pattern });
                }

                updatePrice(candle.close, candle.open);
            }
            else if (message.type === 'price') {
                updatePrice(message.data.close, message.data.open);
            }
            else if (message.type === 'signal') {
                const sig = message.data;
                // Play a beep for any incoming signal
                playBeep();

                const patternName = sig.pattern === 'hammer' ? 'Hammer' : (sig.pattern === 'shooting_star' ? 'Shooting Star' : sig.action);
                showBrowserNotification(`Pattern Alert: ${patternName}`, `${sig.symbol} ${sig.timeframe} - ${patternName} detected at ₹${sig.price.toFixed(2)}`);

                // If the signal is for the currently active ticker & timeframe, show on chart and list
                const activeTf = tfSelector ? tfSelector.value : '5m';
                if (sig.symbol === activeTicker && sig.timeframe === activeTf) {
                    addSignalMarker(sig);
                    addSignalToList({ time: sig.time, action: sig.action, price: sig.price, pattern: sig.pattern });
                } else {
                    // Brief UI notification for signals on other tickers
                    if (connectionStatusEl) {
                        const prev = connectionStatusEl.textContent;
                        connectionStatusEl.textContent = `${patternName} ${sig.symbol}`;
                        setTimeout(() => { connectionStatusEl.textContent = prev; }, 3000);
                    }
                }
            }
        };

        ws.onerror = (err) => {
            console.error('WebSocket error:', err);
            if (connectionStatusEl) connectionStatusEl.textContent = 'Error';
        };

        ws.onclose = () => {
            console.log('WebSocket disconnected. Reconnecting in 5s...');
            if (connectionStatusEl) connectionStatusEl.textContent = 'Reconnecting...';
            setTimeout(connectWebSocket, 5000);
        };
    };

    function updatePrice(close, open) {
        currentPriceEl.textContent = `₹${close.toLocaleString('en-IN', {minimumFractionDigits: 2, maximumFractionDigits: 2})}`;
        
        if (open != null && open !== 0) {
            const diff = close - open;
            const percent = (diff / open) * 100;
            const sign = diff >= 0 ? '+' : '';
            
            priceChangeEl.textContent = `${sign}${percent.toFixed(2)}%`;
            priceChangeEl.className = `price-change ${diff >= 0 ? 'positive' : 'negative'}`;
        }
    }

    function addPatternMarkersFromHistory(data) {
        markers = [];
        data.forEach(item => {
            if (item.pattern === 'hammer' || item.pattern === 'shooting_star') {
                addSignalMarker({
                    time: item.time,
                    action: '',
                    price: item.close,
                    pattern: item.pattern
                });
            }
        });
    }

    function addSignalMarker(sig) {
        const isHammer = sig.pattern === 'hammer' || sig.action === 'HAMMER';
        const isShootingStar = sig.pattern === 'shooting_star' || sig.action === 'SHOOTING_STAR';
        const marker = {
            time: Math.floor(sig.time / 1000),
            position: isHammer ? 'belowBar' : (isShootingStar ? 'aboveBar' : (sig.action === 'BUY' ? 'belowBar' : 'aboveBar')),
            color: isHammer ? '#10b981' : (isShootingStar ? '#ef4444' : (sig.action === 'BUY' ? '#10b981' : '#ef4444')),
            shape: 'circle',
            text: isHammer ? 'H' : (isShootingStar ? 'S' : (sig.action === 'BUY' ? 'B' : 'S'))
        };
        markers.push(marker);
        markers.sort((a, b) => a.time - b.time);
        if (candleSeries) candleSeries.setMarkers(markers);
    }

    function addSignalToList(signal) {
        const emptyState = signalListEl.querySelector('.empty-state');
        if (emptyState) emptyState.remove();

        const actionLabel = signal.pattern === 'hammer' ? 'Hammer' : (signal.pattern === 'shooting_star' ? 'Shooting Star' : signal.action);
        const li = document.createElement('li');
        li.className = `signal-item ${(signal.pattern === 'hammer' || signal.action === 'BUY') ? 'signal-buy' : 'signal-sell'}`;
        
        const timeStr = new Date(signal.time).toLocaleTimeString();
        
        li.innerHTML = `
            <div>
                <strong>${actionLabel}</strong>
                <div class="signal-time">${timeStr}</div>
            </div>
            <div class="signal-price">₹${signal.price.toFixed(2)}</div>
        `;
        
        signalListEl.prepend(li);
        
        if (signalListEl.children.length > 20) {
            signalListEl.removeChild(signalListEl.lastChild);
        }
    }

    async function refreshTickerData(symbol, button, timeframe = null) {
        if (!button) return;
        const tf = timeframe || (tfSelector ? tfSelector.value : '5m');
        button.disabled = true;
        const originalText = button.textContent;
        button.textContent = 'Refreshing...';

        try {
            const res = await fetch('/api/refresh', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({ symbol, timeframe: tf })
            });

            if (!res.ok) {
                throw new Error(`Refresh failed: ${res.status}`);
            }

            button.textContent = 'Updated';
            await fetchTickerMetadata();
            setTimeout(() => {
                button.textContent = originalText;
                button.disabled = false;
            }, 1500);
        } catch (err) {
            console.error(err);
            button.textContent = 'Retry';
            setTimeout(() => {
                button.textContent = originalText;
                button.disabled = false;
            }, 1500);
        }
    }

    // Start connection
    bindIndicatorToggles();
    requestNotificationPermission();
    connectWebSocket();

    // Timeframe selector
    const tfSelector = document.getElementById('timeframe-selector');
    if (tfSelector) {
        tfSelector.addEventListener('change', (e) => {
            if (ws && ws.readyState === WebSocket.OPEN) {
                if (candleSeries) candleSeries.setData([]);
                if (ema7Series) ema7Series.setData([]);
                if (ema25Series) ema25Series.setData([]);
                if (ema99Series) ema99Series.setData([]);
                if (ema200Series) ema200Series.setData([]);
                markers = [];
                signalListEl.innerHTML = '<li class="empty-state">Waiting for signals...</li>';
                currentPriceEl.textContent = 'Loading...';
                priceChangeEl.textContent = '--';
                
                ws.send(JSON.stringify({
                    type: 'change_timeframe',
                    timeframe: e.target.value
                }));
            }
        });
    }
});
