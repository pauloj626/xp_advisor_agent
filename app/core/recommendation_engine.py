def generate_tactical_recommendations(portfolio: dict, kpis: dict, ideal_allocation: dict, sector_strategy: dict, alternative_strategy: dict) -> list[dict]:
    """
    Calculates exact mathematical rebalancing needs and aligns assets with AI-defined sector strategies.
    Injects highly realistic commercial product recommendations and specific stock-picking signals.
    """
    recommendations = []
    
    # 1. Base Variables
    total_wealth = kpis.get("general_kpis", {}).get("total_wealth", 0)
    allocations = kpis.get("allocation_by_class", {})
    
    if total_wealth == 0:
        return recommendations

    # 2. Extract AI Curated Data
    recommended_sectors = sector_strategy.get("recommended_sectors", [])
    recommended_stocks = sector_strategy.get("recommended_stocks", [])
    recommended_tickers = [
        stock.get("ticker")
        for stock in recommended_stocks
        if stock.get("ticker")
    ]

    stock_by_ticker = {
        stock.get("ticker"): stock
        for stock in recommended_stocks
        if stock.get("ticker")
    }

    # Formata a lista de tickers para o texto
    #ticker_str = ", ".join(recommended_tickers) if recommended_tickers else "high-conviction assets in the recommended sectors"
    ticker_str = ", ".join(recommended_tickers)

    # 3. Mathematical Rebalancing Calculation (R$) & Conciliação Financeira
    asset_classes = {
        "Equities": ideal_allocation.get("target_equities_pct", 0),
        "Funds": ideal_allocation.get("target_funds_pct", 0),
        "Fixed Income": ideal_allocation.get("target_fixed_income_pct", 0)
    }

    TOLERANCE_PCT = 3.0
    available_balance = kpis.get("general_kpis", {}).get("available_balance", 0)
    
    raw_sells = []
    raw_buys = []

    # Passo A: Identificar quem está fora da banda e calcular as necessidades teóricas
    for asset_class, target_pct in asset_classes.items():
        current_val = allocations.get(asset_class, 0)
        current_pct = (current_val / total_wealth) * 100
        target_val = total_wealth * (target_pct / 100)
        delta_val = target_val - current_val
        
        if abs(current_pct - target_pct) > TOLERANCE_PCT:
            if delta_val < 0:
                raw_sells.append({"class": asset_class, "value": abs(delta_val), "current_pct": current_pct, "target_pct": target_pct})
            else:
                raw_buys.append({"class": asset_class, "value": delta_val, "current_pct": current_pct, "target_pct": target_pct})
        else:
            # Ativo dentro da tolerância - enviamos um sinal de HOLD para a IA
            recommendations.append({
                "action": "HOLD",
                "asset_class": asset_class,
                "reason": f"Alocação atual ({current_pct:.1f}%) está dentro da banda de tolerância de ±{TOLERANCE_PCT}% em relação ao alvo ({target_pct:.1f}%). Nenhum custo operacional será gerado."
            })

    # Passo B: Conciliação Financeira (Funding vs Necessidade)
    total_sell_value = sum([item["value"] for item in raw_sells])
    total_buy_value = sum([item["value"] for item in raw_buys])
    
    # Registra as ordens de VENDA definitivas
    for sell in raw_sells:
        recommendations.append({
            "action": "SELL",
            "asset_class": sell["class"],
            "reason": f"Vender R$ {sell['value']:,.2f} para enquadrar no alvo tático."
        })

    # Calcula o uso do caixa dividindo entre Necessidade Estrutural e Varredura
    cash_for_rebalance = 0
    delta_needed = total_buy_value - total_sell_value
    
    if delta_needed > 0 and available_balance > 0:
        cash_for_rebalance = min(available_balance, delta_needed)
        
    # O saldo que sobrar (ou o total, se a carteira já estiver no alvo) será varrido para Renda Fixa
    excess_cash = available_balance - cash_for_rebalance

    if available_balance > 0:
        recommendations.append({
            "action": "USE_CASH",
            "asset_class": "Saldo Disponível",
            "reason": f"Utilizar a totalidade do Saldo Disponível (R$ {available_balance:,.2f}) para zerar ociosidade."
        })

    # Passo C: Rateio das COMPRAS (Ajustando a realidade do Funding e aplicando a Varredura)
    funding_to_deploy = total_sell_value + cash_for_rebalance

    for buy in raw_buys:
        # Fator de proporção: se falta dinheiro, corta a compra proporcionalmente
        adjustment_factor = (funding_to_deploy / total_buy_value) if total_buy_value > 0 else 0
        executable_buy = buy["value"] * adjustment_factor
        
        # Se a classe for Renda Fixa, somamos o excesso de caixa (Varredura) nela
        if buy["class"] == "Fixed Income":
            executable_buy += excess_cash
            excess_cash = 0  # Zera a variável para não criar ordem duplicada abaixo
            
        reason = f"Comprar R$ {executable_buy:,.2f}."
        
        if buy["class"] == "Fixed Income":
            reason += " Sugestão: CDB liquidez diária (~100% CDI) ou LCA/LCI isenta."
        elif buy["class"] == "Equities":
            reason += f" Foco nos ativos selecionados: {ticker_str}."
            
        recommendations.append({
            "action": "BUY",
            "asset_class": buy["class"],
            "reason": reason
        })

    # Se a Renda Fixa NÃO estava na lista de compras (pois estava dentro da tolerância de 3%),
    # mas ainda temos excesso de caixa, criamos um sinal de BUY exclusivo para varrer esse caixa.
    if excess_cash > 0:
        recommendations.append({
            "action": "BUY",
            "asset_class": "Fixed Income",
            "reason": f"Comprar R$ {excess_cash:,.2f} (Varredura de Caixa Ocioso). Sugestão: CDB liquidez diária (~100% CDI) ou LCA/LCI isenta."
        })

    # 4. Micro Analysis: Equities Sector Strategy & Swap Execution
    target_equities_pct = ideal_allocation.get("target_equities_pct", 0)
    current_eq_tickers = portfolio.get("equities", {}).get("ticker", [])

    # ========================================================
    # TRAVA DE SUITABILITY: CLIENTE CONSERVADOR (0% AÇÕES)
    # ========================================================
    if target_equities_pct == 0:
        if current_eq_tickers:
            recommendations.append({
                "action": "SELL",
                "asset_class": "Equities",
                "reason": "Vender posição integral em ações. O perfil de risco atual do cliente (Conservador) exige 0% de exposição em renda variável para preservação de capital."
            })
            
    # ========================================================
    # LÓGICA NORMAL: CLIENTES MODERADOS/ARROJADOS
    # ========================================================
    else:
        if recommended_sectors:
            recommendations.append({
                "action": "SECTOR STRATEGY",
                "asset_class": "Equities",
                "reason": f"Based on the current macroeconomic scenario and risk tolerance, equity investments should be heavily concentrated in: {', '.join(recommended_sectors)}."
            })

        for stock in recommended_stocks:
            ticker = stock.get("ticker")
            company_name = stock.get("company_name", "")
            sector = stock.get("sector", "")
            action = stock.get("action", "BUY")

            replaces_ticker = stock.get("replaces_ticker")
            investment_thesis = stock.get("investment_thesis", "")
            swap_rationale = stock.get("swap_rationale", "")
            key_risks = stock.get("key_risks", "")

            # Segurança: não cria recomendação sem ticker
            if not ticker:
                continue

            # --------------------------------------------------------
            # SWAP (Mantendo sua estrutura intacta!)
            # --------------------------------------------------------
            if action == "SWAP" and replaces_ticker:
                # 1. Encontra o valor em R$ e o peso da posição atual a ser vendida
                replaces_val = 0.0
                eq_tickers = portfolio.get("equities", {}).get("ticker", [])
                eq_positions = portfolio.get("equities", {}).get("position", [])
                
                if replaces_ticker in eq_tickers:
                    idx = eq_tickers.index(replaces_ticker)
                    replaces_val = eq_positions[idx]
                    
                current_weight = (replaces_val / total_wealth) * 100 if total_wealth > 0 else 0
                
                # 2. Formata as fontes coletadas pelo Parser
                sources_list = stock.get("sources", [])
                sources_text = "; ".join([f"{s.get('source_name')} ({s.get('source_date')})" for s in sources_list])
                if not sources_text:
                    sources_text = "Dados extraídos via Web Search."

                reason = (
                    f"SWAP ORDER: {replaces_ticker} ➔ {ticker}\n"
                    f"- Vender: R$ {replaces_val:,.2f} de {replaces_ticker}\n"
                    f"- Comprar: R$ {replaces_val:,.2f} de {ticker}\n"
                    f"- Peso alvo: {current_weight:.2f}%\n"
                    f"Tese: {investment_thesis}\n"
                    f"Motivo da troca: {swap_rationale}\n"
                    f"Riscos principais: {key_risks}\n"
                    f"Fontes: {sources_text}"
                )

                recommendations.append({
                    "action": "SWAP",
                    "asset_class": "Equities",
                    "ticker": ticker,
                    "replaces_ticker": replaces_ticker,
                    "sector": sector,
                    "reason": reason,
                    # Enviando dados estruturados para a IA desenhar a tabela depois
                    "financial_data": {
                        "sell_value": replaces_val,
                        "weight": current_weight,
                        "thesis": investment_thesis,
                        "risks": key_risks,
                        "sources": sources_text
                    }
                })

            # --------------------------------------------------------
            # BUY
            # --------------------------------------------------------
            else:
                reason = (
                    f"Recommended BUY: {ticker} ({company_name}). "
                    f"Sector: {sector}. "
                    f"Investment thesis: {investment_thesis}. "
                    f"Main risks: {key_risks}."
                )

                recommendations.append({
                    "action": "BUY",
                    "asset_class": "Equities",
                    "ticker": ticker,
                    "sector": sector,
                    "reason": reason
                })

    # 5. DIVERSIFICATION & ALTERNATIVE ASSETS (New Module)
    alt_fiis = alternative_strategy.get("recommended_fiis", ["KNCR11", "HGLG11"])
    alt_etfs = alternative_strategy.get("recommended_etfs", ["IVVB11"])
    alt_bdrs = alternative_strategy.get("recommended_bdrs", ["AAPL34"])
    crypto_limit = alternative_strategy.get("alternative_exposure_pct", 0.0)

    # CORREÇÃO: Buscamos os tickers direto do dicionário do portfólio para evitar erro de variável não declarada
    current_tickers = portfolio.get("equities", {}).get("ticker", [])
    
    # Verifica se existe algum BDR (final 34) ou ETF/FII (final 11) na carteira atual
    has_offshore_exposure = any("34" in t or "11" in t for t in current_tickers)
    
    if not has_offshore_exposure:
        recommendations.append({
            "action": "DIVERSIFY",
            "asset_class": "ETFs & BDRs (Offshore Exposure)",
            "reason": f"Portfolio currently lacks dollar-linked diversification. Recommended action: Allocate capital into ETFs like {', '.join(alt_etfs)} for S&P 500 exposure, or BDRs such as {', '.join(alt_bdrs)}. Mechanics: Invest directly via the broker's home broker using the ticker."
        })

    recommendations.append({
        "action": "YIELD GENERATION",
        "asset_class": "Fundos Imobiliários (FIIs)",
        "reason": f"To generate tax-exempt monthly passive income, consider starting a position in Real Estate Funds. Recommended tickers: {', '.join(alt_fiis)} (mixing brick and paper strategies). Mechanics: Acquired via home broker, generating monthly dividends directly into the account."
    })

    if crypto_limit > 0.0:
        recommendations.append({
            "action": "HEDGE / HIGH RISK",
            "asset_class": "Criptoativos & Ouro",
            "reason": f"Risk profile allows up to {crypto_limit}% exposure in descorrelated alternative assets. Recommended action: Consider ETFs like HASH11 (Crypto) or QBTC11 (Bitcoin), or OZ1D (Gold) for extreme tail-risk hedging. Mechanics: Traded via home broker (ETFs) or direct crypto exchanges. WARNING: High volatility. Capital strictly limited to the {crypto_limit}% cap."
        })
            
    return recommendations