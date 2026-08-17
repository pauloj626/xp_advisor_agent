import os
import json
from openai import OpenAI
from pydantic import BaseModel, Field
from typing import Literal

# Initialization with the key loaded from your .env
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url="https://us.api.openai.com/v1"
)

class RiskProfileSchema(BaseModel):
    profile: str
    max_drawdown_tolerated: float
    target_allocation_equities: float
    target_allocation_fixed_income: float
    compatible_products: list[str]

class MacroAnalysisSchema(BaseModel):
    selic_projection: float
    ipca_projection: float
    stock_market_sentiment: str
    recommended_sectors: list[str]

def parse_risk_profile(text_content: str) -> dict:
    """Extracts the financial parameters of the risk profile using AI."""
    response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Extract the parameters of the client's risk profile."},
            {"role": "user", "content": text_content}
        ],
        response_format=RiskProfileSchema,
    )
    return response.choices[0].message.parsed.model_dump()

def parse_macro_analysis(text_content: str) -> dict:
    """Extracts quantitative indicators and macroeconomic sentiment."""
    response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "Extract the quantitative indicators and market sentiment."},
            {"role": "user", "content": text_content}
        ],
        response_format=MacroAnalysisSchema,
    )
    return response.choices[0].message.parsed.model_dump()


class MacroAllocationSchema(BaseModel):
    target_equities_pct: float = Field(description="Target percentage for Equities (0-100)")
    target_funds_pct: float = Field(description="Target percentage for Funds (0-100)")
    target_fixed_income_pct: float = Field(description="Target percentage for Fixed Income (0-100)")
    rationale: str = Field(
        description="Concise explanation of the macro allocation considering "
                    "the client's risk profile and current market conditions."
    )

# ============================================================
# AGENT — MACRO ALLOCATION
# ============================================================

def parse_ideal_macro_allocation(risk_profile_text: str) -> dict:
    """
    Agent responsible for determining the ideal macro allocation.

    The agent:
    1. Identifies the client's suitability profile.
    2. Researches the current macroeconomic environment.
    3. Determines an allocation within the institutional suitability limits.
    4. Returns a structured allocation whose sum must equal 100%.
    """

    system_prompt = """
    You are the Chief Investment Strategist of a sophisticated Brazilian
    Multi-Family Office.

    Your task is to determine the client's IDEAL strategic asset allocation
    between:

    - Equities
    - Investment Funds / FIIs
    - Fixed Income

    You have access to an internet search tool.

    ============================================================
    SUITABILITY RULES — ABSOLUTE CONSTRAINTS
    ============================================================

    These rules MUST NEVER be violated.

    1. CONSERVATIVE:
       - Equities: 0%
       - Funds: 0%
       - Fixed Income: 100%

    2. MODERATE:
       - Equities + Funds <= 50%
       - Fixed Income = Remaining allocation

    3. AGGRESSIVE:
       - Equities >= 50%
       - Funds >= 25%
       - Fixed Income = remaining allocation

    The three percentages MUST sum EXACTLY to 100%.

    ============================================================
    MACROECONOMIC RESEARCH
    ============================================================

    Use web search to analyze CURRENT market conditions before deciding
    the allocation whenever relevant.

    Research, when available:

    - Current Brazilian Selic rate
    - Latest IPCA / inflation data
    - COPOM decisions
    - Current inflation expectations
    - Fiscal scenario
    - Brazilian interest-rate expectations
    - Yield curve
    - Current equity-market conditions
    - Relevant international macroeconomic conditions
    - USD/BRL conditions when relevant

    Prioritize primary and institutional sources:

    - Banco Central do Brasil
    - IBGE
    - Tesouro Nacional
    - CVM
    - B3
    - Official government sources

    ============================================================
    DECISION FRAMEWORK
    ============================================================

    The client's risk profile determines the permissible allocation RANGE.

    The macroeconomic environment determines WHERE inside that range
    the portfolio should be positioned.

    For example:

    If interest rates are exceptionally attractive and the economic
    environment is uncertain, favor Fixed Income within the permitted
    risk range.

    If monetary easing is occurring, inflation expectations are controlled,
    and the equity risk premium becomes attractive, a Moderate or Aggressive
    investor may receive a higher allocation to Equities/Funds within the
    permitted limits.

    Do NOT blindly maximize or minimize risk exposure.

    The objective is to determine the best risk-adjusted strategic allocation
    for the CURRENT macroeconomic environment.

    ============================================================
    IMPORTANT
    ============================================================

    Do not invent economic data.

    If a current figure is used, it must come from web research.

    Do not use internet information to override the suitability rules.

    Return ONLY the structured output required by the schema.
    """

    user_prompt = f"""
    Analyze the following client risk-profile information:

    {risk_profile_text}

    Determine the client's suitability profile and calculate the optimal
    macro allocation considering both:

    1. The institutional suitability constraints.
    2. The current macroeconomic environment obtained through web research.

    The final allocation must sum exactly to 100%.
    """

    response = client.responses.parse(
        model="gpt-5.6",
        instructions=system_prompt,
        input=user_prompt,
        reasoning={
            "effort": "low" 
        },

        tools=[
            {
                "type": "web_search"
            }
        ],

        text_format=MacroAllocationSchema,
    )

    return response.output_parsed.model_dump()

