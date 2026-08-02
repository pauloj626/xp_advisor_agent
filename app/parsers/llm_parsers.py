import os
from openai import OpenAI
from pydantic import BaseModel

# Initialization with the key loaded from your .env
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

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

# Adicione ao seu arquivo app/parsers/llm_parsers.py
from pydantic import BaseModel, Field

class MacroAllocationSchema(BaseModel):
    target_equities_pct: float = Field(description="Target percentage for Equities (0-100)")
    target_funds_pct: float = Field(description="Target percentage for Funds (0-100)")
    target_fixed_income_pct: float = Field(description="Target percentage for Fixed Income (0-100)")

class SectorStrategySchema(BaseModel):
    recommended_sectors: list[str] = Field(description="Specific stock market sectors suitable for the client's risk profile")

def parse_ideal_macro_allocation(risk_profile_text: str) -> dict:
    """Agent 1: Determines ideal macro allocation based strictly on risk profile."""
    prompt = """Analyze the client's risk profile and determine the IDEAL macro allocation percentages for Equities, Funds, and Fixed Income. 
    The sum MUST be exactly 100. Conservative profiles need more Fixed Income; Aggressive profiles need more Equities."""
    
    response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": risk_profile_text}
        ],
        response_format=MacroAllocationSchema,
    )
    return response.choices[0].message.parsed.model_dump()

def parse_sector_strategy(risk_profile_text: str) -> dict:
    """Agent 2: Recommends equity sectors based on risk tolerance."""
    prompt = """Analyze the client's risk profile. Recommend 3 to 4 specific stock market sectors that fit this profile. 
    Conservative = Perennial/Utilities/Banks. Aggressive = Retail/Tech/Growth."""
    
    response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": prompt},
            {"role": "user", "content": risk_profile_text}
        ],
        response_format=SectorStrategySchema,
    )
    return response.choices[0].message.parsed.model_dump()