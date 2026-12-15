// =========================================================
// CODECOP
// PREFERÊNCIAS GLOBAIS
//
// Tema:
// claro / escuro
//
// Idioma:
// pt / en
//
// Versão estável:
// - sem MutationObserver
// - sem loop de eventos
// - protege elementos com HTML interno
// =========================================================


document.addEventListener(
    "DOMContentLoaded",
    function () {

        aplicarTemaGlobal();
        aplicarIdiomaGlobal();

    }
);


// =========================================================
// TEMA
// =========================================================

function obterTemaAtual() {

    const tema =
        localStorage.getItem(
            "codecop-tema"
        );

    if (tema === "escuro") {
        return "escuro";
    }

    return "claro";
}


// =========================================================
// APLICAR TEMA
// =========================================================

function aplicarTemaGlobal() {

    const tema =
        obterTemaAtual();


    document.documentElement.setAttribute(
        "data-theme",
        tema
    );


    /*
     * Compatibilidade com os estilos antigos
     * que usam body.dark-mode.
     */

    if (document.body) {

        document.body.classList.toggle(
            "dark-mode",
            tema === "escuro"
        );

    }

}


// =========================================================
// ALTERAR TEMA
// =========================================================

function alterarTema(tema) {

    if (
        tema !== "claro"
        &&
        tema !== "escuro"
    ) {
        return;
    }


    localStorage.setItem(
        "codecop-tema",
        tema
    );


    aplicarTemaGlobal();


    /*
     * O evento é disparado somente quando
     * o usuário realmente ALTERA o tema.
     *
     * aplicarTemaGlobal() não dispara evento.
     * Isso evita loops.
     */

    document.dispatchEvent(
        new CustomEvent(
            "codecop:temaAlterado",
            {
                detail: {
                    tema: tema
                }
            }
        )
    );

}


// =========================================================
// IDIOMA
// =========================================================

function obterIdiomaAtual() {

    const idioma =
        localStorage.getItem(
            "codecop-idioma"
        );


    if (idioma === "en") {
        return "en";
    }


    return "pt";
}


// =========================================================
// TRADUZIR TEXTO SIMPLES
// =========================================================

function traduzirTextos(idioma) {

    const elementos =
        document.querySelectorAll(
            "[data-pt][data-en]"
        );


    elementos.forEach(
        function (elemento) {

            /*
             * IMPORTANTE:
             *
             * Se houver outro elemento HTML dentro,
             * não usamos textContent.
             *
             * Isso evita destruir spans, ícones,
             * valores Django, imagens etc.
             */

            if (
                elemento.children.length > 0
            ) {
                return;
            }


            const texto =
                idioma === "en"
                    ? elemento.dataset.en
                    : elemento.dataset.pt;


            if (
                typeof texto === "string"
            ) {

                elemento.textContent =
                    texto;

            }

        }
    );

}


// =========================================================
// PLACEHOLDERS
// =========================================================

function traduzirPlaceholders(idioma) {

    document
        .querySelectorAll(
            "[data-placeholder-pt][data-placeholder-en]"
        )
        .forEach(
            function (elemento) {

                elemento.placeholder =
                    idioma === "en"
                        ? elemento.dataset.placeholderEn
                        : elemento.dataset.placeholderPt;

            }
        );

}


// =========================================================
// TITLE
// =========================================================

function traduzirTitles(idioma) {

    document
        .querySelectorAll(
            "[data-title-pt][data-title-en]"
        )
        .forEach(
            function (elemento) {

                elemento.title =
                    idioma === "en"
                        ? elemento.dataset.titleEn
                        : elemento.dataset.titlePt;

            }
        );

}


// =========================================================
// ARIA LABEL
// =========================================================

function traduzirAriaLabels(idioma) {

    document
        .querySelectorAll(
            "[data-aria-pt][data-aria-en]"
        )
        .forEach(
            function (elemento) {

                elemento.setAttribute(
                    "aria-label",
                    idioma === "en"
                        ? elemento.dataset.ariaEn
                        : elemento.dataset.ariaPt
                );

            }
        );

}