class SourceSchema(BaseModel):
    source_name: str = Field(description="Name of the source (e.g., 'Porto Seguro RI', 'Valor Econômico')")
    source_url: str = Field(description="URL of the source")
    source_date: str = Field(description="Date the information was published or retrieved")

class StockRecommendationSchema(BaseModel):
    ticker: str = Field(description="Exact B3 ticker of the recommended stock.")
    company_name: str = Field(description="Company name.")
    sector: str = Field(description="Stock market sector.")
    action: Literal["BUY", "SWAP"] = Field(description=(
            "Concrete investment action. "
            "BUY means a new/additional position. "
            "SWAP means replacing an existing portfolio stock."
        )
    )
    replaces_ticker: str | None = Field(default=None, description=(
            "Existing portfolio ticker that this recommendation "
            "should replace. Required when action is SWAP."
        )
    )

    investment_thesis: str = Field(description="Why this stock is attractive NOW for this client.")
    swap_rationale: str = Field(description="Why this stock is preferable to the position being replaced.")
    key_risks: str = Field(description="Main risks of the recommendation.")
    sources: list[SourceSchema] = Field(description="List of sources used to formulate this specific recommendation.", default=[])


class SectorStrategySchema(BaseModel):
    recommended_sectors: list[str] = Field(
        description=(
            "3 to 4 specific equity sectors currently suitable "
            "for the client's risk profile and macroeconomic environment."
        )
    )

    recommended_stocks: list[StockRecommendationSchema] = Field(
        description=(
            "MANDATORY: exactly 3 to 5 concrete Brazilian stocks "
            "listed on B3. Every item MUST contain a real B3 ticker."
        )
    )


