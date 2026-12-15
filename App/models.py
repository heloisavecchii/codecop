from django.db import models
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
import secrets


#=================================================
#CODTURMA
#==================================================

ALFABETO_CODIGO = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
 
 
# gera um codigo de acesso com 6 caracteres aleatorios com letras e numeros definidos em ALFABETO_CODIGO, 
# usando secrets.choice para a aleatoriedade. depois, salva em codigo_acesso da turma.
def gerar_codigo_turma(tamanho=6):
 
    return "".join(
        secrets.choice(ALFABETO_CODIGO)
        for _ in range(tamanho)
    )

# =========================================================
# USUÁRIO
# =========================================================

# CLASSE UsuarioManager: Gerenciador personalizado de contas; define como criar usuários e superusuários com e-mail como identificador.
class UsuarioManager(BaseUserManager):

    # responsavel pela criação de um usuario comum, definindo informçãoes importantes (como nome completo, email e senha)
    # e salva as informações no banco de dados e a senha com set_password() para garantir que seja armazenada de forma segura.
    def create_user(self, email, nome_completo=None, password=None, **extra_fields):

        if not email:
            raise ValueError("O usuário precisa de um email.")

        email = self.normalize_email(email)

        nome_completo = nome_completo or extra_fields.get("nome_completo") or ""
        nome_completo = nome_completo.strip()

        usuario = self.model(
            email=email,
            nome_completo=nome_completo,
            **extra_fields # Permite passar campos extras como status, is_staff, etc.
            
        )

        usuario.set_password(password)

        usuario.save(using=self._db)

        return usuario


    # cria o super_usuario/administrador da pagina do sistema. ele é responsavel por ter acesso a todas as funcionalidades do sistema, 
    # incluindo a criação de outros usuários e a modificação de dados sensíveis.
    def create_superuser(self, email, nome_completo=None, password=None, **extra_fields):

        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault(
            "status",
            Usuario.Status.ATIVO
        )

        if extra_fields.get("is_staff") is not True: # is_staff significa que o usuário tem acesso ao painel administrativo do Django
            raise ValueError(
                "Superusuário precisa ter is_staff=True."
            )

        if extra_fields.get("is_superuser") is not True: # is_superuser significa que o usuário tem permissões de superusuário, podendo gerenciar outros usuários e permissões
            raise ValueError(
                "Superusuário precisa ter is_superuser=True."
            )

        return self.create_user(
            email,
            nome_completo,
            password,
            **extra_fields
        )


# essa class define como o usuario é representado no banco de dados, incluindo campos como email, nome completo, 
# status, data de cadastro e permissões. 

class Usuario(AbstractBaseUser, PermissionsMixin): # AbstractBaseUser fornece funcionalidades básicas de autenticação, como gerenciamento de senha e autenticação; 
                                                   # PermissionsMixin adiciona suporte a permissões e grupos;

    class Status(models.TextChoices): # define as opções de status para o usuário, permitindo que o sistema diferencie entre usuários ativos e inativos.
        ATIVO = "ativo", "Ativo"
        INATIVO = "inativo", "Inativo"

    # ESTUDO | CAMPO id_usuario: Armazena o dado «id usuario» deste registro. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_usuario = models.AutoField(
        primary_key=True
    )
    email = models.EmailField(
        unique=True
    )

    # define o nome usado na interface (Ex: "Bem-vindo(a), Heloísa!")    
    nome_completo = models.CharField(
        max_length=150,
        default="",
        blank=True
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ATIVO
    )

    # ESTUDO | CAMPO data_cadastro: Data em que o registro foi criado. Tipo DateTimeField: Data e hora.
    data_cadastro = models.DateTimeField(
        auto_now_add=True
    )

    # ESTUDO | CAMPO is_staff: Indica acesso administrativo ao painel do Django. Tipo BooleanField: Valor verdadeiro/falso.
    is_staff = models.BooleanField(
        default=False
    )

    objects = UsuarioManager() 

    USERNAME_FIELD = "email"

    REQUIRED_FIELDS = []


    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"


    # __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):
        return self.email


    # Propriedade calculada: retorna True quando status é ATIVO. Não é um campo separado no banco.
    @property
    def is_active(self):
        return self.status == self.Status.ATIVO


    # Ao atribuir usuario.is_active = True/False, traduz o booleano para o campo status; salvar no banco ainda requer save().
    @is_active.setter
    def is_active(self, value):

        self.status = (
            self.Status.ATIVO
            if value
            else self.Status.INATIVO
        )


    # Retorna True se existir um PerfilUsuario do tipo informado para este usuário.
    # Consulta o relacionamento perfis e devolve True/False conforme exista o perfil solicitado. 
    # Usado para autorizar interfaces de aluno ou professor.
    def tem_perfil(self, tipo_perfil):

        return self.perfis.filter(
            tipo_perfil=tipo_perfil
        ).exists()

    # ESTUDO | meus_alunos(): Busca usuários matriculados em turmas lecionadas pelo usuário atual; distinct() elimina 
    # repetições quando um aluno está em mais de uma turma.
    def meus_alunos(self):
 
        """Todos os alunos das turmas que este professor leciona."""
 
        return Usuario.objects.filter(
            turmas_matriculadas__id_turma__id_usuario_prof=self
        ).distinct()
 
 
    # ESTUDO | meus_professores(): Busca os professores das turmas nas quais o usuário atual é aluno; distinct() evita professores repetidos.
    def meus_professores(self):
 
        """Todos os professores das turmas em que este aluno está."""
 
        return Usuario.objects.filter(
            turmas_lecionadas__alunos_vinculados__id_usuario_aluno=self                 
        ).distinct()
 

