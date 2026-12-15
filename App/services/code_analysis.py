from __future__ import annotations

import ast
import hashlib
import math
import re
from decimal import Decimal, ROUND_HALF_UP
from difflib import SequenceMatcher
from pathlib import Path

from django.conf import settings
from django.db import transaction

from App.models import (
    ComparacaoEnvios,
    EmbeddingCodigo,
    Envio,
    Feedback,
    Gabarito,
    ResultadoAnalise,
    TrechoSimilar,
)
from .gemini_service import (
    GeminiServiceError,
    analisar_codigo_com_gemini,
    gerar_embedding,
    gerar_embeddings,
)


EXTENSOES_SUPORTADAS = {".py", ".js", ".html", ".css"}


class AnaliseCodigoError(RuntimeError):
    pass


def extensao_arquivo(nome: str) -> str:
    return Path(nome or "").suffix.lower()


def validar_extensao_suportada(nome: str) -> str:
    ext = extensao_arquivo(nome)

    if ext not in EXTENSOES_SUPORTADAS:
        permitidas = ", ".join(sorted(EXTENSOES_SUPORTADAS))
        raise AnaliseCodigoError(
            f"Formato não suportado para análise automática. Use: {permitidas}."
        )

    return ext


# ============================================================
# DETECÇÃO E VALIDAÇÃO DA LINGUAGEM DO ARQUIVO ENVIADO
# ============================================================

_LINGUAGENS_POR_EXTENSAO = {
    ".py": "Python",
    ".js": "JavaScript",
    ".html": "HTML",
    ".css": "CSS",
}


def _chave_linguagem(nome: str) -> str:
    """Normaliza o nome da linguagem para comparar rótulos equivalentes."""
    chave = re.sub(r"[^a-z0-9]+", "", (nome or "").strip().lower())
    aliases = {
        "py": "python",
        "python": "python",
        "js": "javascript",
        "javascript": "javascript",
        "html": "html",
        "css": "css",
    }
    return aliases.get(chave, chave)


def detectar_linguagem(nome_arquivo: str) -> str:
    """Identifica a linguagem pela extensão do arquivo enviado."""
    extensao = extensao_arquivo(nome_arquivo)
    linguagem = _LINGUAGENS_POR_EXTENSAO.get(extensao)

    if not linguagem:
        permitidas = ", ".join(sorted(_LINGUAGENS_POR_EXTENSAO))
        raise AnaliseCodigoError(
            f"Não foi possível identificar a linguagem do arquivo '{nome_arquivo}'. "
            f"Extensões aceitas: {permitidas}."
        )

    return linguagem


def validar_linguagem_para_correcao(
    nome_arquivo: str, linguagem_atividade: str
) -> str:
    """Verifica se a linguagem do arquivo corresponde à atividade."""

    if not linguagem_atividade or not linguagem_atividade.strip():
        raise AnaliseCodigoError(
            "A atividade não possui uma linguagem definida."
        )

    linguagem_detectada = detectar_linguagem(nome_arquivo)

    if _chave_linguagem(linguagem_detectada) != _chave_linguagem(
        linguagem_atividade
    ):

        raise AnaliseCodigoError(
            f"Linguagem incompatível: a atividade exige "
            f"{linguagem_atividade}, mas a linguagem do arquivo "
            f"enviado foi identificada como {linguagem_detectada}. "
            "Envie um arquivo com a extensão correspondente "
            "à linguagem da atividade."
        )

    return linguagem_detectada


def obter_linguagem_envio(envio: Envio) -> str:
    """Retorna a linguagem validada do arquivo que será corrigido."""
    nome_arquivo = envio.arquivo_cod.name
    linguagem_atividade = envio.id_linguagem.nome
    return validar_linguagem_para_correcao(nome_arquivo, linguagem_atividade)


