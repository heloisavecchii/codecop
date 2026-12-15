from django.urls import path, reverse_lazy
from django.contrib.auth import views as auth_views
from . import views
from .forms import CodecopPasswordResetForm


# Cada path abaixo liga uma URL a uma view e atribui um name usado por redirect() e {% url %}.
# Alterar a ordem/estrutura dessas rotas mudaria o funcionamento; aqui foram adicionados apenas comentários.
urlpatterns = [

    # =====================================================
    # AUTENTICAÇÃO
    # =====================================================

    path(
        "registro/",
        views.registro_view,
        name="registro"
    ),

    path(
        "login/",
        views.CodecopLoginView.as_view(),
        name="login"
    ),

    path(
        "logout/",
        views.logout_view,
        name="logout"
    ),

    # Recuperação de senha por e-mail.
    path(
        "redefinir-senha/",
        auth_views.PasswordResetView.as_view(
            form_class=CodecopPasswordResetForm,
            template_name="App/password_reset_form.html",
            email_template_name="App/password_reset_email.html",
            subject_template_name="App/password_reset_subject.txt",
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),

    path(
        "redefinir-senha/enviado/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="App/password_reset_done.html"
        ),
        name="password_reset_done",
    ),

    path(
        "redefinir-senha/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="App/password_reset_confirm.html",
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),

    path(
        "redefinir-senha/concluido/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="App/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),


    # =====================================================
    # HOME
    # =====================================================

    path(
        "homealuno/",
        views.homealuno_view,
        name="homealuno"
    ),

    path(
        "homeprofessor/",
        views.homeprofessor_view,
        name="homeprofessor"
    ),


    # =====================================================
    # ATIVIDADES
    # =====================================================

    path(
        "atividades_aluno/",
        views.atividades_aluno_view,
        name="atividades_aluno"
    ),

    path(
        "atividades_aluno/turma/<int:id_turma>/",
        views.atividades_aluno_view,
        name="atividades_aluno_turma"
    ),

    path(
        "atividades_aluno/<int:id_atividade>/enviar/",
        views.envio_atividade_aluno_view,
        name="envio_atividade_aluno"
    ),

    path(
        "atividades_aluno/<int:id_atividade>/cancelar-envio/",
        views.cancelar_envio_aluno_view,
        name="cancelar_envio_aluno"
    ),

    path(
        "atividades_professor/",
        views.atividades_professor_view,
        name="atividades_professor"
    ),

    path(
        "criar_atividade/",
        views.criar_atividade_view,
        name="criar_atividade"
    ),

    # Editar atividade criada pelo professor, reutilizando o formulário de criação.
    path(
        "atividade/<int:id_atividade>/editar/",
        views.editar_atividade_view,
        name="editar_atividade"
    ),

    # Excluir atividade criada pelo professor
    path(
        "atividade/<int:id_atividade>/excluir/",
        views.excluir_atividade_view,
        name="excluir_atividade"
    ),

    # Excluir somente a entrega de um aluno, preservando a atividade cadastrada.
    path(
        "envio/<int:id_envio>/excluir/",
        views.excluir_envio_view,
        name="excluir_envio"
    ),

    path(
        "envio_concluido/",
        views.envio_concluido_view,
        name="envio_concluido"
    ),


    # =====================================================
    # PROFESSOR
    # =====================================================

    path(
        "relatorios_professor/",
        views.relatorios_professor_view,
        name="relatorios_professor"
    ),

    path(
        "espaco_correcao/",
        views.espaco_correcao_view,
        name="espaco_correcao"
    ),


    # =====================================================
    # CONFIGURAÇÕES
    # =====================================================

    path(
        "configuracoes/",
        views.configuracoes_view,
        name="configuracoes"
    ),


    # =====================================================
    # DESEMPENHO
    # =====================================================

    path(
        "desempenho/",
        views.desempenho_view,
        name="desempenho"
    ),


    # =====================================================
    # TURMAS - PROFESSOR
    # =====================================================

    # Criar/listar
    path(
        "turmas_professor/",
        views.turmas_professor_view,
        name="turmas_professor"
    ),

    # Visualizar
    path(
        "turma/<int:id_turma>/",
        views.turma_detalhe_view,
        name="turma_detalhe"
    ),

    # Editar
    path(
        "turma/<int:id_turma>/editar/",
        views.editar_turma_view,
        name="editar_turma"
    ),

    # Excluir
    path(
        "turma/<int:id_turma>/excluir/",
        views.excluir_turma_view,
        name="excluir_turma"
    ),

    # Remover aluno
    path(
        "turma/<int:id_turma>/aluno/<int:id_aluno>/remover/",
        views.remover_aluno_turma_view,
        name="remover_aluno_turma"
    ),


    # =====================================================
    # TURMAS - ALUNO
    # =====================================================

    path(
        "entrar_turma/",
        views.entrar_turma_view,
        name="entrar_turma"
    ),
]