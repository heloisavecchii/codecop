from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm
from .validators import validar_cpf

from .models import (
    Usuario,
    PerfilUsuario,
    Atividade,
    Turma,
    LinguagemProgramacao,
    AlunoTurma,
)


# =====================================================
# REDEFINIÇÃO DE SENHA
# =====================================================
# O PasswordResetForm padrão do Django filtra usuários por is_active=True.
# Neste projeto, Usuario não possui is_active como campo do banco; o estado
# da conta é armazenado no campo status (ativo/inativo). Por isso sobrescrevemos
# get_users() para usar a estrutura real do model.
class CodecopPasswordResetForm(PasswordResetForm):

    def get_users(self, email):
        email = (email or "").strip()

        usuarios_ativos = Usuario._default_manager.filter(
            email__iexact=email,
            status=Usuario.Status.ATIVO,
        )

        return (
            usuario
            for usuario in usuarios_ativos
            if usuario.has_usable_password()
        )



# Formulário responsável pelo cadastro do usuário e pela criação do PerfilUsuario correspondente.
# ModelForm reaproveita campos do model Usuario e adiciona tipo de perfil e dados complementares.
class RegistroForm(forms.ModelForm):

    # =====================================================
    # TIPO DE PERFIL
    # =====================================================

    tipo_perfil = forms.ChoiceField(
        choices=PerfilUsuario.TipoPerfil.choices,
        label="Eu sou",
        widget=forms.RadioSelect,
    )


    # =====================================================
    # ENDEREÇO
    # Também pertence ao PerfilUsuario.
    # =====================================================

    endereco = forms.CharField(
        label="Endereço",
        max_length=255,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Rua, número, bairro, cidade"
            }
        ),
    )


    # =====================================================
    # DADOS DO RESPONSÁVEL
    # Exibidos no cadastro de aluno, mas opcionais.
    # =====================================================

    nome_responsavel = forms.CharField(
        label="Nome do responsável",
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Nome completo do responsável"
            }
        ),
    )

    telefone_responsavel = forms.CharField(
        label="Telefone do responsável",
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "(00) 00000-0000"
            }
        ),
    )


    # =====================================================
    # SENHAS
    # =====================================================

    password1 = forms.CharField(
        label="Senha",
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Digite sua senha"
            }
        ),
        min_length=8,
    )

    password2 = forms.CharField(
        label="Confirme a senha",
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Confirme sua senha"
            }
        ),
    )
    
    # =====================================================
    # MODEL PRINCIPAL DO FORMULÁRIO
    # =====================================================

    class Meta:
        model = Usuario

        # SOMENTE campos que realmente pertencem
        # ao model Usuario podem ficar aqui.
        fields = [
            "email",
            "nome_completo",
        ]

        labels = {
            "email": "Email",
            "nome_completo": "Nome completo",
        }

        widgets = {

            "email": forms.EmailInput(
                attrs={
                    "placeholder": "seuemail@exemplo.com"
                }
            ),

            "nome_completo": forms.TextInput(
                attrs={
                    "placeholder": "Nome completo"
                }
            ),
        }


    # =====================================================
    # CONFIGURAÇÕES DOS CAMPOS
    # =====================================================

    def __init__(self, *args, **kwargs): # args significa argumentos posicionais, kwargs significa argumentos nomeados

        super().__init__(*args, **kwargs)

        self.fields["email"].required = True
        self.fields["nome_completo"].required = True
        self.fields["endereco"].required = True


    # =====================================================
    # VALIDAÇÃO DO EMAIL
    # =====================================================

    # clean_<campo> é executado pelo Django durante is_valid() para validar e normalizar este campo.
    def clean_email(self):

        email = self.cleaned_data["email"].strip().lower()

        if Usuario.objects.filter(email=email).exists():

            raise forms.ValidationError(
                "Já existe uma conta com esse email."
            )

        return email


    # =====================================================
    # VALIDAÇÕES GERAIS
    # =====================================================

    # clean() faz validações que dependem de mais de um campo, como confirmação de senha e tipo de perfil.
    def clean(self):

        cleaned_data = super().clean()

        senha1 = cleaned_data.get("password1")
        senha2 = cleaned_data.get("password2")


        # ---------------------------------------------
        # Confirmação da senha
        # ---------------------------------------------

        if senha1 and senha2 and senha1 != senha2:

            self.add_error(
                "password2",
                "As senhas não coincidem."
            )


        # Os dados do responsável são opcionais no cadastro do aluno.
        # Quando informados, serão salvos normalmente no PerfilUsuario.

        return cleaned_data


    # =====================================================
    # SALVAR USUÁRIO + PERFIL
    # =====================================================

    # Salva os dados validados. set_password é essencial para não armazenar a senha em texto puro.
    def save(self, commit=True):

        # ---------------------------------------------
        # Cria o Usuario
        # ---------------------------------------------

        usuario = super().save(commit=False)

        usuario.set_password(
            self.cleaned_data["password1"]
        )


        if commit:

            usuario.save()


            # -----------------------------------------
            # Cria o PerfilUsuario relacionado
            # -----------------------------------------

            PerfilUsuario.objects.create(

                id_usuario=usuario,

                tipo_perfil=self.cleaned_data[
                    "tipo_perfil"
                ],

                cpf=None,

                endereco=self.cleaned_data["endereco"],

                nome_responsavel=self.cleaned_data.get(
                    "nome_responsavel",
                    ""
                ),

                telefone_responsavel=self.cleaned_data.get(
                    "telefone_responsavel",
                    ""
                ),
            )


        return usuario
    
