
import sqlite3
from pathlib import Path

# ==========================================
# CONFIGURAÇÃO DO BANCO DE DADOS
# ==========================================

CAMINHO_BANCO = Path(__file__).resolve().parent / "vacinas.db"


def conectar():
    return sqlite3.connect(CAMINHO_BANCO)


# ==========================================
# POSTOS DE SAÚDE
# ==========================================

POSTOS = [
    ("UBS Vila Pereira", "Rua Constantino Bastia, 230"),
    ("UBS Jardim São José", "Avenida Aquelino Benassi, 585"),
    ("UBS Bairro Alto", "Rua Pedro Bigal, 1530"),
    ("UBS IV Centenário", "Rua João Pessoa, 2190"),
    ("Centro de Saúde II", "Avenida Vinte e Oito de Agosto, 465"),
    ("UBS Jardim Paraíso", "Avenida Francisco Albericci, 3060"),
    ("USF São Judas Tadeu / CAIC", "Rua Silvio Quaresima, 53"),
    ("USF São Lourenço do Turvo", "Rua Angelo Pastori, 665")
]


def criar_banco():
    with conectar() as conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS unidades (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL UNIQUE,
                endereco TEXT NOT NULL,
                latitude REAL,
                longitude REAL
            )
        """)

        for nome, endereco in POSTOS:
            conexao.execute("""
                INSERT OR IGNORE INTO unidades
                (nome, endereco)
                VALUES (?, ?)
            """, (nome, endereco))


def listar_unidades():
    with conectar() as conexao:
        conexao.row_factory = sqlite3.Row

        registros = conexao.execute("""
            SELECT *
            FROM unidades
            ORDER BY nome
        """).fetchall()

        return [dict(registro) for registro in registros]


def salvar_coordenadas(id_posto, coordenadas):
    with conectar() as conexao:
        conexao.execute("""
            UPDATE unidades
            SET latitude = ?, longitude = ?
            WHERE id = ?
        """, (
            coordenadas[0],
            coordenadas[1],
            id_posto
        ))


def buscar_posto_por_id(posto_id):
    with conectar() as conexao:
        conexao.row_factory = sqlite3.Row

        registro = conexao.execute("""
            SELECT *
            FROM unidades
            WHERE id = ?
        """, (posto_id,)).fetchone()

        return dict(registro) if registro else None


# ==========================================
# VACINAS DISPONÍVEIS NOS POSTOS
# ==========================================

def criar_tabela_vacinas():
    with conectar() as conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS vacinas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                posto_id INTEGER NOT NULL,
                nome TEXT NOT NULL,
                disponivel INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY (posto_id)
                    REFERENCES unidades(id)
            )
        """)

        nomes_vacinas = [
            "Hepatite B",
            "Tríplice Viral",
            "Febre Amarela",
            "Influenza",
            "Covid-19"
        ]

        unidades = conexao.execute("""
            SELECT id FROM unidades
        """).fetchall()

        for (posto_id,) in unidades:
            for nome in nomes_vacinas:
                existe = conexao.execute("""
                    SELECT id FROM vacinas
                    WHERE posto_id = ? AND nome = ?
                """, (posto_id, nome)).fetchone()

                if existe is None:
                    conexao.execute("""
                        INSERT INTO vacinas
                        (posto_id, nome, disponivel)
                        VALUES (?, ?, 1)
                    """, (posto_id, nome))


def buscar_vacinas(posto_id):
    with conectar() as conexao:
        conexao.row_factory = sqlite3.Row

        registros = conexao.execute("""
            SELECT nome, disponivel
            FROM vacinas
            WHERE posto_id = ?
            ORDER BY nome
        """, (posto_id,)).fetchall()

        return [dict(registro) for registro in registros]


# ==========================================
# CADASTRO DE USUÁRIOS
# ==========================================

def criar_tabela_usuarios():
    with conectar() as conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                senha_hash TEXT NOT NULL
            )
        """)


def cadastrar_usuario(nome, email, senha_hash):
    with conectar() as conexao:
        cursor = conexao.execute("""
            INSERT INTO usuarios
            (nome, email, senha_hash)
            VALUES (?, ?, ?)
        """, (
            nome,
            email,
            senha_hash
        ))

        return cursor.lastrowid


def buscar_usuario_por_email(email):
    with conectar() as conexao:
        conexao.row_factory = sqlite3.Row

        registro = conexao.execute("""
            SELECT *
            FROM usuarios
            WHERE email = ?
        """, (email,)).fetchone()

        return dict(registro) if registro else None


def buscar_usuario_por_id(usuario_id):
    with conectar() as conexao:
        conexao.row_factory = sqlite3.Row

        registro = conexao.execute("""
            SELECT id, nome, email
            FROM usuarios
            WHERE id = ?
        """, (usuario_id,)).fetchone()

        return dict(registro) if registro else None


# ==========================================
# INICIALIZAÇÃO DAS TABELAS
# ==========================================

def inicializar_banco():
    criar_banco()
    criar_tabela_vacinas()
    criar_tabela_usuarios()


# Executa somente quando banco.py é iniciado diretamente
if __name__ == "__main__":
    inicializar_banco()
    print("Banco de dados VacinaMatão inicializado!")
    print("Postos cadastrados:", len(listar_unidades()))


# ==========================================
# CARTEIRA DIGITAL (REGISTROS DO USUÁRIO)
# ==========================================

def criar_tabela_carteira():
    with conectar() as conexao:
        conexao.execute("""
            CREATE TABLE IF NOT EXISTS carteira_vacinas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario_id INTEGER NOT NULL,
                nome TEXT NOT NULL,
                data_aplicacao TEXT NOT NULL,
                proxima_dose TEXT,
                FOREIGN KEY (usuario_id) REFERENCES usuarios(id)
            )
        """)


def listar_carteira(usuario_id):
    with conectar() as conexao:
        conexao.row_factory = sqlite3.Row
        registros = conexao.execute("""
            SELECT id, nome, data_aplicacao, proxima_dose
            FROM carteira_vacinas
            WHERE usuario_id = ?
            ORDER BY data_aplicacao DESC, id DESC
        """, (usuario_id,)).fetchall()
        return [dict(registro) for registro in registros]


def adicionar_vacina_carteira(usuario_id, nome, data_aplicacao, proxima_dose):
    with conectar() as conexao:
        cursor = conexao.execute("""
            INSERT INTO carteira_vacinas
            (usuario_id, nome, data_aplicacao, proxima_dose)
            VALUES (?, ?, ?, ?)
        """, (usuario_id, nome, data_aplicacao, proxima_dose))
        return cursor.lastrowid


def excluir_vacina_carteira(usuario_id, vacina_id):
    with conectar() as conexao:
        cursor = conexao.execute("""
            DELETE FROM carteira_vacinas
            WHERE id = ? AND usuario_id = ?
        """, (vacina_id, usuario_id))
        return cursor.rowcount > 0
