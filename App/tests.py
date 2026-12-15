from django.contrib.auth import get_user_model
from django.test import TestCase

from .forms import EntrarTurmaForm


class EntrarTurmaFormTests(TestCase):

    def test_form_accepts_aluno_parameter(self):
        User = get_user_model()
        user = User.objects.create_user(
            email="aluno@teste.com",
            nome_completo="Aluno Teste",
            password="Senha@123"
        )

        form = EntrarTurmaForm(aluno=user)

        self.assertIsNotNone(form)
        self.assertEqual(form.aluno, user)

from types import SimpleNamespace
from django.test import SimpleTestCase
from .services.code_analysis import (
    AnaliseCodigoError,
    detectar_linguagem,
    obter_linguagem_envio,
    validar_linguagem_para_correcao,
)


class DeteccaoLinguagemTests(SimpleTestCase):
    """Testes funcionais da identificação da linguagem antes da correção."""

    def test_detecta_python_pela_extensao(self):
        resultado = detectar_linguagem("resposta.py")
        print(f"\n[TESTE LINGUAGEM] resposta.py -> {resultado}")
        self.assertEqual(resultado, "Python")

    def test_detecta_javascript_pela_extensao(self):
        resultado = detectar_linguagem("resposta.js")
        print(f"\n[TESTE LINGUAGEM] resposta.js -> {resultado}")
        self.assertEqual(resultado, "JavaScript")

    def test_detecta_html_pela_extensao(self):
        resultado = detectar_linguagem("pagina.html")
        print(f"\n[TESTE LINGUAGEM] pagina.html -> {resultado}")
        self.assertEqual(resultado, "HTML")

    def test_detecta_css_pela_extensao(self):
        resultado = detectar_linguagem("estilo.css")
        print(f"\n[TESTE LINGUAGEM] estilo.css -> {resultado}")
        self.assertEqual(resultado, "CSS")

    def test_rejeita_extensao_nao_suportada(self):
        with self.assertRaises(AnaliseCodigoError):
            detectar_linguagem("resposta.ts")

    def test_aceita_linguagem_compativel_com_atividade(self):
        self.assertEqual(
            validar_linguagem_para_correcao("resposta.js", "JavaScript"),
            "JavaScript",
        )

    def test_rejeita_linguagem_incompativel_com_atividade(self):
        with self.assertRaisesMessage(
            AnaliseCodigoError, "identificada como JavaScript"
        ):
            validar_linguagem_para_correcao("resposta.js", "Python")

    def test_obtem_linguagem_do_envio_para_correcao(self):
        envio = SimpleNamespace(
            arquivo_cod=SimpleNamespace(name="envios/resposta.py"),
            id_linguagem=SimpleNamespace(nome="Python"),
        )
        resultado = obter_linguagem_envio(envio)
        print(f"\n[TESTE CORRECAO] linguagem que sera usada: {resultado}")
        self.assertEqual(resultado, "Python")

    def test_bloqueia_envio_incompativel_antes_da_correcao(self):
        envio = SimpleNamespace(
            arquivo_cod=SimpleNamespace(name="envios/resposta.css"),
            id_linguagem=SimpleNamespace(nome="HTML"),
        )
        with self.assertRaisesMessage(AnaliseCodigoError, "identificada como CSS"):
            obter_linguagem_envio(envio)



from django.urls import reverse
from .forms import RegistroForm
from .models import PerfilUsuario


class RegistroFormTests(TestCase):
    """Garante que o cadastro de demonstração não depende de CPF ou responsável."""

    def dados_aluno(self, email="aluno.teste@exemplo.com"):
        return {
            "email": email,
            "nome_completo": "Aluno de Teste",
            "tipo_perfil": PerfilUsuario.TipoPerfil.ALUNO,
            "endereco": "Rua de Teste, 123",
            "password1": "SenhaForte123!",
            "password2": "SenhaForte123!",
            # CPF, nome e telefone do responsável são intencionalmente omitidos.
        }

    def test_cadastro_de_aluno_nao_exige_cpf_ou_dados_do_responsavel(self):
        form = RegistroForm(data=self.dados_aluno())

        self.assertNotIn("cpf", form.fields)
        self.assertTrue(form.is_valid(), form.errors)

        usuario = form.save()
        perfil = PerfilUsuario.objects.get(id_usuario=usuario)

        self.assertIsNone(perfil.cpf)
        self.assertEqual(perfil.nome_responsavel, "")
        self.assertEqual(perfil.telefone_responsavel, "")
        self.assertTrue(usuario.check_password("SenhaForte123!"))

    def test_login_aceita_email_ficticio_e_senha(self):
        form = RegistroForm(data=self.dados_aluno("aluno.demo@exemplo.com"))
        self.assertTrue(form.is_valid(), form.errors)
        form.save()

        resposta = self.client.post(
            reverse("login"),
            {
                "username": "ALUNO.DEMO@EXEMPLO.COM",
                "password": "SenhaForte123!",
            },
        )

        self.assertRedirects(
            resposta,
            reverse("homealuno"),
            fetch_redirect_response=False,
        )