// =========================================================
// ALT DAS IMAGENS
// =========================================================

function traduzirAlt(idioma) {

    document
        .querySelectorAll(
            "[data-alt-pt][data-alt-en]"
        )
        .forEach(
            function (elemento) {

                elemento.alt =
                    idioma === "en"
                        ? elemento.dataset.altEn
                        : elemento.dataset.altPt;

            }
        );

}


// =========================================================
// VALUE
// =========================================================

function traduzirValues(idioma) {

    document
        .querySelectorAll(
            "[data-value-pt][data-value-en]"
        )
        .forEach(
            function (elemento) {

                elemento.value =
                    idioma === "en"
                        ? elemento.dataset.valueEn
                        : elemento.dataset.valuePt;

            }
        );

}


// =========================================================
// TEXTO DINÂMICO
//
// Exemplo:
//
// <span
//     data-template-pt="Enviado em {valor}"
//     data-template-en="Submitted on {valor}"
//     data-i18n-value="06/10/2026"
// ></span>
//
// =========================================================

function traduzirTemplates(idioma) {

    document
        .querySelectorAll(
            "[data-template-pt]" +
            "[data-template-en]" +
            "[data-i18n-value]"
        )
        .forEach(
            function (elemento) {

                const modelo =
                    idioma === "en"
                        ? elemento.dataset.templateEn
                        : elemento.dataset.templatePt;


                const valor =
                    elemento.dataset.i18nValue
                    || "";


                elemento.textContent =
                    modelo.replace(
                        "{valor}",
                        valor
                    );

            }
        );

}


// =========================================================
// APLICAR IDIOMA
// =========================================================

function aplicarIdiomaGlobal() {

    const idioma =
        obterIdiomaAtual();


    document.documentElement.lang =
        idioma === "en"
            ? "en"
            : "pt-br";


    traduzirTextos(
        idioma
    );


    traduzirPlaceholders(
        idioma
    );


    traduzirTitles(
        idioma
    );


    traduzirAriaLabels(
        idioma
    );


    traduzirAlt(
        idioma
    );


    traduzirValues(
        idioma
    );


    traduzirTemplates(
        idioma
    );


    /*
     * Sincroniza o select de configurações.
     */

    const selects = [
        document.getElementById(
            "idioma"
        ),

        document.getElementById(
            "idioma-select"
        )
    ];


    selects.forEach(
        function (select) {

            if (select) {
                select.value = idioma;
            }

        }
    );


    /*
     * NÃO dispara codecop:idiomaAlterado aqui.
     *
     * Isso é proposital.
     *
     * Caso alguma página escute esse evento
     * e chame aplicarIdiomaGlobal(), teríamos
     * risco de recursão.
     */

}


// =========================================================
// ALTERAR IDIOMA
// =========================================================

function alterarIdioma(idioma) {

    if (
        idioma !== "pt"
        &&
        idioma !== "en"
    ) {
        return;
    }


    const idiomaAnterior =
        obterIdiomaAtual();


    localStorage.setItem(
        "codecop-idioma",
        idioma
    );


    aplicarIdiomaGlobal();


    /*
     * O evento ocorre somente após uma
     * ALTERAÇÃO REAL do usuário.
     */

    if (
        idiomaAnterior !== idioma
    ) {

        document.dispatchEvent(
            new CustomEvent(
                "codecop:idiomaAlterado",
                {
                    detail: {
                        idioma: idioma
                    }
                }
            )
        );

    }

}


// =========================================================
// EXPORTAÇÃO GLOBAL
// =========================================================

window.obterTemaAtual =
    obterTemaAtual;

window.aplicarTemaGlobal =
    aplicarTemaGlobal;

window.alterarTema =
    alterarTema;


window.obterIdiomaAtual =
    obterIdiomaAtual;

window.aplicarIdiomaGlobal =
    aplicarIdiomaGlobal;

window.alterarIdioma =
    alterarIdioma;