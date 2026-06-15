const CACHE_VERSION = 31; // increment to force client cache refresh

function portfolioDetail() {
    const currentYear = new Date().getFullYear();
    const yearsList = [];
    for (let y = currentYear; y >= 2020; y--) yearsList.push(y);

    return {
        selectedYear: String(currentYear),
        years: yearsList,
        currentPrice: 0,
        lots: [],
        loading: false,
        totalPL: 0,
        buyForm: { quantity: '', price: '', date: new Date().toISOString().split('T')[0] },
        buying: false,
        sellModalOpen: false,
        sellForm: { txnId: null, quantity: '', price: '', date: new Date().toISOString().split('T')[0], available: 0 },
        selling: false,

        init() {
            const urlYear = new URLSearchParams(window.location.search).get('year');
            if (urlYear && this.years.includes(parseInt(urlYear, 10)))
                this.selectedYear = String(urlYear);
            this.loadLots();
            window.addEventListener('pageshow', () => {
                const year = new URLSearchParams(window.location.search).get('year');
                if (year && this.years.includes(parseInt(year, 10))) {
                    this.selectedYear = String(year);
                    this.loadLots();
                }
            });
        },

        async loadLots() {
            // Update URL without page reload
            const url = new URL(window.location);
            url.searchParams.set('year', this.selectedYear);
            window.history.replaceState({}, '', url);

            this.loading = true;
            try {
                const r = await fetch(`../api/portfolio/${portfolioId}?year=${this.selectedYear}&v=${CACHE_VERSION}`);
                if (r.ok) {
                    const data = await r.json();
                    this.currentPrice = data.current_price || 0;
                    this.lots = (data.lots || []).map(l => ({ ...l, showSells: false }));
                    this.totalPL = this.lots.reduce((s, l) => s + (l.unrealized_pl || 0) + (l.realized_pl || 0), 0);
                } else { this.lots = []; }
            } catch (e) { console.error(e); this.lots = []; }
            finally { this.loading = false; }
        },

        async addBuy() {
            if (!this.buyForm.quantity || !this.buyForm.price || !this.buyForm.date) return;
            
            const roundedQty = Math.round(parseFloat(this.buyForm.quantity));
            const formattedPrice = parseFloat(this.buyForm.price).toFixed(2);
            
            if (roundedQty <= 0) {
                alert('Quantity must be a positive integer.'); return;
            }
            if (parseFloat(formattedPrice) <= 0) {
                alert('Price must be a positive number.'); return;
            }
            
            this.buying = true;
            const fd = new FormData();
            fd.append('quantity', roundedQty);
            fd.append('price', formattedPrice);
            fd.append('date', this.buyForm.date);
            try {
                const r = await fetch(`../api/portfolio/${portfolioId}/transaction/buy`, { method: 'POST', body: fd });
                if (r.ok) {
                    this.buyForm.quantity = ''; this.buyForm.price = '';
                    this.buyForm.date = new Date().toISOString().split('T')[0];
                    this.loadLots();
                } else { alert('Buy failed: ' + r.status + ' ' + await r.text()); }
            } catch (e) { alert('Buy failed: network error'); }
            finally { this.buying = false; }
        },

        openSell(lot) {
            this.sellForm.txnId = lot.txn_id;
            this.sellForm.available = lot.remaining;
            this.sellForm.quantity = ''; this.sellForm.price = '';
            this.sellForm.date = new Date().toISOString().split('T')[0];
            this.sellModalOpen = true;
        },

        closeSell() { this.sellModalOpen = false; },

        toggleSells(txnId) {
            const lot = this.lots.find(l => l.txn_id === txnId);
            if (lot) {
                // Force Alpine reactivity by reassigning the lots array
                this.lots = this.lots.map(l => {
                    if (l.txn_id === txnId) {
                        return { ...l, showSells: !l.showSells };
                    }
                    return l;
                });
            }
        },

        async submitSell() {
            if (!this.sellForm.quantity || !this.sellForm.price || !this.sellForm.date) return;
            
            const roundedQty = Math.round(parseFloat(this.sellForm.quantity));
            const formattedPrice = parseFloat(this.sellForm.price).toFixed(2);
            
            if (roundedQty <= 0) {
                alert('Quantity must be a positive integer.'); return;
            }
            if (parseFloat(formattedPrice) <= 0) {
                alert('Price must be a positive number.'); return;
            }
            if (roundedQty > this.sellForm.available) {
                alert('Cannot sell more than available (' + this.sellForm.available + ')'); return;
            }
            this.selling = true;
            const fd = new FormData();
            fd.append('buy_txn_id', this.sellForm.txnId);
            fd.append('quantity', roundedQty);
            fd.append('price', formattedPrice);
            fd.append('date', this.sellForm.date);
            try {
                const r = await fetch(`../api/portfolio/${portfolioId}/transaction/sell`, { method: 'POST', body: fd });
                if (r.ok) { this.closeSell(); this.loadLots(); }
                else { alert('Sell failed: ' + r.status + ' ' + await r.text()); }
            } catch (e) { alert('Sell failed: network error'); }
            finally { this.selling = false; }
        },

        fmt$(value) {
            if (value == null) return '-';
            const n = parseFloat(value);
            return isNaN(n) ? '-' : new Intl.NumberFormat('en-US', {
                style: 'currency', currency: 'USD',
                minimumFractionDigits: 0, maximumFractionDigits: 0
            }).format(n);
        },

        fmtPrice(value) {
            if (value == null) return '-';
            const n = parseFloat(value);
            return isNaN(n) ? '-' : new Intl.NumberFormat('en-US', {
                style: 'currency', currency: 'USD',
                minimumFractionDigits: 2, maximumFractionDigits: 2
            }).format(n);
        },

        fmtQty(value) {
            if (value == null) return '-';
            const n = parseFloat(value);
            return isNaN(n) ? '-' : (n % 1 === 0 ? n.toString() : n.toFixed(4));
        }
    };
}
