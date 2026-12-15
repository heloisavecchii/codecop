-- =========================================================
-- CODECOP - complemento para o schema SQL de referência
-- =========================================================
-- RECOMENDAÇÃO: se o projeto Django já usa migrations, NÃO execute
-- este arquivo. Use: python manage.py migrate
--
-- Este SQL existe apenas para documentar o equivalente das novas
-- estruturas quando o banco é criado/manipulado manualmente.

USE codecop_db;

-- JSON estruturado da correção (acertos, erros, recomendações etc.).
ALTER TABLE resultado_analise
    ADD COLUMN detalhes_json JSON NULL;

-- Embeddings do Gemini armazenados no MySQL Community.
-- O cálculo de cosseno é feito pela aplicação Python.
CREATE TABLE embedding_codigo (
    id_embedding       INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    id_envio           INT UNSIGNED NULL UNIQUE,
    id_gabarito        INT UNSIGNED NULL UNIQUE,
    vetor              JSON NOT NULL,
    modelo             VARCHAR(100) NOT NULL,
    dimensoes          INT UNSIGNED NOT NULL,
    hash_conteudo      CHAR(64) NOT NULL,
    data_atualizacao   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                       ON UPDATE CURRENT_TIMESTAMP,

    CONSTRAINT fk_embedding_envio
        FOREIGN KEY (id_envio) REFERENCES envio(id_envio)
        ON DELETE CASCADE,

    CONSTRAINT fk_embedding_gabarito
        FOREIGN KEY (id_gabarito) REFERENCES gabarito(id_gabarito)
        ON DELETE CASCADE,

    INDEX idx_embedding_hash (hash_conteudo)
) ENGINE=InnoDB;

-- Linguagens que a correção automática desta versão suporta.
INSERT INTO linguagem_programacao
    (nome, extensao_padrao, versao_suportada, status)
SELECT 'HTML', '.html', 'HTML5', 'ativo'
WHERE NOT EXISTS (
    SELECT 1 FROM linguagem_programacao WHERE LOWER(nome) = 'html'
);

INSERT INTO linguagem_programacao
    (nome, extensao_padrao, versao_suportada, status)
SELECT 'CSS', '.css', 'CSS3', 'ativo'
WHERE NOT EXISTS (
    SELECT 1 FROM linguagem_programacao WHERE LOWER(nome) = 'css'
);
