from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import (
    Usuario,
    PerfilUsuario,
    IntervencaoProf,
    Turma,
    AlunoTurma,
    Atividade,
    Gabarito,
    LinguagemProgramacao,
    Envio,
    ResultadoAnalise,
    Feedback,
    AnaliseRelatorio,
    ComparacaoEnvios,
    TrechoSimilar,
    EmbeddingCodigo,
)

# USUÁRIO / PERFIL

class PerfilUsuarioInline(admin.TabularInline):
    model = PerfilUsuario
    extra = 0


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    model = Usuario
    list_display = ("email", "status", "is_staff", "data_cadastro")
    list_filter = ("status", "is_staff")
    ordering = ("email",)
    search_fields = ("email",)
    readonly_fields = ("data_cadastro",)
    inlines = [PerfilUsuarioInline]

    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Permissões",
            {"fields": ("status", "is_staff", "is_superuser", "groups", "user_permissions")},
        ),
        ("Datas", {"fields": ("data_cadastro",)}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2")}),
    )


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ("id_perfil", "id_usuario", "tipo_perfil", "status")
    list_filter = ("tipo_perfil", "status")
    search_fields = ("id_usuario__email",)
    autocomplete_fields = ("id_usuario",)


@admin.register(IntervencaoProf)
class IntervencaoProfAdmin(admin.ModelAdmin):
    list_display = ("id_intervencao", "id_aluno", "id_atividade", "data_intervencao")
    list_filter = ("data_intervencao",)
    search_fields = ("id_aluno__email", "id_atividade__titulo")
    autocomplete_fields = ("id_aluno", "id_atividade")
    readonly_fields = ("data_intervencao",)


# TURMA / ALUNO_TURMA

class AlunoTurmaInline(admin.TabularInline):
    model = AlunoTurma
    extra = 0
    autocomplete_fields = ("id_usuario_aluno", "id_perfil")


@admin.register(Turma)
class TurmaAdmin(admin.ModelAdmin):
    list_display = ("id_turma", "nome", "ano_semestre", "id_usuario_prof", "data_cadastro")
    list_filter = ("ano_semestre",)
    search_fields = ("nome", "id_usuario_prof__email")
    autocomplete_fields = ("id_usuario_prof",)
    readonly_fields = ("data_cadastro",)
    inlines = [AlunoTurmaInline]


@admin.register(AlunoTurma)
class AlunoTurmaAdmin(admin.ModelAdmin):
    list_display = ("id_aluno_turma", "id_turma", "id_usuario_aluno", "data_ingresso")
    list_filter = ("id_turma",)
    search_fields = ("id_usuario_aluno__email", "id_turma__nome")
    autocomplete_fields = ("id_turma", "id_usuario_aluno", "id_perfil")
    readonly_fields = ("data_ingresso",)


# ATIVIDADE / GABARITO

class GabaritoInline(admin.StackedInline):
    model = Gabarito
    extra = 0


@admin.register(Atividade)
class AtividadeAdmin(admin.ModelAdmin):
    list_display = ("id_atividade", "titulo", "id_turma", "id_usuario_prof", "status", "data_entrega")
    list_filter = ("status", "id_turma")
    search_fields = ("titulo", "id_turma__nome")
    autocomplete_fields = ("id_turma", "id_usuario_prof")
    readonly_fields = ("data_cadastro",)
    inlines = [GabaritoInline]


@admin.register(Gabarito)
class GabaritoAdmin(admin.ModelAdmin):
    list_display = ("id_gabarito", "id_atividade", "data_cadastro")
    search_fields = ("id_atividade__titulo",)
    autocomplete_fields = ("id_atividade",)
    readonly_fields = ("data_cadastro",)


# LINGUAGEM / ENVIO

@admin.register(LinguagemProgramacao)
class LinguagemProgramacaoAdmin(admin.ModelAdmin):
    list_display = ("id_linguagem", "nome", "extensao_padrao", "versao_suportada", "status")
    list_filter = ("status",)
    search_fields = ("nome",)


@admin.register(Envio)
class EnvioAdmin(admin.ModelAdmin):
    list_display = (
        "id_envio",
        "id_atividade",
        "id_usuario_aluno",
        "id_linguagem",
        "status",
        "data_envio",
    )
    list_filter = ("status", "id_linguagem", "id_atividade__id_turma")
    search_fields = ("id_usuario_aluno__email", "id_atividade__titulo")
    autocomplete_fields = ("id_atividade", "id_usuario_aluno", "id_linguagem")
    readonly_fields = ("data_envio",)


# RESULTADO_ANALISE / FEEDBACK / ANALISE_RELATORIO

class FeedbackInline(admin.StackedInline):
    model = Feedback
    extra = 0


class AnaliseRelatorioInline(admin.TabularInline):
    model = AnaliseRelatorio
    extra = 0
    readonly_fields = ("data_geracao",)


@admin.register(ResultadoAnalise)
class ResultadoAnaliseAdmin(admin.ModelAdmin):
    list_display = (
        "id_resultado",
        "id_envio",
        "similaridade_global",
        "similaridade_gabarito",
        "indicativo_plagio",
        "indicativo_ia",
        "data_analise",
    )
    list_filter = ("indicativo_plagio", "indicativo_ia")
    search_fields = ("id_envio__id_usuario_aluno__email",)
    autocomplete_fields = ("id_envio",)
    readonly_fields = ("data_analise",)
    inlines = [FeedbackInline, AnaliseRelatorioInline]


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("id_feedback", "id_resultado", "data_feedback")
    search_fields = ("id_resultado__id_envio__id_usuario_aluno__email",)
    autocomplete_fields = ("id_resultado",)
    readonly_fields = ("data_feedback",)


@admin.register(AnaliseRelatorio)
class AnaliseRelatorioAdmin(admin.ModelAdmin):
    list_display = ("id_relatorio", "id_resultado", "data_geracao")
    autocomplete_fields = ("id_resultado",)
    readonly_fields = ("data_geracao",)

# COMPARAÇÕES / EMBEDDINGS

@admin.register(ComparacaoEnvios)
class ComparacaoEnviosAdmin(admin.ModelAdmin):
    list_display = (
        "id_comparacao",
        "id_envio_a",
        "id_envio_b",
        "percentual_similaridade",
        "metodo",
        "data_comparacao",
    )
    list_filter = ("metodo", "data_comparacao")
    search_fields = (
        "id_envio_a__id_usuario_aluno__email",
        "id_envio_b__id_usuario_aluno__email",
    )
    autocomplete_fields = ("id_envio_a", "id_envio_b")
    readonly_fields = ("data_comparacao",)


@admin.register(TrechoSimilar)
class TrechoSimilarAdmin(admin.ModelAdmin):
    list_display = (
        "id_trecho",
        "id_comparacao",
        "id_envio",
        "id_gabarito",
        "linha_inicio",
        "linha_fim",
        "percentual_match",
    )
    autocomplete_fields = ("id_comparacao", "id_envio", "id_gabarito")


@admin.register(EmbeddingCodigo)
class EmbeddingCodigoAdmin(admin.ModelAdmin):
    list_display = (
        "id_embedding",
        "id_envio",
        "id_gabarito",
        "modelo",
        "dimensoes",
        "data_atualizacao",
    )
    search_fields = ("modelo", "hash_conteudo")
    readonly_fields = ("data_atualizacao",)

