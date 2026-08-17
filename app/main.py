import os
import base64
import smtplib
import uuid
from dotenv import load_dotenv, find_dotenv
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage

# 1. LOADING .ENV MUST BE THE FIRST THING!
# find_dotenv() will automatically look for the .env file in parent folders (project root)
load_dotenv(find_dotenv())

# 2. Now we import the libraries and our internal modules
from flask import Flask, render_template, request, session, jsonify
import pandas as pd

from parsers.portfolio_parser import parse_portfolio
from parsers.llm_parsers import parse_risk_profile, parse_macro_analysis, sanitize_tickers_with_ai
from services.brapi_service import fetch_market_data, fetch_historical_data, fetch_historical_data_with_fallback
from core.kpi_calculator import calculate_kpis
from services.llm_agents import generate_html_report, answer_chatbot_question
from core.recommendation_engine import generate_tactical_recommendations
from parsers.llm_parsers import parse_ideal_macro_allocation, parse_sector_strategy, parse_alternative_strategy

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "xp_advisor_super_secret_key_123")

APP_CACHE = {}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/generate_report', methods=['POST'])
def generate_report():
    file_portfolio = request.files.get('file_portfolio')
    file_risk = request.files.get('file_risk')
    file_macro = request.files.get('file_macro')

    if not (file_portfolio and file_risk and file_macro):
        return "Error: All three files are required.", 400

    text_portfolio = file_portfolio.read().decode('utf-8')
    text_risk = file_risk.read().decode('utf-8')
    text_macro = file_macro.read().decode('utf-8')

    portfolio_dict = parse_portfolio(text_portfolio)

    # 1. Extração Original
    original_tickers = portfolio_dict.get("equities", {}).get("ticker", [])
    # 2. Sanitização via LLM (Resolve o ARZZ3 -> AZZA3)
    if original_tickers:
        sanitization_result = sanitize_tickers_with_ai(original_tickers)
        corrected_tickers = [item["corrected_ticker"] for item in sanitization_result.get("validated_tickers", [])]
        
        # Atualiza o dicionário com os tickers novos para o resto da aplicação
        portfolio_dict["equities"]["ticker"] = corrected_tickers
    else:
        corrected_tickers = []

    risk_profile = parse_risk_profile(text_risk)
    macro_data = parse_macro_analysis(text_macro)
    alternative_strategy = parse_alternative_strategy(text_risk)

    tickers = portfolio_dict.get("equities", {}).get("ticker", [])
    market_data = fetch_market_data(tickers)
    #historical_market_data = fetch_historical_data(tickers, range_val="5y", interval="1d")
    historical_market_data = fetch_historical_data_with_fallback(corrected_tickers, range_val="5y", interval="1d")

    ideal_allocation = parse_ideal_macro_allocation(text_risk)
    sector_strategy = parse_sector_strategy(text_risk, macro_data, ideal_allocation, portfolio_dict)
    
    kpis = calculate_kpis(portfolio_dict, market_data, historical_market_data)

    # Gera os sinais de compra/venda determinísticos
    tactical_signals = generate_tactical_recommendations(portfolio_dict, kpis, ideal_allocation, sector_strategy, alternative_strategy)

    print("\n================ SECTOR STRATEGY ================")
    print(sector_strategy)

    print("\n================ TACTICAL SIGNALS ================")
    print(tactical_signals)

    print("==================================================\n")

    report_html = generate_html_report(kpis, macro_data, risk_profile, tactical_signals)

    # Gera um ID único para o usuário e salva apenas esse ID (que é leve) no cookie
    session_id = str(uuid.uuid4())
    session['session_id'] = session_id

    APP_CACHE[session_id] = {
        "portfolio": portfolio_dict,
        "kpis": kpis,
        "profile": risk_profile,
        "macro": macro_data,
        "signals": tactical_signals,
        "report_html": report_html 
    }

    session['chat_history'] = []

    general_kpis = kpis.get("general_kpis", {})
    
    def format_currency(value):
        return f"R$ {value:,.2f}".replace(',', 'X').replace('.', ',').replace('X', '.')

    # Main KPIs
    wealth_fmt = format_currency(general_kpis.get("total_wealth", 0.0))
    total_invested_fmt = format_currency(general_kpis.get("total_invested", 0.0))
    balance_fmt = format_currency(general_kpis.get("available_balance", 0.0))
    period_return = general_kpis.get("period_return_pct", 0.0)

    # Chart Data
    return_by_class = kpis.get("return_by_class", {})
    allocation_by_class = kpis.get("allocation_by_class", {})
    
    class_labels = list(return_by_class.keys())
    class_data_return = list(return_by_class.values())
    class_data_allocation = list(allocation_by_class.values())

    # Extract the time-series returns
    return_1m_pct = general_kpis.get("return_1m_pct", 0.0)
    return_6m_pct = general_kpis.get("return_6m_pct", 0.0)
    return_12m_pct = general_kpis.get("return_12m_pct", 0.0)
    return_historical_pct = general_kpis.get("return_historical_pct", 0.0)

    return render_template(
        'report.html',
        client_name=general_kpis.get("client", "N/A"),
        advisor_name=general_kpis.get("advisor", "N/A"),
        wealth_fmt=wealth_fmt,
        total_invested_fmt=total_invested_fmt,
        balance_fmt=balance_fmt,
        return_1m_pct=return_1m_pct,
        return_6m_pct=return_6m_pct,
        return_12m_pct=return_12m_pct,
        return_historical_pct=return_historical_pct,
        period_return=period_return,
        report_html=report_html,
        class_labels=class_labels,
        class_data_return=class_data_return,
        class_data_allocation=class_data_allocation,
        ideal_data_allocation=[
            ideal_allocation.get("target_equities_pct", 0),
            ideal_allocation.get("target_funds_pct", 0),
            ideal_allocation.get("target_fixed_income_pct", 0)
        ],
        general_kpis=general_kpis # <--- ADICIONE ESTA LINHA PARA O HTML RECONHECER A VARIÁVEL
    )

