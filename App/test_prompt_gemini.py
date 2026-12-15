import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

from App.services.gemini_service import AnaliseGemini, analisar_codigo_com_gemini


class PayloadGeminiTests(SimpleTestCase):
    @override_settings(GEMINI_CORRECTION_COOLDOWN_SECONDS=0)
    @patch("App.services.gemini_service._client")
    def test_payload_tem_estrutura_esperada_pela_api_gemini(self, mock_client_factory):
        resposta_json = {
            "percentual_nota": 80.0,
            "indice_indicio_ia": 10.0,
            "resumo": "Análise simulada para o teste.",
            "acertos": ["Usou a operação correta."],
            "erros": [],
            "recomendacoes": ["Adicionar comentários explicativos."],
            "criterios": [],
            "observacao_ia": "Resposta simulada; nenhuma chamada real foi feita.",
        }

        cliente = MagicMock()
        cliente.__enter__.return_value = cliente
        cliente.__exit__.return_value = False
        cliente.models.generate_content.return_value = SimpleNamespace(
            text=json.dumps(resposta_json, ensure_ascii=False)
        )
        mock_client_factory.return_value = cliente

        resultado = analisar_codigo_com_gemini(
            titulo_atividade="Calcular total",
            descricao_atividade="Multiplicar preço pela quantidade.",
            linguagem="Python",
            nota_maxima=10,
            codigo_aluno="def total(preco, qtd):\n    return preco * qtd",
            codigo_gabarito="def calcular_total(preco, quantidade):\n    return preco * quantidade",
            similaridade_gabarito=92.32,
            comparacoes_resumo="Sem outras submissões para comparar.",
        )

        chamada = cliente.models.generate_content.call_args
        self.assertIsNotNone(chamada, "A chamada simulada ao Gemini deveria ocorrer.")

        argumentos = chamada.kwargs
        prompt = argumentos["contents"]
        config = argumentos["config"]

        # O prompt precisa incluir o contexto e os dois blocos de código.
        self.assertIn("Calcular total", prompt)
        self.assertIn("Multiplicar preço pela quantidade.", prompt)
        self.assertIn("def total(preco, qtd):", prompt)
        self.assertIn("def calcular_total(preco, quantidade):", prompt)
        self.assertIn("92.32%", prompt)

        # A configuração precisa solicitar uma resposta JSON estruturada.
        self.assertEqual(config.response_mime_type, "application/json")
        self.assertIs(config.response_schema, AnaliseGemini)
        self.assertTrue(config.automatic_function_calling.disable)
        self.assertEqual(config.temperature, 0.1)
        self.assertTrue(config.system_instruction)

        # A resposta simulada deve ser validada e convertida para o modelo esperado.
        self.assertIsInstance(resultado, AnaliseGemini)
        self.assertEqual(resultado.percentual_nota, 80.0)

        print(
            "\n[TESTE TU03] Payload enviado ao cliente Gemini contém o prompt, "
            "os códigos do aluno e do gabarito, e configuração de saída JSON estruturada."
        )
