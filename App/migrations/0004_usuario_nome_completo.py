from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("App", "0003_turma_codigo_acesso"),
    ]

    operations = [
        migrations.AddField(
            model_name="usuario",
            name="nome_completo",
            field=models.CharField(blank=True, default="", max_length=150),
        ),
    ]
