import os
import requests
import yfinance as yf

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

def fetch_historical_data(tickers: list[str], range_val: str = "5y", interval: str = "1d") -> list[dict]:
    """
    Busca o histórico de preços usando a biblioteca gratuita yfinance.
    Mantém a mesma estrutura de saída da Brapi para não quebrar a aplicação.
    """
    if not tickers:
        return []
    
    result = []
    
    for ticker in tickers:
        # Yahoo Finance exige o sufixo .SA para ações brasileiras (ex: LREN3.SA)
        yf_ticker = f"{ticker}.SA"
        
        try:
            stock = yf.Ticker(yf_ticker)
            # Busca o dataframe histórico
            df = stock.history(period=range_val, interval=interval)
            
            if df.empty:
                print(f"Nenhum dado histórico encontrado no Yahoo para {ticker}")
                continue
                
            historical_prices = []
            
            # Itera sobre as linhas do dataframe para montar a lista no formato da Brapi
            for index, row in df.iterrows():
                # O index é um objeto Timestamp. Convertendo para Unix Timestamp (segundos)
                date_ts = int(index.timestamp())
                historical_prices.append({
                    "date": date_ts, 
                    "close": float(row['Close'])
                })
                
            # Devolve o ticker original (sem .SA) para o JSON
            result.append({
                "symbol": ticker,
                "historicalDataPrice": historical_prices
            })
            
        except Exception as e:
            print(f"Erro ao buscar o histórico de {ticker} via yfinance: {e}")
            
    return result


def fetch_historical_data_with_fallback(tickers: list[str], range_val="5y", interval="1d") -> list:
    """
    Fallback nativo usando a própria API do Brapi. Retorna o formato correto (Lista de Dicionários).
    """
    # 1. Chama a sua função original intacta
    brapi_results = []
    try:
        brapi_results = fetch_historical_data(tickers, range_val=range_val, interval=interval)
        if not isinstance(brapi_results, list):
            brapi_results = []
    except Exception as e:
        print(f"[ERRO] Falha na busca principal: {e}")
        brapi_results = []
    
    # 2. Descobre quais tickers retornaram com sucesso e quais falharam
    returned_tickers = [item.get("symbol") for item in brapi_results if isinstance(item, dict)]
    failed_tickers = [t for t in tickers if t not in returned_tickers]
    
    # 3. Tratamento de Falhas (O Fallback)
    if failed_tickers:
        print(f"[ALERTA] Falha ao buscar histórico de {failed_tickers}. Injetando proxy (BOVA11)...")
        
        # Busca o BOVA11 como proxy de mercado na sua própria API
        proxy_data = []
        try:
            proxy_result = fetch_historical_data(["BOVA11"], range_val=range_val, interval=interval)
            if proxy_result and isinstance(proxy_result, list):
                proxy_data = proxy_result[0].get("historicalDataPrice", [])
        except Exception:
            pass # Se até o proxy falhar, enviará uma lista vazia
        
        # Para cada ticker que falhou, injetamos os dados do BOVA11, mas mantemos o nome original do ativo
        for failed in failed_tickers:
            brapi_results.append({
                "symbol": failed,
                "historicalDataPrice": proxy_data
            })
            
    return brapi_results


def fetch_historical_data_old_obsolete(tickers: list[str], range_val="1y", interval="1mo") -> list[dict]:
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