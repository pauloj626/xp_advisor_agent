import unittest
import pandas as pd
from core.kpi_calculator import calcular_cagr, calculate_kpis

class TestKPIs(unittest.TestCase):

    def setUp(self):
        # Mock do dicionário de portfólio retornado pelo parser
        self.mock_portfolio = {
            "resumo": {
                "cliente": "Albert da Silva",
                "assessor": "Antonio Bicudo",
                "total_investido": 100000.0, # VF simulado para o teste
                "patrimonio": 100000.0
            },
            "ações": {
                "ticker": ["LREN3", "MRFG3"],
                "Posição": [15000.0, 10000.0], # Total VF = 25000
                "Qtd. total": [1000.0, 1000.0],
                "Preço médio": ["R$ 10,00", "R$ 5,00"], # Total VI = 10000 + 5000 = 15000
                "Data do investimento": ["01/01/2022", "01/01/2022"]
            },
            "fundos": {
                "nome": ["Fundo A"],
                "Valor aplicado": [40000.0], # VI
                "Valor líquido": [45000.0],  # VF
                "Data do investimento": ["01/01/2023"]
            },
            "fixa": {
                "nome": ["CDB B"],
                "Valor aplicado": [25000.0], # VI
                "Posição": [30000.0],        # VF
                "Data do investimento": ["01/01/2023"]
            }
        }
        
        # Mock do histórico retornado pela Brapi
        self.mock_historical = [
            {
                "symbol": "LREN3",
                "historicalDataPrice": [
                    {"date": 1672531200, "close": 15.0}, # Jan 2023
                    {"date": 1675209600, "close": 16.0}  # Fev 2023
                ]
            }
        ]

    def test_calcular_cagr(self):
        # VI = 100, VF = 121, Anos = 2 -> (121/100)^(1/2) - 1 = 0.1 -> 10%
        cagr = calcular_cagr(121.0, 100.0, 2)
        self.assertAlmostEqual(cagr, 10.0, places=2)
        
        # Teste com valores zerados
        self.assertEqual(calcular_cagr(100.0, 0.0, 1), 0.0)

    def test_calculate_kpis_rentabilidade_classe(self):
        resultado = calculate_kpis(self.mock_portfolio, [], self.mock_historical)
        
        # VI Ações = 15000, VF = 25000 -> Retorno = 10000 -> 66.67%
        self.assertAlmostEqual(resultado["retorno_por_classe"]["Ações"], 66.67, places=2)
        
        # VI Fundos = 40000, VF = 45000 -> Retorno = 5000 -> 12.5%
        self.assertAlmostEqual(resultado["retorno_por_classe"]["Fundos"], 12.50, places=2)
        
        # VI Fixa = 25000, VF = 30000 -> Retorno = 5000 -> 20.0%
        self.assertAlmostEqual(resultado["retorno_por_classe"]["Renda Fixa"], 20.00, places=2)

    def test_calculate_kpis_serie_temporal(self):
        resultado = calculate_kpis(self.mock_portfolio, [], self.mock_historical)
        
        serie = resultado["serie_temporal"]
        self.assertEqual(len(serie["meses"]), 2) # Historico base tem 2 pontos
        self.assertEqual(len(serie["portfolio"]), 2)
        self.assertEqual(len(serie["cdi"]), 2)
        self.assertGreater(serie["cdi"][-1], serie["cdi"][0]) # CDI deve crescer

if __name__ == '__main__':
    unittest.main()