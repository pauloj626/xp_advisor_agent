import pandas as pd
from datetime import datetime, timedelta


# ============================================================
# DATE HELPERS
# ============================================================

def parse_brazilian_date(date_str: str) -> datetime | None:
    """Converte datas brasileiras (dd/mm/yyyy) para datetime."""
    if not date_str or not isinstance(date_str, str):
        return None

    clean_date = date_str.split(",")[0].strip()

    try:
        return datetime.strptime(clean_date, "%d/%m/%Y")
    except ValueError:
        return None


def get_reference_date(portfolio_dict: dict) -> datetime:
    """
    Obtém a data-base da carteira.

    Prioridade:
    1. Data explícita no summary, caso exista.
    2. Data de cota mais recente dos fundos.
    3. Data atual como último fallback.
    """
    summary = portfolio_dict.get("summary", {})

    explicit_date = (
        summary.get("reference_date")
        or summary.get("statement_date")
        or summary.get("report_date")
    )

    parsed_explicit_date = parse_brazilian_date(explicit_date)
    if parsed_explicit_date is not None:
        return parsed_explicit_date

    quota_dates = portfolio_dict.get("funds", {}).get("quota_date", [])

    valid_dates = []
    for date_str in quota_dates:
        parsed = parse_brazilian_date(date_str)
        if parsed is not None:
            valid_dates.append(parsed)

    if valid_dates:
        return max(valid_dates)

    return datetime.now()


# ============================================================
# GENERIC HELPERS
# ============================================================

def _safe_float(value, default: float = 0.0) -> float:
    """Converte valores numéricos para float de forma defensiva."""
    try:
        if pd.isna(value):
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _unix_timestamp_to_date(timestamp_value) -> datetime | None:
    """Converte timestamp Unix em segundos ou milissegundos para datetime UTC."""
    try:
        ts = float(timestamp_value)
    except (TypeError, ValueError):
        return None

    if ts > 10_000_000_000:
        ts /= 1000.0

    try:
        return datetime.utcfromtimestamp(ts)
    except (ValueError, OSError, OverflowError):
        return None


# ============================================================
# MARKET PRICE HELPERS
# ============================================================

def get_closest_price(
    historical_prices: list[dict],
    target_date: datetime,
    max_lookback_days: int = 7,
) -> float | None:
    """
    Retorna o fechamento mais recente IGUAL OU ANTERIOR à data-alvo.
    Evita usar preços futuros em relação ao período analisado.
    """
    if not historical_prices or target_date is None:
        return None

    target_day = target_date.date()
    closest_price = None
    min_diff_days = float("inf")

    for daily_data in historical_prices:
        candidate_dt = _unix_timestamp_to_date(daily_data.get("date"))
        if candidate_dt is None:
            continue

        candidate_day = candidate_dt.date()

        if candidate_day > target_day:
            continue

        diff_days = (target_day - candidate_day).days

        if diff_days > max_lookback_days or diff_days >= min_diff_days:
            continue

        close = daily_data.get("close")

        try:
            close = float(close)
        except (TypeError, ValueError):
            continue

        if close > 0:
            closest_price = close
            min_diff_days = diff_days

    return closest_price


def _get_ticker_history(
    ticker: str,
    historical_market_data: list[dict] | None,
) -> list[dict]:
    """Retorna a série histórica correspondente ao ticker."""
    if not historical_market_data:
        return []

    ticker_data = next(
        (
            item
            for item in historical_market_data
            if item.get("symbol") == ticker
        ),
        None,
    )

    if not ticker_data:
        return []

    return ticker_data.get("historicalDataPrice", []) or []


def calculate_equity_real_returns(
    ticker: str,
    historical_market_data: list[dict],
    reference_date: datetime,
    current_price: float,
) -> dict:
    """
    Calcula retornos observados de PREÇO de ações em 1M, 6M e 12M.
    Retorna None quando não existe série suficiente para o período.
    """
    returns = {
        "1M": None,
        "6M": None,
        "12M": None,
    }

    historical_prices = _get_ticker_history(
        ticker,
        historical_market_data,
    )

    if not historical_prices:
        return returns

    end_price = get_closest_price(
        historical_prices,
        reference_date,
    )

    if end_price is None:
        try:
            current_price = float(current_price)
            end_price = current_price if current_price > 0 else None
        except (TypeError, ValueError):
            end_price = None

    if end_price is None or end_price <= 0:
        return returns

    target_dates = {
        "1M": reference_date - timedelta(days=30),
        "6M": reference_date - timedelta(days=180),
        "12M": reference_date - timedelta(days=365),
    }

    for period, target_date in target_dates.items():
        start_price = get_closest_price(
            historical_prices,
            target_date,
        )

        if start_price is not None and start_price > 0:
            returns[period] = (
                (end_price / start_price) - 1
            ) * 100

    return returns


