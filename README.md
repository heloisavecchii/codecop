# CodeCop --- Análise Inteligente de Código

O **CodeCop** é uma aplicação web desenvolvida com Django, voltada à
análise de códigos-fonte e à identificação de similaridades entre
soluções enviadas por estudantes.

O projeto integra recursos de inteligência artificial do Google Gemini
para auxiliar na análise dos códigos, combinando técnicas de comparação
e análise automatizada.

## Funcionalidades

-   Análise de códigos-fonte enviados à plataforma.
-   Identificação de similaridades entre diferentes soluções.
-   Análise automatizada com integração à API do Google Gemini.
-   Organização e gerenciamento das atividades e dos envios.
-   Interface web desenvolvida com Django.

## Tecnologias utilizadas

-   **Python** --- linguagem principal.
-   **Django** --- desenvolvimento da aplicação web.
-   **SQLite / MySQL** --- gerenciamento de banco de dados.
-   **Google Gemini API** --- recursos de inteligência artificial.
-   **HTML, CSS e JavaScript** --- estrutura, estilização e
    interatividade.
-   **Pillow** --- processamento de imagens.

## Banco de dados e adaptação

A versão original do CodeCop foi desenvolvida utilizando **MySQL**,
considerando a infraestrutura e as dependências disponibilizadas no
ambiente escolar do SENAI.

Posteriormente, o projeto foi adaptado para utilizar **SQLite** como
banco de dados padrão. Essa alteração foi realizada para reduzir a
necessidade de configurações externas e permitir que a aplicação seja
executada em diferentes computadores, sem depender de um servidor MySQL
local.

A adaptação preserva a estrutura principal da aplicação, embora recursos
específicos originalmente associados ao MySQL possam exigir
configurações adicionais.

## Como executar o projeto

### 1. Clone o repositório

``` bash
git clone https://github.com/heloisavecchii/codecop.git
cd codecop
```

### 2. Crie um ambiente virtual

``` bash
python -m venv .venv
```

### 3. Ative o ambiente virtual

No Windows:

``` bash
.venv\Scripts\activate
```

### 4. Instale as dependências

``` bash
pip install -r requirements.txt
```

### 5. Configure as variáveis de ambiente

Crie uma cópia do arquivo `.env.example` com o nome `.env` e configure
as variáveis necessárias, incluindo sua chave da API do Google Gemini e
a chave secreta do Django.

**Não compartilhe ou publique o arquivo `.env`.**

### 6. Execute as migrações

``` bash
python manage.py migrate
```

### 7. Inicie o servidor

``` bash
python manage.py runserver
```

Acesse a aplicação em:

`http://127.0.0.1:8000/`

## Observações

-   Uma chave válida da API do Google Gemini é necessária para utilizar
    os recursos que dependem da integração com inteligência artificial.
-   O projeto utiliza SQLite por padrão nesta versão adaptada.
-   O arquivo `.env` e outros arquivos locais ou privados não fazem
    parte do repositório.

## Sobre o projeto

O CodeCop foi desenvolvido no contexto da formação técnica em
**Desenvolvimento de Sistemas do SENAI**, envolvendo conceitos de
desenvolvimento web, banco de dados, lógica de programação e integração
com inteligência artificial.

O projeto representa a aplicação prática dos conhecimentos adquiridos
durante a formação, além da exploração de tecnologias utilizadas no
desenvolvimento de software.

------------------------------------------------------------------------

**Desenvolvido por Heloisa Vecchi.**
