import yfinance as yf
import requests
from typing import Optional


def search_tickers(query: str, max_results: int = 10) -> list[dict]:
    """Search for tickers matching the query using Yahoo Finance autocomplete API."""
    if not query or len(query) < 1:
        return []

    results = []
    seen = set()

    # Method 1: Yahoo Finance autocomplete API
    try:
        url = f"https://query2.finance.yahoo.com/v1/finance/search"
        params = {
            "q": query,
            "quotesCount": max_results,
            "newsCount": 0,
            "listsCount": 0,
            "enableFuzzyQuery": False,
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        resp = requests.get(url, params=params, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        if "quotes" in data:
            for item in data["quotes"]:
                symbol = item.get("symbol", "")
                quote_type = item.get("quoteType", "")
                if symbol and quote_type == "EQUITY" and symbol not in seen:
                    seen.add(symbol)
                    results.append({
                        "symbol": symbol,
                        "name": item.get("shortname") or item.get("longname") or symbol,
                    })
                if len(results) >= max_results:
                    break
    except Exception as e:
        print(f"Yahoo search API error: {e}")

    # Method 2: Fallback — try direct ticker lookup
    try:
        ticker = yf.Ticker(query.upper())
        info = ticker.info
        if info and info.get("symbol") and info.get("symbol") not in seen:
            results.insert(0, {
                "symbol": info["symbol"],
                "name": info.get("shortName") or info.get("longName") or info["symbol"],
            })
    except Exception:
        pass

    return results[:max_results]


def get_current_price(ticker: str) -> Optional[float]:
    """Get the current price for a ticker using Yahoo Finance quote API."""
    try:
        # Use Yahoo Finance v8 chart API with proper headers
        url = f"https://query2.finance.yahoo.com/v8/finance/chart/{ticker}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
        }
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if "chart" in data and data["chart"]["result"]:
            result = data["chart"]["result"][0]
            meta = result.get("meta", {})
            price = meta.get("regularMarketPrice") or meta.get("currentTradingPeriod", {}).get("pre", {}).get("price")
            if price:
                return float(price)
    except Exception as e:
        print(f"Error getting price for {ticker}: {e}")
    
    # Fallback: try yfinance
    try:
        t = yf.Ticker(ticker)
        info = t.info
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        if price:
            return float(price)
    except Exception:
        pass
    
    return None


def get_ticker_info(ticker: str) -> Optional[dict]:
    """Get basic info for a ticker."""
    try:
        t = yf.Ticker(ticker)
        info = t.info
        return {
            "symbol": info.get("symbol", ticker),
            "name": info.get("shortName") or info.get("longName") or ticker,
            "current_price": info.get("currentPrice") or info.get("regularMarketPrice"),
        }
    except Exception:
        return None
