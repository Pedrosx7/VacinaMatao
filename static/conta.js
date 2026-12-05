
document.addEventListener("DOMContentLoaded", () => {

    const formCadastro = document.getElementById("form-cadastro");
    const formLogin = document.getElementById("form-login");
    const formulariosConta = document.getElementById("formularios-conta");
    const usuarioLogado = document.getElementById("usuario-logado");
    const mensagemUsuario = document.getElementById("mensagem-usuario");
    const mensagemConta = document.getElementById("mensagem-conta");
    const botaoSair = document.getElementById("botao-sair");

    if (!formCadastro || !formLogin) {
        console.error("Formulários de cadastro/login não encontrados.");
        return;
    }

    console.log("VacinaMatão: sistema de login carregado!");

    function mostrarMensagem(texto) {
        mensagemConta.textContent = texto;
    }

    function atualizarTela(usuario) {
        const conectado = Boolean(usuario);

        formulariosConta.hidden = conectado;
        usuarioLogado.hidden = !conectado;

        document.dispatchEvent(new CustomEvent("vacina:autenticacao", { detail: { conectado } }));

        mensagemUsuario.textContent = conectado
            ? `Olá, ${usuario.nome}!`
            : "";
    }

    async function enviarDados(url, dados) {
        const resposta = await fetch(url, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(dados)
        });

        const resultado = await resposta.json();

        if (!resposta.ok) {
            throw new Error(resultado.erro || "Erro na solicitação.");
        }

        return resultado;
    }

    // CADASTRAR USUÁRIO
    formCadastro.addEventListener("submit", async (evento) => {
        evento.preventDefault();

        const nome = document.getElementById("cadastro-nome").value.trim();
        const email = document.getElementById("cadastro-email").value.trim();
        const senha = document.getElementById("cadastro-senha").value;

        mostrarMensagem("Cadastrando usuário...");

        try {
            const dados = await enviarDados("/api/cadastrar", {
                nome,
                email,
                senha
            });

            mostrarMensagem(dados.mensagem + " Agora faça login.");
            formCadastro.reset();

        } catch (erro) {
            mostrarMensagem(erro.message);
        }
    });

    // ENTRAR NA CONTA
    formLogin.addEventListener("submit", async (evento) => {
        evento.preventDefault();

        const email = document.getElementById("login-email").value.trim();
        const senha = document.getElementById("login-senha").value;

        mostrarMensagem("Entrando na conta...");

        try {
            const dados = await enviarDados("/api/login", {
                email,
                senha
            });

            atualizarTela(dados.usuario);
            mostrarMensagem(dados.mensagem);
            formLogin.reset();

        } catch (erro) {
            mostrarMensagem(erro.message);
        }
    });

    // SAIR DA CONTA
    botaoSair.addEventListener("click", async () => {
        try {
            const resposta = await fetch("/api/logout", {
                method: "POST"
            });

            if (!resposta.ok) {
                throw new Error("Não foi possível sair da conta.");
            }

            atualizarTela(null);
            mostrarMensagem("Você saiu da sua conta.");

        } catch (erro) {
            mostrarMensagem(erro.message);
        }
    });

    // VERIFICAR SE O USUÁRIO JÁ ESTÁ CONECTADO
    async function verificarLogin() {
        try {
            const resposta = await fetch("/api/usuario");

            if (!resposta.ok) {
                throw new Error("Erro ao verificar a sessão.");
            }

            const dados = await resposta.json();

            atualizarTela(
                dados.autenticado ? dados.usuario : null
            );

        } catch (erro) {
            mostrarMensagem("Não foi possível verificar sua sessão.");
        }
    }

    verificarLogin();
});