# =========================================================
# PERFIL DO USUÁRIO
# =========================================================

# Separa os dados de perfil dos dados de autenticação do Usuario.
# Um mesmo usuário pode ter perfil de aluno ou professor; a relação é feita por ForeignKey.
# ESTUDO | CLASSE PerfilUsuario: Complementa a conta com papel aluno/professor e dados cadastrais. A relação com Usuario é ForeignKey (1:N), limitada por unique_together para impedir dois perfis do mesmo tipo.
class PerfilUsuario(models.Model):

    class TipoPerfil(models.TextChoices):
        ALUNO = "aluno", "Aluno"
        PROFESSOR = "professor", "Professor"

    # ESTUDO | CAMPO id_perfil: Referência ao perfil cadastral. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_perfil = models.AutoField(
        primary_key=True
    )

    # ESTUDO | CAMPO id_usuario: Armazena o dado «id usuario» deste registro. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_usuario = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="perfis"
    )

    # ESTUDO | CAMPO tipo_perfil: Armazena o dado «tipo perfil» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    tipo_perfil = models.CharField(
        max_length=10,
        choices=TipoPerfil.choices
    )

    # ESTUDO | CAMPO status: Estado do registro, conforme choices definidos no model. Tipo CharField: Texto curto com comprimento máximo configurado.
    status = models.CharField(
        max_length=10,
        choices=Usuario.Status.choices,
        default=Usuario.Status.ATIVO
    )
    
    # ESTUDO | CAMPO cpf: Armazena o dado «cpf» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    cpf = models.CharField(
        max_length=14,
        unique=True,
        null=True,
        blank=True,
        help_text="Somente números, sem pontos ou traço.",
    )
 
 
    # ESTUDO | CAMPO endereco: Armazena o dado «endereco» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    endereco = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )
 
    # ESTUDO | CAMPO nome_responsavel: Armazena o dado «nome responsavel» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    nome_responsavel = models.CharField(
        max_length=150,
        blank=True,
        help_text="Preenchido apenas para perfis de aluno.",
    )
 
 
    # ESTUDO | CAMPO telefone_responsavel: Armazena o dado «telefone responsavel» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    telefone_responsavel = models.CharField(
        max_length=20,
        blank=True,
        help_text="Preenchido apenas para perfis de aluno.",
    )
    
    # ESTUDO | CAMPO foto_perfil: Armazena o dado «foto perfil» deste registro. Tipo ImageField: Arquivo de imagem.
    foto_perfil = models.ImageField(
    upload_to="fotos_perfil/",
    null=True,
    blank=True
)
 


    class Meta:

        verbose_name = "Perfil de Usuário"

        verbose_name_plural = "Perfis de Usuário"

        unique_together = (
            "id_usuario",
            "tipo_perfil"
        )


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"{self.id_usuario.email} "
            f"({self.get_tipo_perfil_display()})"
        )
      

# =========================================================
# INTERVENÇÃO DO PROFESSOR
# =========================================================

# Registra intervenções do professor relacionadas a um aluno e a uma atividade.
# As ForeignKeys permitem descobrir quem recebeu a intervenção e em qual atividade.
# ESTUDO | CLASSE IntervencaoProf: Registra ações pedagógicas direcionadas a um aluno e uma atividade, com descrição, plano e data.
class IntervencaoProf(models.Model):

    id_intervencao = models.AutoField(
        primary_key=True
    )
    id_aluno = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="intervencoes_recebidas"
    )
    id_atividade = models.ForeignKey(
        "Atividade",
        on_delete=models.CASCADE,
        related_name="intervencoes"
    )

    descricao = models.TextField()

    plano_acao = models.TextField()


    data_intervencao = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = "Intervenção do Professor"

        verbose_name_plural = (
            "Intervenções do Professor"
        )


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"Intervenção em "
            f"{self.id_aluno.email} - "
            f"{self.id_atividade}"
        )


