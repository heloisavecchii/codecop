
# Conceito-chave: URL encaminha a requisição -> view verifica/consulta/processa -> render ou redirect responde.
# GET costuma consultar/exibir; POST costuma enviar/alterar dados. @login_required exige autenticação.

from urllib import request

from django.contrib.auth import login as auth_login, logout as auth_logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.http import request
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse_lazy
from django.contrib import messages
from django.db.models import Count
from django.utils import timezone

from .forms import (
    RegistroForm,
    LoginForm,
    AtividadeForm,
    TurmaForm,
    EntrarTurmaForm,
    EditarPerfilForm,
)
from .models import (
    Usuario,
    PerfilUsuario,
    Atividade,
    Turma,
    LinguagemProgramacao,
    AlunoTurma,
    Envio,
    Gabarito,
    ResultadoAnalise,
    ComparacaoEnvios,
    TrechoSimilar,
    EmbeddingCodigo,
)

from .services.code_analysis import (
    AnaliseCodigoError,
    EXTENSOES_SUPORTADAS,
    analisar_envio,
    extensao_arquivo,
    ler_codigo_upload,
    obter_codigo_envio,
)



# ---------------------------------------------------------------
# _validar_arquivo_gabarito — Valida o arquivo usado como solução de referência.
# Lê o código e confere se a extensão corresponde à linguagem da atividade; se não, lança AnaliseCodigoError.
# ---------------------------------------------------------------
def _validar_arquivo_gabarito(arquivo, linguagem):
    """Lê e valida o arquivo de gabarito antes de salvar a atividade."""

    codigo = ler_codigo_upload(arquivo)
    extensao_esperada = (
        linguagem.extensao_padrao if linguagem else ""
    ).lower()

    if extensao_esperada and not extensao_esperada.startswith("."):
        extensao_esperada = "." + extensao_esperada

    if (
        extensao_esperada
        and extensao_arquivo(arquivo.name) != extensao_esperada
    ):
        raise AnaliseCodigoError(
            f"O gabarito desta atividade deve ser {extensao_esperada}."
        )

    return codigo



# ---------------------------------------------------------------
# _linhas_para_template — Prepara o código para a interface de correção.
# Converte texto em linhas numeradas, com indicador de destaque para faixas sinalizadas.
# ---------------------------------------------------------------
def _linhas_para_template(codigo, faixas_destaque=None):
    """Transforma o código em linhas numeradas para o editor visual do template."""

    faixas_destaque = faixas_destaque or []

    def destacada(numero):
        return any(inicio <= numero <= fim for inicio, fim in faixas_destaque)

    return [
        {
            "numero": numero,
            "texto": linha if linha else " ",
            "destaque": destacada(numero),
        }
        for numero, linha in enumerate((codigo or "").splitlines(), start=1)
    ]


# View de cadastro: recebe o formulário, valida os dados, salva o usuário e inicia a sessão.
# request.method diferencia a exibição inicial (GET) do envio do formulário (POST).

# ---------------------------------------------------------------
# registro_view — Processa o cadastro de usuários.
# GET mostra RegistroForm; POST valida, cria a conta/perfil pelo formulário, autentica e redireciona conforme o tipo de usuário.
# ---------------------------------------------------------------
def registro_view(request):
    if request.user.is_authenticated:         
        if request.user.tem_perfil(PerfilUsuario.TipoPerfil.PROFESSOR):
            return redirect("homeprofessor")

        return redirect("homealuno")

    # POST significa que o visitante enviou o formulário de cadastro.
    if request.method == "POST":
        form = RegistroForm(request.POST)

        if form.is_valid():
            usuario = form.save()
            auth_login(request, usuario)

            messages.success(
                request,
                "Cadastro realizado com sucesso!"
            )

            if usuario.tem_perfil(PerfilUsuario.TipoPerfil.PROFESSOR):
                return redirect("homeprofessor")

            return redirect("homealuno")

    else:
        form = RegistroForm()

    return render(request, "App/registro.html", {"form": form})


# Login baseado na LoginView do Django, usando o LoginForm personalizado.
# Após autenticar, get_success_url decide a home conforme o perfil do usuário.

# ---------------------------------------------------------------
# CodecopLoginView — Personaliza o login padrão do Django.
# Usa o LoginForm e o template de login; seus métodos escolhem a página inicial depois da autenticação.
# ---------------------------------------------------------------
class CodecopLoginView(LoginView):
    template_name = "App/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    # get_success_url: Escolhe o destino após o login. Professor/superusuário vai para homeprofessor; demais usuários autenticados vão para homealuno.
    def get_success_url(self):
        if (
            self.request.user.is_superuser
            or self.request.user.tem_perfil(
                PerfilUsuario.TipoPerfil.PROFESSOR
            )
        ):
            return reverse_lazy("homeprofessor")

        return reverse_lazy("homealuno")

    # get_redirect_url: Personaliza redirecionamento solicitado ao login. Retorna None para não usar um destino alternativo vindo da URL.
    def get_redirect_url(self):
        return None


# Encerra a sessão do usuário com auth_logout e redireciona para a tela de login.

# ---------------------------------------------------------------
# logout_view — Realiza o logout.
# Encerra a sessão com auth_logout e redireciona para a tela de login.
# ---------------------------------------------------------------
def logout_view(request):
    auth_logout(request) 
    return redirect("login")



# ---------------------------------------------------------------
# homealuno_view — Monta o painel inicial do aluno.
# Verifica o perfil; consulta turmas, atividades e entregas; calcula pendências/progresso e apresenta os próximos prazos.
# ---------------------------------------------------------------
@login_required
def homealuno_view(request):

    # =====================================================
    # PROTEÇÃO
    # =====================================================

    if not request.user.tem_perfil(
        PerfilUsuario.TipoPerfil.ALUNO
    ):
        if (
            request.user.is_superuser
            or request.user.tem_perfil(
                PerfilUsuario.TipoPerfil.PROFESSOR
            )
        ):
            return redirect("homeprofessor")

        return redirect("logout")


    # =====================================================
    # TURMAS DO ALUNO
    # =====================================================

    # Obtém IDs das turmas onde o aluno está matriculado, usando AlunoTurma.
    turmas_aluno = (
        AlunoTurma.objects
        .filter(
            id_usuario_aluno=request.user
        )
        .values_list(
            "id_turma_id",
            flat=True
        )
    )


    # =====================================================
    # ATIVIDADES DAS TURMAS
    # =====================================================

    # Limita a consulta às atividades dessas turmas.
    atividades = (
        Atividade.objects
        .filter(
            id_turma_id__in=turmas_aluno
        )
        .select_related(
            "id_turma",
            "id_linguagem"
        )
    )


    total_atividades = atividades.count()


    # =====================================================
    # ENTREGAS DO ALUNO
    # =====================================================

    # Procura entregas feitas pelo usuário autenticado.
    envios = (
        Envio.objects
        .filter(
            id_usuario_aluno=request.user,
            id_atividade__in=atividades
        )
        .select_related(
            "id_atividade",
            "id_atividade__id_turma"
        )
    )


    atividades_entregues = envios.count()


    # IDs das atividades que o aluno já enviou.

    atividades_enviadas_ids = set(
        envios.values_list(
            "id_atividade_id",
            flat=True
        )
    )


    # =====================================================
    # PENDENTES
    # =====================================================

    atividades_pendentes = max(
        total_atividades
        - atividades_entregues,
        0
    )


    # =====================================================
    # PROGRESSO
    # =====================================================

    if total_atividades > 0:

        progresso = round(
            (
                atividades_entregues
                / total_atividades
            ) * 100
        )

    else:

        progresso = 0


    # =====================================================
    # PRÓXIMOS PRAZOS
    # =====================================================

    proximos_prazos = (
        atividades
        .filter(
            status=Atividade.Status.ATIVA,
            data_entrega__gte=timezone.now()
        )
        .exclude(
            id_atividade__in=
                atividades_enviadas_ids
        )
        .order_by(
            "data_entrega"
        )[:3]
    )


    # =====================================================
    # ÚLTIMA ENTREGA
    # =====================================================

    ultima_entrega = (
        envios
        .order_by(
            "-data_envio"
        )
        .first()
    )


    # =====================================================
    # CONTEXTO
    # =====================================================

    contexto = {

        "total_atividades":
            total_atividades,

        "atividades_entregues":
            atividades_entregues,

        "atividades_pendentes":
            atividades_pendentes,

        "progresso":
            progresso,

        "proximos_prazos":
            proximos_prazos,

        "ultima_entrega":
            ultima_entrega,
    }


    return render(
        request,
        "App/inicio_aluno.html",
        contexto
    )


