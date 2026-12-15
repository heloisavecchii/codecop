# CodeCop --- Integração com Gemini e análise de similaridade

Este documento descreve os recursos de análise de código e a integração
com a API do Google Gemini implementados no CodeCop.

## Visão geral

O CodeCop é uma aplicação web desenvolvida com Django para apoiar a
análise de códigos-fonte enviados por estudantes. A aplicação combina
comparação textual e estrutural com recursos de inteligência artificial
para produzir análises, notas e feedbacks que podem auxiliar o professor
na correção.

A integração com o Gemini não substitui a avaliação do professor. Os
resultados automatizados devem ser revisados, especialmente em situações
que possam gerar consequências acadêmicas.

## Funcionalidades relacionadas à análise

-   Leitura de arquivos `.py`, `.js`, `.html` e `.css`. O código enviado
    não é executado pela aplicação.
-   Armazenamento do conteúdo textual dos códigos enviados.
-   Geração e armazenamento de embeddings por meio da API do Gemini.
-   Cálculo de similaridade por cosseno.
-   Comparação híbrida de similaridade textual, estrutural e vetorial.
-   Comparação de um envio com o gabarito fornecido pelo professor.
-   Geração de nota proporcional à pontuação máxima da atividade.
-   Geração de feedback com acertos, erros e recomendações.
-   Armazenamento dos resultados nos modelos `ResultadoAnalise`,
    `Feedback`, `ComparacaoEnvios` e `TrechoSimilar`.
-   Apresentação dos resultados nas áreas de correção do professor e
    desempenho do aluno.

Os recursos disponíveis dependem da configuração do projeto, da chave de
API e da compatibilidade das migrações com o banco de dados utilizado.

## Integração com o Google Gemini

A aplicação utiliza a API do Google Gemini para gerar embeddings e
produzir análises e feedbacks.

As configurações são carregadas por variáveis de ambiente no arquivo
`.env`. Entre as variáveis utilizadas pela integração estão:

``` env
GEMINI_API_KEY=SUA_CHAVE
GEMINI_MODEL=gemini-3.8-flash
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
GEMINI_EMBEDDING_DIMENSIONS=768
```

Os valores acima representam a configuração documentada para esta
versão. A disponibilidade dos modelos depende da API e da conta
utilizada.

**Nunca coloque uma chave real diretamente no código-fonte ou publique o
arquivo `.env`.** Utilize o `.env.example` como referência para criar
seu próprio arquivo local.

## Banco de dados: versão original e adaptação

A versão original do CodeCop foi desenvolvida utilizando **MySQL**, de
acordo com a infraestrutura e as dependências disponibilizadas no
ambiente escolar do SENAI.

Posteriormente, o projeto foi adaptado para utilizar **SQLite como banco
de dados padrão**, com o objetivo de facilitar a execução em outros
computadores e reduzir a necessidade de instalar e configurar um
servidor MySQL.

Na configuração atual, o Django utiliza o banco SQLite definido em
`Codecop/settings.py`. Os dados estruturados da aplicação, incluindo os
registros relacionados às análises, são gerenciados pelas models e
migrations do Django.

Os embeddings são armazenados por meio do campo/modelo definido na
aplicação, e a similaridade por cosseno é calculada em Python. Portanto,
esta versão não depende de um índice vetorial nativo do MySQL.

O arquivo `SQL_COMPLEMENTO_ANALISE_VETORIAL.sql`, caso mantido no
projeto, deve ser entendido como material complementar da implementação
original em MySQL. Ele não é necessário para a configuração SQLite
padrão. As migrations do Django devem ser utilizadas para preparar o
banco da versão adaptada.

A adaptação para SQLite facilita a execução local, mas não garante, por
si só, que todo recurso específico do ambiente MySQL original tenha
comportamento idêntico. Funcionalidades que dependam de SQL ou recursos
exclusivos do MySQL podem exigir adaptações adicionais.

## Configuração e execução

### 1. Requisitos

-   Python instalado.
-   Acesso à internet para instalar as dependências e utilizar a API do
    Gemini.
-   Uma chave da API do Google Gemini para os recursos que dependem da
    integração.

### 2. Criar e ativar o ambiente virtual

Na pasta principal do projeto, execute:

``` bash
python -m venv .venv
```

No Windows (CMD):

``` cmd
.venv\Scripts\activate
```

### 3. Instalar as dependências

Com o ambiente virtual ativado:

``` bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configurar o arquivo `.env`

Crie uma cópia do `.env.example` com o nome `.env`.

Preencha localmente as variáveis necessárias, incluindo:

``` env
DJANGO_SECRET_KEY=SUA_CHAVE_SECRETA_DO_DJANGO
GEMINI_API_KEY=SUA_CHAVE_DA_API_GEMINI
GEMINI_MODEL=gemini-3.8-flash
GEMINI_EMBEDDING_MODEL=gemini-embedding-001
GEMINI_EMBEDDING_DIMENSIONS=768
```

Mantenha no `.env` as demais configurações necessárias que estiverem
presentes no `.env.example`.

O arquivo `.env` contém informações privadas e não deve ser enviado ao
GitHub.

### 5. Aplicar as migrations

``` bash
python manage.py migrate
```

As migrations do Django criam e atualizam a estrutura do banco SQLite
utilizado por esta versão.

### 6. Verificar a configuração

``` bash
python manage.py check
```

### 7. Iniciar o servidor

``` bash
python manage.py runserver
```

Por padrão, a aplicação pode ser acessada em:

`http://127.0.0.1:8000/`

## Fluxo de utilização da análise

O fluxo geral documentado para a funcionalidade é:

1.  O professor cria uma atividade e define a linguagem aceita.
2.  Os alunos acessam a turma e enviam seus arquivos.
3.  A aplicação armazena o arquivo e o conteúdo textual do código.
4.  O professor acessa o espaço de correção e seleciona a atividade.
5.  O professor fornece o arquivo de gabarito.
6.  O professor seleciona o envio que deseja analisar.
7.  A aplicação calcula ou recupera os embeddings necessários e realiza
    as comparações disponíveis.
8.  O Gemini é utilizado para auxiliar na geração da nota e do feedback.
9.  Os resultados são armazenados e apresentados nas telas
    correspondentes.

A execução exata de cada etapa depende da implementação atual das views,
services e models do projeto.

## Como a similaridade é calculada

A implementação documentada utiliza uma pontuação híbrida.

### Python

A pontuação combina:

-   35% de similaridade textual normalizada;
-   35% de similaridade estrutural baseada em AST anonimizada;
-   30% de similaridade vetorial por embeddings.

### HTML, CSS e JavaScript

A pontuação combina:

-   65% de similaridade textual normalizada;
-   35% de similaridade vetorial.

O limiar padrão documentado para sinalizar uma possível similaridade
elevada é de `75%`, configurável pela variável:

``` env
CODECOP_PLAGIO_THRESHOLD=75
```

Esse limiar é um recurso de triagem. Uma pontuação elevada,
isoladamente, não comprova plágio.

## Interpretação do indicador de sinais de uso de IA

Não existe um método confiável que determine a porcentagem real de
código escrito por inteligência artificial apenas pela análise do código
final.

Por esse motivo, o campo `percentual_ia` deve ser interpretado como um
**indicador heurístico de sinais estilísticos**, e não como uma medição
ou prova de autoria por IA.

Esse indicador não deve ser utilizado isoladamente para penalizar
estudantes. Qualquer conclusão deve envolver revisão humana e
consideração do contexto da atividade.

## Como a nota é calculada

A similaridade com o gabarito não é convertida diretamente em nota.

Na implementação documentada, o Gemini recebe informações da atividade,
o código enviado, o gabarito e dados das comparações disponíveis. A
resposta estruturada contém um percentual de aproveitamento, utilizado
pelo backend para calcular a nota proporcional à pontuação máxima.

A fórmula é:

``` text
nota = nota_maxima * percentual_nota / 100
```

Exemplo: em uma atividade com nota máxima de 10 e aproveitamento de 82%,
a nota calculada será 8,20.

Como modelos de linguagem podem cometer erros, o professor deve revisar
os resultados antes de utilizá-los como avaliação definitiva.

## Segurança

-   O CodeCop não executa diretamente o código enviado pelos estudantes.
-   O arquivo `.env` não deve ser publicado.
-   Chaves de API e chaves secretas devem ser mantidas em variáveis de
    ambiente.
-   Conteúdos enviados por usuários devem ser tratados como dados não
    confiáveis.
-   Análises automatizadas devem ser revisadas por uma pessoa
    responsável.

A decisão de não executar os códigos enviados evita que arquivos de
estudantes sejam executados diretamente no servidor da aplicação. A
execução de código não confiável exigiria um ambiente isolado e
controles de segurança adicionais.

## Custos e desempenho

A utilização da API do Gemini pode gerar custos ou estar sujeita aos
limites do plano e da conta utilizados.

A geração inicial de embeddings e a produção de análises podem exigir
chamadas à API. Embeddings armazenados podem ser reutilizados conforme
as regras implementadas no projeto e desde que o conteúdo correspondente
não tenha mudado.

Em cenários com grande volume de envios, o processamento assíncrono em
filas pode ser considerado como evolução futura para evitar que
operações demoradas bloqueiem requisições web.

## Contexto acadêmico

O CodeCop foi desenvolvido no contexto da formação técnica em
**Desenvolvimento de Sistemas do SENAI**. A integração com o Gemini e os
recursos de análise de similaridade fazem parte da evolução do projeto,
que posteriormente recebeu adaptações para facilitar sua execução fora
da infraestrutura escolar.

------------------------------------------------------------------------

**Desenvolvido por Heloisa Vecchi.**
