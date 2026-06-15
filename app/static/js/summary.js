function portfolioApp() {
    const currentYear = new Date().getFullYear();
    const yearsList = [];
    for (let y = currentYear; y >= 2020; y--) {
        yearsList.push(y);
    }

    return {
        selectedYear: window.INITIAL_YEAR || currentYear,
        years: yearsList,
        tickerSearch: '',
        tickerResults: [],
        selectedTicker: null,
        showDropdown: false,
        searching: false,
        adding: false,
        records: [],
        totalPL: 0,
        loading: false,
        searchTimeout: null,

        init() {
            this.syncYearFromURL();
            this.loadSummary();
        },

        syncYearFromURL() {
            const urlParams = new URLSearchParams(window.location.search);
            const urlYear = urlParams.get('year');
            const currentYear = new Date().getFullYear();
            if (urlYear && !isNaN(urlYear)) {
                const parsed = parseInt(urlYear, 10);
                if (this.years.includes(parsed)) {
                    this.selectedYear = parsed;
                    return;
                }
            }
            // Fallback: no year in URL, use current year
            this.selectedYear = currentYear;
        },

        // Called after Alpine boots, on every page load AND bfcache restore
        _restoreFromURL() {
            this.syncYearFromURL();
        },

        async searchTickers() {
            clearTimeout(this.searchTimeout);
            if (this.tickerSearch.length < 1) {
                this.tickerResults = [];
                this.showDropdown = false;
                this.searching = false;
                return;
            }

            this.searching = true;
            this.searchTimeout = setTimeout(async () => {
                try {
                    const response = await fetch(`./api/search-tickers?q=${encodeURIComponent(this.tickerSearch)}`);
                    this.tickerResults = await response.json();
                    this.showDropdown = this.tickerResults.length > 0;
                } catch (error) {
                    console.error('Error searching tickers:', error);
                    this.tickerResults = [];
                } finally {
                    this.searching = false;
                }
            }, 400);
        },

        selectTicker(ticker) {
            this.selectedTicker = ticker;
            this.tickerSearch = ticker.symbol;
            this.showDropdown = false;
            this.tickerResults = [];
        },

        selectFirstResult() {
            if (this.tickerResults.length > 0) {
                this.selectTicker(this.tickerResults[0]);
            }
        },

        async addPortfolio() {
            if (!this.selectedTicker) return;

            this.adding = true;
            try {
                const formData = new FormData();
                formData.append('ticker', this.selectedTicker.symbol);
                formData.append('description', this.selectedTicker.name);

                const response = await fetch('./api/portfolio', {
                    method: 'POST',
                    body: formData
                });

                if (!response.ok) {
                    const err = await response.text();
                    console.error('Failed to add portfolio:', response.status, err);
                    alert('Failed to add ticker: ' + response.status + ' - ' + err);
                    return;
                }

                this.selectedTicker = null;
                this.tickerSearch = '';
                this.loadSummary();
            } catch (error) {
                console.error('Error adding portfolio:', error);
            } finally {
                this.adding = false;
            }
        },

        async loadSummary() {
            // Update URL without page reload
            const url = new URL(window.location);
            url.searchParams.set('year', this.selectedYear);
            window.history.replaceState({}, '', url);
            this.loading = true;
            try {
                const response = await fetch(`./api/portfolio-summary?year=${this.selectedYear}`);
                if (response.ok) {
                    const data = await response.json();
                    this.records = data.records;
                    this.totalPL = data.total_profit_loss;
                }
            } catch (error) {
                console.error('Error loading summary:', error);
            } finally {
                this.loading = false;
            }
        },

        formatCurrency(value) {
            if (value === null || value === undefined) return '-';
            const num = parseFloat(value);
            if (isNaN(num)) return '-';
            return new Intl.NumberFormat('en-US', {
                style: 'currency',
                currency: 'USD',
                minimumFractionDigits: 2
            }).format(num);
        }
    };
}