# =========================================================
# TURMA
# =========================================================

# Representa uma turma criada por um professor.
# O professor é ligado à turma por ForeignKey e o código de acesso permite a entrada dos alunos.
# ESTUDO | CLASSE Turma: Conjunto de alunos e atividades administrado por um professor; possui código único de ingresso.
class Turma(models.Model):

    id_turma = models.AutoField(
        primary_key=True
    )

    nome = models.CharField(
        max_length=100
    )

    descricao = models.TextField(
        blank=True
    )

    ano_semestre = models.CharField(
        max_length=10,
        help_text="Ex.: 2026/1"
    )

    id_usuario_prof = models.ForeignKey(
        Usuario,
        on_delete=models.SET_NULL,
        null=True,
        related_name="turmas_lecionadas",
        help_text="Professor responsável pela turma"
    )

    data_cadastro = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = "Turma"

        verbose_name_plural = "Turmas"


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"{self.nome} "
            f"({self.ano_semestre})"
        )

    # ESTUDO | CAMPO codigo_acesso: Código único que o aluno informa ao entrar na turma. Tipo CharField: Texto curto com comprimento máximo configurado.
    codigo_acesso = models.CharField(
        max_length=8,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        help_text=(
            "Gerado automaticamente ao salvar a turma"
        )
    )

    # Sobrescreve o save da turma para gerar um código de acesso quando ainda não existe.
    # ESTUDO | save(): Personaliza o salvamento: se a turma ainda não possui código, tenta gerar um código não utilizado até dez vezes e então chama super().save(). A coluna unique também protege a unicidade no banco.
    def save(self, *args, **kwargs):
        if not self.codigo_acesso:
            for _ in range(10):
                codigo = gerar_codigo_turma()
                existe = Turma.objects.filter(
                    codigo_acesso=codigo
                ).exists()

                if not existe:
                    self.codigo_acesso = codigo
                    break

        super().save(*args, **kwargs)

    # ESTUDO | total_alunos(): Propriedade que conta registros em AlunoTurma relacionados à turma; acessada como turma.total_alunos, sem parênteses.
    @property
    def total_alunos(self):
        return self.alunos_vinculados.count()

    # ESTUDO | total_atividades(): Propriedade que conta as atividades vinculadas à turma, acessada como turma.total_atividades.
    @property
    def total_atividades(self):
        return self.atividades.count()


# =========================================================
# ALUNO / TURMA
# =========================================================

# Model intermediário que representa a matrícula de um aluno em uma turma.
# unique_together impede que o mesmo aluno seja matriculado duas vezes na mesma turma.
# ESTUDO | CLASSE AlunoTurma: Tabela intermediária de matrículas, responsável por implementar a relação conceitual N:N entre alunos e turmas.
class AlunoTurma(models.Model):

    # ESTUDO | CAMPO id_aluno_turma: Armazena o dado «id aluno turma» deste registro. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_aluno_turma = models.AutoField(
        primary_key=True
    )

    # ESTUDO | CAMPO id_turma: Referência à turma correspondente. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_turma = models.ForeignKey(
        Turma,
        on_delete=models.CASCADE,
        related_name="alunos_vinculados"
    )

    # ESTUDO | CAMPO id_usuario_aluno: Referência à conta do aluno. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_usuario_aluno = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="turmas_matriculadas"
    )

    # ESTUDO | CAMPO id_perfil: Referência ao perfil cadastral. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_perfil = models.ForeignKey(
        PerfilUsuario,
        on_delete=models.CASCADE,
        related_name="vinculos_turma"
    )

    # ESTUDO | CAMPO data_ingresso: Data da matrícula do aluno na turma. Tipo DateTimeField: Data e hora.
    data_ingresso = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = "Aluno da Turma"

        verbose_name_plural = (
            "Alunos das Turmas"
        )

        unique_together = (
            "id_turma",
            "id_usuario_aluno"
        )


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"{self.id_usuario_aluno.email} "
            f"em {self.id_turma.nome}"
        )


# =========================================================
# LINGUAGEM DE PROGRAMAÇÃO
# =========================================================

