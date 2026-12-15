from django.test import SimpleTestCase

from App.services.code_analysis import calcular_similaridade_hibrida


class SimilaridadeCodigoTests(SimpleTestCase):
    def test_similaridade_acima_85_com_variaveis_renomeadas(self):
        codigo_a = """def calcular_total(preco, quantidade):
    total = preco * quantidade
    return total
"""

        codigo_b = """def calcular_total(preco_item, qtd):
    valor_total = preco_item * qtd
    return valor_total
"""

        # Vetores iguais e determinísticos para testar o algoritmo sem chamar a API Gemini.
        vetor_a = [1.0, 0.0, 0.0]
        vetor_b = [1.0, 0.0, 0.0]

        resultado = calcular_similaridade_hibrida(
            codigo_a,
            codigo_b,
            vetor_a,
            vetor_b,
            ".py",
        )

        print(
            f"\\n[TESTE TU02] Similaridade lexical: {resultado['lexical']}%; "
            f"estrutural: {resultado['estrutural']}%; "
            f"vetorial: {resultado['vetorial']}%; "
            f"combinada: {resultado['combinada']}%"
        )

        self.assertEqual(resultado["estrutural"], 100.0)
        self.assertGreater(
            resultado["combinada"],
            85.0,
            msg="A similaridade combinada deveria superar o limiar de 85%.",
        )
