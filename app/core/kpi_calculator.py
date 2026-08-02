import pandas as pd
import numpy as np
from datetime import datetime

def calculate_cagr(fv: float, iv: float, years: float) -> float:
    """Calculates the Compound Annual Growth Rate (CAGR)."""
    if iv <= 0 or years <= 0:
        return 0.0
    return ((fv / iv) ** (1 / years) - 1) * 100

def calculate_kpis(portfolio_dict: dict, market_data: list[dict]) -> dict:
    """Consolidates portfolio data and calculates KPIs focused on the investment period."""
    
    df_equities = pd.DataFrame(portfolio_dict.get("equities", {}))
    df_funds = pd.DataFrame(portfolio_dict.get("funds", {}))
    df_fixed_income = pd.DataFrame(portfolio_dict.get("fixed_income", {}))
    
    return_by_class = {"Equities": 0.0, "Funds": 0.0, "Fixed Income": 0.0}
    allocation_by_class = {"Equities": 0.0, "Funds": 0.0, "Fixed Income": 0.0}
    
    iv_total = 0.0
    total_financial_return = 0.0
    
    # --- Profitability and Allocation by Class ---
    
    # Equities: IV (Initial Value) = average_price * total_qty
    if not df_equities.empty:
        df_equities['IV'] = df_equities['average_price'] * df_equities['total_qty']
        df_equities['FV'] = df_equities['position']
        df_equities['Fin_Return'] = df_equities['FV'] - df_equities['IV']
        return_by_class["Equities"] = (df_equities['Fin_Return'].sum() / df_equities['IV'].sum()) * 100 if df_equities['IV'].sum() > 0 else 0
        allocation_by_class["Equities"] = df_equities['position'].sum()
        iv_total += df_equities['IV'].sum()
        total_financial_return += df_equities['Fin_Return'].sum()
        
    # Funds: IV = invested_value
    if not df_funds.empty:
        df_funds['IV'] = df_funds['invested_value']
        df_funds['FV'] = df_funds['net_value']
        df_funds['Fin_Return'] = df_funds['FV'] - df_funds['IV']
        return_by_class["Funds"] = (df_funds['Fin_Return'].sum() / df_funds['IV'].sum()) * 100 if df_funds['IV'].sum() > 0 else 0
        allocation_by_class["Funds"] = df_funds['position'].sum()
        iv_total += df_funds['IV'].sum()
        total_financial_return += df_funds['Fin_Return'].sum()
        
    # Fixed Income: IV = invested_value
    if not df_fixed_income.empty:
        df_fixed_income['IV'] = df_fixed_income['invested_value']
        df_fixed_income['FV'] = df_fixed_income['position']
        df_fixed_income['Fin_Return'] = df_fixed_income['FV'] - df_fixed_income['IV']
        return_by_class["Fixed Income"] = (df_fixed_income['Fin_Return'].sum() / df_fixed_income['IV'].sum()) * 100 if df_fixed_income['IV'].sum() > 0 else 0
        allocation_by_class["Fixed Income"] = df_fixed_income['position'].sum()
        iv_total += df_fixed_income['IV'].sum()
        total_financial_return += df_fixed_income['Fin_Return'].sum()

    # Absolute return calculation for the period
    consolidated_return_pct = (total_financial_return / iv_total) * 100 if iv_total > 0 else 0

    return {
        "general_kpis": {
            "client": portfolio_dict.get("summary", {}).get("client", "N/A"),
            "advisor": portfolio_dict.get("summary", {}).get("advisor", "N/A"),
            "total_wealth": portfolio_dict.get("summary", {}).get("total_wealth", 0.0),
            "total_invested": portfolio_dict.get("summary", {}).get("total_invested", iv_total),
            "available_balance": portfolio_dict.get("summary", {}).get("available_balance", 0.0),
            "period_return_pct": round(consolidated_return_pct, 2),
        },
        "return_by_class": {k: round(v, 2) for k, v in return_by_class.items()},
        "allocation_by_class": {k: round(v, 2) for k, v in allocation_by_class.items()}
    }