def _decodificar(conteudo: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return conteudo.decode(encoding)
        except UnicodeDecodeError:
            continue

    raise AnaliseCodigoError("Não foi possível ler o arquivo como texto.")


def ler_codigo_upload(arquivo) -> str:
    """Lê UploadedFile sem executar o conteúdo e reposiciona o ponteiro."""

    validar_extensao_suportada(arquivo.name)

    limite = getattr(settings, "CODECOP_MAX_SOURCE_BYTES", 300_000)

    if getattr(arquivo, "size", 0) > limite:
        raise AnaliseCodigoError(
            f"O arquivo excede o limite de {limite // 1000} KB para análise."
        )

    conteudo = arquivo.read()
    arquivo.seek(0)

    return _decodificar(conteudo)


def ler_codigo_fieldfile(field_file) -> str:
    validar_extensao_suportada(field_file.name)

    limite = getattr(settings, "CODECOP_MAX_SOURCE_BYTES", 300_000)

    field_file.open("rb")
    try:
        conteudo = field_file.read(limite + 1)
    finally:
        field_file.close()

    if len(conteudo) > limite:
        raise AnaliseCodigoError(
            f"O arquivo excede o limite de {limite // 1000} KB para análise."
        )

    return _decodificar(conteudo)


def obter_codigo_envio(envio: Envio) -> str:
    if envio.cod_fonte:
        return envio.cod_fonte

    codigo = ler_codigo_fieldfile(envio.arquivo_cod)
    Envio.objects.filter(pk=envio.pk).update(cod_fonte=codigo)
    envio.cod_fonte = codigo
    return codigo


def obter_codigo_gabarito(gabarito: Gabarito) -> str:
    if gabarito.cod_gabarito:
        return gabarito.cod_gabarito

    codigo = ler_codigo_fieldfile(gabarito.arquivo_gabarito)
    Gabarito.objects.filter(pk=gabarito.pk).update(cod_gabarito=codigo)
    gabarito.cod_gabarito = codigo
    return codigo


def _remover_comentario_bloco_preservando_linhas(texto: str, padrao: str) -> str:
    def repl(match):
        return "\n" * match.group(0).count("\n")

    return re.sub(padrao, repl, texto, flags=re.DOTALL)


def normalizar_codigo(codigo: str, extensao: str) -> str:
    """Normalização leve para reduzir diferenças irrelevantes de formatação."""

    texto = codigo or ""
    ext = (extensao or "").lower()

    if ext == ".html":
        texto = _remover_comentario_bloco_preservando_linhas(
            texto,
            r"<!--.*?-->",
        )

    if ext in {".js", ".css"}:
        texto = _remover_comentario_bloco_preservando_linhas(
            texto,
            r"/\*.*?\*/",
        )
        texto = re.sub(r"//[^\n]*", "", texto)

    if ext == ".py":
        texto = re.sub(r"#[^\n]*", "", texto)

    # Strings e números costumam mudar sem alterar a estrutura do exercício.
    texto = re.sub(r"(['\"]).*?\1", "<STR>", texto, flags=re.DOTALL)
    texto = re.sub(r"\b\d+(?:\.\d+)?\b", "<NUM>", texto)
    texto = re.sub(r"\s+", " ", texto).strip().lower()

    return texto


class _AnonimizadorAST(ast.NodeTransformer):
    def visit_Name(self, node):
        node.id = "VAR"
        return self.generic_visit(node)

    def visit_arg(self, node):
        node.arg = "ARG"
        return self.generic_visit(node)

    def visit_FunctionDef(self, node):
        node.name = "FUNC"
        return self.generic_visit(node)

    def visit_AsyncFunctionDef(self, node):
        node.name = "FUNC"
        return self.generic_visit(node)

    def visit_ClassDef(self, node):
        node.name = "CLASS"
        return self.generic_visit(node)

    def visit_Constant(self, node):
        if isinstance(node.value, str):
            node.value = "STR"
        elif isinstance(node.value, (int, float, complex)):
            node.value = 0
        return node


def assinatura_estrutural_python(codigo: str) -> str | None:
    try:
        arvore = ast.parse(codigo)
    except SyntaxError:
        return None

    arvore = _AnonimizadorAST().visit(arvore)
    ast.fix_missing_locations(arvore)
    return ast.dump(arvore, include_attributes=False)


def similaridade_cosseno(vetor_a: list[float], vetor_b: list[float]) -> float:
    if not vetor_a or not vetor_b or len(vetor_a) != len(vetor_b):
        return 0.0

    produto = sum(a * b for a, b in zip(vetor_a, vetor_b))
    norma_a = math.sqrt(sum(a * a for a in vetor_a))
    norma_b = math.sqrt(sum(b * b for b in vetor_b))

    if not norma_a or not norma_b:
        return 0.0

    valor = produto / (norma_a * norma_b)
    return max(0.0, min(1.0, valor))


def _hash_codigo(codigo: str) -> str:
    return hashlib.sha256((codigo or "").encode("utf-8")).hexdigest()


def _embedding_para(*, codigo: str, envio=None, gabarito=None) -> list[float]:
    modelo = getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    hash_conteudo = _hash_codigo(codigo)

    consulta = EmbeddingCodigo.objects.all()

    if envio is not None:
        registro = consulta.filter(id_envio=envio).first()
    else:
        registro = consulta.filter(id_gabarito=gabarito).first()

    if (
        registro
        and registro.hash_conteudo == hash_conteudo
        and registro.modelo == modelo
        and registro.vetor
    ):
        return [float(v) for v in registro.vetor]

    try:
        vetor = gerar_embedding(codigo)
    except GeminiServiceError as exc:
        raise AnaliseCodigoError(str(exc)) from exc

    defaults = {
        "vetor": vetor,
        "modelo": modelo,
        "dimensoes": len(vetor),
        "hash_conteudo": hash_conteudo,
    }

    if envio is not None:
        EmbeddingCodigo.objects.update_or_create(
            id_envio=envio,
            defaults={**defaults, "id_gabarito": None},
        )
    else:
        EmbeddingCodigo.objects.update_or_create(
            id_gabarito=gabarito,
            defaults={**defaults, "id_envio": None},
        )

    return vetor


def _embeddings_para_lote(itens: list[dict]) -> list[list[float]]:
    """
    Recupera embeddings já salvos e gera todos os embeddings ausentes
    em uma única requisição à API.

    Cada item deve possuir "codigo" e exatamente um entre "envio"
    ou "gabarito". A ordem dos vetores retornados é a mesma dos itens.
    """

    if not itens:
        return []

    modelo = getattr(settings, "GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
    resultados: list[list[float] | None] = [None] * len(itens)
    faltantes: list[tuple[int, dict, str]] = []

    for indice, item in enumerate(itens):
        codigo = item["codigo"]
        envio = item.get("envio")
        gabarito = item.get("gabarito")
        hash_conteudo = _hash_codigo(codigo)

        consulta = EmbeddingCodigo.objects.all()

        if envio is not None:
            registro = consulta.filter(id_envio=envio).first()
        else:
            registro = consulta.filter(id_gabarito=gabarito).first()

        if (
            registro
            and registro.hash_conteudo == hash_conteudo
            and registro.modelo == modelo
            and registro.vetor
        ):
            resultados[indice] = [float(v) for v in registro.vetor]
        else:
            faltantes.append((indice, item, hash_conteudo))

    if faltantes:
        try:
            vetores_novos = gerar_embeddings(
                [item["codigo"] for _, item, _ in faltantes]
            )
        except GeminiServiceError as exc:
            raise AnaliseCodigoError(str(exc)) from exc

        if len(vetores_novos) != len(faltantes):
            raise AnaliseCodigoError(
                "O Gemini não retornou todos os embeddings necessários para a análise."
            )

        for (indice, item, hash_conteudo), vetor in zip(
            faltantes,
            vetores_novos,
        ):
            envio = item.get("envio")
            gabarito = item.get("gabarito")

            defaults = {
                "vetor": vetor,
                "modelo": modelo,
                "dimensoes": len(vetor),
                "hash_conteudo": hash_conteudo,
            }

            if envio is not None:
                EmbeddingCodigo.objects.update_or_create(
                    id_envio=envio,
                    defaults={**defaults, "id_gabarito": None},
                )
            else:
                EmbeddingCodigo.objects.update_or_create(
                    id_gabarito=gabarito,
                    defaults={**defaults, "id_envio": None},
                )

            resultados[indice] = vetor

    return [vetor or [] for vetor in resultados]


def calcular_similaridade_hibrida(
    codigo_a: str,
    codigo_b: str,
    vetor_a: list[float],
    vetor_b: list[float],
    extensao: str,
) -> dict:
    normal_a = normalizar_codigo(codigo_a, extensao)
    normal_b = normalizar_codigo(codigo_b, extensao)

    lexical = SequenceMatcher(None, normal_a, normal_b, autojunk=False).ratio()
    vetorial = similaridade_cosseno(vetor_a, vetor_b)

    estrutural = lexical

    if extensao.lower() == ".py":
        ast_a = assinatura_estrutural_python(codigo_a)
        ast_b = assinatura_estrutural_python(codigo_b)

        if ast_a and ast_b:
            estrutural = SequenceMatcher(
                None,
                ast_a,
                ast_b,
                autojunk=False,
            ).ratio()

        combinado = (
            0.35 * lexical
            + 0.35 * estrutural
            + 0.30 * vetorial
        )
    else:
        combinado = 0.65 * lexical + 0.35 * vetorial

    return {
        "lexical": round(lexical * 100, 2),
        "estrutural": round(estrutural * 100, 2),
        "vetorial": round(vetorial * 100, 2),
        "combinada": round(max(0.0, min(1.0, combinado)) * 100, 2),
    }


def _normalizar_linha(linha: str, extensao: str) -> str:
    return normalizar_codigo(linha, extensao)


def encontrar_trechos_semelhantes(
    codigo_a: str,
    codigo_b: str,
    extensao: str,
    min_linhas: int = 2,
    limite: int = 8,
) -> list[dict]:
    linhas_a = codigo_a.splitlines()
    linhas_b = codigo_b.splitlines()

    norm_a = [_normalizar_linha(l, extensao) for l in linhas_a]
    norm_b = [_normalizar_linha(l, extensao) for l in linhas_b]

    matcher = SequenceMatcher(None, norm_a, norm_b, autojunk=False)
    trechos = []

    for bloco in matcher.get_matching_blocks():
        if bloco.size < min_linhas:
            continue

        trecho_a_norm = norm_a[bloco.a : bloco.a + bloco.size]

        # Ignora blocos compostos apenas por linhas vazias ou muito triviais.
        if not any(len(linha.strip()) >= 4 for linha in trecho_a_norm):
            continue

        trechos.append(
            {
                "linha_inicio_aluno": bloco.a + 1,
                "linha_fim_aluno": bloco.a + bloco.size,
                "linha_inicio_comparado": bloco.b + 1,
                "linha_fim_comparado": bloco.b + bloco.size,
                "trecho_aluno": "\n".join(
                    linhas_a[bloco.a : bloco.a + bloco.size]
                ),
                "trecho_comparado": "\n".join(
                    linhas_b[bloco.b : bloco.b + bloco.size]
                ),
            }
        )

        if len(trechos) >= limite:
            break

    return trechos


def _texto_feedback(analise) -> str:
    partes = [analise.resumo.strip()]

    if analise.acertos:
        partes.append("\nAcertos:\n- " + "\n- ".join(analise.acertos))

    if analise.erros:
        erros = []
        for erro in analise.erros:
            local = f" (linha {erro.linha})" if erro.linha else ""
            erros.append(
                f"{erro.problema}{local}. Como corrigir: {erro.correcao}"
            )
        partes.append("\nPontos a corrigir:\n- " + "\n- ".join(erros))

    return "\n".join(partes).strip()


def analisar_envio(envio: Envio, comparar_com_id: int | None = None):
    """Executa a análise completa e persiste o resultado no MySQL."""

    envio = (
        Envio.objects
        .select_related(
            "id_atividade",
            "id_atividade__id_turma",
            "id_usuario_aluno",
            "id_linguagem",
        )
        .get(pk=envio.pk)
    )

    atividade = envio.id_atividade

    try:
        gabarito = atividade.gabarito
    except Gabarito.DoesNotExist as exc:
        raise AnaliseCodigoError(
            "Esta atividade ainda não possui gabarito. Envie o gabarito antes de analisar."
        ) from exc

    codigo_aluno = obter_codigo_envio(envio)
    codigo_gabarito = obter_codigo_gabarito(gabarito)

    extensao = extensao_arquivo(envio.arquivo_cod.name)
    validar_extensao_suportada(envio.arquivo_cod.name)
    linguagem_detectada = obter_linguagem_envio(envio)

    candidatos = (
        Envio.objects
        .filter(id_atividade=atividade)
        .exclude(pk=envio.pk)
        .select_related("id_usuario_aluno", "id_linguagem")
    )

    if comparar_com_id:
        candidatos = candidatos.filter(pk=comparar_com_id)

        if not candidatos.exists():
            raise AnaliseCodigoError(
                "O envio escolhido para comparação não pertence a esta atividade."
            )

    # Materializamos a lista uma única vez para poder preparar os embeddings em lote.
    candidatos = list(candidatos)
    codigos_outros = {
        outro.pk: obter_codigo_envio(outro)
        for outro in candidatos
    }

    itens_embedding = [
        {"codigo": codigo_aluno, "envio": envio},
        {"codigo": codigo_gabarito, "gabarito": gabarito},
    ]

    itens_embedding.extend(
        {"codigo": codigos_outros[outro.pk], "envio": outro}
        for outro in candidatos
    )

    # Em vez de uma chamada por aluno, todos os embeddings ausentes são
    # solicitados de uma vez. Os já armazenados no MySQL continuam reutilizados.
    vetores = _embeddings_para_lote(itens_embedding)
    vetor_aluno = vetores[0]
    vetor_gabarito = vetores[1]
    vetores_outros = {
        outro.pk: vetor
        for outro, vetor in zip(candidatos, vetores[2:])
    }

    sim_gabarito = calcular_similaridade_hibrida(
        codigo_aluno,
        codigo_gabarito,
        vetor_aluno,
        vetor_gabarito,
        extensao,
    )

    comparacoes = []

    for outro in candidatos:
        codigo_outro = codigos_outros[outro.pk]
        vetor_outro = vetores_outros[outro.pk]

        metricas = calcular_similaridade_hibrida(
            codigo_aluno,
            codigo_outro,
            vetor_aluno,
            vetor_outro,
            extensao,
        )

        envio_a, envio_b = sorted(
            (envio, outro),
            key=lambda item: item.pk,
        )

        comparacao, _ = ComparacaoEnvios.objects.update_or_create(
            id_envio_a=envio_a,
            id_envio_b=envio_b,
            defaults={
                "percentual_similaridade": Decimal(
                    str(metricas["combinada"])
                ),
                "metodo": "hibrido_embedding_estrutura",
            },
        )

        trechos = encontrar_trechos_semelhantes(
            codigo_aluno,
            codigo_outro,
            extensao,
        )

        TrechoSimilar.objects.filter(id_comparacao=comparacao).delete()

        for trecho in trechos:
            TrechoSimilar.objects.create(
                id_comparacao=comparacao,
                linha_inicio=trecho["linha_inicio_aluno"],
                linha_fim=trecho["linha_fim_aluno"],
                trecho_codigo=trecho["trecho_aluno"],
                percentual_match=Decimal("100.00"),
            )

        comparacoes.append(
            {
                "envio_id": outro.pk,
                "aluno": (
                    outro.id_usuario_aluno.nome_completo
                    or outro.id_usuario_aluno.email
                ),
                "similaridade": metricas["combinada"],
                "metricas": metricas,
                "trechos": trechos,
                "codigo": codigo_outro,
            }
        )

    comparacoes.sort(key=lambda item: item["similaridade"], reverse=True)

    maior_similaridade = (
        comparacoes[0]["similaridade"]
        if comparacoes
        else 0.0
    )

    limite_plagio = float(getattr(settings, "CODECOP_PLAGIO_THRESHOLD", 75.0))
    suspeitas = [
        item
        for item in comparacoes
        if item["similaridade"] >= limite_plagio
    ]

    resumo_comparacoes = []
    for item in comparacoes[:5]:
        resumo_comparacoes.append(
            f"- {item['aluno']}: {item['similaridade']:.2f}% de similaridade híbrida."
        )

        for trecho in item["trechos"][:2]:
            resumo_comparacoes.append(
                "  Trecho coincidente no aluno analisado, linhas "
                f"{trecho['linha_inicio_aluno']}-{trecho['linha_fim_aluno']}."
            )

    try:
        analise_gemini = analisar_codigo_com_gemini(
            titulo_atividade=atividade.titulo,
            descricao_atividade=atividade.descricao,
            linguagem=linguagem_detectada,
            nota_maxima=float(atividade.nota_maxima),
            codigo_aluno=codigo_aluno,
            codigo_gabarito=codigo_gabarito,
            similaridade_gabarito=sim_gabarito["combinada"],
            comparacoes_resumo="\n".join(resumo_comparacoes),
        )
    except GeminiServiceError as exc:
        raise AnaliseCodigoError(str(exc)) from exc

    nota = (
        Decimal(str(atividade.nota_maxima))
        * Decimal(str(analise_gemini.percentual_nota))
        / Decimal("100")
    ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    limite_ia = float(getattr(settings, "CODECOP_AI_SIGNAL_THRESHOLD", 85.0))

    detalhes = {
        "versao": 1,
        "nota_percentual": analise_gemini.percentual_nota,
        "acertos": analise_gemini.acertos,
        "erros": [erro.model_dump() for erro in analise_gemini.erros],
        "recomendacoes": analise_gemini.recomendacoes,
        "criterios": [criterio.model_dump() for criterio in analise_gemini.criterios],
        "observacao_ia": analise_gemini.observacao_ia,
        "similaridade_gabarito_metricas": sim_gabarito,
        "comparacoes": [
            {
                "envio_id": item["envio_id"],
                "aluno": item["aluno"],
                "similaridade": item["similaridade"],
                "metricas": item["metricas"],
                "trechos": item["trechos"],
            }
            for item in comparacoes[:10]
        ],
        "aviso_ia": (
            "O índice de IA é apenas heurístico e não comprova autoria ou uso de IA."
        ),
    }

    with transaction.atomic():
        resultado, _ = ResultadoAnalise.objects.update_or_create(
            id_envio=envio,
            defaults={
                "similaridade_global": Decimal(str(maior_similaridade)),
                "similaridade_gabarito": Decimal(str(sim_gabarito["combinada"])),
                "percentual_ia": Decimal(str(analise_gemini.indice_indicio_ia)),
                "indicativo_plagio": bool(suspeitas),
                "indicativo_ia": analise_gemini.indice_indicio_ia >= limite_ia,
                "resumo_analise": analise_gemini.resumo,
                "detalhes_json": detalhes,
            },
        )

        Feedback.objects.update_or_create(
            id_resultado=resultado,
            defaults={
                "feedback_sistema": _texto_feedback(analise_gemini),
                "recomendacoes": "\n".join(analise_gemini.recomendacoes),
            },
        )

        TrechoSimilar.objects.filter(
            id_envio=envio,
            id_gabarito=gabarito,
        ).delete()

        for trecho in encontrar_trechos_semelhantes(
            codigo_aluno,
            codigo_gabarito,
            extensao,
        ):
            TrechoSimilar.objects.create(
                id_envio=envio,
                id_gabarito=gabarito,
                linha_inicio=trecho["linha_inicio_aluno"],
                linha_fim=trecho["linha_fim_aluno"],
                trecho_codigo=trecho["trecho_aluno"],
                percentual_match=Decimal("100.00"),
            )

        envio.nota = nota
        envio.status = Envio.Status.ANALISADA
        envio.save(update_fields=["nota", "status"])

    return resultado
