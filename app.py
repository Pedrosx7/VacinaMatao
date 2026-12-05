
import os
import sqlite3
import time
from datetime import date
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.request import Request, urlopen
from urllib.parse import quote
import xml.etree.ElementTree as ET
import re
import unicodedata

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    session
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from banco import (
    criar_banco,
    criar_tabela_vacinas,
    criar_tabela_usuarios,
    listar_unidades,
    salvar_coordenadas,
    buscar_vacinas,
    cadastrar_usuario,
    buscar_usuario_por_email,
    buscar_usuario_por_id,
    criar_tabela_carteira,
    listar_carteira,
    adicionar_vacina_carteira,
    excluir_vacina_carteira
)

from localizacao import (
    consultar_cep,
    obter_coordenadas,
    calcular_distancia
)


# ==========================================
# CONFIGURAÇÃO DO FLASK
# ==========================================

app = Flask(__name__)

# Para desenvolvimento local.
# Antes de publicar, configure SECRET_KEY no ambiente.
app.secret_key = os.environ.get(
    "SECRET_KEY",
    "chave-temporaria-apenas-para-desenvolvimento"
)

app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

criar_banco()
criar_tabela_vacinas()
criar_tabela_usuarios()
criar_tabela_carteira()


# ==========================================
# PÁGINA INICIAL
# ==========================================

# Notícias: títulos e links obtidos de feed público; cache em memória por 1 hora.
# O feed pode ficar indisponível. Nesse caso mostramos apenas links para as fontes.
_NOTICIAS_CACHE = {"hora": None, "itens": []}
FONTES_SAUDE = [
    ("Ministério da Saúde", "https://www.gov.br/saude/pt-br/assuntos/noticias"),
    ("Fiocruz", "https://portal.fiocruz.br/noticias"),
    ("Agência Brasil", "https://agenciabrasil.ebc.com.br/saude"),
]

def normalizar_texto(texto):
    """Remove acentos e padroniza texto para verificar títulos de notícias."""
    texto = unicodedata.normalize("NFKD", texto.casefold())
    return "".join(letra for letra in texto if not unicodedata.combining(letra))


def noticia_relevante(titulo):
    """Aceita notícias cujo TÍTULO trata de vacinação ou prevenção vacinal."""
    texto = normalizar_texto(titulo)

    # Impede assuntos estranhos ao propósito do VacinaMatão.
    assuntos_excluidos = (
        "bet", "aposta", "cassino", "loteria", "eleicao", "partido",
        "supremo tribunal", "stf", "mercado financeiro", "futebol",
    )
    if any(termo in texto for termo in assuntos_excluidos):
        return False

    # Palavras inteiras evitam falsos positivos em títulos genéricos.
    padrao = (
        r"\b(?:vacin\w*|imuniza\w*|imunizante\w*|"
        r"sarampo|poliomielite|meningite|febre amarela|hepatite b|"
        r"coqueluche|hpv|influenza|gripe|pneumococ\w*|"
        r"calendario vacinal|cobertura vacinal)\b"
    )
    return bool(re.search(padrao, texto))


def carregar_noticias():
    agora = datetime.now(timezone.utc)
    anterior = _NOTICIAS_CACHE["hora"]
    if anterior and (agora - anterior).total_seconds() < 3600:
        return _NOTICIAS_CACHE["itens"]

    itens = []
    try:
        # A busca ajuda a encontrar notícias; a validação final é pelo título.
        consulta = '(vacinação OR vacina OR imunização OR "cobertura vacinal") (site:gov.br/saude OR site:fiocruz.br OR site:agenciabrasil.ebc.com.br)'
        url = 'https://news.google.com/rss/search?q=' + quote(consulta) + '&hl=pt-BR&gl=BR&ceid=BR:pt-419'
        requisicao = Request(url, headers={"User-Agent": "VacinaMatao-MVP/1.0"})
        with urlopen(requisicao, timeout=5) as resposta:
            raiz = ET.fromstring(resposta.read(250000))

        links_vistos = set()
        for item in raiz.findall('./channel/item'):
            titulo = (item.findtext('title') or '').strip()
            link = (item.findtext('link') or '').strip()
            fonte = (item.findtext('source') or '').strip()
            data = (item.findtext('pubDate') or '').strip()

            if not titulo or not link.startswith('https://') or link in links_vistos:
                continue

            fonte_normalizada = normalizar_texto(fonte)
            fontes_permitidas = ('ministerio da saude', 'fiocruz', 'agencia brasil')
            if not any(nome in fonte_normalizada for nome in fontes_permitidas):
                continue
            if not noticia_relevante(titulo):
                continue

            try:
                data_formatada = parsedate_to_datetime(data).strftime('%d/%m/%Y')
            except (ValueError, TypeError, OverflowError):
                data_formatada = ''

            links_vistos.add(link)
            itens.append({"titulo": titulo, "link": link, "fonte": fonte, "data": data_formatada})
            if len(itens) == 3:
                break
    except Exception:
        app.logger.info('Feed de notícias indisponível; exibindo links das fontes.')

    _NOTICIAS_CACHE.update(hora=agora, itens=itens)
    return itens

