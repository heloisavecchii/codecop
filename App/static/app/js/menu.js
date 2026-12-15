document.addEventListener(
    "DOMContentLoaded",
    function () {

        // =================================================
        // ELEMENTOS
        // =================================================

        const botao =
            document.querySelector(".menu-toggle");

        const sidebar =
            document.querySelector(".sidebar");

        const overlay =
            document.querySelector(".sidebar-overlay");


        // =================================================
        // SEGURANÇA
        // =================================================

        if (!botao || !sidebar) {

            console.error(
                "CODECOP: botão do menu ou sidebar não encontrados."
            );

            return;

        }


        // =================================================
        // ABRIR MENU
        // =================================================

        function abrirMenu() {

            /*
             * Mantém as classes que seu CSS original
             * pode estar utilizando.
             */

            sidebar.classList.add("aberta");

            botao.classList.add("aberto");


            if (overlay) {

                overlay.classList.add("ativo");

            }


            /*
             * Atributo de acessibilidade.
             */

            botao.setAttribute(
                "aria-expanded",
                "true"
            );

        }


        // =================================================
        // FECHAR MENU
        // =================================================

        function fecharMenu() {

            sidebar.classList.remove("aberta");

            botao.classList.remove("aberto");


            if (overlay) {

                overlay.classList.remove("ativo");

            }


            botao.setAttribute(
                "aria-expanded",
                "false"
            );

        }


        // =================================================
        // ALTERNAR MENU
        // =================================================

        function alternarMenu(evento) {

            /*
             * Impede qualquer comportamento inesperado
             * do botão.
             */

            evento.preventDefault();

            evento.stopPropagation();


            const estaAberto =
                sidebar.classList.contains("aberta");


            if (estaAberto) {

                fecharMenu();

            } else {

                abrirMenu();

            }

        }


        // =================================================
        // BOTÃO HAMBÚRGUER
        // =================================================

        botao.addEventListener(
            "click",
            alternarMenu
        );


        // =================================================
        // OVERLAY
        // =================================================

        if (overlay) {

            overlay.addEventListener(
                "click",
                fecharMenu
            );

        }


        // =================================================
        // TECLA ESC
        // =================================================

        document.addEventListener(
            "keydown",
            function (evento) {

                if (evento.key === "Escape") {

                    fecharMenu();

                }

            }
        );


        // =================================================
        // LINKS DO MENU
        // =================================================

        const links =
            sidebar.querySelectorAll("nav a");


        links.forEach(
            function (link) {

                link.addEventListener(
                    "click",
                    fecharMenu
                );

            }
        );


   

        fecharMenu();

    }
);