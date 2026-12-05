document.addEventListener("DOMContentLoaded", () => {
    const area = document.getElementById("area-carteira");
    const form = document.getElementById("form-carteira");
    const lista = document.getElementById("lista-carteira");
    const mensagem = document.getElementById("mensagem-carteira");
    const dataAplicacao = document.getElementById("vacina-data");
    const painel = document.getElementById("painel-alertas");

    function dataLocalISO(data) {
        const ano = data.getFullYear();
        const mes = String(data.getMonth() + 1).padStart(2, "0");
        const dia = String(data.getDate()).padStart(2, "0");
        return `${ano}-${mes}-${dia}`;
    }
    dataAplicacao.max = dataLocalISO(new Date());

    function dataBR(data) {
        if (!data) return "Não cadastrada";
        const [ano, mes, dia] = data.split("-");
        return `${dia}/${mes}/${ano}`;
    }

    // Compara datas civis sem depender de fuso horário ou horário de verão.
    function diasAte(dataISO) {
        const hoje = new Date();
        const hojeUTC = Date.UTC(hoje.getFullYear(), hoje.getMonth(), hoje.getDate());
        const [ano, mes, dia] = dataISO.split("-").map(Number);
        return Math.round((Date.UTC(ano, mes - 1, dia) - hojeUTC) / 86400000);
    }

    function situacao(vacina) {
        if (!vacina.proxima_dose) return { chave: "sem-data", rotulo: "Sem próxima dose cadastrada" };
        const dias = diasAte(vacina.proxima_dose);
        if (dias < 0) return { chave: "atrasada", rotulo: `Data ultrapassada há ${-dias} dia(s)` };
        if (dias <= 30) return { chave: "proxima", rotulo: dias === 0 ? "Data cadastrada para hoje" : `Próxima dose em ${dias} dia(s)` };
        return { chave: "em-dia", rotulo: "Próxima dose em mais de 30 dias" };
    }

    async function requisicao(url, opcoes) {
        const resposta = await fetch(url, opcoes);
        const dados = await resposta.json();
        if (!resposta.ok) throw new Error(dados.erro || "Erro na operação.");
        return dados;
    }

    function atualizarResumo(vacinas) {
        const contagens = { "em-dia": 0, "proxima": 0, "atrasada": 0, "sem-data": 0 };
        for (const vacina of vacinas) contagens[situacao(vacina).chave]++;
        document.getElementById("total-vacinas").textContent = vacinas.length;
        document.getElementById("total-em-dia").textContent = contagens["em-dia"];
        document.getElementById("total-proximas").textContent = contagens.proxima;
        document.getElementById("total-atrasadas").textContent = contagens.atrasada;
        document.getElementById("total-sem-data").textContent = contagens["sem-data"];
        painel.hidden = false;
    }

    async function carregar() {
        try {
            const dados = await requisicao("/api/carteira");
            lista.replaceChildren();
            atualizarResumo(dados.vacinas);
            if (!dados.vacinas.length) {
                lista.textContent = "Nenhuma vacina registrada ainda.";
                return;
            }
            for (const vacina of dados.vacinas) {
                const status = situacao(vacina);
                const item = document.createElement("article");
                item.className = `registro-vacina ${status.chave}`;
                const titulo = document.createElement("h4");
                titulo.textContent = vacina.nome;
                const etiqueta = document.createElement("span");
                etiqueta.className = `status-dose status-${status.chave}`;
                etiqueta.textContent = status.rotulo;
                const aplicacao = document.createElement("p");
                aplicacao.textContent = `Aplicação: ${dataBR(vacina.data_aplicacao)}`;
                const proxima = document.createElement("p");
                proxima.textContent = `Próxima dose cadastrada: ${dataBR(vacina.proxima_dose)}`;
                const excluir = document.createElement("button");
                excluir.type = "button";
                excluir.textContent = "Excluir registro";
                excluir.addEventListener("click", async () => {
                    if (!confirm("Deseja excluir este registro?")) return;
                    try {
                        await requisicao(`/api/carteira/${vacina.id}`, { method: "DELETE" });
                        mensagem.textContent = "Registro excluído.";
                        await carregar();
                    } catch (erro) { mensagem.textContent = erro.message; }
                });
                item.append(titulo, etiqueta, aplicacao, proxima, excluir);
                lista.append(item);
            }
        } catch (erro) { mensagem.textContent = erro.message; painel.hidden = true; }
    }

    document.addEventListener("vacina:autenticacao", async (evento) => {
        area.hidden = !evento.detail.conectado;
        if (evento.detail.conectado) await carregar();
        else { lista.replaceChildren(); form.reset(); mensagem.textContent = ""; painel.hidden = true; }
    });

    form.addEventListener("submit", async (evento) => {
        evento.preventDefault();
        const dados = {
            nome: document.getElementById("vacina-nome").value.trim(),
            data_aplicacao: dataAplicacao.value,
            proxima_dose: document.getElementById("vacina-proxima").value
        };
        try {
            await requisicao("/api/carteira", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(dados)
            });
            form.reset();
            mensagem.textContent = "Vacina registrada com sucesso!";
            await carregar();
        } catch (erro) { mensagem.textContent = erro.message; }
    });
});