# ---------------------------------------------------------------
# homeprofessor_view — Monta o painel inicial do professor.
# Verifica perfil e consulta números de turmas, alunos, atividades e envios, além de prazos e atividade recente.
# ---------------------------------------------------------------
@login_required
# Dashboard do professor. Primeiro valida o perfil e depois reúne os indicadores exibidos na home.
# As consultas usam relacionamentos do ORM para contar turmas, alunos, atividades e envios.
def homeprofessor_view(request):

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        if request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.ALUNO
        ):
            return redirect("homealuno")

        return redirect("logout")

    # Seleciona apenas as turmas do professor atual.
    turmas_professor = Turma.objects.filter(
        id_usuario_prof=request.user
    )

    total_turmas = turmas_professor.count()

    total_alunos = (
        AlunoTurma.objects
        .filter(
            id_turma__id_usuario_prof=request.user
        )
        .values("id_usuario_aluno")
        .distinct()
        .count()
    )

    atividades_professor = (
        Atividade.objects
        .filter(id_usuario_prof=request.user)
        .select_related("id_turma")
    )

    total_atividades = atividades_professor.count()

    envios_professor = Envio.objects.filter(
        id_atividade__id_usuario_prof=request.user
    )

    total_envios = envios_professor.count()

    envios_pendentes = (
        envios_professor
        .exclude(status=Envio.Status.ANALISADA)
        .count()
    )

    envios_analisados = envios_professor.filter(
        status=Envio.Status.ANALISADA
    ).count()

    proximos_prazos = (
        atividades_professor
        .filter(
            status=Atividade.Status.ATIVA,
            data_entrega__gte=timezone.now()
        )
        .order_by("data_entrega")[:3]
    )

    atividade_recente = (
        atividades_professor
        .order_by("-data_cadastro")
        .first()
    )

    contexto = {
        "total_turmas": total_turmas,
        "total_alunos": total_alunos,
        "total_atividades": total_atividades,
        "total_envios": total_envios,
        "envios_pendentes": envios_pendentes,
        "envios_analisados": envios_analisados,
        "proximos_prazos": proximos_prazos,
        "atividade_recente": atividade_recente,
    }

    return render(
        request,
        "App/inicio_professor.html",
        contexto
    )



# ---------------------------------------------------------------
# atividades_aluno_view — Lista as atividades disponíveis para o aluno.
# Restringe às turmas matriculadas, permite filtro por turma e indica quais já foram enviadas e podem ser alteradas.
# ---------------------------------------------------------------
@login_required
# Exibe todas as atividades do aluno ou somente as de uma turma selecionada.
def atividades_aluno_view(request, id_turma=None):
    if not request.user.tem_perfil(PerfilUsuario.TipoPerfil.ALUNO):
        return redirect("homeprofessor")

    turmas_aluno = AlunoTurma.objects.filter(
        id_usuario_aluno=request.user
    ).values_list("id_turma_id", flat=True)

    turma_selecionada = None
    if id_turma is not None:
        turma_selecionada = get_object_or_404(
            Turma.objects.filter(
                alunos_vinculados__id_usuario_aluno=request.user
            ),
            id_turma=id_turma,
        )

    atividades = (
        Atividade.objects
        .filter(
            id_turma_id__in=turmas_aluno,
            status=Atividade.Status.ATIVA,
        )
        .select_related("id_turma", "id_linguagem")
    )

    if turma_selecionada is not None:
        atividades = atividades.filter(id_turma=turma_selecionada)

    atividades = atividades.order_by("-data_cadastro")

    # Cria mapa de envios para informar o status de cada atividade sem várias buscas individuais.
    envios_aluno = {
        envio.id_atividade_id: envio
        for envio in Envio.objects.filter(
            id_usuario_aluno=request.user,
            id_atividade__in=atividades,
        )
    }

    lista_atividades = []
    for atividade in atividades:
        envio = envios_aluno.get(atividade.id_atividade)
        enviada = envio is not None
        # O aluno pode editar enquanto o professor ainda não concluiu a correção.
        pode_editar_envio = bool(
            envio
            and envio.status != Envio.Status.ANALISADA
            and envio.nota is None
        )

        lista_atividades.append({
            "atividade": atividade,
            "enviada": enviada,
            "envio": envio,
            "pode_editar_envio": pode_editar_envio,
            "status": "enviada" if enviada else "pendente",
        })

    return render(
        request,
        "App/atividades_aluno.html",
        {
            "lista_atividades": lista_atividades,
            "turma_selecionada": turma_selecionada,
        },
    )