# =========================================================
# FORMULÁRIO DE LOGIN
# =========================================================

# =========================================================
# FORMULÁRIO DE LOGIN
# =========================================================

# Personaliza o formulário de autenticação padrão do Django.
# O campo chamado 'username' continua existindo internamente, mas recebe um e-mail porque USERNAME_FIELD é email.
class LoginForm(AuthenticationForm):

    # =====================================================
    # MENSAGENS DE ERRO
    # =====================================================

    error_messages = {
        "invalid_login": (
            "E-mail ou senha incorretos. "
            "Verifique seus dados e tente novamente."
        ),
        "inactive": (
            "Esta conta está desativada."
        ),
    }

    # =====================================================
    # E-MAIL
    # =====================================================

    username = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(
            attrs={
                "autofocus": True,
                "placeholder": "Digite seu e-mail",
                "autocomplete": "username",
            }
        ),
    )

    # =====================================================
    # SENHA
    # =====================================================

    password = forms.CharField(
        label="Senha",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Digite sua senha",
                "autocomplete": "current-password",
            }
        ),
    )

    def clean_username(self):
        """Normaliza o e-mail para evitar falhas por letras maiúsculas."""
        return self.cleaned_data["username"].strip().lower()
    
# =========================================================
# FORMULÁRIO DE ATIVIDADE
# =========================================================

# ModelForm usado pelo professor para criar atividades.
# O __init__ limita o campo de turma às turmas pertencentes ao professor logado.
class AtividadeForm(forms.ModelForm):

    # O gabarito pertence ao model Gabarito, separado de Atividade.
    # Este campo recebe o arquivo no mesmo formulário de criação/edição; a view
    # valida o código e salva o registro relacionado depois de salvar a atividade.
    arquivo_gabarito = forms.FileField(
        label="Arquivo de gabarito",
        required=False,
        widget=forms.FileInput(
            attrs={"accept": ".py,.js,.html,.css"}
        ),
    )

    class Meta:
        model = Atividade

        fields = [
            "titulo",
            "descricao",
            "local_envio",
            "arquivo_atividade",
            "id_turma",
            "id_linguagem",
            "data_entrega",
            "nota_maxima",
        ]

        labels = {
            "titulo": "Nome da atividade",
            "descricao": "Descrição da atividade",
            "local_envio": "Local para enviar arquivo",
            "arquivo_atividade": "Arquivo da atividade",
            "id_turma": "Turma",
            "id_linguagem": "Tipo de linguagem",
            "data_entrega": "Prazo de entrega",
            "nota_maxima": "Nota máxima",
        }

        widgets = {

            "titulo": forms.TextInput(
                attrs={
                    "placeholder": "Digite o nome da atividade"
                }
            ),

            "descricao": forms.Textarea(
                attrs={
                    "placeholder": "Digite as instruções e os detalhes da atividade",
                    "rows": 5,
                }
            ),

            "local_envio": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Envio de arquivo .py",
                    "data-placeholder-pt": "Ex.: Envio de arquivo .py",
                    "data-placeholder-en": "Ex.: .py file submission",
                }
            ),

            "arquivo_atividade": forms.FileInput(),

            "id_turma": forms.Select(),

            "id_linguagem": forms.Select(),

            "data_entrega": forms.DateInput(
                attrs={
                    "type": "date"
                }
            ),

            "nota_maxima": forms.NumberInput(
                attrs={
                    "placeholder": "Ex.: 10",
                    "min": "0",
                    "max": "10",
                    "step": "0.1",
                }
            ),
        }

    def __init__(self, *args, professor=None, **kwargs):

        super().__init__(*args, **kwargs)

        # Professor só pode selecionar as próprias turmas
        if professor is not None:

            self.fields["id_turma"].queryset = (
                Turma.objects.filter(
                    id_usuario_prof=professor
                ).order_by("nome")
            )

        else:

            self.fields["id_turma"].queryset = (
                Turma.objects.none()
            )

        # Mostra as linguagens cadastradas
        self.fields["id_linguagem"].queryset = (
            LinguagemProgramacao.objects.all().order_by("nome")
        )
        
