
const formulario = document.getElementById("form-busca");
const resultado = document.getElementById("resultado-busca");
const botao = document.getElementById("botao-busca");

function criarTexto(tag, texto) {
    const elemento = document.createElement(tag);
    elemento.textContent = texto;
    return elemento;
}

// ==========================================
// BUSCAR POSTOS PELO CEP
// ==========================================

formulario.addEventListener("submit", async function(evento) {
    evento.preventDefault();

    const cep = document.getElementById("cep").value.trim();

    botao.disabled = true;
    botao.textContent = "Buscando...";

    resultado.replaceChildren(
        criarTexto("p", "Localizando postos. Aguarde...")
    );

    try {
        const resposta = await fetch("/api/buscar-postos", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ cep: cep })
        });

        const dados = await resposta.json();

        resultado.replaceChildren();

        if (!resposta.ok) {
            resultado.appendChild(
                criarTexto("p", dados.erro || "Erro na pesquisa.")
            );
            return;
        }

        resultado.appendChild(
            criarTexto("h3", "Postos mais próximos")
        );

        resultado.appendChild(
            criarTexto("p", "Endereço: " + dados.endereco)
        );

        if (dados.postos.length === 0) {
            resultado.appendChild(
                criarTexto("p", "Nenhum posto localizado.")
            );
        }

        // ==========================================
        // MOSTRAR OS POSTOS ENCONTRADOS
        // ==========================================

        dados.postos.forEach((posto, indice) => {
            const card = document.createElement("div");
            card.className = "resultado";

            card.appendChild(
                criarTexto("h3", `${indice + 1}º - ${posto.nome}`)
            );

            card.appendChild(
                criarTexto("p", posto.endereco + " - Matão/SP")
            );

            card.appendChild(
                criarTexto(
                    "p",
                    `Distância aproximada: ${posto.distancia} km`
                )
            );

            // ==========================================
            // BOTÃO VER VACINAS DISPONÍVEIS
            // ==========================================

            const botaoVacinas = document.createElement("button");
            botaoVacinas.type = "button";
            botaoVacinas.textContent = "Ver vacinas disponíveis";

            const listaVacinas = document.createElement("div");
            listaVacinas.className = "lista-vacinas";
            listaVacinas.hidden = true;

            botaoVacinas.addEventListener("click", async () => {

                // Fechar a lista caso esteja aberta
                if (!listaVacinas.hidden) {
                    listaVacinas.hidden = true;
                    botaoVacinas.textContent = "Ver vacinas disponíveis";
                    return;
                }

                listaVacinas.hidden = false;
                botaoVacinas.disabled = true;
                botaoVacinas.textContent = "Consultando...";

                listaVacinas.replaceChildren(
                    criarTexto("p", "Consultando vacinas...")
                );

                try {
                    const resposta = await fetch(
                        `/api/vacinas/${posto.id}`
                    );

                    if (!resposta.ok) {
                        throw new Error("Erro na consulta");
                    }

                    const dados = await resposta.json();

                    listaVacinas.replaceChildren();

                    listaVacinas.appendChild(
                        criarTexto("h4", "Vacinas cadastradas")
                    );

                    listaVacinas.appendChild(
                        criarTexto(
                            "small",
                            "Dados demonstrativos. Não representam estoque real."
                        )
                    );

                    if (dados.vacinas.length === 0) {
                        listaVacinas.appendChild(
                            criarTexto("p", "Nenhuma vacina cadastrada.")
                        );
                    }

                    dados.vacinas.forEach(vacina => {
                        const status = vacina.disponivel
                            ? "Disponível (simulado)"
                            : "Indisponível (simulado)";

                        listaVacinas.appendChild(
                            criarTexto(
                                "p",
                                `${vacina.nome} — ${status}`
                            )
                        );
                    });

                    botaoVacinas.textContent = "Ocultar vacinas";

                } catch (erro) {
                    listaVacinas.replaceChildren(
                        criarTexto(
                            "p",
                            "Não foi possível consultar as vacinas."
                        )
                    );

                    botaoVacinas.textContent = "Tentar novamente";

                } finally {
                    botaoVacinas.disabled = false;
                }
            });

            card.appendChild(botaoVacinas);
            card.appendChild(listaVacinas);

            resultado.appendChild(card);
        });

        if (dados.aviso) {
            resultado.appendChild(
                criarTexto("p", dados.aviso)
            );
        }

        resultado.appendChild(
            criarTexto(
                "small",
                "Distâncias em linha reta, sujeitas à precisão dos endereços."
            )
        );

    } catch (erro) {
        resultado.replaceChildren(
            criarTexto(
                "p",
                "Não foi possível conectar ao servidor."
            )
        );

    } finally {
        botao.disabled = false;
        botao.textContent = "Buscar postos";
    }
});