# ============================================================
# CONSTANT-RATE EQUIVALENT RETURNS
# ============================================================

def calculate_equivalent_returns(
    historical_return_pct: float,
    investment_date: datetime,
    reference_date: datetime,
) -> dict:
    """
    Calcula retornos equivalentes de 1M, 6M e 12M assumindo uma taxa
    composta diária constante.

    IMPORTANTE:
    Para Fundos e Renda Fixa, como não há série histórica de valores,
    os retornos de 1M/6M/12M são ESTIMATIVAS equivalentes, não retornos
    observados de mercado.
    """
    if investment_date is None or reference_date is None:
        return {
            "1M": None,
            "6M": None,
            "12M": None,
            "Historical": historical_return_pct,
        }

    days_invested = (reference_date - investment_date).days

    if days_invested <= 0:
        return {
            "1M": None,
            "6M": None,
            "12M": None,
            "Historical": historical_return_pct,
        }

    total_factor = 1 + (historical_return_pct / 100)

    if total_factor <= 0:
        return {
            "1M": None,
            "6M": None,
            "12M": None,
            "Historical": historical_return_pct,
        }

    daily_factor = total_factor ** (1 / days_invested)

    return {
        "1M": ((daily_factor ** 30) - 1) * 100,
        "6M": ((daily_factor ** 180) - 1) * 100,
        "12M": ((daily_factor ** 365) - 1) * 100,
        "Historical": historical_return_pct,
    }


# ============================================================
# RETURN AGGREGATION
# ============================================================

def calculate_weighted_return(
    df: pd.DataFrame,
    return_column: str,
    weight_column: str = "IV",
) -> tuple[float, float]:
    """
    Calcula a rentabilidade ponderada pelo VALOR INVESTIDO.

    Fórmula:

        R_classe =
            Σ(Valor_Investido_i × Retorno_i)
            --------------------------------
                  Σ Valor_Investido_i

    Exemplo:
        Fundo A: R$ 10.000, retorno +10%
        Fundo B: R$  1.000, retorno -20%

        R_classe = (10.000*10 + 1.000*(-20)) / 11.000
                 = +7,27%

    Retorna:
        (rentabilidade_ponderada_pct, cobertura_pct)
    """
    if df.empty:
        return 0.0, 0.0

    if return_column not in df.columns or weight_column not in df.columns:
        return 0.0, 0.0

    weights = pd.to_numeric(
        df[weight_column],
        errors="coerce",
    )

    returns = pd.to_numeric(
        df[return_column],
        errors="coerce",
    )

    total_invested = weights[
        weights.notna() & (weights > 0)
    ].sum()

    if total_invested <= 0:
        return 0.0, 0.0

    valid_mask = (
        weights.notna()
        & (weights > 0)
        & returns.notna()
    )

    valid_weights = weights[valid_mask]
    valid_returns = returns[valid_mask]

    valid_invested = valid_weights.sum()

    if valid_invested <= 0:
        return 0.0, 0.0

    weighted_return_pct = (
        valid_weights * valid_returns
    ).sum() / valid_invested

    coverage_pct = (
        valid_invested / total_invested
    ) * 100

    return weighted_return_pct, coverage_pct


def calculate_consolidated_weighted_return(
    dataframes: list[pd.DataFrame],
    return_column: str,
) -> tuple[float, float]:
    """
    Calcula o retorno consolidado da carteira ponderado pelo valor investido
    (IV) de cada posição.
    """
    total_invested = 0.0
    valid_invested = 0.0
    weighted_sum = 0.0

    for df in dataframes:
        if df.empty or "IV" not in df.columns:
            continue

        weights = pd.to_numeric(
            df["IV"],
            errors="coerce",
        )

        total_invested += weights[
            weights.notna() & (weights > 0)
        ].sum()

        if return_column not in df.columns:
            continue

        returns = pd.to_numeric(
            df[return_column],
            errors="coerce",
        )

        valid_mask = (
            weights.notna()
            & (weights > 0)
            & returns.notna()
        )

        if not valid_mask.any():
            continue

        valid_weights = weights[valid_mask]
        valid_returns = returns[valid_mask]

        valid_invested += valid_weights.sum()

        weighted_sum += (
            valid_weights * valid_returns
        ).sum()

    if valid_invested <= 0:
        return 0.0, 0.0

    weighted_return_pct = (
        weighted_sum / valid_invested
    )

    coverage_pct = (
        valid_invested / total_invested * 100
        if total_invested > 0
        else 0.0
    )

    return weighted_return_pct, coverage_pct