# =========================================================
# FORMULÁRIO DE TURMA
# =========================================================

# =========================================================
# FORMULÁRIO DE TURMA
# =========================================================

# ModelForm usado para criar e editar turmas.
# Ele trabalha diretamente com os campos definidos no model Turma.
class TurmaForm(forms.ModelForm):

    class Meta:
        model = Turma

        fields = [
            "nome",
            "descricao",
            "ano_semestre",
        ]

        labels = {
            "nome": "Nome da turma",
            "descricao": "Descrição",
            "ano_semestre": "Ano/Semestre",
        }

        widgets = {
            "nome": forms.TextInput(
                attrs={
                    "placeholder": "Digite o nome da turma"
                }
            ),

            "descricao": forms.Textarea(
                attrs={
                    "placeholder": "Digite uma descrição para a turma",
                    "rows": 4,
                }
            ),

            "ano_semestre": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: 2026/2"
                }
            ),
        }

    def __init__(self, *args, professor=None, **kwargs):
        super().__init__(*args, **kwargs)

        # Guarda o professor que está criando a turma
        self.professor = professor
        
# =========================================================
# FORMULÁRIO PARA ENTRAR EM UMA TURMA
# =========================================================

# Formulário simples (não ModelForm) porque sua função principal é validar um código de acesso.
# Depois da validação, a turma encontrada fica disponível em self.turma para a view usar.
class EntrarTurmaForm(forms.Form):

    codigo_acesso = forms.CharField(
        label="Código da turma",
        max_length=8,
        widget=forms.TextInput(
            attrs={
                "placeholder": "D I G I T E  O  C Ó D I G O",
                "maxlength": "8",
                "autocomplete": "off",
            }
        ),
    )

    def __init__(self, *args, aluno=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.aluno = aluno

    # =====================================================
    # VALIDAÇÃO DO CÓDIGO
    # =====================================================

    # Valida o código informado e guarda a Turma encontrada para a view reutilizar.
    def clean_codigo_acesso(self):

        codigo = self.cleaned_data["codigo_acesso"]

        # Remove espaços e transforma em maiúsculo
        codigo = codigo.strip().upper()

        # Procura uma turma com esse código
        try:

            turma = Turma.objects.get(
                codigo_acesso=codigo
            )

        except Turma.DoesNotExist:

            raise forms.ValidationError(
                "Nenhuma turma foi encontrada com esse código."
            )

        if self.aluno is not None and turma.alunos_vinculados.filter(
            id_usuario_aluno=self.aluno
        ).exists():
            raise forms.ValidationError(
                "Você já está cadastrado nessa turma."
            )

        # Guardamos a turma encontrada para a view utilizar
        self.turma = turma

        return codigo
    
    # =========================================================
# EDITAR PERFIL / DADOS CADASTRAIS
# =========================================================

# Formulário usado na página de Configurações.
# Ele recebe Usuario e PerfilUsuario porque os dados editáveis estão divididos entre esses dois models.
class EditarPerfilForm(forms.Form):

    # =====================================================
    # FOTO DE PERFIL
    # =====================================================

    foto_perfil = forms.ImageField(
        label="Foto de perfil",
        required=False,
        widget=forms.ClearableFileInput(
            attrs={
                "class": "config-input config-file-input",
                "accept": "image/*",
            }
        ),
    )

    # =====================================================
    # NOME COMPLETO
    # =====================================================

    nome_completo = forms.CharField(
        label="Nome completo",
        max_length=150,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Nome completo",
                "class": "config-input",
            }
        ),
    )

    # =====================================================
    # E-MAIL
    # =====================================================

    email = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(
            attrs={
                "placeholder": "seuemail@exemplo.com",
                "class": "config-input",
            }
        ),
    )

    # =====================================================
    # CPF
    # =====================================================

    cpf = forms.CharField(
        label="CPF",
        max_length=14,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "000.000.000-00",
                "maxlength": "14",
                "class": "config-input",
            }
        ),
    )

    # =====================================================
    # ENDEREÇO
    # =====================================================

    endereco = forms.CharField(
        label="Endereço",
        max_length=255,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Rua, número, bairro, cidade",
                "class": "config-input",
            }
        ),
    )

    # =====================================================
    # DADOS DO RESPONSÁVEL
    # =====================================================

    nome_responsavel = forms.CharField(
        label="Nome do responsável",
        max_length=150,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Nome do responsável",
                "class": "config-input",
            }
        ),
    )

    telefone_responsavel = forms.CharField(
        label="Telefone do responsável",
        max_length=20,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "(00) 00000-0000",
                "class": "config-input",
            }
        ),
    )

    # =====================================================
    # INICIALIZAÇÃO
    # =====================================================

    def __init__(
        self,
        *args,
        usuario=None,
        perfil=None,
        **kwargs
    ):
        super().__init__(*args, **kwargs)

        self.usuario = usuario
        self.perfil = perfil

        # ---------------------------------------------
        # Dados atuais do usuário
        # ---------------------------------------------

        if usuario and not self.is_bound:
            self.fields["nome_completo"].initial = (
                usuario.nome_completo
            )

            self.fields["email"].initial = (
                usuario.email
            )

        # ---------------------------------------------
        # Dados atuais do perfil
        # ---------------------------------------------

        if perfil and not self.is_bound:
            self.fields["cpf"].initial = (
                perfil.cpf
            )

            self.fields["endereco"].initial = (
                perfil.endereco
            )

            self.fields["nome_responsavel"].initial = (
                perfil.nome_responsavel
            )

            self.fields["telefone_responsavel"].initial = (
                perfil.telefone_responsavel
            )

        # ---------------------------------------------
        # Professor não possui dados de responsável
        # ---------------------------------------------

        if (
            perfil
            and perfil.tipo_perfil
            == PerfilUsuario.TipoPerfil.PROFESSOR
        ):
            self.fields.pop(
                "nome_responsavel",
                None
            )

            self.fields.pop(
                "telefone_responsavel",
                None
            )

    # =====================================================
    # VALIDAÇÃO DO E-MAIL
    # =====================================================

    # clean_<campo> é executado pelo Django durante is_valid() para validar e normalizar este campo.
    def clean_email(self):

        email = (
            self.cleaned_data["email"]
            .strip()
            .lower()
        )

        consulta = Usuario.objects.filter(
            email=email
        )

        if self.usuario:
            consulta = consulta.exclude(
                pk=self.usuario.pk
            )

        if consulta.exists():
            raise forms.ValidationError(
                "Já existe uma conta com esse e-mail."
            )

        return email

    # =====================================================
    # VALIDAÇÃO DO CPF
    # =====================================================

    # Remove a máscara do CPF, valida os dígitos e verifica duplicidade no banco.
    def clean_cpf(self):

        cpf = self.cleaned_data.get(
            "cpf",
            ""
        )

        cpf = "".join(
            caractere
            for caractere in cpf
            if caractere.isdigit()
        )

        if not cpf:
            return ""

        if not validar_cpf(cpf):
            raise forms.ValidationError(
                "Digite um CPF válido."
            )

        consulta = PerfilUsuario.objects.filter(
            cpf=cpf
        )

        if self.perfil:
            consulta = consulta.exclude(
                pk=self.perfil.pk
            )

        if consulta.exists():
            raise forms.ValidationError(
                "Este CPF já está cadastrado."
            )

        return cpf

    # =====================================================
    # SALVAR ALTERAÇÕES
    # =====================================================

    # Salva os dados validados. set_password é essencial para não armazenar a senha em texto puro.
    def save(self):

        usuario = self.usuario
        perfil = self.perfil

        # ---------------------------------------------
        # Atualiza dados do Usuario
        # ---------------------------------------------

        usuario.nome_completo = (
            self.cleaned_data["nome_completo"]
        )

        usuario.email = (
            self.cleaned_data["email"]
        )

        usuario.save(
            update_fields=[
                "nome_completo",
                "email",
            ]
        )

        # ---------------------------------------------
        # Atualiza dados do PerfilUsuario
        # ---------------------------------------------

        if perfil:

            perfil.cpf = (
                self.cleaned_data.get("cpf")
                or None
            )

            perfil.endereco = (
                self.cleaned_data.get(
                    "endereco",
                    ""
                )
            )

            # -----------------------------------------
            # FOTO DE PERFIL
            # -----------------------------------------

            nova_foto = self.cleaned_data.get(
                "foto_perfil"
            )

            if nova_foto:
                perfil.foto_perfil = nova_foto

            # -----------------------------------------
            # Dados específicos do aluno
            # -----------------------------------------

            if (
                perfil.tipo_perfil
                == PerfilUsuario.TipoPerfil.ALUNO
            ):

                perfil.nome_responsavel = (
                    self.cleaned_data.get(
                        "nome_responsavel",
                        ""
                    )
                )

                perfil.telefone_responsavel = (
                    self.cleaned_data.get(
                        "telefone_responsavel",
                        ""
                    )
                )

            perfil.save()

        return usuario