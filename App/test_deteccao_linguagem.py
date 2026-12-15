from django.test import SimpleTestCase

from App.services.code_analysis import (
    AnaliseCodigoError,
    detectar_linguagem,
    validar_linguagem_para_correcao,
)


class DeteccaoLinguagemTests(SimpleTestCase):
    """Testes funcionais da identificação da linguagem pela extensão do arquivo."""

    def test_identifica_python(self):
        self.assertEqual(detectar_linguagem("atividade.py"), "Python")

    def test_identifica_javascript(self):
        self.assertEqual(detectar_linguagem("atividade.js"), "JavaScript")

    def test_identifica_html(self):
        self.assertEqual(detectar_linguagem("pagina.html"), "HTML")

    def test_identifica_css(self):
        self.assertEqual(detectar_linguagem("estilo.css"), "CSS")

    def test_extensao_maiuscula_e_aceita(self):
        self.assertEqual(detectar_linguagem("ATIVIDADE.PY"), "Python")

    def test_extensao_nao_suportada_gera_erro(self):
        with self.assertRaises(AnaliseCodigoError):
            detectar_linguagem("atividade.java")

    def test_linguagem_compativel_com_atividade(self):
        self.assertEqual(
            validar_linguagem_para_correcao("atividade.js", "JavaScript"),
            "JavaScript",
        )

    def test_alias_da_linguagem_e_aceito(self):
        self.assertEqual(
            validar_linguagem_para_correcao("atividade.js", "Java Script"),
            "JavaScript",
        )

    def test_linguagem_diferente_da_atividade_gera_erro(self):
        with self.assertRaisesMessage(
            AnaliseCodigoError,
            "Linguagem incompatível",
        ):
            validar_linguagem_para_correcao("atividade.py", "JavaScript")

    def test_linguagem_esperada_vazia_gera_erro(self):
        with self.assertRaisesMessage(
            AnaliseCodigoError,
            "não possui uma linguagem",
        ):
            validar_linguagem_para_correcao("atividade.py", "")
