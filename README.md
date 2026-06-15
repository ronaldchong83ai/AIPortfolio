# Portfolio Tracker

A web application where users can login using their Telegram ID to track their stock portfolio.

## Features

- **Telegram Authentication**: Login using your Telegram ID
- **Ticker Search**: Autocomplete dropdown that searches Yahoo Finance for tickers
- **Portfolio Summary**: View all your holdings with calculated P&L per year
- **Portfolio Details**: Add/edit buy and sell transactions with quantity, price, and date
- **Year Filter**: Filter portfolio records by year
- **Real-time Prices**: Current prices pulled from Yahoo Finance for P&L calculations
- **Total P&L Display**: Shows total profit/loss for the selected year

## Tech Stack

- **Backend**: FastAPI (Python)
- **Database**: SQLite with SQLAlchemy ORM
- **Frontend**: HTMX + Alpine.js + Tailwind CSS
- **Market Data**: Yahoo Finance (yfinance)

## Setup

1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Start the server:
   ```
   python main.py
   ```
   Or double-click `start.bat` on Windows.

3. Open http://localhost:8000 in your browser

## Usage

1. **Login**: Enter your Telegram ID on the login page
2. **Add Tickers**: Use the autocomplete search to find and add tickers from Yahoo Finance
3. **View Summary**: See your portfolio with quantity, invested amount, and P&L for the selected year
4. **See Details**: Click "See Details" on any ticker to add/edit buy/sell transactions
5. **Filter by Year**: Use the year dropdown to view portfolio performance for different years

## Project Structure

```
Portfolio/
├── main.py                 # FastAPI application entry point
├── requirements.txt        # Python dependencies
├── start.bat              # Windows startup script
├── app/
│   ├── __init__.py
│   ├── models.py          # Database models (User, Portfolio, Transaction)
│   ├── auth.py            # Session-based authentication
│   ├── yahoo_finance.py   # Yahoo Finance API integration
│   ├── templates/
│   │   ├── login.html     # Login page
│   │   ├── summary.html   # Portfolio summary page
│   │   └── portfolio_detail.html  # Portfolio details page
│   ├── static/
│   │   └── js/
│   │       ├── summary.js        # Summary page Alpine.js logic
│   │       └── portfolio_detail.js  # Detail page Alpine.js logic
│   └── routes/
│       ├── __init__.py
│       ├── pages.py       # Page routes (HTML)
│       └── api.py         # API routes (JSON)
└── portfolio.db           # SQLite database (auto-created)
```