@app.route('/api/chat', methods=['POST'])
def api_chat():
    request_data = request.get_json()
    user_message = request_data.get('message', '')

    if not user_message:
        return jsonify({"error": "Empty message"}), 400

    history = session.get('chat_history', [])
    session_id = session.get('session_id')
    client_data = APP_CACHE.get(session_id, {})

    ai_response = answer_chatbot_question(user_message, history, client_data)

    history.append({"role": "user", "content": user_message})
    history.append({"role": "assistant", "content": ai_response})
    session['chat_history'] = history
    session.modified = True

    return jsonify({"response": ai_response})

@app.route('/api/send_email', methods=['POST'])
def api_send_email():
    """Route to send the report with embedded charts via CID."""
    data = request.get_json()
    to_email = data.get('to')
    cc = data.get('cc', '')
    subject = data.get('subject')
    body_html = data.get('body')
    
    # Receive the Base64 images separately
    class_chart_b64 = data.get('classChart')
    alloc_chart_b64 = data.get('allocChart')

    sender = os.getenv("EMAIL_USER")
    password = os.getenv("EMAIL_PASS")

    if not sender or not password:
        return jsonify({"error": "Email credentials are not configured on the server (.env)."}), 500

    if not to_email or not subject or not body_html:
        return jsonify({"error": "Please fill in the required fields (To, Subject, and Message)."}), 400

    # 'related' is required for emails with embedded images
    msg = MIMEMultipart('related')
    msg['From'] = sender
    msg['To'] = to_email
    if cc:
        msg['Cc'] = cc
    msg['Subject'] = subject

    # The email body goes inside an 'alternative' container
    msg_alternative = MIMEMultipart('alternative')
    msg.attach(msg_alternative)
    msg_alternative.attach(MIMEText(body_html, 'html'))

    # Internal function to decode the Base64 and attach as an embedded image (CID)
    def attach_inline_image(b64_string, cid_name):
        if b64_string:
            # Remove the "data:image/png;base64," header if it exists
            if "," in b64_string:
                b64_string = b64_string.split(",")[1]
            img_data = base64.b64decode(b64_string)
            img = MIMEImage(img_data)
            img.add_header('Content-ID', f'<{cid_name}>')
            img.add_header('Content-Disposition', 'inline') # Define as inline
            msg.attach(img)

    # Attach the two charts referenced in the HTML
    attach_inline_image(class_chart_b64, 'classChart')
    attach_inline_image(alloc_chart_b64, 'allocChart')

    recipients = [to_email]
    if cc:
        recipients.extend([email.strip() for email in cc.split(',')])

    try:
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(sender, password)
        server.sendmail(sender, recipients, msg.as_string())
        server.quit()
        return jsonify({"success": "Email sent successfully!"})
    except Exception as e:
        print(f"SMTP Error: {e}")
        return jsonify({"error": f"Failed to send email: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)