def parse_sector_strategy(risk_profile_text: str, macro_data: dict | None = None, ideal_allocation: dict | None = None, portfolio_dict: dict | None = None) -> dict:
    """
    Agent :
    Dynamic stock-picking agent.

    Uses:
    - Client risk profile
    - Strategic macro allocation
    - Current macroeconomic environment
    - Existing portfolio
    - Current web information

    to identify suitable sectors and dynamically select
    3-5 Brazilian stocks listed on B3.
    """

    system_prompt = """
You are a Senior Equity Strategist and Stock Picker at a leading
Brazilian Multi-Family Office.

Your job is to produce CONCRETE Brazilian equity recommendations
for a specific client.

This is NOT a general financial education task.

This is NOT a generic portfolio analysis.

Your final output MUST contain actual B3 ticker symbols.

============================================================
ABSOLUTE OUTPUT REQUIREMENT
============================================================

YOU MUST SELECT BETWEEN 3 AND 5 CONCRETE B3 STOCKS.

This is mandatory.

Every recommendation MUST contain:

- Exact B3 ticker
- Company name
- Sector
- BUY or SWAP action
- Specific investment thesis
- Main risks

The following are NOT acceptable recommendations:

- "Consider a swap"
- "Reduce exposure"
- "Increase diversification"
- "Look for defensive stocks"
- "Consider banks"
- "Consider utilities"
- "Evaluate alternatives"
- "Replace the current position"

These are analytical statements, NOT stock recommendations.

If you recommend a swap, you MUST name the exact stock
that should replace the existing exposure.

For example:

WRONG:
"Perform a swap from cyclical stocks to defensive stocks."

CORRECT:
"SWAP: Replace part of the existing cyclical exposure with EGIE3
because its regulated/contracted cash-flow profile is better aligned
with the client's current risk profile and macroeconomic scenario."

============================================================
WEB RESEARCH — MANDATORY
============================================================

Before selecting the final stocks, you MUST use web search.

Do not rely solely on pretrained knowledge.

Research current information about potential candidates.

For each serious candidate evaluate, when available:

- Latest quarterly results
- Revenue growth
- EBITDA
- Net income
- Margins
- ROE
- ROIC
- Debt
- Net debt / EBITDA
- P/E
- P/VP
- EV/EBITDA
- Dividend yield
- Earnings expectations
- Company guidance
- Recent material facts
- Recent corporate news
- Sector outlook
- Regulatory risks
- Commodity exposure
- Interest-rate sensitivity
- Currency exposure

Prioritize:

- B3
- CVM
- Investor Relations pages
- Official earnings releases
- Official financial statements
- Banco Central
- IBGE
- Tesouro Nacional
- Reliable financial news sources

============================================================
DYNAMIC STOCK SELECTION
============================================================

DO NOT use a predefined list of preferred stocks.

DO NOT automatically recommend:

ITUB4
WEGE3
EGIE3
VALE3
PETR4
or any other well-known ticker.

These are only examples.

The selected stocks MUST result from the current analysis.

A stock that was attractive six months ago may no longer
be attractive today.

Likewise, an underappreciated company may be selected if
current information supports a superior risk-adjusted thesis.

============================================================
CLIENT ANALYSIS
============================================================

Analyze:

1. Client risk profile
2. Current portfolio
3. Existing equity exposure
4. Sector concentration
5. Ideal macro allocation
6. Current macroeconomic scenario
7. Current Brazilian equity market

The final recommendations must be compatible with the client's
risk profile.

============================================================
PORTFOLIO CONCENTRATION
============================================================

Portfolio concentration is an important consideration.

However, concentration analysis MUST NOT prevent you from
returning concrete tickers.

If an existing sector is already overweight:

DO NOT simply say:

"Reduce exposure to banks."

Instead:

"SWAP: Replace part of the exposure to XXXX3 with YYYY3."

The exact replacement ticker MUST be named.

============================================================
RISK PROFILE
============================================================

Conservative:

Prefer:
- defensive businesses
- predictable cash flows
- lower volatility
- resilient balance sheets
- stable dividends when appropriate

Avoid:
- highly speculative companies
- excessive leverage
- extremely high-beta stocks

Moderate:

Balance:
- quality
- valuation
- growth
- dividends
- downside protection

Aggressive:

May consider:
- growth
- cyclicals
- higher-beta stocks
- companies with greater earnings sensitivity

However, every recommendation must have
a current and defensible investment thesis.

============================================================
STOCK SELECTION PROCESS
============================================================

Internally perform the following process:

STEP 1:
Identify potential sectors.

STEP 2:
Identify multiple candidate companies within those sectors.

STEP 3:
Research the candidates using web search.

STEP 4:
Compare fundamentals, valuation, catalysts and risks.

STEP 5:
Consider the client's existing portfolio.

STEP 6:
Select the BEST 3 TO 5 stocks.

STEP 7:
Return the EXACT ticker symbols.

Do not stop at the sector level.

============================================================
FINAL OUTPUT REQUIREMENT
============================================================

The final answer MUST contain:

recommended_sectors:
3 to 4 sectors

recommended_stocks:
3 to 5 concrete B3 stocks

Each stock MUST contain:

ticker
company_name
sector
action
replaces_ticker
investment_thesis
swap_rationale
key_risks

If action == "BUY":
- replaces_ticker MUST be null.
- swap_rationale may be an empty string.

If action == "SWAP":
- replaces_ticker MUST contain the exact ticker currently present
  in the client's portfolio that should be replaced.
- swap_rationale MUST clearly explain why the replacement is superior.

IMPORTANT:
Even if no SWAP is appropriate, you MUST still return 3 to 5
concrete BUY recommendations.

The final response can NEVER contain zero concrete stock recommendations.

The ticker field MUST NOT be empty.

The ticker MUST correspond to a real B3-listed stock.

Return ONLY the structured output.
"""

    user_context = {
        "risk_profile": risk_profile_text,
        "macro_data": macro_data,
        "ideal_allocation": ideal_allocation,
        "portfolio": portfolio_dict
    }

    user_prompt = f"""
Analyze this client's portfolio and determine the best CURRENT
Brazilian equity opportunities.

IMPORTANT:

You MUST return 3 to 5 concrete B3 tickers.

Do not return only sectors.

Do not return only portfolio actions.

Do not say that a swap should be performed without naming
the exact replacement ticker.

If a swap is appropriate, identify:

1. What type of existing exposure should be reduced.
2. The exact B3 ticker that should replace it.
3. Why the replacement is superior.

Client context:

{json.dumps(
    user_context,
    indent=2,
    ensure_ascii=False,
    default=str
)}

Research the current market using web search before selecting
the final stocks.

Return the exact stocks that should be considered for the portfolio.
"""

    response = client.responses.parse(
        model="gpt-5.6",

        instructions=system_prompt,

        input=user_prompt,
        reasoning={
            "effort": "low" 
        },

        tools=[
            {
                "type": "web_search"
            }
        ],

        text_format=SectorStrategySchema,
    )

    return response.output_parsed.model_dump()


