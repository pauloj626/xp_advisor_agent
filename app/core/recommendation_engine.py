def generate_tactical_recommendations(portfolio: dict, kpis: dict, ideal_allocation: dict, sector_strategy: dict) -> list[dict]:
    """
    Calculates exact mathematical rebalancing needs and aligns assets with AI-defined sector strategies.
    """
    recommendations = []
    
    # 1. Base Variables
    total_wealth = kpis.get("general_kpis", {}).get("total_wealth", 0)
    allocations = kpis.get("allocation_by_class", {})
    
    if total_wealth == 0:
        return recommendations

    # 2. Mathematical Rebalancing Calculation (R$)
    asset_classes = {
        "Equities": ideal_allocation.get("target_equities_pct", 0),
        "Funds": ideal_allocation.get("target_funds_pct", 0),
        "Fixed Income": ideal_allocation.get("target_fixed_income_pct", 0)
    }

    for asset_class, target_pct in asset_classes.items():
        current_val = allocations.get(asset_class, 0)
        current_pct = (current_val / total_wealth) * 100
        target_val = total_wealth * (target_pct / 100)
        delta_val = target_val - current_val
        
        # Only recommend changes if deviation is larger than 3% to avoid micro-transactions
        if abs(current_pct - target_pct) > 3.0:
            action = "BUY" if delta_val > 0 else "SELL"
            recommendations.append({
                "action": action,
                "asset_class": asset_class,
                "reason": f"Current allocation is {current_pct:.1f}% vs Ideal of {target_pct:.1f}%. Action required: {action} R$ {abs(delta_val):,.2f} to realign with risk profile."
            })

    # 3. Micro Analysis: Equities vs. Recommended Sectors
    equities = portfolio.get("equities", {})
    tickers = equities.get("ticker", [])
    returns = equities.get("profitability_pct", [])
    recommended_sectors = sector_strategy.get("recommended_sectors", [])
    
    if recommended_sectors:
        recommendations.append({
            "action": "SECTOR STRATEGY",
            "asset_class": "Equities",
            "reason": f"Based on the risk profile, equity investments should be heavily concentrated in: {', '.join(recommended_sectors)}."
        })

    for i, ticker in enumerate(tickers):
        asset_return = returns[i]
        
        if asset_return < -15.0:
            recommendations.append({
                "action": "REVIEW / SELL",
                "asset_class": ticker,
                "reason": f"Asset {ticker} is dragging performance ({asset_return:.1f}%). Consider selling and rotating capital into the recommended target sectors."
            })
            
    return recommendations