# ---------------------------------------------------------------
# envio_atividade_aluno_view — Recebe ou substitui o arquivo de uma atividade.
# Verifica acesso, status, prazo e extensão. Guarda arquivo/código e, ao substituir, elimina resultados antigos de análise.
# ---------------------------------------------------------------
@login_required
def envio_atividade_aluno_view(request, id_atividade):
    """Permite enviar uma atividade ou substituir o arquivo antes da correção."""

    if not request.user.tem_perfil(PerfilUsuario.TipoPerfil.ALUNO):
        return redirect("homeprofessor")

    turmas_aluno = AlunoTurma.objects.filter(
        id_usuario_aluno=request.user
    ).values_list("id_turma_id", flat=True)

    # get_object_or_404 também impede consultar atividade de turma não matriculada.
    atividade = get_object_or_404(
        Atividade.objects.select_related("id_turma", "id_linguagem"),
        id_atividade=id_atividade,
        id_turma_id__in=turmas_aluno,
        status=Atividade.Status.ATIVA,
    )

    envio_atividade = Envio.objects.filter(
        id_atividade=atividade,
        id_usuario_aluno=request.user,
    ).first()

    prazo_encerrado = timezone.now() > atividade.data_entrega
    chave_envio_cancelado = f"envio_cancelado_{atividade.id_atividade}"
    envio_cancelado = bool(
        request.session.get(chave_envio_cancelado)
        and envio_atividade is None
    )
    pode_editar_envio = bool(
        envio_atividade
        and envio_atividade.status != Envio.Status.ANALISADA
        and envio_atividade.nota is None
    )

    # Ações de gravação só são tratadas no POST.
    if request.method == "POST":
        # Um envio existente só pode ser substituído se ainda não foi corrigido.
        if envio_atividade is not None and not pode_editar_envio:
            messages.error(
                request,
                "Este envio já foi corrigido pelo professor e não pode ser alterado."
            )
            return redirect(
                "envio_atividade_aluno",
                id_atividade=atividade.id_atividade,
            )

        # O prazo vale para o primeiro envio. A substituição de um envio já feito
        # fica disponível até a correção do professor, conforme solicitado.
        if envio_atividade is None and prazo_encerrado and not envio_cancelado:
            messages.error(
                request,
                "O prazo para envio desta atividade já terminou."
            )
            return redirect(
                "envio_atividade_aluno",
                id_atividade=atividade.id_atividade,
            )

        # O arquivo enviado vem em request.FILES, e não request.POST.
        arquivo = request.FILES.get("arquivo")
        if not arquivo:
            messages.error(request, "Selecione um arquivo para enviar ou substituir.")
            return redirect(
                "envio_atividade_aluno",
                id_atividade=atividade.id_atividade,
            )

        if atividade.id_linguagem is None:
            messages.error(
                request,
                "Esta atividade ainda não possui uma linguagem definida."
            )
            return redirect(
                "envio_atividade_aluno",
                id_atividade=atividade.id_atividade,
            )

        extensao_esperada = (atividade.id_linguagem.extensao_padrao or "").strip().lower()
        if extensao_esperada:
            if not extensao_esperada.startswith("."):
                extensao_esperada = "." + extensao_esperada

            if not arquivo.name.lower().endswith(extensao_esperada):
                messages.error(
                    request,
                    f"Envie um arquivo {extensao_esperada} para esta atividade.",
                )
                return redirect(
                    "envio_atividade_aluno",
                    id_atividade=atividade.id_atividade,
                )

        codigo_fonte = None
        if extensao_arquivo(arquivo.name) in EXTENSOES_SUPORTADAS:
            try:
                codigo_fonte = ler_codigo_upload(arquivo)
            except AnaliseCodigoError as erro:
                messages.error(request, str(erro))
                return redirect(
                    "envio_atividade_aluno",
                    id_atividade=atividade.id_atividade,
                )

        # Atualiza a entrega existente, se o aluno já a enviou.
        if envio_atividade is not None:
            # Guardar a referência antiga para apagar o arquivo físico depois que
            # o novo arquivo for salvo com sucesso.
            nome_arquivo_antigo = (
                envio_atividade.arquivo_cod.name
                if envio_atividade.arquivo_cod else ""
            )
            armazenamento_antigo = (
                envio_atividade.arquivo_cod.storage
                if envio_atividade.arquivo_cod else None
            )

            envio_atividade.arquivo_cod = arquivo
            envio_atividade.cod_fonte = codigo_fonte
            envio_atividade.status = Envio.Status.ENVIADA
            envio_atividade.data_envio = timezone.now()
            envio_atividade.save(
                update_fields=["arquivo_cod", "cod_fonte", "status", "data_envio"]
            )

            # Exclui métricas da versão antiga para evitar análises desatualizadas.
            # Descarta resultados e comparações do arquivo anterior para que o
            # professor analise a versão nova, não a versão substituída.
            ResultadoAnalise.objects.filter(id_envio=envio_atividade).delete()
            ComparacaoEnvios.objects.filter(id_envio_a=envio_atividade).delete()
            ComparacaoEnvios.objects.filter(id_envio_b=envio_atividade).delete()
            TrechoSimilar.objects.filter(id_envio=envio_atividade).delete()
            EmbeddingCodigo.objects.filter(id_envio=envio_atividade).delete()

            nome_arquivo_novo = envio_atividade.arquivo_cod.name
            if (
                nome_arquivo_antigo
                and armazenamento_antigo
                and nome_arquivo_antigo != nome_arquivo_novo
                and not Envio.objects.filter(arquivo_cod=nome_arquivo_antigo).exists()
            ):
                try:
                    armazenamento_antigo.delete(nome_arquivo_antigo)
                except Exception:
                    # A troca já foi salva; falha ao limpar o arquivo antigo não
                    # deve invalidar o novo envio.
                    pass

            messages.success(
                request,
                "Arquivo substituído com sucesso! O professor verá a nova versão."
            )
            return redirect(
                "envio_atividade_aluno",
                id_atividade=atividade.id_atividade,
            )

        # Primeiro envio: cria uma nova linha na tabela Envio.
        Envio.objects.create(
            id_atividade=atividade,
            id_usuario_aluno=request.user,
            id_linguagem=atividade.id_linguagem,
            arquivo_cod=arquivo,
            cod_fonte=codigo_fonte,
            status=Envio.Status.ENVIADA,
        )

        if envio_cancelado:
            request.session.pop(chave_envio_cancelado, None)
            messages.success(request, "Envio atualizado com sucesso!")
        else:
            messages.success(request, "Atividade enviada com sucesso!")
        return redirect("envio_concluido")

    return render(
        request,
        "App/envio_atividade_aluno.html",
        {
            "atividade": atividade,
            "envio_atividade": envio_atividade,
            "prazo_encerrado": prazo_encerrado,
            "pode_editar_envio": pode_editar_envio,
            # Após cancelar, mostra o formulário de atualização mesmo se o prazo original passou.
            "envio_cancelado": envio_cancelado,
        },
    )


# ---------------------------------------------------------------
# cancelar_envio_aluno_view — Cancela uma entrega ainda não corrigida.
# Verifica aluno, atividade e permissões; elimina o envio e informações associadas e controla o reenvio pela sessão.
# ---------------------------------------------------------------
@login_required
def cancelar_envio_aluno_view(request, id_atividade):
    """Permite cancelar o envio do aluno enquanto ele não foi corrigido."""

    if request.method != "POST":
        return redirect("atividades_aluno")

    if not request.user.tem_perfil(PerfilUsuario.TipoPerfil.ALUNO):
        return redirect("homeprofessor")

    turmas_aluno = AlunoTurma.objects.filter(
        id_usuario_aluno=request.user
    ).values_list("id_turma_id", flat=True)

    # A atividade precisa pertencer a uma turma em que o aluno está matriculado.
    atividade = get_object_or_404(
        Atividade.objects.select_related("id_turma"),
        id_atividade=id_atividade,
        id_turma_id__in=turmas_aluno,
        status=Atividade.Status.ATIVA,
    )

    # Um envio já realizado pode ser cancelado até o professor concluir a correção,
    # mesmo que o prazo original tenha terminado.

    envio = get_object_or_404(
        Envio.objects.select_related("id_atividade"),
        id_atividade=atividade,
        id_usuario_aluno=request.user,
    )

    # Não permite cancelar envios em análise ou já corrigidos.
    if envio.status == Envio.Status.ANALISADA or envio.nota is not None:
        messages.error(
            request,
            "Este envio já está em análise ou corrigido e não pode ser cancelado."
        )
        return redirect(
            "envio_atividade_aluno",
            id_atividade=atividade.id_atividade,
        )

    nome_arquivo = envio.arquivo_cod.name if envio.arquivo_cod else ""
    armazenamento_arquivo = envio.arquivo_cod.storage if envio.arquivo_cod else None

    # Excluir o registro remove também os dados vinculados por CASCADE.
    envio.delete()

    # Remove o arquivo físico somente se nenhum outro registro usar o mesmo caminho.
    if (
        nome_arquivo
        and armazenamento_arquivo
        and not Envio.objects.filter(arquivo_cod=nome_arquivo).exists()
    ):
        try:
            armazenamento_arquivo.delete(nome_arquivo)
        except Exception:
            # O registro já foi removido; uma falha de armazenamento não deve ocultar isso.
            pass

    # Guarda na sessão que o aluno cancelou este envio. Assim, ao voltar à tela,
    # o botão vira ATUALIZAR ENVIO e ele pode anexar a nova versão.
    request.session[f"envio_cancelado_{atividade.id_atividade}"] = True

    messages.success(
        request,
        "Envio cancelado. Selecione um novo arquivo para atualizar sua entrega."
    )
    return redirect(
        "envio_atividade_aluno",
        id_atividade=atividade.id_atividade,
    )



# ---------------------------------------------------------------
# atividades_professor_view — Lista as atividades do professor.
# Consulta apenas atividades do usuário e calcula indicadores de entregas, pendências e correções.
# ---------------------------------------------------------------
@login_required
# Lista as atividades do professor e resume os envios relacionados a elas.
# annotate(Count(...)) adiciona a cada atividade a quantidade de envios sem criar um campo no banco.
def atividades_professor_view(request):

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    # Atividades criadas pelo professor.
    atividades = (
        Atividade.objects
        .filter(id_usuario_prof=request.user)
        .select_related("id_turma")
        .annotate(
            total_envios=Count("envios", distinct=True)
        )
        .order_by("-data_cadastro")
    )

    total_atividades = atividades.count()

    # Alunos únicos matriculados nas turmas do professor.
    total_alunos = (
        AlunoTurma.objects
        .filter(id_turma__id_usuario_prof=request.user)
        .values("id_usuario_aluno")
        .distinct()
        .count()
    )

    # Todos os envios pertencentes às atividades do professor.
    envios_professor = (
        Envio.objects
        .filter(id_atividade__id_usuario_prof=request.user)
        .select_related(
            "id_usuario_aluno",
            "id_atividade",
            "id_atividade__id_turma",
        )
    )

    total_envios = envios_professor.count()

    envios_pendentes = (
        envios_professor
        .exclude(status=Envio.Status.ANALISADA)
        .count()
    )

    envios_analisados = (
        envios_professor
        .filter(status=Envio.Status.ANALISADA)
        .count()
    )

    # Lista completa de entregas para que o professor possa abrir a correção
    # ou excluir o envio de qualquer aluno, inclusive os já analisados.
    todos_envios = envios_professor.order_by("-data_envio")

    # Mantida para qualquer componente antigo que ainda use a lista de pendências.
    correcoes_pendentes = (
        envios_professor
        .exclude(status=Envio.Status.ANALISADA)
        .order_by("-data_envio")[:8]
    )

    atividade_recente = atividades.first()

    contexto = {
        "atividades": atividades,
        "atividade_recente": atividade_recente,
        "total_atividades": total_atividades,
        "total_alunos": total_alunos,
        "total_envios": total_envios,
        "envios_pendentes": envios_pendentes,
        "envios_analisados": envios_analisados,
        "correcoes_pendentes": correcoes_pendentes,
        "todos_envios": todos_envios,
    }

    return render(
        request,
        "App/atividades_professor.html",
        contexto
    )


