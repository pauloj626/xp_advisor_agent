import os
import requests

def fetch_market_data(tickers: list[str]) -> list[dict]:
    """Fetches current quotes from Brapi."""
    token = os.getenv("BRAPI_TOKEN")
    if not tickers:
        return []
        
    tickers_str = ",".join(tickers)
    url = f"https://brapi.dev/api/quote/{tickers_str}"
    
    params = {"token": token}
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json().get("results", [])
    except Exception as e:
        print(f"Error fetching data from Brapi: {e}")
        return []

def fetch_historical_data(tickers: list[str], range_val="1y", interval="1mo") -> list[dict]:
    """Fetches the time series (price history) of the assets from Brapi."""
    token = os.getenv("BRAPI_TOKEN")
    if not tickers:
        return []
        
    tickers_str = ",".join(tickers)
    url = f"https://brapi.dev/api/quote/{tickers_str}"
    
    params = {
        "token": token,
        "range": range_val,
        "interval": interval,
        "fundamental": "false",
        "dividends": "false"
    }
    
    try:
        response = requests.get(url, params=params)
        response.raise_for_status()
        return response.json().get("results", [])
    except Exception as e:
        print(f"Error fetching history from Brapi: {e}")
        return []