# Guarda as linguagens aceitas pelo sistema e a extensão esperada de cada uma.
# Exemplo: Python pode usar '.py'; esse dado é usado na validação do envio.
# ESTUDO | CLASSE LinguagemProgramacao: Catálogo de linguagens permitidas e extensões dos arquivos aceitos.
class LinguagemProgramacao(models.Model):

    # ESTUDO | CAMPO id_linguagem: Referência à linguagem de programação escolhida. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_linguagem = models.AutoField(
        primary_key=True
    )

    # ESTUDO | CAMPO nome: Armazena o dado «nome» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    nome = models.CharField(
        max_length=50
    )

    # ESTUDO | CAMPO extensao_padrao: Armazena o dado «extensao padrao» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    extensao_padrao = models.CharField(
        max_length=10,
        help_text="Ex.: .py, .js"
    )

    # ESTUDO | CAMPO versao_suportada: Armazena o dado «versao suportada» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    versao_suportada = models.CharField(
        max_length=30,
        blank=True
    )

    # ESTUDO | CAMPO status: Estado do registro, conforme choices definidos no model. Tipo CharField: Texto curto com comprimento máximo configurado.
    status = models.CharField(
        max_length=10,
        choices=Usuario.Status.choices,
        default=Usuario.Status.ATIVO
    )


    class Meta:

        verbose_name = (
            "Linguagem de Programação"
        )

        verbose_name_plural = (
            "Linguagens de Programação"
        )


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):
        return self.nome


# =========================================================
# ATIVIDADE
# =========================================================

# Representa uma atividade criada pelo professor para uma turma.
# Ela relaciona professor, turma e linguagem e também armazena prazo, descrição, nota máxima e status.
# ESTUDO | CLASSE Atividade: Tarefa criada pelo professor para uma turma; inclui linguagem, enunciado, nota máxima e prazo.
class Atividade(models.Model):

    class Status(models.TextChoices):

        ATIVA = "ativa", "Ativa"

        INATIVA = "inativa", "Inativa"


    # ESTUDO | CAMPO id_atividade: Referência à atividade correspondente. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_atividade = models.AutoField(
        primary_key=True
    )


    # ESTUDO | CAMPO id_turma: Referência à turma correspondente. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_turma = models.ForeignKey(
        Turma,
        on_delete=models.CASCADE,
        related_name="atividades"
    )


    # ESTUDO | CAMPO id_usuario_prof: Referência ao professor responsável. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_usuario_prof = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="atividades_criadas"
    )

    # ESTUDO | CAMPO id_linguagem: Referência à linguagem de programação escolhida. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_linguagem = models.ForeignKey(
        LinguagemProgramacao,
        on_delete=models.PROTECT,
        related_name="atividades",
        null=True,
        blank=True
    )


    # ESTUDO | CAMPO titulo: Armazena o dado «titulo» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    titulo = models.CharField(
        max_length=150
    )


    # ESTUDO | CAMPO descricao: Armazena o dado «descricao» deste registro. Tipo TextField: Texto longo.
    descricao = models.TextField(
        default="Sem descrição"
    )


    # Campos complementares da atividade, exibidos no formulário do professor.
    # ESTUDO | CAMPO local_envio: Armazena o dado «local envio» deste registro. Tipo CharField: Texto curto com comprimento máximo configurado.
    local_envio = models.CharField(
        max_length=255,
        blank=True,
        default=""
    )


    # ESTUDO | CAMPO arquivo_atividade: Armazena o dado «arquivo atividade» deste registro. Tipo FileField: Caminho e acesso ao arquivo armazenado.
    arquivo_atividade = models.FileField(
        upload_to="atividades/",
        blank=True,
        default=""
    )


    # ESTUDO | CAMPO nota_maxima: Pontuação máxima definida para a atividade. Tipo DecimalField: Número decimal com precisão definida.
    nota_maxima = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=10
    )


    # ESTUDO | CAMPO data_cadastro: Data em que o registro foi criado. Tipo DateTimeField: Data e hora.
    data_cadastro = models.DateTimeField(
        auto_now_add=True
    )


    # ESTUDO | CAMPO data_entrega: Prazo limite associado à atividade. Tipo DateTimeField: Data e hora.
    data_entrega = models.DateTimeField()


    # ESTUDO | CAMPO status: Estado do registro, conforme choices definidos no model. Tipo CharField: Texto curto com comprimento máximo configurado.
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ATIVA
    )


    class Meta:

        verbose_name = "Atividade"

        verbose_name_plural = "Atividades"


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return self.titulo


# =========================================================
# GABARITO
# =========================================================

