import json
import os
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY"),
    base_url="https://us.api.openai.com/v1"
)

# Adicione tactical_signals na assinatura da função
def generate_html_report(consolidated_data: dict, macro_data: dict, risk_profile: dict, tactical_signals: list) -> str:
    """
    Agent responsible for writing the monthly investment letter in HTML format with a Chief Strategist posture.
    """
    
    injectable_context = {
        "portfolio_kpis": consolidated_data,
        "macro_scenario": macro_data,
        "client_profile": risk_profile,
        "tactical_buy_sell_signals": tactical_signals # NOVO
    }
    
    system_prompt = """You are the Chief Strategist of a renowned Multi-Family Office and Private Bank.
Your mission is to write a highly sophisticated, dense, and analytical monthly investment report (Manager's Letter) for the client, STRICTLY using the quantitative data provided in the JSON. Do not invent numbers.

The structure of the document MUST contain the following 4 sections:

1. Manager's Letter (Executive Summary):
   - A polite and institutional opening greeting the client.
   - A high-level commentary on the annualized return (CAGR), monthly return, and the evolution of the consolidated equity.

2. Performance Analysis (Performance Attribution):
   - Detailed assessment of what drove (highlights) and what dragged (detractors) the portfolio, separating the analysis into Equities, Funds, and Fixed Income.
   - You MUST create a clean and professional HTML TABLE summarizing the profitability by asset class.

3. Macroeconomic Perspectives and Projections (6 to 12 months):
   - A deep thesis on how the provided IPCA (inflation) and Selic (interest rate) projections will affect the portfolio in the medium term.
   - Connect the market sentiment and macroeconomic vectors directly to the client's current portfolio.

4. Tactical Moves (Rebalancing Recommendations):
   - STRICT INSTRUCTION: You must base your recommendations EXACTLY on the "tactical_buy_sell_signals" array provided in the JSON.
   - Do not invent asset classes to buy or sell. Translate the JSON signals into a well-written, strategic, and persuasive paragraph explaining the reasons (which are also provided in the JSON).

Formatting Rules:
- Use semantic and elegant HTML: <h2>, <h3>, <p>, <strong>, <table>, <tr>, <th>, <td>, <ul>, <li>.
- Apply basic inline CSS styles to the tables for a professional look (e.g., style="border-collapse: collapse; width: 100%; text-align: left;").
- DO NOT include the ```html or <html><body> tags in the output, respond ONLY with the internal HTML code ready for Jinja2 injection.
- The tone must convey absolute security, quantitative authority, and empathy.
- CRITICAL CONSTRAINT: The total text generated MUST NOT exceed 500 words. You must be extremely concise and direct to ensure the final document fits strictly within a two-page PDF limit.
- IMPORTANT: Write the final output letter strictly in Portuguese."""

    user_prompt = f"Draft the Manager's Letter based on the following structured data:\n{json.dumps(injectable_context, indent=2, ensure_ascii=False, default=str)}"

    response = client.chat.completions.create(
        model="gpt-5.5", 
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ]
    )
    
    return response.choices[0].message.content

def answer_chatbot_question(user_message: str, chat_history: list, client_data: dict) -> str:
    """
    Conversational agent that acts as dynamic support alongside the report.
    """
    client_name = client_data.get("portfolio", {}).get("resumo", {}).get("cliente", "Client")
    
    # FIX: Added default=str to serialize Pandas datetimes
    system_prompt = f"""You are the exclusive virtual assistant for the investment portfolio of {client_name}. 
The client is currently reading their monthly report. 

You have exclusive access to the following allocation and profile:
{json.dumps(client_data, indent=2, ensure_ascii=False, default=str)}

Guidelines:
- Answer specific questions about the assets present in their portfolio.
- Explain financial concepts if the client asks.
- Justify the report's recommendations based on the macro scenario and risk profile.
- Be concise, direct, empathetic, and friendly.
- Never suggest assets that are not on the radar or strict profile of the brokerage.
- IMPORTANT: Write all your responses strictly in Portuguese."""

    api_messages = [{"role": "system", "content": system_prompt}]
    
    for msg in chat_history:
        api_messages.append({"role": msg["role"], "content": msg["content"]})
        
    api_messages.append({"role": "user", "content": user_message})

    response = client.chat.completions.create(
        model="gpt-4o",
        temperature=0.5,
        messages=api_messages
    )
    
    return response.choices[0].message.content