# =========================================================
# EXCLUIR ATIVIDADE
# =========================================================


# ---------------------------------------------------------------
# excluir_atividade_view — Exclui uma atividade do professor.
# Verifica se o registro pertence ao professor e realiza a exclusão no fluxo POST.
# ---------------------------------------------------------------
@login_required
def excluir_atividade_view(request, id_atividade):
    # Somente professores (ou superusuários) podem acessar esta ação.
    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    # Garante que o professor só consiga excluir uma atividade criada por ele.
    atividade = get_object_or_404(
        Atividade,
        id_atividade=id_atividade,
        id_usuario_prof=request.user
    )

    # A exclusão só é aceita por POST. Abrir a URL diretamente não exclui nada.
    if request.method != "POST":
        return redirect("atividades_professor")

    titulo_atividade = atividade.titulo

    # Os relacionamentos configurados com on_delete=models.CASCADE
    # são removidos pelo Django junto com a atividade.
    atividade.delete()

    messages.success(
        request,
        f'A atividade "{titulo_atividade}" foi excluída com sucesso.'
    )

    return redirect("atividades_professor")



# ---------------------------------------------------------------
# excluir_envio_view — Exclui um envio específico pela área do professor.
# Confere a propriedade da atividade antes de remover a entrega; não exclui a atividade inteira.
# ---------------------------------------------------------------
@login_required
def excluir_envio_view(request, id_envio):
    """Exclui a entrega de um aluno e os resultados/análises relacionados."""

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(PerfilUsuario.TipoPerfil.PROFESSOR)
    ):
        return redirect("homealuno")

    # A exclusão exige POST e só pode atingir entregas de atividades do professor.
    if request.method != "POST":
        return redirect("atividades_professor")

    envio = get_object_or_404(
        Envio.objects.select_related("id_atividade", "id_usuario_aluno"),
        id_envio=id_envio,
        id_atividade__id_usuario_prof=request.user,
    )

    atividade_id = envio.id_atividade_id
    atividade_titulo = envio.id_atividade.titulo
    aluno_nome = (
        envio.id_usuario_aluno.nome_completo
        or envio.id_usuario_aluno.email
    )
    nome_arquivo = envio.arquivo_cod.name if envio.arquivo_cod else ""
    armazenamento_arquivo = envio.arquivo_cod.storage if envio.arquivo_cod else None

    # O on_delete=CASCADE remove também resultado, embedding, trechos e comparações.
    envio.delete()

    # Remove o arquivo físico somente se nenhum outro envio estiver usando o mesmo caminho.
    if (
        nome_arquivo
        and armazenamento_arquivo
        and not Envio.objects.filter(arquivo_cod=nome_arquivo).exists()
    ):
        try:
            armazenamento_arquivo.delete(nome_arquivo)
        except Exception:
            # A entrega já foi excluída do banco; falha de storage não deve desfazer a ação.
            pass

    messages.success(
        request,
        f"A entrega de {aluno_nome} para '{atividade_titulo}' foi excluída. "
        "O aluno poderá enviar novamente enquanto o prazo da atividade estiver aberto."
    )

    origem = request.POST.get("origem")
    if origem == "espaco_correcao":
        return redirect(f"{reverse_lazy('espaco_correcao')}?atividade={atividade_id}")

    return redirect("atividades_professor")