# Guarda o gabarito de uma atividade.
# OneToOneField significa que cada atividade pode ter no máximo um gabarito relacionado.
# ESTUDO | CLASSE Gabarito: Código de referência de uma atividade; OneToOneField evita múltiplos gabaritos para uma mesma atividade.
class Gabarito(models.Model):

    # ESTUDO | CAMPO id_gabarito: Referência ao código de referência da atividade. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_gabarito = models.AutoField(
        primary_key=True
    )


    # ESTUDO | CAMPO id_atividade: Referência à atividade correspondente. Tipo OneToOneField: Relação de no máximo um registro por objeto do outro lado (1:1).
    id_atividade = models.OneToOneField(
        Atividade,
        on_delete=models.CASCADE,
        related_name="gabarito"
    )


    # ESTUDO | CAMPO arquivo_gabarito: Arquivo de solução de referência do professor. Tipo FileField: Caminho e acesso ao arquivo armazenado.
    arquivo_gabarito = models.FileField(
        upload_to="gabaritos/"
    )


    # ESTUDO | CAMPO cod_gabarito: Conteúdo textual do gabarito usado na análise. Tipo TextField: Texto longo.
    cod_gabarito = models.TextField(
        help_text=(
            "Código-fonte do gabarito em texto, "
            "usado na comparação"
        )
    )


    # ESTUDO | CAMPO data_cadastro: Data em que o registro foi criado. Tipo DateTimeField: Data e hora.
    data_cadastro = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = "Gabarito"

        verbose_name_plural = "Gabaritos"


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"Gabarito de "
            f"{self.id_atividade.titulo}"
        )


# =========================================================
# ENVIO DO ALUNO
# =========================================================

# Representa a entrega de uma atividade por um aluno.
# O arquivo, a linguagem, a data, a nota e o status pertencem à entrega específica daquele aluno.
# ESTUDO | CLASSE Envio: Uma entrega de código realizada por aluno em uma atividade; unique_together evita duplicar a mesma combinação aluno/atividade.
class Envio(models.Model):

    class Status(models.TextChoices):

        ENVIADA = (
            "enviada",
            "Enviada"
        )

        EM_ANALISE = (
            "em_analise",
            "Em análise"
        )

        ANALISADA = (
            "analisada",
            "Analisada"
        )


    # ESTUDO | CAMPO id_envio: Referência ao envio analisado. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_envio = models.AutoField(
        primary_key=True
    )


    # ESTUDO | CAMPO id_atividade: Referência à atividade correspondente. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_atividade = models.ForeignKey(
        Atividade,
        on_delete=models.CASCADE,
        related_name="envios"
    )


    # ESTUDO | CAMPO id_usuario_aluno: Referência à conta do aluno. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_usuario_aluno = models.ForeignKey(
        Usuario,
        on_delete=models.CASCADE,
        related_name="envios_realizados"
    )


    # ESTUDO | CAMPO id_linguagem: Referência à linguagem de programação escolhida. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_linguagem = models.ForeignKey(
        LinguagemProgramacao,
        on_delete=models.PROTECT,
        related_name="envios"
    )


    # ESTUDO | CAMPO arquivo_cod: Arquivo de código submetido pelo aluno. Tipo FileField: Caminho e acesso ao arquivo armazenado.
    arquivo_cod = models.FileField(
        upload_to="envios/"
    )


    # Texto extraído do arquivo enviado.
    # Guardamos esse conteúdo para evitar reler o arquivo em toda análise
    # e para conseguir gerar embeddings/comparações de forma consistente.
    # ESTUDO | CAMPO cod_fonte: Texto do código enviado, disponível para comparação sem reler o arquivo. Tipo TextField: Texto longo.
    cod_fonte = models.TextField(
        null=True,
        blank=True,
        help_text="Texto do código extraído do arquivo, usado nas comparações"
    )


    # A nota pertence à entrega específica
    # realizada pelo aluno.
    #
    # Ela começa vazia e será preenchida
    # quando o professor corrigir.

    # ESTUDO | CAMPO nota: Avaliação atribuída ao envio; pode ficar vazia até a correção. Tipo DecimalField: Número decimal com precisão definida.
    nota = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True
    )


    # ESTUDO | CAMPO data_envio: Momento em que o arquivo foi enviado. Tipo DateTimeField: Data e hora.
    data_envio = models.DateTimeField(
        auto_now_add=True
    )


    # ESTUDO | CAMPO status: Estado do registro, conforme choices definidos no model. Tipo CharField: Texto curto com comprimento máximo configurado.
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ENVIADA
    )


    class Meta:

        verbose_name = "Envio"

        verbose_name_plural = "Envios"

        unique_together = (
            "id_atividade",
            "id_usuario_aluno"
        )


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"Envio de "
            f"{self.id_usuario_aluno.email} - "
            f"{self.id_atividade.titulo}"
        )