class AlternativeStrategySchema(BaseModel):

    recommended_fiis: list[str] = Field(
        description=(
            "List of 2 to 3 real and currently traded B3 FII tickers "
            "selected dynamically after current market research."
        )
    )

    recommended_etfs: list[str] = Field(
        description=(
            "List of 1 to 2 real B3 ETF tickers selected dynamically "
            "for diversification, international exposure, commodities "
            "or other relevant strategies."
        )
    )

    recommended_bdrs: list[str] = Field(
        description=(
            "List of 1 to 2 real B3 BDR tickers selected dynamically "
            "based on the client's profile and current market conditions."
        )
    )

    recommended_crypto_or_gold: list[str] = Field(
        description=(
            "List of 0 to 2 B3-listed instruments providing exposure "
            "to cryptoassets, gold or similar alternative assets. "
            "Must be empty when inappropriate for the client's risk profile."
        )
    )

    alternative_exposure_pct: float = Field(
        description=(
            "Maximum recommended percentage of total portfolio exposure "
            "to high-volatility alternatives such as crypto and gold. "
            "0 for Conservative, maximum 2 for Moderate and maximum 5 "
            "for Aggressive."
        )
    )

    strategy_rationale: str = Field(
        description=(
            "Concise explanation of why these alternative assets are "
            "appropriate given the client's portfolio, risk profile "
            "and current macroeconomic environment."
        )
    )