# ---------------------------------------------------------------
# relatorios_professor_view — Prepara dados e métricas para relatórios.
# Permite filtro geral, por turma ou aluno, respeitando o professor; calcula indicadores de envios, notas e desempenho.
# ---------------------------------------------------------------
@login_required
def relatorios_professor_view(request):
    """Relatórios do professor com escopo geral, por turma ou por aluno."""

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(PerfilUsuario.TipoPerfil.PROFESSOR)
    # Relatórios só estão disponíveis para professor ou superusuário.
    ):
        return redirect("homealuno")

    # Os filtros só oferecem turmas e alunos vinculados às turmas deste professor.
    turmas_filtro = Turma.objects.filter(
        id_usuario_prof=request.user
    ).order_by("nome", "ano_semestre")

    alunos_filtro = Usuario.objects.filter(
        turmas_matriculadas__id_turma__id_usuario_prof=request.user
    ).distinct().order_by("nome_completo", "email")

    filtro_modo = request.GET.get("filtro", "geral").lower()
    if filtro_modo not in {"geral", "turma", "aluno"}:
        filtro_modo = "geral"

    turma_selecionada = None
    aluno_selecionado = None
    escopo_pronto = filtro_modo == "geral"

    if filtro_modo == "turma":
        turma_id = request.GET.get("turma_id")
        if turma_id and turma_id.isdigit():
            turma_selecionada = turmas_filtro.filter(
                id_turma=int(turma_id)
            ).first()
        escopo_pronto = turma_selecionada is not None

    elif filtro_modo == "aluno":
        aluno_id = request.GET.get("aluno_id")
        if aluno_id and aluno_id.isdigit():
            aluno_selecionado = alunos_filtro.filter(
                id_usuario=int(aluno_id)
            ).first()
        escopo_pronto = aluno_selecionado is not None

    # Atividades que o professor pode consultar.
    atividades = Atividade.objects.filter(
        id_usuario_prof=request.user
    ).select_related(
        "id_turma",
        "id_linguagem",
    )

    if not escopo_pronto:
        atividades = Atividade.objects.none()
    elif filtro_modo == "turma":
        atividades = atividades.filter(id_turma=turma_selecionada)
    elif filtro_modo == "aluno":
        turmas_do_aluno = AlunoTurma.objects.filter(
            id_usuario_aluno=aluno_selecionado,
            id_turma__id_usuario_prof=request.user,
        ).values_list("id_turma_id", flat=True)
        atividades = atividades.filter(
            id_turma_id__in=turmas_do_aluno
        ).distinct()

    atividades = atividades.annotate(
        total_envios=Count("envios", distinct=True)
    ).order_by("-data_cadastro")
    total_atividades = atividades.count()

    if filtro_modo == "geral":
        total_turmas = turmas_filtro.count()
        total_alunos = alunos_filtro.count()
    elif filtro_modo == "turma" and turma_selecionada:
        total_turmas = 1
        total_alunos = AlunoTurma.objects.filter(
            id_turma=turma_selecionada
        ).values("id_usuario_aluno").distinct().count()
    elif filtro_modo == "aluno" and aluno_selecionado:
        total_turmas = AlunoTurma.objects.filter(
            id_usuario_aluno=aluno_selecionado,
            id_turma__id_usuario_prof=request.user,
        ).values("id_turma").distinct().count()
        total_alunos = 1
    else:
        total_turmas = 0
        total_alunos = 0

    # Entregas respeitam o escopo selecionado, sem permitir consultar outros professores.
    envios = Envio.objects.filter(
        id_atividade__id_usuario_prof=request.user
    ).select_related(
        "id_atividade",
        "id_atividade__id_turma",
        "id_usuario_aluno",
    ).order_by("data_envio")

    if not escopo_pronto:
        envios = Envio.objects.none()
    elif filtro_modo == "turma":
        envios = envios.filter(id_atividade__id_turma=turma_selecionada)
    elif filtro_modo == "aluno":
        envios = envios.filter(id_usuario_aluno=aluno_selecionado)

    total_envios = envios.count()
    envios_analisados = envios.filter(
        status=Envio.Status.ANALISADA,
        nota__isnull=False,
    )
    total_analisados = envios_analisados.count()
    envios_pendentes = envios.exclude(
        status=Envio.Status.ANALISADA
    ).count()

    # As notas são convertidas para a escala comum de 0 a 10.
    notas_normalizadas = []
    for envio in envios_analisados:
        nota_maxima = float(envio.id_atividade.nota_maxima or 10)
        if nota_maxima <= 0:
            continue
        notas_normalizadas.append(
            (float(envio.nota or 0) / nota_maxima) * 10
        )

    media_turma = round(
        sum(notas_normalizadas) / len(notas_normalizadas), 2
    ) if notas_normalizadas else 0

    progresso = round((total_analisados / total_envios) * 100) if total_envios else 0

    meses_ano = [
        "Jan", "Fev", "Mar", "Abr", "Mai", "Jun",
        "Jul", "Ago", "Set", "Out", "Nov", "Dez",
    ]
    ano_atual = timezone.localdate().year
    grafico_meses = []
    grafico_medias = []
    grafico_quantidades = []
    grafico_detalhes = []

    if filtro_modo == "aluno" and aluno_selecionado and escopo_pronto:
        # No relatório individual, cada ponto é uma atividade avaliada, em ordem cronológica.
        envios_do_grafico = list(
            envios_analisados.select_related(
                "id_atividade", "id_atividade__id_turma"
            ).order_by("data_envio", "id_envio")
        )
        for indice, envio in enumerate(envios_do_grafico, start=1):
            nota_maxima = float(envio.id_atividade.nota_maxima or 10)
            if nota_maxima <= 0:
                continue
            nota_normalizada = (float(envio.nota or 0) / nota_maxima) * 10
            data_local = timezone.localtime(envio.data_envio)
            grafico_meses.append(str(indice))
            grafico_medias.append(round(nota_normalizada, 2))
            grafico_quantidades.append(1)
            grafico_detalhes.append(
                f"{envio.id_atividade.titulo} · {data_local.strftime('%d/%m/%Y')}"
            )
        grafico_titulo = "Evolução das notas por atividade"
        grafico_descricao = "Cada ponto representa uma atividade corrigida, em ordem cronológica."
        grafico_legenda = "Nota do aluno"
        periodo_grafico = "Ao longo do curso"
    else:
        soma_por_mes = {numero: 0.0 for numero in range(1, 13)}
        quantidade_por_mes = {numero: 0 for numero in range(1, 13)}

        for envio in envios_analisados:
            data_local = timezone.localtime(envio.data_envio)
            if data_local.year != ano_atual:
                continue
            nota_maxima = float(envio.id_atividade.nota_maxima or 10)
            if nota_maxima <= 0:
                continue
            mes = data_local.month
            soma_por_mes[mes] += (float(envio.nota or 0) / nota_maxima) * 10
            quantidade_por_mes[mes] += 1

        grafico_meses = meses_ano
        for mes in range(1, 13):
            quantidade = quantidade_por_mes[mes]
            grafico_quantidades.append(quantidade)
            grafico_detalhes.append(meses_ano[mes - 1])
            grafico_medias.append(
                round(soma_por_mes[mes] / quantidade, 2)
                if quantidade else None
            )

        grafico_titulo = "Média mensal das notas"
        grafico_descricao = "Média das correções concluídas, normalizada para uma escala de 0 a 10."
        grafico_legenda = "Média das avaliações"
        periodo_grafico = str(ano_atual)

    medias_validas = [nota for nota in grafico_medias if nota is not None]
    melhor_media = round(max(medias_validas), 2) if medias_validas else 0

    atividades_recentes = list(atividades[:5])
    desempenho_aluno = []
    if filtro_modo == "aluno" and aluno_selecionado and escopo_pronto:
        for envio in envios.select_related(
            "id_atividade", "id_atividade__id_turma"
        ).order_by("-data_envio")[:8]:
            nota_normalizada = None
            if envio.nota is not None:
                nota_maxima = float(envio.id_atividade.nota_maxima or 10)
                if nota_maxima > 0 and envio.status == Envio.Status.ANALISADA:
                    nota_normalizada = round((float(envio.nota) / nota_maxima) * 10, 2)
            desempenho_aluno.append({
                "id_atividade": envio.id_atividade.id_atividade,
                "id_envio": envio.pk,
                "titulo": envio.id_atividade.titulo,
                "turma": envio.id_atividade.id_turma.nome,
                "data": timezone.localtime(envio.data_envio).strftime("%d/%m/%Y"),
                "nota": nota_normalizada,
                "tem_nota": nota_normalizada is not None,
                "status": envio.get_status_display(),
            })

    if filtro_modo == "turma" and turma_selecionada:
        resumo_filtro = f"Turma: {turma_selecionada.nome}"
    elif filtro_modo == "aluno" and aluno_selecionado:
        resumo_filtro = f"Aluno: {aluno_selecionado.nome_completo or aluno_selecionado.email}"
    elif filtro_modo == "geral":
        resumo_filtro = "Visão consolidada de todas as turmas, alunos e atividades."
    elif filtro_modo == "turma":
        resumo_filtro = "Selecione uma turma para consultar somente os dados dela."
    else:
        resumo_filtro = "Selecione um aluno para acompanhar suas notas ao longo do curso."

    contexto = {
        "filtro_modo": filtro_modo,
        "escopo_pronto": escopo_pronto,
        "turmas_filtro": turmas_filtro,
        "alunos_filtro": alunos_filtro,
        "turma_selecionada": turma_selecionada,
        "aluno_selecionado": aluno_selecionado,
        "resumo_filtro": resumo_filtro,
        "total_turmas": total_turmas,
        "total_alunos": total_alunos,
        "total_atividades": total_atividades,
        "total_envios": total_envios,
        "total_analisados": total_analisados,
        "envios_pendentes": envios_pendentes,
        "media_turma": media_turma,
        "melhor_media": melhor_media,
        "progresso": progresso,
        "ano_grafico": ano_atual,
        "periodo_grafico": periodo_grafico,
        "grafico_meses": grafico_meses,
        "grafico_medias": grafico_medias,
        "grafico_quantidades": grafico_quantidades,
        "grafico_detalhes": grafico_detalhes,
        "grafico_titulo": grafico_titulo,
        "grafico_descricao": grafico_descricao,
        "grafico_legenda": grafico_legenda,
        "atividades_recentes": atividades_recentes,
        "desempenho_aluno": desempenho_aluno,
    }

    return render(request, "App/relatorios_professor.html", contexto)