@app.route("/")
def inicio():
    return render_template("index.html", noticias=carregar_noticias(), fontes=FONTES_SAUDE)


# ==========================================
# BUSCAR POSTOS PELO CEP
# ==========================================

@app.route("/postos")
def pagina_postos():
    return render_template("postos.html")

@app.route("/carteira")
def pagina_carteira():
    return render_template("carteira.html")

@app.route("/conta")
def pagina_conta():
    return render_template("conta.html")


@app.route("/api/buscar-postos", methods=["POST"])
def api_buscar_postos():
    dados_requisicao = request.get_json(silent=True) or {}
    cep = str(dados_requisicao.get("cep", "")).strip()

    try:
        dados = consultar_cep(cep)

        logradouro = dados.get("logradouro", "")
        bairro = dados.get("bairro", "")

        if not logradouro:
            return jsonify({
                "erro": "Este CEP não identifica uma rua específica."
            }), 400

        endereco = f"{logradouro}, {bairro}, Matão, SP, Brasil"
        origem = obter_coordenadas(endereco)

        if origem is None:
            return jsonify({
                "erro": "Não foi possível localizar esse endereço."
            }), 400

        postos = []

        for unidade in listar_unidades():
            if (
                unidade["latitude"] is not None
                and unidade["longitude"] is not None
            ):
                coordenadas = (
                    unidade["latitude"],
                    unidade["longitude"]
                )
            else:
                consulta = (
                    f'{unidade["endereco"]}, Matão, SP, Brasil'
                )

                time.sleep(1.1)
                coordenadas = obter_coordenadas(consulta)

                if coordenadas:
                    salvar_coordenadas(
                        unidade["id"],
                        coordenadas
                    )

            if coordenadas:
                unidade["distancia"] = calcular_distancia(
                    origem,
                    coordenadas
                )
                postos.append(unidade)

        postos.sort(key=lambda p: p["distancia"])

        return jsonify({
            "endereco": endereco,
            "postos": postos[:3],
            "aviso": (
                "Algumas unidades não puderam ser localizadas."
                if len(postos) < 3 else ""
            )
        })

    except ValueError as erro:
        return jsonify({
            "erro": str(erro)
        }), 400

    except Exception:
        app.logger.exception("Erro na busca de postos")

        return jsonify({
            "erro": "Erro ao consultar os postos. Tente novamente."
        }), 500


# ==========================================
# CONSULTAR VACINAS DE UM POSTO
# ==========================================

@app.route("/api/vacinas/<int:posto_id>", methods=["GET"])
def api_vacinas(posto_id):
    posto = next(
        (
            unidade
            for unidade in listar_unidades()
            if unidade["id"] == posto_id
        ),
        None
    )

    if posto is None:
        return jsonify({
            "erro": "Posto não encontrado."
        }), 404

    vacinas = buscar_vacinas(posto_id)

    return jsonify({
        "posto": posto["nome"],
        "vacinas": vacinas,
        "demonstracao": True
    })


# ==========================================
# CADASTRO DE USUÁRIO
# ==========================================

@app.route("/api/cadastrar", methods=["POST"])
def api_cadastrar():
    dados = request.get_json(silent=True) or {}

    nome = str(dados.get("nome", "")).strip()
    email = str(dados.get("email", "")).strip().lower()
    senha = str(dados.get("senha", ""))

    if not nome or not email or "@" not in email or len(senha) < 8:
        return jsonify({
            "erro": (
                "Informe nome, e-mail válido e "
                "senha de pelo menos 8 caracteres."
            )
        }), 400

    if buscar_usuario_por_email(email):
        return jsonify({
            "erro": "Este e-mail já está cadastrado."
        }), 409

    senha_hash = generate_password_hash(senha)

    try:
        usuario_id = cadastrar_usuario(
            nome,
            email,
            senha_hash
        )

    except sqlite3.IntegrityError:
        return jsonify({
            "erro": "Este e-mail já está cadastrado."
        }), 409

    return jsonify({
        "mensagem": "Cadastro realizado com sucesso!",
        "usuario_id": usuario_id
    }), 201