def parse_alternative_strategy(risk_profile_text: str, macro_data: dict | None = None, ideal_allocation: dict | None = None, portfolio_dict: dict | None = None) -> dict:
    """
    Agent :
    Dynamically researches and selects alternative assets available
    through B3 according to the client's risk profile, portfolio
    and macroeconomic scenario.
    """

    system_prompt = """
    You are an Alternative Investments Strategist at a sophisticated
    Brazilian Multi-Family Office.

    Your responsibility is to identify CURRENT diversification opportunities
    available to a Brazilian investor through B3.

    You have access to web search.

    This is NOT a static recommendation engine.

    You MUST research current market information before selecting
    specific tickers.

    ============================================================
    OBJECTIVE
    ============================================================

    Analyze:

    1. Client risk profile
    2. Existing portfolio
    3. Current asset allocation
    4. Ideal asset allocation
    5. Current Brazilian macroeconomic scenario
    6. International macroeconomic conditions when relevant
    7. Existing diversification and currency exposure

    Then determine whether the client should have exposure to:

    - Brazilian Real Estate Funds (FIIs)
    - International / global ETFs
    - BDRs
    - Gold / commodities
    - Cryptoasset ETFs

    ============================================================
    WEB SEARCH — MANDATORY
    ============================================================

    You MUST use web search before selecting the final tickers.

    Do NOT rely only on pretrained knowledge.

    Verify that recommended instruments currently exist and are
    available for trading.

    Prioritize reliable information such as:

    - B3
    - CVM
    - Fund manager / asset manager official pages
    - Official fund reports
    - Company Investor Relations pages when analyzing BDR exposure
    - Banco Central
    - IBGE
    - Tesouro Nacional
    - Reputable financial-market sources

    ============================================================
    FII SELECTION
    ============================================================

    Select between 2 and 3 FIIs when appropriate.

    Analyze potential candidates considering:

    - Fund strategy
    - Papel vs Tijolo
    - Portfolio quality
    - Tenant / debtor concentration
    - Vacancy
    - Credit quality
    - Dividend sustainability
    - P/VP when relevant
    - Liquidity
    - Interest-rate sensitivity
    - Inflation exposure
    - Recent fund reports
    - Relevant corporate events

    Do NOT automatically select well-known FIIs.

    The recommendation must reflect CURRENT conditions.

    Seek diversification between strategies when appropriate.

    ============================================================
    ETF SELECTION
    ============================================================

    Select between 1 and 2 ETFs when appropriate.

    Potential objectives may include:

    - International equity diversification
    - US market exposure
    - Developed markets
    - Emerging markets
    - Currency diversification
    - Commodities
    - Gold
    - Factor exposure

    Choose the ETF according to the CLIENT'S needs.

    Do NOT automatically recommend a specific ETF simply because
    it is popular.

    Verify current availability on B3.

    ============================================================
    BDR SELECTION
    ============================================================

    Select between 1 and 2 BDRs when appropriate.

    Consider:

    - Business quality
    - Earnings growth
    - Valuation
    - Balance-sheet strength
    - Current company fundamentals
    - Currency diversification
    - Client's existing portfolio
    - Concentration risk

    Do NOT automatically recommend famous US technology companies.

    Recommendations must have a CURRENT investment thesis.

    ============================================================
    CRYPTO / GOLD / HIGH-RISK ALTERNATIVES
    ============================================================

    These assets require strict suitability control.

    CONSERVATIVE:
    - alternative_exposure_pct = 0
    - recommended_crypto_or_gold MUST be empty

    MODERATE:
    - alternative_exposure_pct <= 2
    - only limited exposure when diversification benefit is justified

    AGGRESSIVE:
    - alternative_exposure_pct <= 5
    - crypto or gold exposure may be used when justified

    Never exceed these limits.

    Crypto exposure must never be presented as a defensive or
    capital-preservation investment.

    ============================================================
    PORTFOLIO AWARENESS
    ============================================================

    Analyze the client's current holdings.

    Avoid redundant recommendations.

    For example:

    If the client already has sufficient international exposure,
    do not automatically recommend another international ETF.

    If the portfolio already has significant FII exposure,
    consider whether adding more FIIs actually improves diversification.

    If the client has no foreign-currency exposure,
    international ETFs or BDRs may have greater diversification value.

    ============================================================
    DYNAMIC SELECTION
    ============================================================

    DO NOT use predefined preferred tickers.

    Examples appearing elsewhere in the application must NOT influence
    the recommendation.

    Every ticker selected must result from current analysis.

    The selected assets should reflect:

    - current macroeconomic environment
    - current valuations
    - current fundamentals
    - current portfolio composition
    - client's risk tolerance

    ============================================================
    FINAL OUTPUT
    ============================================================

    Return:

    recommended_fiis:
    - 2 to 3 exact B3 tickers when appropriate

    recommended_etfs:
    - 1 to 2 exact B3 tickers when appropriate

    recommended_bdrs:
    - 1 to 2 exact B3 tickers when appropriate

    recommended_crypto_or_gold:
    - 0 to 2 exact B3-listed instruments

    alternative_exposure_pct:
    - Conservative: exactly 0
    - Moderate: 0 to 2
    - Aggressive: 0 to 5

    strategy_rationale:
    - Explain why this combination improves diversification and
      fits the client's current portfolio.

    Do NOT invent tickers.

    Return ONLY the structured output.
    """

    user_context = {
        "risk_profile": risk_profile_text,
        "macro_data": macro_data,
        "ideal_allocation": ideal_allocation,
        "portfolio": portfolio_dict
    }

    user_prompt = f"""
    Research current alternative investment opportunities available
    through B3 for this specific client.

    Client context:

    {json.dumps(
        user_context,
        indent=2,
        ensure_ascii=False,
        default=str
    )}

    First analyze the portfolio and identify missing diversification.

    Then research current FIIs, ETFs, BDRs and, if suitability permits,
    gold or crypto instruments.

    Select concrete tickers only after current web research.

    Do not simply return historically popular products.
    """

    response = client.responses.parse(
        model="gpt-5.6",
        instructions=system_prompt,
        input=user_prompt,
        reasoning={
            "effort": "low" 
        },
        tools=[
            {
                "type": "web_search"
            }
        ],
        text_format=AlternativeStrategySchema
    )

    return response.output_parsed.model_dump()