# ---------------------------------------------------------------
# espaco_correcao_view — Coordena o espaço de correção de códigos.
# Seleciona atividade/envio, permite salvar o gabarito, chama analisar_envio e apresenta resultados, comparações e feedbacks.
# ---------------------------------------------------------------
@login_required
def espaco_correcao_view(request):
    """
    Tela do professor para escolher uma atividade, enviar o gabarito e
    executar a comparação vetorial/estrutural + correção pedagógica do Gemini.
    """

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    atividades = (
        Atividade.objects
        .filter(id_usuario_prof=request.user)
        .select_related("id_turma", "id_linguagem")
        .order_by("-data_cadastro")
    )

    atividade_id = (
        request.POST.get("atividade")
        or request.GET.get("atividade")
    )

    atividade = None

    if atividade_id:
        atividade = atividades.filter(pk=atividade_id).first()

    if atividade is None:
        atividade = atividades.first()

    envios = Envio.objects.none()
    envio_selecionado = None
    gabarito = None

    if atividade:
        envios = (
            Envio.objects
            .filter(id_atividade=atividade)
            .select_related("id_usuario_aluno", "id_linguagem")
            .order_by("id_usuario_aluno__nome_completo", "data_envio")
        )

        try:
            gabarito = atividade.gabarito
        except Gabarito.DoesNotExist:
            gabarito = None

        envio_id = request.POST.get("envio") or request.GET.get("envio")

        if envio_id:
            envio_selecionado = envios.filter(pk=envio_id).first()

        if envio_selecionado is None:
            envio_selecionado = envios.first()

    if request.method == "POST" and atividade:
        acao = request.POST.get("acao")

        if acao == "salvar_gabarito":
            arquivo_gabarito = request.FILES.get("gabarito")

            if not arquivo_gabarito:
                messages.error(request, "Selecione o arquivo de gabarito.")
            else:
                try:
                    codigo_gabarito = ler_codigo_upload(arquivo_gabarito)

                    extensao_esperada = (
                        atividade.id_linguagem.extensao_padrao
                        if atividade.id_linguagem
                        else ""
                    ).lower()

                    if (
                        extensao_esperada
                        and not extensao_esperada.startswith(".")
                    ):
                        extensao_esperada = "." + extensao_esperada

                    if (
                        extensao_esperada
                        and extensao_arquivo(arquivo_gabarito.name)
                        != extensao_esperada
                    ):
                        raise AnaliseCodigoError(
                            f"O gabarito desta atividade deve ser "
                            f"{extensao_esperada}."
                        )

                    Gabarito.objects.update_or_create(
                        id_atividade=atividade,
                        defaults={
                            "arquivo_gabarito": arquivo_gabarito,
                            "cod_gabarito": codigo_gabarito,
                        },
                    )

                    messages.success(
                        request,
                        "Gabarito salvo. A atividade já pode ser analisada."
                    )

                    return redirect(
                        f"{reverse_lazy('espaco_correcao')}?"
                        f"atividade={atividade.pk}"
                    )

                except AnaliseCodigoError as erro:
                    messages.error(request, str(erro))

        elif acao == "analisar":
            envio_id = request.POST.get("envio")
            envio_selecionado = envios.filter(pk=envio_id).first()

            if envio_selecionado is None:
                messages.error(request, "Selecione um envio para analisar.")
            else:
                comparar_com = request.POST.get("comparar_com", "todos")
                comparar_com_id = None

                if comparar_com not in {"", "todos"}:
                    try:
                        comparar_com_id = int(comparar_com)
                    except ValueError:
                        comparar_com_id = None

                try:
                    analisar_envio(
                        envio_selecionado,
                        comparar_com_id=comparar_com_id,
                    )

                    messages.success(
                        request,
                        "Análise concluída e salva no banco de dados."
                    )

                    return redirect(
                        f"{reverse_lazy('espaco_correcao')}?"
                        f"atividade={atividade.pk}&"
                        f"envio={envio_selecionado.pk}"
                    )

                except AnaliseCodigoError as erro:
                    messages.error(request, str(erro))

    resultado = None
    feedback = None
    detalhes = {}
    codigo_aluno = ""
    codigo_comparado = ""
    outro_envio = None
    linhas_aluno = []
    linhas_comparado = []
    comparacoes_salvas = []

    if envio_selecionado:
        try:
            codigo_aluno = obter_codigo_envio(envio_selecionado)
        except AnaliseCodigoError:
            codigo_aluno = ""

        resultado = (
            ResultadoAnalise.objects
            .filter(id_envio=envio_selecionado)
            .select_related("id_envio")
            .first()
        )

        if resultado:
            detalhes = resultado.detalhes_json or {}

            try:
                feedback = resultado.feedback
            except Exception:
                feedback = None

            comparacoes_salvas = detalhes.get("comparacoes", [])

            if comparacoes_salvas:
                primeiro = comparacoes_salvas[0]
                outro_envio = (
                    Envio.objects
                    .filter(
                        pk=primeiro.get("envio_id"),
                        id_atividade=atividade,
                    )
                    .select_related("id_usuario_aluno")
                    .first()
                )

                if outro_envio:
                    try:
                        codigo_comparado = obter_codigo_envio(outro_envio)
                    except AnaliseCodigoError:
                        codigo_comparado = ""

                faixas_aluno = [
                    (
                        trecho.get("linha_inicio_aluno", 0),
                        trecho.get("linha_fim_aluno", 0),
                    )
                    for trecho in primeiro.get("trechos", [])
                ]
                faixas_comparado = [
                    (
                        trecho.get("linha_inicio_comparado", 0),
                        trecho.get("linha_fim_comparado", 0),
                    )
                    for trecho in primeiro.get("trechos", [])
                ]
            else:
                faixas_aluno = []
                faixas_comparado = []
        else:
            faixas_aluno = []
            faixas_comparado = []

        linhas_aluno = _linhas_para_template(
            codigo_aluno,
            faixas_aluno,
        )
        linhas_comparado = _linhas_para_template(
            codigo_comparado,
            faixas_comparado,
        )

    outros_envios = (
        envios.exclude(pk=envio_selecionado.pk)
        if envio_selecionado
        else envios
    )

    return render(
        request,
        "App/espaco_correcao.html",
        {
            "atividades": atividades,
            "atividade": atividade,
            "envios": envios,
            "envio": envio_selecionado,
            "outros_envios": outros_envios,
            "gabarito": gabarito,
            "resultado": resultado,
            "feedback": feedback,
            "detalhes": detalhes,
            "comparacoes_salvas": comparacoes_salvas,
            "outro_envio": outro_envio,
            "linhas_aluno": linhas_aluno,
            "linhas_comparado": linhas_comparado,
        },
    )