# ============================================================
# OTHER FINANCIAL HELPERS
# ============================================================

def calculate_cagr(
    fv: float,
    iv: float,
    years: float,
) -> float:
    """Calcula o CAGR."""
    if iv <= 0 or years <= 0:
        return 0.0

    return (
        (fv / iv) ** (1 / years) - 1
    ) * 100


# ============================================================
# MAIN KPI CALCULATOR
# ============================================================

def calculate_kpis(
    portfolio_dict: dict,
    market_data: list[dict],
    historical_market_data: list[dict] = None,
) -> dict:
    """
    Consolida a carteira e calcula os KPIs.

    METODOLOGIA:

    AÇÕES
    - Retorno histórico: ΣFV / ΣIV - 1
    - 1M/6M/12M por ativo: preços históricos observados.
    - Retorno da classe: ponderado pelo IV de cada ação.

    FUNDOS
    - IV = invested_value
    - FV = net_value
    - Retorno histórico individual = FV / IV - 1
    - 1M/6M/12M: taxa equivalente constante derivada do retorno histórico.
    - Retorno da classe: ponderado pelo IV de cada fundo.

    RENDA FIXA
    - IV = invested_value
    - FV = position
    - Retorno histórico individual = FV / IV - 1
    - 1M/6M/12M: taxa equivalente constante derivada do retorno histórico.
    - Retorno da classe: ponderado pelo IV de cada ativo.

    CONSOLIDADO
    - Retornos temporais também ponderados pelo IV de cada posição.

    market_data permanece na assinatura para compatibilidade com o restante
    da aplicação, mas não é utilizado para não misturar preço live com a
    fotografia do extrato.
    """
    _ = market_data
    historical_market_data = historical_market_data or []

    df_equities = pd.DataFrame(
        portfolio_dict.get("equities", {})
    )

    df_funds = pd.DataFrame(
        portfolio_dict.get("funds", {})
    )

    df_fixed_income = pd.DataFrame(
        portfolio_dict.get("fixed_income", {})
    )

    reference_date = get_reference_date(
        portfolio_dict
    )

    return_by_class = {
        "Equities": 0.0,
        "Funds": 0.0,
        "Fixed Income": 0.0,
    }

    allocation_by_class = {
        "Equities": 0.0,
        "Funds": 0.0,
        "Fixed Income": 0.0,
    }

    # ========================================================
    # EQUITIES
    # ========================================================

    if not df_equities.empty:
        for col in [
            "average_price",
            "total_qty",
            "position",
            "last_price",
        ]:
            if col in df_equities.columns:
                df_equities[col] = pd.to_numeric(
                    df_equities[col],
                    errors="coerce",
                ).fillna(0.0)

        df_equities["IV"] = (
            df_equities["average_price"]
            * df_equities["total_qty"]
        )

        df_equities["FV"] = (
            df_equities["position"]
        )

        df_equities["Fin_Return"] = (
            df_equities["FV"]
            - df_equities["IV"]
        )

        returns_1m = []
        returns_6m = []
        returns_12m = []

        for _, row in df_equities.iterrows():
            real_returns = calculate_equity_real_returns(
                ticker=row.get("ticker"),
                historical_market_data=historical_market_data,
                reference_date=reference_date,
                current_price=_safe_float(
                    row.get("last_price")
                ),
            )

            returns_1m.append(
                real_returns["1M"]
            )

            returns_6m.append(
                real_returns["6M"]
            )

            returns_12m.append(
                real_returns["12M"]
            )

        df_equities["Return_1M"] = returns_1m
        df_equities["Return_6M"] = returns_6m
        df_equities["Return_12M"] = returns_12m

        equity_iv = df_equities["IV"].sum()
        equity_fv = df_equities["FV"].sum()

        return_by_class["Equities"] = (
            ((equity_fv / equity_iv) - 1) * 100
            if equity_iv > 0
            else 0.0
        )

        allocation_by_class["Equities"] = (
            equity_fv
        )

    # ========================================================
    # FUNDS
    # ========================================================

    if not df_funds.empty:
        for col in [
            "invested_value",
            "net_value",
            "position",
            "profitability_pct",
        ]:
            if col in df_funds.columns:
                df_funds[col] = pd.to_numeric(
                    df_funds[col],
                    errors="coerce",
                ).fillna(0.0)

        df_funds["IV"] = (
            df_funds["invested_value"]
        )

        df_funds["FV"] = (
            df_funds["net_value"]
        )

        df_funds["Fin_Return"] = (
            df_funds["FV"]
            - df_funds["IV"]
        )

        historical_returns = []
        returns_1m = []
        returns_6m = []
        returns_12m = []

        for _, row in df_funds.iterrows():
            iv = _safe_float(
                row.get("IV")
            )

            fv = _safe_float(
                row.get("FV")
            )

            # Mesma base financeira para histórico e equivalentes.
            hist_pct = (
                ((fv / iv) - 1) * 100
                if iv > 0
                else 0.0
            )

            historical_returns.append(
                hist_pct
            )

            inv_date = parse_brazilian_date(
                row.get("investment_date")
            )

            equiv_returns = calculate_equivalent_returns(
                historical_return_pct=hist_pct,
                investment_date=inv_date,
                reference_date=reference_date,
            )

            returns_1m.append(
                equiv_returns["1M"]
            )

            returns_6m.append(
                equiv_returns["6M"]
            )

            returns_12m.append(
                equiv_returns["12M"]
            )

        df_funds["Historical_Return"] = (
            historical_returns
        )

        df_funds["Return_1M"] = returns_1m
        df_funds["Return_6M"] = returns_6m
        df_funds["Return_12M"] = returns_12m

        funds_iv = df_funds["IV"].sum()
        funds_fv = df_funds["FV"].sum()

        # Retorno histórico da classe ponderado implicitamente pelo IV.
        return_by_class["Funds"] = (
            ((funds_fv / funds_iv) - 1) * 100
            if funds_iv > 0
            else 0.0
        )

        allocation_by_class["Funds"] = (
            df_funds["position"].sum()
        )

    # ========================================================
    # FIXED INCOME
    # ========================================================

    if not df_fixed_income.empty:
        for col in [
            "invested_value",
            "position",
        ]:
            if col in df_fixed_income.columns:
                df_fixed_income[col] = pd.to_numeric(
                    df_fixed_income[col],
                    errors="coerce",
                ).fillna(0.0)

        df_fixed_income["IV"] = (
            df_fixed_income["invested_value"]
        )

        df_fixed_income["FV"] = (
            df_fixed_income["position"]
        )

        df_fixed_income["Fin_Return"] = (
            df_fixed_income["FV"]
            - df_fixed_income["IV"]
        )

        historical_returns = []
        returns_1m = []
        returns_6m = []
        returns_12m = []

        for _, row in df_fixed_income.iterrows():
            iv = _safe_float(
                row.get("IV")
            )

            fv = _safe_float(
                row.get("FV")
            )

            hist_pct = (
                ((fv / iv) - 1) * 100
                if iv > 0
                else 0.0
            )

            historical_returns.append(
                hist_pct
            )

            inv_date_str = (
                row.get("application_date")
                or row.get("data_aplicacao")
                or row.get("investment_date")
            )

            inv_date = parse_brazilian_date(
                inv_date_str
            )

            equiv_returns = calculate_equivalent_returns(
                historical_return_pct=hist_pct,
                investment_date=inv_date,
                reference_date=reference_date,
            )

            returns_1m.append(
                equiv_returns["1M"]
            )

            returns_6m.append(
                equiv_returns["6M"]
            )

            returns_12m.append(
                equiv_returns["12M"]
            )

        df_fixed_income["Historical_Return"] = (
            historical_returns
        )

        df_fixed_income["Return_1M"] = returns_1m
        df_fixed_income["Return_6M"] = returns_6m
        df_fixed_income["Return_12M"] = returns_12m

        fixed_iv = df_fixed_income["IV"].sum()
        fixed_fv = df_fixed_income["FV"].sum()

        return_by_class["Fixed Income"] = (
            ((fixed_fv / fixed_iv) - 1) * 100
            if fixed_iv > 0
            else 0.0
        )

        allocation_by_class["Fixed Income"] = (
            fixed_fv
        )

    # ========================================================
    # TEMPORAL RETURNS BY CLASS — WEIGHTED BY IV
    # ========================================================

    temporal_returns_by_class = {}
    temporal_coverage_by_class = {}

    class_data = [
        ("Equities", df_equities),
        ("Funds", df_funds),
        ("Fixed Income", df_fixed_income),
    ]

    for class_name, df in class_data:
        if df.empty:
            temporal_returns_by_class[
                class_name
            ] = {
                "1M": 0.0,
                "6M": 0.0,
                "12M": 0.0,
                "Historical": 0.0,
            }

            temporal_coverage_by_class[
                class_name
            ] = {
                "1M": 0.0,
                "6M": 0.0,
                "12M": 0.0,
            }

            continue

        return_1m, coverage_1m = (
            calculate_weighted_return(
                df,
                "Return_1M",
                "IV",
            )
        )

        return_6m, coverage_6m = (
            calculate_weighted_return(
                df,
                "Return_6M",
                "IV",
            )
        )

        return_12m, coverage_12m = (
            calculate_weighted_return(
                df,
                "Return_12M",
                "IV",
            )
        )

        temporal_returns_by_class[
            class_name
        ] = {
            "1M": round(return_1m, 2),
            "6M": round(return_6m, 2),
            "12M": round(return_12m, 2),
            "Historical": round(
                return_by_class[class_name],
                2,
            ),
        }

        temporal_coverage_by_class[
            class_name
        ] = {
            "1M": round(coverage_1m, 2),
            "6M": round(coverage_6m, 2),
            "12M": round(coverage_12m, 2),
        }

    # ========================================================
    # CONSOLIDATED TEMPORAL RETURNS — ALSO WEIGHTED BY IV
    # ========================================================

    all_dataframes = [
        df_equities,
        df_funds,
        df_fixed_income,
    ]

    return_1m_pct, coverage_1m_pct = (
        calculate_consolidated_weighted_return(
            all_dataframes,
            "Return_1M",
        )
    )

    return_6m_pct, coverage_6m_pct = (
        calculate_consolidated_weighted_return(
            all_dataframes,
            "Return_6M",
        )
    )

    return_12m_pct, coverage_12m_pct = (
        calculate_consolidated_weighted_return(
            all_dataframes,
            "Return_12M",
        )
    )

    # ========================================================
    # HISTORICAL CONSOLIDATED RETURN
    # ========================================================

    cost_basis_total = 0.0
    historical_fv_total = 0.0

    for df in all_dataframes:
        if df.empty:
            continue

        if "IV" in df.columns:
            cost_basis_total += (
                pd.to_numeric(
                    df["IV"],
                    errors="coerce",
                )
                .fillna(0.0)
                .sum()
            )

        if "FV" in df.columns:
            historical_fv_total += (
                pd.to_numeric(
                    df["FV"],
                    errors="coerce",
                )
                .fillna(0.0)
                .sum()
            )

    return_historical_pct = (
        (
            (
                historical_fv_total
                / cost_basis_total
            ) - 1
        ) * 100
        if cost_basis_total > 0
        else 0.0
    )

    # ========================================================
    # SUMMARY / RECONCILIATION
    # ========================================================

    summary = portfolio_dict.get(
        "summary",
        {},
    )

    total_wealth_header = _safe_float(
        summary.get("total_wealth")
    )

    total_invested_header = _safe_float(
        summary.get("total_invested")
    )

    available_balance_header = _safe_float(
        summary.get("available_balance")
    )

    calculated_invested_value = sum(
        allocation_by_class.values()
    )

    calculated_total_wealth = (
        calculated_invested_value
        + available_balance_header
    )

    invested_reconciliation_difference = (
        total_invested_header
        - calculated_invested_value
    )

    wealth_reconciliation_difference = (
        total_wealth_header
        - calculated_total_wealth
    )

    # ========================================================
    # ALLOCATION PERCENTAGES
    # ========================================================

    allocation_pct_by_class = {
        asset_class: (
            (value / total_wealth_header) * 100
            if total_wealth_header > 0
            else 0.0
        )
        for asset_class, value
        in allocation_by_class.items()
    }

    cash_pct = (
        (
            available_balance_header
            / total_wealth_header
        ) * 100
        if total_wealth_header > 0
        else 0.0
    )

    # ========================================================
    # EQUITY POSITION MAP — FOR SWAP SIZING
    # ========================================================

    equity_positions = {}

    if not df_equities.empty:
        for _, row in df_equities.iterrows():
            ticker = row.get("ticker")

            if not ticker:
                continue

            current_value = _safe_float(
                row.get("position")
            )

            weight_pct = (
                (
                    current_value
                    / total_wealth_header
                ) * 100
                if total_wealth_header > 0
                else 0.0
            )

            equity_positions[str(ticker)] = {
                "current_value": round(
                    current_value,
                    2,
                ),

                "weight_pct": round(
                    weight_pct,
                    4,
                ),

                "quantity": round(
                    _safe_float(
                        row.get("total_qty")
                    ),
                    8,
                ),

                "average_price": round(
                    _safe_float(
                        row.get("average_price")
                    ),
                    8,
                ),

                "last_price": round(
                    _safe_float(
                        row.get("last_price")
                    ),
                    8,
                ),
            }

    # ========================================================
    # OUTPUT
    # ========================================================

    return {
        "general_kpis": {
            "client": summary.get(
                "client",
                "N/A",
            ),

            "advisor": summary.get(
                "advisor",
                "N/A",
            ),

            "reference_date": (
                reference_date.strftime(
                    "%d/%m/%Y"
                )
            ),

            "total_wealth": (
                total_wealth_header
            ),

            "total_invested": (
                total_invested_header
                if total_invested_header > 0
                else calculated_invested_value
            ),

            "available_balance": (
                available_balance_header
            ),

            "return_1m_pct": round(
                return_1m_pct,
                2,
            ),

            "return_6m_pct": round(
                return_6m_pct,
                2,
            ),

            "return_12m_pct": round(
                return_12m_pct,
                2,
            ),

            "return_historical_pct": round(
                return_historical_pct,
                2,
            ),

            "period_return_pct": round(
                return_historical_pct,
                2,
            ),
        },

        "return_by_class": {
            key: round(value, 2)
            for key, value
            in return_by_class.items()
        },

        "allocation_by_class": {
            key: round(value, 2)
            for key, value
            in allocation_by_class.items()
        },

        "allocation_pct_by_class": {
            key: round(value, 2)
            for key, value
            in allocation_pct_by_class.items()
        },

        "cash_pct": round(
            cash_pct,
            2,
        ),

        "temporal_returns_by_class": (
            temporal_returns_by_class
        ),

        "temporal_coverage_by_class": (
            temporal_coverage_by_class
        ),

        "temporal_coverage_portfolio": {
            "1M": round(
                coverage_1m_pct,
                2,
            ),

            "6M": round(
                coverage_6m_pct,
                2,
            ),

            "12M": round(
                coverage_12m_pct,
                2,
            ),
        },

        "equity_positions": (
            equity_positions
        ),

        "temporal_return_method": {
            "Equities": (
                "Retorno de preço observado com base em preços "
                "históricos de mercado; não inclui dividendos. "
                "A consolidação é ponderada pelo valor investido."
            ),

            "Funds": (
                "Retorno equivalente estimado a partir do retorno "
                "acumulado individual de cada fundo, assumindo taxa "
                "composta diária constante. A consolidação é ponderada "
                "pelo valor investido em cada fundo."
            ),

            "Fixed Income": (
                "Retorno equivalente estimado a partir do retorno "
                "acumulado individual de cada ativo, assumindo taxa "
                "composta diária constante. A consolidação é ponderada "
                "pelo valor investido em cada ativo."
            ),
        },

        "reconciliation": {
            "calculated_invested_value": round(
                calculated_invested_value,
                2,
            ),

            "header_total_invested": round(
                total_invested_header,
                2,
            ),

            "invested_difference": round(
                invested_reconciliation_difference,
                2,
            ),

            "calculated_total_wealth": round(
                calculated_total_wealth,
                2,
            ),

            "header_total_wealth": round(
                total_wealth_header,
                2,
            ),

            "wealth_difference": round(
                wealth_reconciliation_difference,
                2,
            ),
        },
    }


if __name__ == "__main__":
    # Teste simples da fórmula de ponderação:
    # R$ 10.000 a +10% e R$ 1.000 a -20% => +7,2727%
    test_df = pd.DataFrame(
        {
            "IV": [10_000.0, 1_000.0],
            "Return_1M": [10.0, -20.0],
        }
    )

    test_return, test_coverage = (
        calculate_weighted_return(
            test_df,
            "Return_1M",
        )
    )

    print(
        f"Teste de ponderação: {test_return:.4f}%"
    )

    print(
        f"Cobertura: {test_coverage:.2f}%"
    )