# =========================================================
# RESULTADO DA ANÁLISE
# =========================================================

# Armazena o resultado da análise de um envio.
# A relação OneToOne garante um único resultado de análise para cada envio.
# ESTUDO | CLASSE ResultadoAnalise: Armazena a análise gerada para um envio: similaridades, sinais heurísticos, resumo e detalhes JSON. Envio pode existir antes do resultado.
class ResultadoAnalise(models.Model):

    # ESTUDO | CAMPO id_resultado: Referência ao resultado de análise. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_resultado = models.AutoField(
        primary_key=True
    )


    # ESTUDO | CAMPO id_envio: Referência ao envio analisado. Tipo OneToOneField: Relação de no máximo um registro por objeto do outro lado (1:1).
    id_envio = models.OneToOneField(
        Envio,
        on_delete=models.CASCADE,
        related_name="resultado"
    )


    # ESTUDO | CAMPO similaridade_global: Percentual de semelhança com outros envios. Tipo DecimalField: Número decimal com precisão definida.
    similaridade_global = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text=(
            "% de similaridade com outros envios"
        )
    )


    # ESTUDO | CAMPO similaridade_gabarito: Percentual de semelhança com a referência do professor. Tipo DecimalField: Número decimal com precisão definida.
    similaridade_gabarito = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        help_text=(
            "% de similaridade com o gabarito"
        )
    )


    # Índice heurístico produzido pela análise automática.
    # IMPORTANTE: este valor NÃO comprova autoria por IA.
    # Ele representa apenas sinais estilísticos estimados pelo modelo.
    # ESTUDO | CAMPO percentual_ia: Índice heurístico de sinais estilísticos, não comprovação de autoria por IA. Tipo DecimalField: Número decimal com precisão definida.
    percentual_ia = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text=(
            "Índice heurístico de sinais compatíveis com geração por IA (0 a 100)"
        )
    )


    # ESTUDO | CAMPO indicativo_plagio: Sinalizador de possível similaridade suspeita, não veredito. Tipo BooleanField: Valor verdadeiro/falso.
    indicativo_plagio = models.BooleanField(
        default=False
    )


    # ESTUDO | CAMPO indicativo_ia: Sinalizador heurístico relacionado à IA, não prova conclusiva. Tipo BooleanField: Valor verdadeiro/falso.
    indicativo_ia = models.BooleanField(
        default=False
    )


    # ESTUDO | CAMPO resumo_analise: Resumo textual da avaliação automática. Tipo TextField: Texto longo.
    resumo_analise = models.TextField(
        blank=True
    )


    # Guarda o JSON estruturado devolvido pela análise: acertos, erros,
    # recomendações, critérios de nota e trechos suspeitos.
    # ESTUDO | CAMPO detalhes_json: Estrutura JSON com dados detalhados da análise. Tipo JSONField: Dados estruturados em JSON.
    detalhes_json = models.JSONField(
        default=dict,
        blank=True
    )


    # ESTUDO | CAMPO data_analise: Armazena o dado «data analise» deste registro. Tipo DateTimeField: Data e hora.
    data_analise = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = (
            "Resultado de Análise"
        )

        verbose_name_plural = (
            "Resultados de Análise"
        )


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"Resultado do envio "
            f"#{self.id_envio_id}"
        )


# =========================================================
# COMPARAÇÃO ENTRE ENVIOS
# =========================================================

# ESTUDO | CLASSE ComparacaoEnvios: Registra a similaridade entre dois envios e o método utilizado; unique_together impede duplicidade do mesmo par ordenado.
class ComparacaoEnvios(models.Model):

    # ESTUDO | CAMPO id_comparacao: Referência à comparação de dois envios. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_comparacao = models.AutoField(primary_key=True)

    # ESTUDO | CAMPO id_envio_a: Primeiro código participante da comparação. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_envio_a = models.ForeignKey(
        Envio,
        on_delete=models.CASCADE,
        related_name="comparacoes_como_a"
    )

    # ESTUDO | CAMPO id_envio_b: Segundo código participante da comparação. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_envio_b = models.ForeignKey(
        Envio,
        on_delete=models.CASCADE,
        related_name="comparacoes_como_b"
    )

    # ESTUDO | CAMPO percentual_similaridade: Métrica percentual calculada para o par de códigos. Tipo DecimalField: Número decimal com precisão definida.
    percentual_similaridade = models.DecimalField(
        max_digits=5,
        decimal_places=2
    )

    # ESTUDO | CAMPO metodo: Identifica a técnica de comparação empregada. Tipo CharField: Texto curto com comprimento máximo configurado.
    metodo = models.CharField(
        max_length=80,
        default="hibrido_embedding_estrutura",
        help_text="Método usado na comparação"
    )

    # ESTUDO | CAMPO data_comparacao: Armazena o dado «data comparacao» deste registro. Tipo DateTimeField: Data e hora.
    data_comparacao = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Comparação entre Envios"
        verbose_name_plural = "Comparações entre Envios"
        unique_together = ("id_envio_a", "id_envio_b")

    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):
        return (
            f"Envio #{self.id_envio_a_id} x "
            f"Envio #{self.id_envio_b_id}: "
            f"{self.percentual_similaridade}%"
        )


