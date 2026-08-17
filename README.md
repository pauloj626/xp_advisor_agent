# 📊 XP Advisor Agent

> AI-powered investment advisor that transforms raw portfolio data into actionable insights, professional reports, and personalized client communication.

![Python](https://img.shields.io/badge/Python-3.11-blue)
![Flask](https://img.shields.io/badge/Flask-Web%20App-black)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--5.5-green)
![Docker](https://img.shields.io/badge/Docker-Containerized-blue)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

# Overview

XP Advisor Agent is an AI-powered assistant designed to support investment advisors throughout the portfolio analysis process.

Instead of simply generating reports with an LLM, the application follows a **hybrid deterministic architecture**:

- deterministic Python code performs every financial calculation;
- Large Language Models interpret qualitative information and communicate results naturally;
- market data is retrieved in real time through the Brapi API;
- the final output is a professional client report, interactive dashboard, chatbot and email-ready recommendation.

The architecture was intentionally designed to separate **mathematical reasoning** from **natural language generation**, minimizing hallucinations while preserving explainability.

---

# Features

✅ Portfolio parsing from broker TXT files

✅ Risk profile interpretation using OpenAI Structured Outputs

✅ Macroeconomic scenario analysis

✅ Real-time Brazilian stock market data (Brapi)

✅ Portfolio KPI calculation

✅ Automatic portfolio rebalancing recommendations

✅ Interactive dashboard

✅ AI-generated Investment Manager Letter

✅ Context-aware investment chatbot

✅ PDF export

✅ Professional HTML email generation with embedded charts

---

# System Architecture
<!--
```mermaid
graph TD
    subgraph Frontend
        UI1[index.html]
        UI2[report.html]
        UI3[Chatbot]
        UI4[Email Modal]
    end

    subgraph Backend
        MAIN[main.py]

        subgraph Parsers
            P1[portfolio_parser.py]
            P2[llm_parsers.py]
        end

        subgraph Core
            C1[kpi_calculator.py]
            C2[recommendation_engine.py]
        end

        subgraph Services
            S1[brapi_service.py]
            S2[llm_agents.py]
            S3[SMTP]
        end
    end

    OpenAI((OpenAI))
    Brapi((Brapi API))

    UI1 -- > MAIN
    MAIN -- > P1
    MAIN -- > P2
    P2 -- > OpenAI

    MAIN -- > S1
    S1 -- > Brapi

    MAIN -- > C1
    MAIN -- > C2

    C2 -- > S2
    S2 -- > OpenAI

    MAIN -- > UI2
```
-->

<img width="2061" height="911" alt="System Architecture drawio_2" src="https://github.com/user-attachments/assets/4e58da32-5f60-4d0b-9242-032a4d14b40b" />


---

# Architecture Philosophy

The application follows a strict **Separation of Concerns** principle.

The guiding idea is simple:

> **Python performs all calculations. AI explains them.**

## 1. Data Extraction

### portfolio_parser.py

Deterministic parser responsible for reading the brokerage TXT file using Regular Expressions.

Extracted information includes:

- assets
- ticker
- quantity
- average price

No AI is involved in this stage.

---

### llm_parsers.py

Uses OpenAI Structured Outputs with Pydantic models to extract qualitative information such as:

- investor profile
- ideal asset allocation
- preferred sectors
- macroeconomic strategy

Instead of free text, the model is forced to return validated JSON.

---

## 2. Market Data

`brapi_service.py`

Retrieves:

- latest prices
- dividends
- company information

through the Brapi API.

---

## 3. Financial Engine

`kpi_calculator.py`

Computes:

- portfolio value
- allocation by asset class
- returns
- concentration
- portfolio KPIs

using Pandas and NumPy.

---

## 4. Recommendation Engine

`recommendation_engine.py`

This is the analytical core of the application.

It compares:

Current Portfolio

↓

Ideal Portfolio

↓

Generates deterministic actions

Example:

```
BUY R$ 5,000 Treasury IPCA+

SELL PETR4

INCREASE International Exposure
```

Every recommendation is generated mathematically.

---

## 5. AI Report Generation

The LLM **never performs calculations**.

Instead, it receives:

- KPIs
- recommendations
- market scenario
- portfolio information

and transforms them into a professional Investment Manager Letter.

The model is responsible only for:

- writing
- tone
- formatting
- explanations

---

## 6. Frontend

The dashboard presents:

- KPIs
- allocation charts
- performance charts
- investment letter
- chatbot

Charts are rendered with Chart.js.

Templates are rendered with Jinja2.

---

## 7. Chatbot

The chatbot has access to:

- portfolio data
- generated report
- conversation history

allowing contextual investment discussions.

---

## 8. Email Export

The report can be sent directly by email.

Charts are converted to Base64, transformed into CID embedded images and sent through SMTP, allowing the recipient to view everything without external links.

---

# Project Structure

```
xp_advisor_agent/
│
├── app/
│   ├── core/
│   │      kpi_calculator.py
│   │      recommendation_engine.py
│   │
│   ├── parsers/
│   │      portfolio_parser.py
│   │      llm_parsers.py
│   │
│   ├── services/
│   │      brapi_service.py
│   │      llm_agents.py
│   │
│   ├── templates/
│   │      index.html
│   │      report.html
│   │
│   ├── main.py
│   └── app.py
│
├── Dockerfile
├── .env
├── docker-compose.yml
└── requirements.txt
```

---

# Technology Stack

Backend

- Python
- Flask
- Pandas
- NumPy

AI

- OpenAI API
- GPT-5.5
- Structured Outputs
- Pydantic

Frontend

- HTML
- CSS
- JavaScript
- Chart.js

Infrastructure

- Docker
- Docker Compose

External Services

- Brapi API
- SMTP

---

# Running the Project

Clone the repository

```bash
git clone https://github.com/pauloj626/xp_advisor_agent.git
```

Install dependencies

```bash
pip install -r requirements.txt
```

Configure environment variables

```text
OPENAI_API_KEY=...

BRAPI_TOKEN=...

EMAIL_USER=...

EMAIL_PASSWORD=...
```
> [!NOTE]
> To generate your Gmail password, go to 
> **"Manage your Google Account"** > **Security** > **2-Step Verification** > **App passwords**


Run

```bash
python app/main.py
```

or

```bash
docker compose up --build
```

---

# Design Principles

- Deterministic financial calculations
- Explainable recommendations
- AI only for language generation
- Separation of concerns
- Modular architecture
- Easily extensible services

---

# Future Improvements

- Portfolio optimization using Modern Portfolio Theory
- Monte Carlo simulations
- Historical backtesting
- Multi-user authentication
- Advisor dashboard
- RAG with financial reports
- Function Calling for brokerage integration
- Automated investment monitoring

---

# License

This project was developed as a technical case study and educational demonstration.