# ---------------------------------------------------------------
# configuracoes_view — Gerencia a página de configurações do usuário.
# Obtém perfil correto; em POST valida/salva EditarPerfilForm inclusive foto; em GET mostra campos preenchidos.
# ---------------------------------------------------------------
@login_required
# Controla a edição dos dados do usuário e do perfil na página de Configurações.
# request.FILES é enviado ao formulário para permitir salvar a foto de perfil.
def configuracoes_view(request):

    # =====================================================
    # IDENTIFICA SE É PROFESSOR OU ALUNO
    # =====================================================

    if (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        base_template = "App/homeprofessor.html"

        perfil = request.user.perfis.filter(
            tipo_perfil=PerfilUsuario.TipoPerfil.PROFESSOR
        ).first()

    elif request.user.tem_perfil(
        PerfilUsuario.TipoPerfil.ALUNO
    ):
        base_template = "App/homealuno.html"

        perfil = request.user.perfis.filter(
            tipo_perfil=PerfilUsuario.TipoPerfil.ALUNO
        ).first()

    else:
        return redirect("logout")

    # =====================================================
    # ALTERAÇÃO DOS DADOS
    # =====================================================

    if request.method == "POST":

        form = EditarPerfilForm(
            request.POST,
            request.FILES,  # IMPORTANTE: recebe a foto enviada
            usuario=request.user,
            perfil=perfil,
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                "Suas informações foram atualizadas com sucesso!"
            )

            return redirect("configuracoes")

    else:

        form = EditarPerfilForm(
            usuario=request.user,
            perfil=perfil,
        )

    # =====================================================
    # PRIMEIRO NOME DO USUÁRIO
    # =====================================================

    nome_completo = (
        request.user.nome_completo or ""
    ).strip()

    if nome_completo:
        primeiro_nome = nome_completo.split()[0]
    else:
        primeiro_nome = request.user.email.split("@")[0]

    # =====================================================
    # ENVIA OS DADOS PARA O TEMPLATE
    # =====================================================

    contexto = {
        "base_template": base_template,
        "perfil": perfil,
        "form": form,
        "primeiro_nome": primeiro_nome,
    }

    return render(
        request,
        "App/configuracoes.html",
        contexto
    )
    

# ---------------------------------------------------------------
# criar_atividade_view — Cria uma atividade vinculada ao professor.
# Usa AtividadeForm, valida gabarito opcional e grava a atividade com id_usuario_prof do usuário autenticado.
# ---------------------------------------------------------------
@login_required
# Permite somente professor/superusuário criar atividade.
# commit=False cria o objeto em memória para definir o professor antes do save definitivo.
def criar_atividade_view(request):

    # Apenas professor ou superuser pode criar atividade
    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    if request.method == "POST":
        form = AtividadeForm(
            request.POST,
            request.FILES,
            professor=request.user
        )

        if form.is_valid():
            arquivo_gabarito = form.cleaned_data.get("arquivo_gabarito")
            codigo_gabarito = None

            if arquivo_gabarito:
                try:
                    codigo_gabarito = _validar_arquivo_gabarito(
                        arquivo_gabarito,
                        form.cleaned_data.get("id_linguagem"),
                    )
                except AnaliseCodigoError as erro:
                    form.add_error("arquivo_gabarito", str(erro))

            if not form.errors:
                atividade = form.save(commit=False)
                atividade.id_usuario_prof = request.user
                atividade.save()

                # O gabarito enviado aqui fica ligado à atividade e será
                # carregado automaticamente no Espaço de Correção.
                if arquivo_gabarito:
                    Gabarito.objects.update_or_create(
                        id_atividade=atividade,
                        defaults={
                            "arquivo_gabarito": arquivo_gabarito,
                            "cod_gabarito": codigo_gabarito,
                        },
                    )

                messages.success(
                    request,
                    "Atividade criada com sucesso!"
                )
                return redirect("atividades_professor")

    else:
        form = AtividadeForm(
            professor=request.user
        )

    return render(
        request,
        "App/criar_atividade.html",
        {"form": form}
    )


# ---------------------------------------------------------------
# editar_atividade_view — Edita uma atividade existente.
# Recupera apenas atividade do professor, valida os novos dados e permite atualizar o gabarito relacionado.
# ---------------------------------------------------------------
@login_required
def editar_atividade_view(request, id_atividade):
    """Edita uma atividade e permite atualizar o gabarito no mesmo formulário."""

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    atividade = get_object_or_404(
        Atividade,
        id_atividade=id_atividade,
        id_usuario_prof=request.user,
    )

    if request.method == "POST":
        form = AtividadeForm(
            request.POST,
            request.FILES,
            instance=atividade,
            professor=request.user,
        )

        if form.is_valid():
            arquivo_gabarito = form.cleaned_data.get("arquivo_gabarito")
            codigo_gabarito = None

            if arquivo_gabarito:
                try:
                    codigo_gabarito = _validar_arquivo_gabarito(
                        arquivo_gabarito,
                        form.cleaned_data.get("id_linguagem"),
                    )
                except AnaliseCodigoError as erro:
                    form.add_error("arquivo_gabarito", str(erro))

            if not form.errors:
                atividade_atualizada = form.save(commit=False)
                atividade_atualizada.id_usuario_prof = request.user
                atividade_atualizada.save()

                # Se nenhum arquivo novo foi selecionado, o gabarito atual
                # permanece intacto. Se foi enviado, substituímos o registro.
                if arquivo_gabarito:
                    Gabarito.objects.update_or_create(
                        id_atividade=atividade_atualizada,
                        defaults={
                            "arquivo_gabarito": arquivo_gabarito,
                            "cod_gabarito": codigo_gabarito,
                        },
                    )

                messages.success(
                    request,
                    f'A atividade "{atividade_atualizada.titulo}" foi atualizada com sucesso.'
                )
                return redirect("atividades_professor")
    else:
        form = AtividadeForm(
            instance=atividade,
            professor=request.user,
        )

    return render(
        request,
        "App/criar_atividade.html",
        {
            "form": form,
            "atividade": atividade,
            "modo_edicao": True,
        },
    )



# ---------------------------------------------------------------
# envio_concluido_view — Exibe confirmação visual de entrega.
# Renderiza a página de conclusão do envio.
# ---------------------------------------------------------------
@login_required
# Renderiza a confirmação exibida depois que o aluno conclui o envio de uma atividade.
def envio_concluido_view(request):
    return render(
        request,
        "App/envio_concluido.html"
    )
    

# ---------------------------------------------------------------
# desempenho_view — Apresenta o desempenho do aluno.
# Consulta entregas corrigidas e resultados/feedbacks para montar notas, médias e recomendações.
# ---------------------------------------------------------------
@login_required
def desempenho_view(request):
    """Mostra ao aluno notas e feedbacks gerados nas análises concluídas."""

    if not request.user.tem_perfil(PerfilUsuario.TipoPerfil.ALUNO):
        return redirect("homeprofessor")

    envios = (
        Envio.objects
        .filter(
            id_usuario_aluno=request.user,
            status=Envio.Status.ANALISADA,
            nota__isnull=False,
        )
        .select_related(
            "id_atividade",
            "id_atividade__id_turma",
            "resultado",
            "resultado__feedback",
        )
        .order_by("-data_envio")
    )

    resultados = []
    soma_notas = 0.0
    soma_maximas = 0.0

    for envio in envios:
        resultado = getattr(envio, "resultado", None)
        feedback = getattr(resultado, "feedback", None) if resultado else None

        nota = float(envio.nota or 0)
        nota_maxima = float(envio.id_atividade.nota_maxima or 10)

        soma_notas += nota
        soma_maximas += nota_maxima

        resultados.append({
            "atividade": envio.id_atividade,
            "nota": envio.nota,
            "nota_maxima": envio.id_atividade.nota_maxima,
            "data_resultado": (
                resultado.data_analise
                if resultado
                else envio.data_envio
            ),
            "resultado": resultado,
            "feedback_sistema": (
                feedback.feedback_sistema
                if feedback
                else ""
            ),
            "feedback_professor": (
                feedback.feedback_professor
                if feedback
                else ""
            ),
            "recomendacoes": (
                feedback.recomendacoes
                if feedback
                else ""
            ),
            "detalhes": (
                resultado.detalhes_json
                if resultado
                else {}
            ),
        })

    atividades_corrigidas = len(resultados)

    media_geral = (
        round(soma_notas / atividades_corrigidas, 2)
        if atividades_corrigidas
        else 0
    )

    aproveitamento = (
        round((soma_notas / soma_maximas) * 100, 1)
        if soma_maximas
        else 0
    )

    return render(
        request,
        "App/desempenho.html",
        {
            "resultados": resultados,
            "media_geral": media_geral,
            "atividades_corrigidas": atividades_corrigidas,
            "aproveitamento": aproveitamento,
        },
    )



# ---------------------------------------------------------------
# turmas_professor_view — Lista e cria turmas para professores.
# Usa TurmaForm e associa o professor ao novo registro; também reúne as turmas existentes.
# ---------------------------------------------------------------
@login_required
# Página usada pelo professor para listar suas turmas e criar novas turmas.
def turmas_professor_view(request):

    # ------------------------------------------
    # PROTEÇÃO DA PÁGINA
    # ------------------------------------------
    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    # ------------------------------------------
    # CRIAÇÃO DA TURMA
    # ------------------------------------------
    if request.method == "POST":
        form = TurmaForm(
            request.POST,
            professor=request.user
        )

        if form.is_valid():
            turma = form.save(commit=False)
            turma.id_usuario_prof = request.user
            turma.save()

            messages.success(
                request,
                f"Turma criada. O código de acesso é "
                f"{turma.codigo_acesso} — passe esse código "
                f"para os alunos."
            )

            return redirect("turmas_professor")
    else:
        form = TurmaForm(professor=request.user)

    # ------------------------------------------
    # LISTA DAS TURMAS DO PROFESSOR
    # ------------------------------------------
    turmas = (
        Turma.objects
        .filter(id_usuario_prof=request.user)
        .annotate(
            qtd_alunos=Count("alunos_vinculados", distinct=True),
            qtd_atividades=Count("atividades", distinct=True),
        )
        .order_by("-data_cadastro")
    )

    return render(
        request,
        "App/turmas_professor.html",
        {
            "form": form,
            "turmas": turmas,
        }
    )


# =========================================================
# DETALHE DA TURMA
# aqui o professor "puxa" os dados dos alunos
# =========================================================


# ---------------------------------------------------------------
# turma_detalhe_view — Mostra o detalhamento de uma turma.
# Confere o professor responsável e consulta matrículas, atividades e entregas da turma.
# ---------------------------------------------------------------
@login_required
# Exibe os detalhes de uma turma específica e seus relacionamentos.
# get_object_or_404 evita continuar a execução quando a turma solicitada não existe.
def turma_detalhe_view(request, id_turma):

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    turma = get_object_or_404(
        Turma,
        id_turma=id_turma,
        id_usuario_prof=request.user
    )

    vinculos = (
        turma.alunos_vinculados
        .select_related("id_usuario_aluno")
        .order_by("data_ingresso")
    )

    total_atividades = turma.atividades.count()

    envios_por_aluno = dict(
        Envio.objects
        .filter(id_atividade__id_turma=turma)
        .values_list("id_usuario_aluno_id")
        .annotate(total=Count("id_envio"))
    )

    lista_alunos = []

    for vinculo in vinculos:
        aluno = vinculo.id_usuario_aluno
        enviados = envios_por_aluno.get(aluno.id_usuario, 0)

        lista_alunos.append({
            "aluno": aluno,
            "data_ingresso": vinculo.data_ingresso,
            "enviados": enviados,
            "pendentes": max(total_atividades - enviados, 0),
        })

    return render(
        request,
        "App/turma_detalhe.html",
        {
            "turma": turma,
            "lista_alunos": lista_alunos,
            "total_atividades": total_atividades,
        }
    )
 
# =========================================================
# EDITAR TURMA
# =========================================================


# ---------------------------------------------------------------
# editar_turma_view — Edita os dados de uma turma do professor.
# Valida identificação/posse da turma e usa TurmaForm para atualizar seus campos.
# ---------------------------------------------------------------
@login_required
# Atualiza uma turma existente usando TurmaForm.
# A verificação do professor evita que um usuário edite uma turma que não pertence a ele.
def editar_turma_view(request, id_turma):

    # -----------------------------------------------------
    # SOMENTE PROFESSOR
    # -----------------------------------------------------

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    # -----------------------------------------------------
    # BUSCA SOMENTE TURMA DO PROFESSOR LOGADO
    # -----------------------------------------------------

    turma = get_object_or_404(
        Turma,
        id_turma=id_turma,
        id_usuario_prof=request.user
    )

    # -----------------------------------------------------
    # FORMULÁRIO
    # -----------------------------------------------------

    if request.method == "POST":

        form = TurmaForm(
            request.POST,
            instance=turma,
            professor=request.user
        )

        if form.is_valid():

            turma_editada = form.save(commit=False)

            # Garante que o professor responsável
            # continue sendo o usuário logado.
            turma_editada.id_usuario_prof = request.user

            turma_editada.save()

            messages.success(
                request,
                "Turma atualizada com sucesso!"
            )

            return redirect(
                "turma_detalhe",
                id_turma=turma.id_turma
            )

    else:

        form = TurmaForm(
            instance=turma,
            professor=request.user
        )

    return render(
        request,
        "App/editar_turma.html",
        {
            "form": form,
            "turma": turma,
        }
    )


# =========================================================
# REMOVER ALUNO DA TURMA
# =========================================================


# ---------------------------------------------------------------
# remover_aluno_turma_view — Desfaz a matrícula de um aluno.
# Remove o vínculo AlunoTurma para a turma selecionada, preservando a conta do usuário.
# ---------------------------------------------------------------
@login_required
# Remove apenas o vínculo AlunoTurma; a conta do aluno não é apagada.
def remover_aluno_turma_view(
    request,
    id_turma,
    id_aluno
):

    # -----------------------------------------------------
    # SOMENTE PROFESSOR
    # -----------------------------------------------------

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    # -----------------------------------------------------
    # GARANTE QUE A TURMA PERTENCE AO PROFESSOR
    # -----------------------------------------------------

    turma = get_object_or_404(
        Turma,
        id_turma=id_turma,
        id_usuario_prof=request.user
    )

    # -----------------------------------------------------
    # ACEITA SOMENTE POST
    # -----------------------------------------------------

    if request.method != "POST":

        return redirect(
            "turma_detalhe",
            id_turma=turma.id_turma
        )

    # -----------------------------------------------------
    # PROCURA O VÍNCULO ALUNO/TURMA
    # -----------------------------------------------------

    vinculo = get_object_or_404(
        AlunoTurma,
        id_turma=turma,
        id_usuario_aluno_id=id_aluno
    )

    nome_aluno = (
        vinculo.id_usuario_aluno.nome_completo
        or vinculo.id_usuario_aluno.email
    )

    # -----------------------------------------------------
    # REMOVE APENAS A MATRÍCULA
    # -----------------------------------------------------
    #
    # IMPORTANTE:
    # NÃO exclui o usuário.
    # NÃO exclui PerfilUsuario.
    #
    # Apenas remove o aluno desta turma.
    # -----------------------------------------------------

    vinculo.delete()

    messages.success(
        request,
        f"{nome_aluno} foi removido da turma."
    )

    return redirect(
        "turma_detalhe",
        id_turma=turma.id_turma
    )


# =========================================================
# EXCLUIR TURMA
# =========================================================


# ---------------------------------------------------------------
# excluir_turma_view — Exclui uma turma do professor.
# Verifica propriedade e confirmação via POST; a exclusão atinge registros dependentes conforme models.py.
# ---------------------------------------------------------------
@login_required
# Exclui a turma selecionada depois das verificações de acesso.
# Os efeitos em registros relacionados seguem as regras on_delete definidas nos models.
def excluir_turma_view(request, id_turma):

    # -----------------------------------------------------
    # SOMENTE PROFESSOR
    # -----------------------------------------------------

    if not (
        request.user.is_superuser
        or request.user.tem_perfil(
            PerfilUsuario.TipoPerfil.PROFESSOR
        )
    ):
        return redirect("homealuno")

    # -----------------------------------------------------
    # GARANTE QUE O PROFESSOR SÓ POSSA EXCLUIR
    # UMA TURMA DELE
    # -----------------------------------------------------

    turma = get_object_or_404(
        Turma,
        id_turma=id_turma,
        id_usuario_prof=request.user
    )

    # -----------------------------------------------------
    # ACEITA SOMENTE POST
    # -----------------------------------------------------

    if request.method != "POST":

        return redirect("turmas_professor")

    nome_turma = turma.nome

    # -----------------------------------------------------
    # EXCLUI A TURMA
    # -----------------------------------------------------

    turma.delete()

    messages.success(
        request,
        f'A turma "{nome_turma}" foi excluída com sucesso.'
    )

    return redirect("turmas_professor")

# =========================================================
# ENTRAR EM UMA TURMA  (aluno)
# =========================================================
 

# ---------------------------------------------------------------
# entrar_turma_view — Matricula o aluno por código de acesso.
# Valida EntrarTurmaForm e cria AlunoTurma via get_or_create; mostra as turmas em que o aluno participa.
# ---------------------------------------------------------------
@login_required
# Permite ao aluno entrar em uma turma por código de acesso.
# Após validar o código, cria o vínculo AlunoTurma entre o usuário e a turma.
def entrar_turma_view(request):
 
    # ------------------------------------------
    # PROTEÇÃO DA PÁGINA
    # ------------------------------------------
 
    if not request.user.tem_perfil(
        PerfilUsuario.TipoPerfil.ALUNO
    ):
        return redirect("homeprofessor")
 
 
    if request.method == "POST":
 
        form = EntrarTurmaForm(
            request.POST,
            aluno=request.user
        )
 
        if form.is_valid():
 
            turma = form.turma
 
            # O AlunoTurma exige o perfil de aluno,
            # então buscamos o perfil correspondente.
 
            perfil_aluno = request.user.perfis.filter(
                tipo_perfil=PerfilUsuario.TipoPerfil.ALUNO
            ).first()
 
            AlunoTurma.objects.get_or_create(
                id_turma=turma,
                id_usuario_aluno=request.user,
                defaults={
                    "id_perfil": perfil_aluno
                }
            )
 
            messages.success(
                request,
                f"Pronto, você entrou na turma {turma.nome}. "
                f"As atividades já aparecem em Minhas Atividades."
            )
 
            return redirect("entrar_turma")
 
    else:
 
        form = EntrarTurmaForm(aluno=request.user)
 
 
    # ------------------------------------------
    # TURMAS EM QUE O ALUNO JÁ ESTÁ
    # ------------------------------------------
    #
    # Repare que é aqui que o aluno "puxa"
    # o professor: Turma -> id_usuario_prof.
 
    turmas = (
        Turma.objects
        .filter(
            alunos_vinculados__id_usuario_aluno=request.user
        )
        .select_related("id_usuario_prof")
        .annotate(
            qtd_atividades=Count(
                "atividades",
                distinct=True
            )
        )
        .order_by("nome")
    )
 
 
    return render(
        request,
        "App/entrar_turma.html",
        {
            "form": form,
            "turmas": turmas,
        }
    )
