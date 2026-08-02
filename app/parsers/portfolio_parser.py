import re
import pandas as pd

def string_to_float(string: str) -> float:
    """Converts financial strings (R$, %) to float."""
    just_numbers = re.sub(r'[^\d,.\-]', '', string)
    if not re.search(r'\d', just_numbers):
        return 0.0

    if "R$" in string:
        if just_numbers.rfind(",") > just_numbers.rfind("."):
            just_numbers = just_numbers.replace(".", "").replace(",", ".")
        else:
            just_numbers = just_numbers.replace(",", "")
    elif "%" in string:
        just_numbers = just_numbers.replace(",", ".").replace("%", "")
    
    return float(just_numbers)

def parse_portfolio(file_content: str) -> dict:
    content_split = file_content.split("\n")
    while '' in content_split:
        content_split.remove('')

    # Base dictionary
    portfolio = {
        "summary": {
            "client" : content_split[0].split(", ")[0],
            "advisor" : "",
            "total_wealth" : string_to_float(content_split[3]),
            "total_invested": string_to_float(content_split[4]),
            "available_balance": string_to_float(content_split[5])
        },
        "equities": {},
        "funds" : {},
        "fixed_income" : {},
    }

    # IMPORTANT: Do not translate these strings as they are used to parse the Portuguese .txt file
    i_stock = content_split.index("Ações")
    i_funds = content_split.index("Fundos de Investimentos")
    i_fixed = content_split.index("Renda Fixa")

    pattern = re.compile(r"\s*Conta:\s*\d+\s*\|\s*\d{2}/\d{2}/\d{4},\s*\d{2}:\d{2}")
    i_dates = next((i for i, text in enumerate(content_split) if pattern.search(text)), -1)

    stock_info_dict = {
        "ticker" : [],
        "position" : [],
        "allocation_pct" : [],
        "profitability_pct" : [],
        "investment_date" : [],
        "average_price" : [],
        "last_price" : [],
        "total_qty" : [],
    }

    fund_info_dict = {
        "name" : [],
        "position" : [],
        "allocation_pct" : [],
        "profitability_pct" : [],
        "investment_date" : [],
        "invested_value" : [],
        "net_value" : [],
        "quota_date" : [],
    }

    fixed_info_dict = {
        "name" : [],
        "position" : [],
        "allocation_pct" : [],
        "invested_value" : [],
        "investment_date" : [],
        "market_rate" : [],
        "application_date" : [],
        "maturity_date" : [],
    }

    stock_info_split = content_split[i_stock:i_funds]

    i = 5
    while i < len(stock_info_split):
        stock_info_dict["ticker"].append(stock_info_split[i])
        stock_info_dict["position"].append(string_to_float(stock_info_split[i+1]))
        stock_info_dict["allocation_pct"].append(string_to_float(stock_info_split[i+2]))
        stock_info_dict["profitability_pct"].append(string_to_float(stock_info_split[i+3]))
        i += 4 

    fund_info_split = content_split[i_funds:i_fixed]

    i = 5
    while i < len(fund_info_split):
        if("Posição" in fund_info_split[i]):
            i += 3
            continue
        if(not string_to_float(fund_info_split[i]) == 0.0):
            fund_info_dict["name"].append(fund_info_split[i+3])
            fund_info_dict["position"].append(string_to_float(fund_info_split[i]))
            fund_info_dict["allocation_pct"].append(string_to_float(fund_info_split[i+1]))
            fund_info_dict["profitability_pct"].append(string_to_float(fund_info_split[i+2]))
        else:
            fund_info_dict["name"].append(fund_info_split[i])
            fund_info_dict["position"].append(string_to_float(fund_info_split[i+1]))
            fund_info_dict["allocation_pct"].append(string_to_float(fund_info_split[i+2]))
            fund_info_dict["profitability_pct"].append(string_to_float(fund_info_split[i+3]))
        i += 4 

    fixed_info_split = content_split[i_fixed:i_dates]

    fixed_info_dict["name"].append(fixed_info_split[2])
    fixed_info_dict["position"].append(string_to_float(fixed_info_split[6]))
    fixed_info_dict["allocation_pct"].append(string_to_float(fixed_info_split[7]))
    fixed_info_dict["invested_value"].append(string_to_float(fixed_info_split[8]))

    info_split = content_split[i_dates:]

    i_dates_stock = 10
    for tck in stock_info_dict["ticker"]:
        stock_info_dict["investment_date"].append(info_split[i_dates_stock])
        stock_info_dict["average_price"].append(string_to_float(info_split[i_dates_stock+1]))
        stock_info_dict["last_price"].append(string_to_float(info_split[i_dates_stock+2]))
        stock_info_dict["total_qty"].append(string_to_float(info_split[i_dates_stock+3]))
        i_dates_stock+=4

    i_dates_fund = i_dates_stock

    i_dates_fund = i_dates_fund + 1
    for name in fund_info_dict["name"]:
        while("Data" in info_split[i_dates_fund]):
            i_dates_fund += 4
        fund_info_dict["investment_date"].append(info_split[i_dates_fund])
        fund_info_dict["invested_value"].append(string_to_float(info_split[i_dates_fund+1]))
        fund_info_dict["net_value"].append(string_to_float(info_split[i_dates_fund+2]))
        fund_info_dict["quota_date"].append(info_split[i_dates_fund+3])
        i_dates_fund+=4

    i_dates_fixed = i_dates_fund

    fixed_info_dict["investment_date"] = [info_split[i_dates_fixed+5]]
    fixed_info_dict["market_rate"] = [info_split[i_dates_fixed+6]]
    fixed_info_dict["application_date"] = [info_split[i_dates_fixed+7]]
    fixed_info_dict["maturity_date"] = [info_split[i_dates_fixed+8]]

    portfolio["summary"]["advisor"] = info_split[4]
    portfolio["equities"] = stock_info_dict
    portfolio["funds"] = fund_info_dict
    portfolio["fixed_income"] = fixed_info_dict

    return portfolio