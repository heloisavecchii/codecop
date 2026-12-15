import django.db.models.deletion
from django.db import migrations, models


def adicionar_linguagens(apps, schema_editor):
    Linguagem = apps.get_model("App", "LinguagemProgramacao")

    linguagens = [
        ("Python", ".py", "3.x"),
        ("JavaScript", ".js", "ES2020+"),
        ("HTML", ".html", "HTML5"),
        ("CSS", ".css", "CSS3"),
    ]

    for nome, extensao, versao in linguagens:
        if not Linguagem.objects.filter(nome__iexact=nome).exists():
            Linguagem.objects.create(
                nome=nome,
                extensao_padrao=extensao,
                versao_suportada=versao,
                status="ativo",
            )


def remover_linguagens_adicionadas(apps, schema_editor):
    # Não apagamos registros no rollback para evitar remover linguagens que
    # possam ter sido usadas por atividades/envios depois da migração.
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("App", "0008_perfilusuario_foto_perfil"),
    ]

    operations = [
        migrations.AddField(
            model_name="envio",
            name="cod_fonte",
            field=models.TextField(
                blank=True,
                null=True,
                help_text="Texto do código extraído do arquivo, usado nas comparações",
            ),
        ),
        migrations.AddField(
            model_name="resultadoanalise",
            name="percentual_ia",
            field=models.DecimalField(
                blank=True,
                null=True,
                max_digits=5,
                decimal_places=2,
                help_text="Índice heurístico de sinais compatíveis com geração por IA (0 a 100)",
            ),
        ),
        migrations.AddField(
            model_name="resultadoanalise",
            name="detalhes_json",
            field=models.JSONField(default=dict, blank=True),
        ),
        migrations.CreateModel(
            name="ComparacaoEnvios",
            fields=[
                (
                    "id_comparacao",
                    models.AutoField(primary_key=True, serialize=False),
                ),
                (
                    "percentual_similaridade",
                    models.DecimalField(max_digits=5, decimal_places=2),
                ),
                (
                    "metodo",
                    models.CharField(
                        max_length=80,
                        default="hibrido_embedding_estrutura",
                        help_text="Método usado na comparação",
                    ),
                ),
                (
                    "data_comparacao",
                    models.DateTimeField(auto_now=True),
                ),
                (
                    "id_envio_a",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="comparacoes_como_a",
                        to="App.envio",
                    ),
                ),
                (
                    "id_envio_b",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="comparacoes_como_b",
                        to="App.envio",
                    ),
                ),
            ],
            options={
                "verbose_name": "Comparação entre Envios",
                "verbose_name_plural": "Comparações entre Envios",
                "unique_together": {("id_envio_a", "id_envio_b")},
            },
        ),
        migrations.CreateModel(
            name="TrechoSimilar",
            fields=[
                (
                    "id_trecho",
                    models.AutoField(primary_key=True, serialize=False),
                ),
                ("linha_inicio", models.PositiveIntegerField()),
                ("linha_fim", models.PositiveIntegerField()),
                ("trecho_codigo", models.TextField()),
                (
                    "percentual_match",
                    models.DecimalField(max_digits=5, decimal_places=2),
                ),
                (
                    "id_comparacao",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="trechos",
                        to="App.comparacaoenvios",
                    ),
                ),
                (
                    "id_envio",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="trechos_similares",
                        to="App.envio",
                    ),
                ),
                (
                    "id_gabarito",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="trechos_similares",
                        to="App.gabarito",
                    ),
                ),
            ],
            options={
                "verbose_name": "Trecho Similar",
                "verbose_name_plural": "Trechos Similares",
            },
        ),
        migrations.CreateModel(
            name="EmbeddingCodigo",
            fields=[
                (
                    "id_embedding",
                    models.AutoField(primary_key=True, serialize=False),
                ),
                (
                    "vetor",
                    models.JSONField(
                        help_text="Lista de números do embedding gerado pelo Gemini"
                    ),
                ),
                ("modelo", models.CharField(max_length=100)),
                ("dimensoes", models.PositiveIntegerField()),
                (
                    "hash_conteudo",
                    models.CharField(max_length=64, db_index=True),
                ),
                ("data_atualizacao", models.DateTimeField(auto_now=True)),
                (
                    "id_envio",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="embedding_codigo",
                        to="App.envio",
                    ),
                ),
                (
                    "id_gabarito",
                    models.OneToOneField(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="embedding_codigo",
                        to="App.gabarito",
                    ),
                ),
            ],
            options={
                "verbose_name": "Embedding de Código",
                "verbose_name_plural": "Embeddings de Código",
            },
        ),
        migrations.RunPython(
            adicionar_linguagens,
            remover_linguagens_adicionadas,
        ),
    ]