# ==========================================
# LOGIN DE USUÁRIO
# ==========================================

@app.route("/api/login", methods=["POST"])
def api_login():
    dados = request.get_json(silent=True) or {}

    email = str(dados.get("email", "")).strip().lower()
    senha = str(dados.get("senha", ""))

    usuario = buscar_usuario_por_email(email)

    if (
        usuario is None
        or not check_password_hash(
            usuario["senha_hash"],
            senha
        )
    ):
        return jsonify({
            "erro": "E-mail ou senha incorretos."
        }), 401

    session.clear()
    session["usuario_id"] = usuario["id"]

    return jsonify({
        "mensagem": "Login realizado com sucesso!",
        "usuario": {
            "id": usuario["id"],
            "nome": usuario["nome"],
            "email": usuario["email"]
        }
    })


# ==========================================
# CONSULTAR USUÁRIO CONECTADO
# ==========================================

@app.route("/api/usuario", methods=["GET"])
def api_usuario():
    usuario_id = session.get("usuario_id")

    if usuario_id is None:
        return jsonify({
            "autenticado": False
        })

    usuario = buscar_usuario_por_id(usuario_id)

    if usuario is None:
        session.clear()

        return jsonify({
            "autenticado": False
        })

    return jsonify({
        "autenticado": True,
        "usuario": usuario
    })


# ==========================================
# SAIR DA CONTA
# ==========================================

@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()

    return jsonify({
        "mensagem": "Você saiu da sua conta."
    })


# ==========================================
# CARTEIRA DIGITAL DO USUÁRIO CONECTADO
# ==========================================

def usuario_autenticado():
    usuario_id = session.get("usuario_id")
    if not usuario_id or not buscar_usuario_por_id(usuario_id):
        return None
    return usuario_id


def validar_data(texto):
    try:
        valor = date.fromisoformat(texto)
        if valor.isoformat() != texto or valor > date.today():
            return None
        return valor
    except (TypeError, ValueError):
        return None


@app.route("/api/carteira", methods=["GET"])
def api_listar_carteira():
    usuario_id = usuario_autenticado()
    if usuario_id is None:
        return jsonify({"erro": "Entre na sua conta para ver a carteira."}), 401
    return jsonify({"vacinas": listar_carteira(usuario_id)})


@app.route("/api/carteira", methods=["POST"])
def api_adicionar_carteira():
    usuario_id = usuario_autenticado()
    if usuario_id is None:
        return jsonify({"erro": "Entre na sua conta para cadastrar vacinas."}), 401

    dados = request.get_json(silent=True) or {}
    nome = str(dados.get("nome", "")).strip()
    aplicacao = str(dados.get("data_aplicacao", "")).strip()
    proxima = str(dados.get("proxima_dose", "") or "").strip()

    data_aplicacao = validar_data(aplicacao)
    if not nome or len(nome) > 100 or data_aplicacao is None:
        return jsonify({"erro": "Informe uma vacina e uma data de aplicação válida (não futura)."}), 400
    if proxima:
        try:
            data_proxima = date.fromisoformat(proxima)
            if data_proxima.isoformat() != proxima or data_proxima <= data_aplicacao:
                raise ValueError()
        except ValueError:
            return jsonify({"erro": "A próxima dose deve ter data posterior à aplicação."}), 400

    vacina_id = adicionar_vacina_carteira(usuario_id, nome, aplicacao, proxima or None)
    return jsonify({"mensagem": "Vacina registrada!", "id": vacina_id}), 201


@app.route("/api/carteira/<int:vacina_id>", methods=["DELETE"])
def api_excluir_carteira(vacina_id):
    usuario_id = usuario_autenticado()
    if usuario_id is None:
        return jsonify({"erro": "Entre na sua conta."}), 401
    if not excluir_vacina_carteira(usuario_id, vacina_id):
        return jsonify({"erro": "Registro não encontrado."}), 404
    return jsonify({"mensagem": "Registro excluído."})


# ==========================================
# INICIAR SERVIDOR
# ==========================================

if __name__ == "__main__":
    app.run(debug=True)