# =========================================================
# TRECHO SIMILAR
# =========================================================

# ESTUDO | CLASSE TrechoSimilar: Guarda intervalo de linhas, conteúdo e índice de correspondência de um trecho comparado.
class TrechoSimilar(models.Model):

    # ESTUDO | CAMPO id_trecho: Armazena o dado «id trecho» deste registro. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_trecho = models.AutoField(primary_key=True)

    # ESTUDO | CAMPO id_comparacao: Referência à comparação de dois envios. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_comparacao = models.ForeignKey(
        ComparacaoEnvios,
        on_delete=models.CASCADE,
        related_name="trechos",
        null=True,
        blank=True
    )

    # ESTUDO | CAMPO id_envio: Referência ao envio analisado. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_envio = models.ForeignKey(
        Envio,
        on_delete=models.CASCADE,
        related_name="trechos_similares",
        null=True,
        blank=True
    )

    # ESTUDO | CAMPO id_gabarito: Referência ao código de referência da atividade. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_gabarito = models.ForeignKey(
        Gabarito,
        on_delete=models.CASCADE,
        related_name="trechos_similares",
        null=True,
        blank=True
    )

    # ESTUDO | CAMPO linha_inicio: Primeira linha de um trecho comparado. Tipo PositiveIntegerField: Número inteiro não negativo.
    linha_inicio = models.PositiveIntegerField()
    # ESTUDO | CAMPO linha_fim: Última linha do trecho comparado. Tipo PositiveIntegerField: Número inteiro não negativo.
    linha_fim = models.PositiveIntegerField()
    # ESTUDO | CAMPO trecho_codigo: Armazena o dado «trecho codigo» deste registro. Tipo TextField: Texto longo.
    trecho_codigo = models.TextField()
    # ESTUDO | CAMPO percentual_match: Métrica de correspondência para o trecho. Tipo DecimalField: Número decimal com precisão definida.
    percentual_match = models.DecimalField(max_digits=5, decimal_places=2)

    class Meta:
        verbose_name = "Trecho Similar"
        verbose_name_plural = "Trechos Similares"

    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):
        return f"Trecho {self.linha_inicio}-{self.linha_fim}"


# =========================================================
# EMBEDDING / VETOR DO CÓDIGO
# =========================================================

# ESTUDO | CLASSE EmbeddingCodigo: Representação vetorial de um código (envio ou gabarito) para análise matemática de similaridade.
class EmbeddingCodigo(models.Model):
    """
    Armazena os vetores gerados pela API de embeddings do Gemini.

    Em MySQL Community o vetor fica em JSON e a similaridade cosseno é
    calculada pela aplicação Python. Assim não dependemos do HeatWave.
    """

    # ESTUDO | CAMPO id_embedding: Armazena o dado «id embedding» deste registro. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_embedding = models.AutoField(primary_key=True)

    # ESTUDO | CAMPO id_envio: Referência ao envio analisado. Tipo OneToOneField: Relação de no máximo um registro por objeto do outro lado (1:1).
    id_envio = models.OneToOneField(
        Envio,
        on_delete=models.CASCADE,
        related_name="embedding_codigo",
        null=True,
        blank=True
    )

    # ESTUDO | CAMPO id_gabarito: Referência ao código de referência da atividade. Tipo OneToOneField: Relação de no máximo um registro por objeto do outro lado (1:1).
    id_gabarito = models.OneToOneField(
        Gabarito,
        on_delete=models.CASCADE,
        related_name="embedding_codigo",
        null=True,
        blank=True
    )

    # ESTUDO | CAMPO vetor: Sequência de números que representa semanticamente o código. Tipo JSONField: Dados estruturados em JSON.
    vetor = models.JSONField(
        help_text="Lista de números do embedding gerado pelo Gemini"
    )

    # ESTUDO | CAMPO modelo: Identificador do modelo que gerou o vetor. Tipo CharField: Texto curto com comprimento máximo configurado.
    modelo = models.CharField(max_length=100)
    # ESTUDO | CAMPO dimensoes: Quantidade de componentes do vetor. Tipo PositiveIntegerField: Número inteiro não negativo.
    dimensoes = models.PositiveIntegerField()
    # ESTUDO | CAMPO hash_conteudo: Assinatura do conteúdo para identificar versões do código. Tipo CharField: Texto curto com comprimento máximo configurado.
    hash_conteudo = models.CharField(max_length=64, db_index=True)
    # ESTUDO | CAMPO data_atualizacao: Armazena o dado «data atualizacao» deste registro. Tipo DateTimeField: Data e hora.
    data_atualizacao = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Embedding de Código"
        verbose_name_plural = "Embeddings de Código"

    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):
        origem = (
            f"envio #{self.id_envio_id}"
            if self.id_envio_id
            else f"gabarito #{self.id_gabarito_id}"
        )
        return f"Embedding de {origem}"