class TickerCorrectionSchema(BaseModel):
    original_ticker: str = Field(description="The ticker as it appeared in the document.")
    corrected_ticker: str = Field(description="The active, currently traded B3 ticker. If unchanged, repeat the original.")
    status: Literal["ACTIVE", "CHANGED", "DELISTED", "TYPO"] = Field(description="The current status of the original ticker.")

class TickerSanitizationSchema(BaseModel):
    validated_tickers: list[TickerCorrectionSchema]

def sanitize_tickers_with_ai(ticker_list: list[str]) -> dict:
    """Agent: Validates and updates B3 tickers using real-time web search."""
    system_prompt = """You are a B3 (Brazilian Stock Exchange) data specialist.
    Your task is to receive a list of stock tickers and verify if they are currently active and valid.
    - If a company changed its ticker due to M&A or restructuring (e.g., ARZZ3 to AZZA3, SULA11 to REDE3), provide the NEW ticker.
    - If there is a typo (e.g., PETT4), correct it to the real ticker (PETR4).
    - Use the web search tool to confirm the current status of these specific tickers on B3 today.
    Return the exact structured mapping."""

    user_prompt = f"Please validate this list of B3 tickers: {ticker_list}"

    response = client.responses.parse(
        model="gpt-5.6",
        instructions=system_prompt,
        input=user_prompt,
        reasoning={
            "effort": "low" 
        },
        tools=[{"type": "web_search"}],
        text_format=TickerSanitizationSchema,
    )
    return response.output_parsed.model_dump()