# =========================================================
# FEEDBACK
# =========================================================

# Armazena feedback associado a um ResultadoAnalise.
# A relação OneToOne evita vários registros de feedback para o mesmo resultado.
# ESTUDO | CLASSE Feedback: Comentários e recomendações ligados a um resultado de análise, incluindo texto do professor e do sistema.
class Feedback(models.Model):

    # ESTUDO | CAMPO id_feedback: Armazena o dado «id feedback» deste registro. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_feedback = models.AutoField(
        primary_key=True
    )


    # ESTUDO | CAMPO id_resultado: Referência ao resultado de análise. Tipo OneToOneField: Relação de no máximo um registro por objeto do outro lado (1:1).
    id_resultado = models.OneToOneField(
        ResultadoAnalise,
        on_delete=models.CASCADE,
        related_name="feedback"
    )


    # Comentário escrito pelo professor
    # que será mostrado ao aluno
    # em desempenho.html.

    # ESTUDO | CAMPO feedback_professor: Comentário redigido pelo professor. Tipo TextField: Texto longo.
    feedback_professor = models.TextField(
        blank=True
    )


    # Feedback que futuramente poderá
    # ser produzido pela análise automática.

    # ESTUDO | CAMPO feedback_sistema: Comentário produzido pelo sistema. Tipo TextField: Texto longo.
    feedback_sistema = models.TextField(
        blank=True
    )


    # ESTUDO | CAMPO recomendacoes: Orientações de melhoria para o estudante. Tipo TextField: Texto longo.
    recomendacoes = models.TextField(
        blank=True
    )


    # ESTUDO | CAMPO data_feedback: Armazena o dado «data feedback» deste registro. Tipo DateTimeField: Data e hora.
    data_feedback = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = "Feedback"

        verbose_name_plural = "Feedbacks"


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"Feedback do resultado "
            f"#{self.id_resultado_id}"
        )


# =========================================================
# RELATÓRIO DA ANÁLISE
# =========================================================

# Representa arquivos de relatório gerados a partir de um resultado de análise.
# A ForeignKey permite relacionar relatórios ao resultado correspondente.
# ESTUDO | CLASSE AnaliseRelatorio: Arquivo de relatório associado a um ResultadoAnalise; vários relatórios podem apontar para um resultado.
class AnaliseRelatorio(models.Model):

    # ESTUDO | CAMPO id_relatorio: Armazena o dado «id relatorio» deste registro. Tipo AutoField: Identificador numérico gerado automaticamente (chave primária quando primary_key=True).
    id_relatorio = models.AutoField(
        primary_key=True
    )


    # ESTUDO | CAMPO id_resultado: Referência ao resultado de análise. Tipo ForeignKey: Chave estrangeira; vários registros podem apontar ao mesmo objeto (1:N).
    id_resultado = models.ForeignKey(
        ResultadoAnalise,
        on_delete=models.CASCADE,
        related_name="relatorios"
    )


    # ESTUDO | CAMPO arquivo_relatorio: Arquivo de relatório persistido. Tipo FileField: Caminho e acesso ao arquivo armazenado.
    arquivo_relatorio = models.FileField(
        upload_to="relatorios/"
    )


    # ESTUDO | CAMPO data_geracao: Armazena o dado «data geracao» deste registro. Tipo DateTimeField: Data e hora.
    data_geracao = models.DateTimeField(
        auto_now_add=True
    )


    class Meta:

        verbose_name = (
            "Relatório de Análise"
        )

        verbose_name_plural = (
            "Relatórios de Análise"
        )


    # ESTUDO | __str__(): Define a representação textual legível deste registro. Não realiza cadastro nem consulta por si só.
    def __str__(self):

        return (
            f"Relatório #{self.id_relatorio} - "
            f"resultado #{self.id_resultado_id}"
        )